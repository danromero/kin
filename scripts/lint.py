"""Loose ends: what the pages on file say that a claim has passed over.

A person or a model weighs the evidence. This only makes sure none of it went unweighed, so two readers of the same pages have to
deal with the same facts. It never says who is right. Every point can be answered: with a claim about what the page says, at any
grade, or by naming the record in the reason, analysis, resolution or note of the person it is about."""
import difflib, re
from collections import defaultdict
from kin_store import KIN, STRENGTH, root_record, slug

ACCEPTED=('proven','probable')
CHRISTENED=('birth','baptism')
ENDED=('death','burial','gravestone')
NEAR_YEARS=5  # Children of one name this close together are easy to take for each other.
MAIN=r'child|groom|bride|deceased|buried|testator|petitioner|writer|head'
LEAD=r'^(?:(?:the|late|named|as|said|reported|stated|to|be|formerly) )*'

def first(name):return (slug(name).split('-') or [''])[0]
def alike(a,b):
    """The same given name and surname, whatever stands between or after them."""
    a,b=slug(a).split('-'),slug(b).split('-')
    return a==b or a[0]==b[0] and len(a)>1 and len(b)>1 and (a[1]==b[1] or a[-1]==b[-1])

def same_parent(stated,name,surnames):
    """Could the parent a page names be this person? Spellings drift, and a mother may go by her husband’s surname."""
    a,b=slug(stated).split('-'),slug(name).split('-')
    if a[0]!=b[0]:return False
    return len(a)<2 or len(b)<2 or a[1] in surnames or difflib.SequenceMatcher(None,a[1],b[1]).ratio()>=.6

def relations(r):
    """Who the page says is whose parent, as (child entry, father or mother or parent, parent entry). Read from the roles."""
    E=r.get('entries',[])
    role={e['n']:re.sub(r'\s+',' ',re.sub(LEAD,'',e['role'].casefold().replace('’',"'"))) for e in E}
    main=[n for n,t in role.items() if re.match(rf"(?:{MAIN})\b(?!')",t)]
    subject=[n for n in main if re.match(r'(?:child|deceased|buried)\b',role[n])]
    def find(words):
        """The entry a phrase means: 'the groom', or a name."""
        words=re.sub(r'^the ','',words)
        if m:=re.match(rf'({MAIN})\b',words):return next((n for n in main if role[n].startswith(m[1]) or m[1]=='deceased' and role[n].startswith('buried')),None)
        named=[e['n'] for e in E if re.match(rf'{re.escape(first(e["name"]))}\b',slug(words))]
        return named[0] if len(named)==1 else next((n for n in named if n in main),None)
    out=[]
    for n,t in role.items():
        child=parent=None
        kind='parent'
        if m:=re.match(r'(father|mother) of (.+)',t):kind,child,parent=m[1],find(m[2]),n
        elif m:=re.match(rf"({MAIN})'s (father|mother)\b",t):kind,child,parent=m[2],find(m[1]),n
        elif m:=re.match(r'(father|mother)(?=$|[,;(])',t):kind,child,parent=m[1],subject[0] if len(subject)==1 else None,n
        elif m:=re.match(r'(?:\w+ )?(?:son|daughter|child) of (.+)',t):child,parent=n,find(m[1])
        elif m:=re.match(rf"({MAIN})'s (?:son|daughter|child)\b",t):child,parent=n,find(m[1])
        if child and parent and child!=parent:out.append((child,kind,parent))
    return out

def year(v):
    m=re.search(r'\d{4}',v or '')
    return int(m[0]) if m else None

class Desk:
    """The records and people side by side, with who each entry is taken to be."""
    def __init__(self,data):
        self.R,self.P=data['records'],data['people']
        self.said={k:relations(r) for k,r in self.R.items()}
        self.entry={k:{e['n']:e for e in r.get('entries',[])} for k,r in self.R.items()}
        self.who=defaultdict(dict)
        names=lambda p:[p['name']]+[c['value'] for c in p.get('claims',[]) if c['field'] in ('name','alias') and c['grade']!='disproven']
        self.names={i:names(p) for i,p in self.P.items()}
        for k,r in self.R.items():
            for e in r.get('entries',[]):
                # A profile can be noted beside someone who is not that person, such as a sponsor. The given name tells them apart.
                if 'near' in e and any(first(e['name'])==first(n) for n in self.names[e['near']]):self.who[k][e['n']]=e['near']
        for i,p in self.P.items():
            for c in p.get('claims',[]):
                if c['grade'] not in ACCEPTED+('possible',):continue
                for t in c.get('cites',[]):
                    k,n=t['record'],t.get('entry')
                    if not n or t.get('evidence')=='negative':continue
                    for child,kind,parent in self.said[k]:
                        if c['field'] in ('father','mother') and kind in (c['field'],'parent') and n in (child,parent):
                            self.who[k].setdefault(child,i)
                            self.who[k].setdefault(parent,c['value'])
                    if c['field'] not in KIN and n in self.entry[k] and any(first(self.entry[k][n]['name'])==first(x) for x in self.names[i]):self.who[k].setdefault(n,i)

    def full(self,k,n):
        """The name on an entry. A child entered by given name alone takes the father’s surname, or the mother’s if no father is named."""
        name=self.entry[k][n]['name']
        if '-' in slug(name):return name
        over={kind:self.entry[k][pa]['name'] for ch,kind,pa in self.said[k] if ch==n}
        named=over.get('father') or over.get('parent') or over.get('mother') or ''
        return name+' '+named.split()[1] if len(named.split())>1 else name

    def name(self,i):return f"{self.P[i]['name']} ({i})"
    def claims(self,i,*fields):return [c for c in self.P[i].get('claims',[]) if c['field'] in fields and c['grade']!='unreviewed']
    def holds(self,i,*fields):return [c for c in self.claims(i,*fields) if c['grade'] in ACCEPTED]

    def answered(self,i,k,*fields):
        """Has anyone dealt with this record when judging these things about this person?"""
        words=lambda x:' '.join(str(x.get(f,'')) for f in ('reason','analysis','resolution','search','text'))
        return any(k in words(n) or k in n.get('records',[]) for n in self.P[i].get('notes',[])) or any(k in words(c) or any(t['record']==k for t in c.get('cites',[])) for c in self.claims(i,*fields))

    def dated(self,i):
        """The years this person is known to have been alive, apart from birth and baptism."""
        return sorted(y for c in self.holds(i,'marriage_date','death_date','burial_date') if (y:=year(c['value'])))

def born(d,i,c):
    """The birth or baptism pages a claim takes to be this person's, with their entry on each."""
    for t in c.get('cites',[]):
        k=t['record']
        if d.R[k]['type'] not in CHRISTENED or t.get('evidence')=='negative':continue
        n=next((n for n,w in d.who[k].items() if w==i),None)
        if n:yield k,n

def told(d,i,role,parent):
    """The separate records on file that name this parent for this person. Copies count once, and accounts someone compiled not at all."""
    return {root_record(d.R,k) for k in d.R if d.R[k].get('kind')!='authored' for ch,kind,pa in d.said[k] if kind in (role,'parent') and d.who[k].get(ch)==i and d.who[k].get(pa)==parent}

def about(d,i):
    """Everything loose about one person, as (record or None, what to do)."""
    out=[]
    recs=set(d.P[i]['records'])|{t['record'] for c in d.claims(i,'father','mother') for t in c.get('cites',[])}
    held={role:d.holds(i,role) for role in ('father','mother')}
    # A page that names another parent.
    for k in sorted(d.R):
        root=root_record(d.R,k)
        for child,kind,parent in d.said[k]:
            if kind=='parent':continue
            taken=d.who[k].get(child)
            if taken!=i and not (taken is None and k in recs and any(alike(d.full(k,child),x) for x in d.names[i])):continue
            known=d.claims(i,kind)
            stated=d.entry[k][parent]['name']
            surnames={slug(x).split('-')[-1] for x in d.names[i]+[d.full(k,child)]} if kind=='mother' else set()
            if any(c['value']==d.who[k].get(parent) or any(same_parent(stated,x,surnames) for x in d.names[c['value']]) for c in known):continue
            if k!=root and any(ch and d.who[root].get(ch)==i for ch,kd,_ in d.said[root] if kd==kind):continue  # A copy that misreads a page already used.
            if d.answered(i,k,kind):continue
            if not known:continue  # See gaps.
            out.append((k,f"{k}.{parent} names {stated} as {kind} of {d.name(i)}, who has {d.name(known[0]['value'])}. Judge that too: claim it as possible or disproven, or say in the {kind} claim why {k} does not count"))
    # One entry is one person, even when nobody knows where they came from.
    for role in held:
        by=defaultdict(dict)
        for c in d.claims(i,role):
            for t in c.get('cites',[]):
                if c['grade'] in ('possible','speculative') and 'entry' in t and t.get('evidence')!='negative' and not ('analysis' in c and d.dated(c['value'])):by[t['record'],t['entry']][c['value']]=c
        for (k,n),rivals in sorted(by.items()):
            if held[role] or len(rivals)<2 or n not in d.entry[k] or not all(first(d.P[v]['name'])==first(d.entry[k][n]['name']) for v in rivals):continue
            out.append((k,f"{k}.{n} is one person, and {' and '.join(d.name(v) for v in sorted(rivals))} are both offered as that {role} of {d.name(i)}. If the doubt is only which baptism is theirs, use one profile for the {role}, claim it at the grade {k} earns, and put the doubt on that profile’s own parents. If they are two grown people, each needs a marriage, death or burial of their own, and --analysis in both claims"))
    for role,claims in held.items():
        for c in claims:
            cited=[(t['record'],t.get('entry')) for t in c.get('cites',[]) if t.get('evidence')!='negative']
            # The entry cited does not say it.
            says=[1 for k,n in cited for ch,kind,pa in d.said[k] if kind in (role,'parent') and n in (ch,pa) and d.who[k].get(ch)==i and d.who[k].get(pa)==c['value']]
            if cited and not says and 'analysis' not in c:
                k,n=cited[0]
                what=f"{k}.{n} is entered as “{d.entry[k][n]['role']}”" if n in d.entry[k] else k
                out.append((k,f"{c['id']} makes {d.name(c['value'])} the {role} of {d.name(i)}, and no entry it cites says so: {what}. Give the reasoning with --analysis. If the page does say it, enter the role as “{role} of” and the child’s name"))
            # A copy cited in place of the page it copies.
            if cited and all(root_record(d.R,k)!=k for k,_ in cited):
                k=cited[0][0]
                out.append((k,f"{c['id']} rests on {k}, a copy of {root_record(d.R,k)}. Cite the page itself"))
        # A birth or baptism that names one parent and not this one.
        other=dict(father='mother',mother='father')[role]
        for k in sorted(d.R) if claims else []:
            if d.R[k]['type'] not in CHRISTENED:continue
            mine=[(kind,pa) for ch,kind,pa in d.said[k] if d.who[k].get(ch)==i]
            if mine and {kind for kind,_ in mine}=={other} and (len(told(d,i,role,claims[0]['value']))<2 or not d.answered(i,k,role)):
                out.append((k,f"{k}, the {d.R[k]['type']} of {d.name(i)}, names a {other} and no {role}, and {claims[0]['id']} gives {d.name(claims[0]['value'])}. Hold that at possible until two separate records name them, not counting family accounts, and say in the claim why {k} is silent"))
    alive=d.dated(i)
    seen=set()
    for c in d.holds(i,'father','mother','birth_date','baptism_date'):
        for k,n in born(d,i,c):
            if k in seen:continue
            seen.add(k)
            when=year(d.R[k].get('date'))
            called=d.full(k,n)
            parents={slug(d.entry[k][pa]['name']) for ch,_,pa in d.said[k] if ch==n}
            for j,r in sorted(d.R.items()):
                then=year(r.get('date'))
                if j==k or 'version_of' in r or 'version_of' in d.R[k] or not when or not then or root_record(d.R,j)==root_record(d.R,k):continue
                for m,e in d.entry[j].items():
                    if not alike(d.full(j,m),called) or d.who[j].get(m,i)!=i:continue  # Already told apart.
                    mine={slug(d.entry[j][pa]['name']) for ch,_,pa in d.said[j] if ch==m}
                    # The child on that page was buried before this person did something.
                    if r['type'] in ENDED and re.match(LEAD+r'(?:deceased|buried|child)\b',e['role'].casefold()) and parents&mine and alive and when<=then<alive[0] and not d.answered(i,j,'father','mother','birth_date','baptism_date'):
                        out.append((j,f"{j} buries {d.full(j,m)} in {then}, with a parent of the same name as in {k}. {d.name(i)} was alive in {alive[0]}, so {k} may be another child’s. Say why it is not"))
                    # Another child of the same name, not yet told apart.
                    elif r['type'] in CHRISTENED and abs(then-when)<=NEAR_YEARS and any(ch==m for ch,_,_ in d.said[j]) and not d.answered(i,j,'father','mother','birth_date','baptism_date'):
                        out.append((j,f"{j} is the {r['type']} of another {d.full(j,m)}, in {then}. Say what shows that {k} is the one for {d.name(i)}"))
    # Nobody chosen, and pages that offer a choice.
    if alive and not any(d.claims(i,x) for x in ('father','mother')):
        same=[k for k,r in sorted(d.R.items()) if k in recs or r['type'] in CHRISTENED and (y:=year(r.get('date'))) and 14<=alive[0]-y<=60
              for ch,_,_ in d.said[k] if r['type'] in CHRISTENED and d.who[k].get(ch) in (None,i) and any(alike(d.full(k,ch),x) for x in d.names[i])]
        same=sorted({root_record(d.R,k) for k in same})
        if same:out.append((None,f"{d.name(i)} has no parents on file, and {', '.join(same)} {'baptize someone' if len(same)>1 else 'baptizes someone'} of that name. If one of them may be the same person, claim on {i} the parents each one gives, as possible, so the choice shows. Do not make a profile for each baptism"))
    return out+[(None,x) for x in order(d,i)]

def gaps(d,i):
    """Plain facts on a page about this person that nobody has entered."""
    out=[]
    for k in sorted(d.R):
        for child,kind,parent in d.said[k]:
            if kind!='parent' and d.who[k].get(child)==i and root_record(d.R,k)==k and not d.claims(i,kind):
                out.append((k,f"{k}.{parent} names {d.entry[k][parent]['name']} as {kind} of {d.name(i)}, who has none on file. Claim it at the grade it deserves"))
    # Every child of theirs, whoever the question was about.
    for k in sorted(d.R):
        if root_record(d.R,k)!=k or d.R[k].get('kind')=='authored':continue
        for child,_,parent in d.said[k]:
            # Someone of that name on file may be the child. That is a question of identity, which about raises.
            if d.who[k].get(parent)==i and child not in d.who[k] and not any(alike(d.full(k,child),x) for names in d.names.values() for x in names):
                out.append((k,f"{k}.{child} names {d.full(k,child)} as a child of {d.name(i)}, and nobody has said who that is. Add them with kin person and claim the parents. If they are on file, claim something about them from that entry"))
    # What the page is for: the day it records.
    for k in sorted(d.R):
        kind=d.R[k]['type']
        if kind not in ('birth','baptism','marriage','death','burial') or 'date' not in d.R[k] or d.claims(i,kind+'_date'):continue
        if any(w==i and re.match(LEAD+(r"(?:groom|bride)\b(?!['’])" if kind=='marriage' else r"(?:child|deceased|buried)\b(?!['’])"),d.entry[k][n]['role'].casefold()) for n,w in d.who[k].items() if n in d.entry[k]):
            out.append((k,f"{k} is the {kind} of {d.name(i)}, who has no {kind} date. Claim it"))
    # A wedding belongs to both of them.
    for c in d.holds(i,'marriage_date'):
        for t in c.get('cites',[]):
            k=t['record']
            pair={w:n for n,w in d.who[k].items() if n in d.entry[k] and re.match(LEAD+r"(?:groom|bride)\b(?!['’])",d.entry[k][n]['role'].casefold())}
            if d.R[k]['type']!='marriage' or i not in pair:continue
            for other in set(pair)-{i}:
                lacks=[f.replace('_',' ') for f in ('marriage_place','spouse') if d.claims(i,f) and not d.claims(other,f)]
                if lacks:out.append((k,f"{k} is the marriage of {d.name(i)} and {d.name(other)}. Give {d.name(other)} the {' and '.join(lacks)} as well"))
    return out

def order(d,i):
    """Dates that cannot all be true."""
    when={}
    for f in ('birth_date','baptism_date','marriage_date','death_date','burial_date'):
        for c in d.holds(i,f):
            if re.fullmatch(r'\d{4}(-\d\d){0,2}',c['value']):when.setdefault(f,(c['value'],c['id']))
    steps=list(when.items())
    out=[]
    for a,(f,(x,p)) in enumerate(steps):
        for g,(y,q) in steps[a+1:]:
            size=min(len(x),len(y))
            if x[:size]>y[:size]:out.append(f"{d.name(i)} has a {f.replace('_',' ')} of {x} after a {g.replace('_',' ')} of {y}. One of {p} and {q} is wrong")
    return out

def unsettled(d,people):
    """Parents still in doubt for these people, so a question about them is not settled."""
    out=[]
    for i in sorted(people):
        for role in ('father','mother'):
            if (left:=[c for c in d.claims(i,role) if c['grade'] in ('possible','speculative')]) and not d.holds(i,role):
                out.append(f"The {role} of {d.name(i)} is still between "+' and '.join(d.name(c['value']) for c in left) if len(left)>1 else f"The {role} of {d.name(i)} is only {left[0]['grade']}")
    return out

def points(data,people=None):
    """Every loose end, or those of some people. Nobody recent is looked at, because their claims are the family's word."""
    return listed(data,people,about)

def missing(data,people=None):return listed(data,people,gaps)

def listed(data,people,look):
    d=Desk(data)
    return [(i,k,why) for i in sorted(people if people is not None else d.P) if i in d.P and not d.P[i].get('recent') for k,why in dict.fromkeys(look(d,i))]
