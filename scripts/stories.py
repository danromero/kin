"""Stories the research already holds. Code finds them and gathers the facts. A writer, usually a model, may then tell one, and code checks every line of it against those facts."""
import calendar, itertools, json, re, unicodedata
from collections import defaultdict
from datetime import date
from kin_store import Problem
from pages import LEVEL, plain, dated, brief, number
from places import country, year

def fold(v):return ''.join(c for c in unicodedata.normalize('NFKD',v) if not unicodedata.combining(c)).casefold()

# ---- finding ----
class Kinship:
    """Parents, children and couples, counting every link nobody has ruled out. Profiles that may be one person count as one."""
    def __init__(self,f):
        self.f=f
        self.parents,self.kids,self.couples=defaultdict(dict),defaultdict(dict),{}
        top={}
        def find(k):
            while top.setdefault(k,k)!=k:k=top[k]
            return k
        for k,others in f.same.items():
            for v in others:top[find(k)]=find(v)
        self.one=find
        self.out=defaultdict(set)  # Parents ruled out. Someone ruled out for one child and accepted for another makes them half-siblings.
        for k in f.people:
            for role in ('father','mother'):
                ruled={c['value'] for c in f.claims.get((k,role),[]) if c['grade']=='disproven'}
                self.out[k,role]={find(v) for v in ruled}
                found={c['value']:LEVEL[c['grade']] for c in f.claims.get((k,role),[]) if c['value'] not in ruled}
                if role in f.up.get(k,{}):found[f.up[k][role][0]]=f.up[k][role][1]
                for v,l in found.items():
                    if v in f.people:self.parents[k][v],self.kids[v][k]=(role,l),l
        for k,p in f.people.items():
            both=[f.up[k][r][0] for r in ('father','mother') if r in f.up.get(k,{})]
            if len(both)==2 and all(b in f.people for b in both):self.couples.setdefault(tuple(sorted(both)),1)
        for k,p in f.people.items():
            if p.get('spouse') in f.people:self.couples[tuple(sorted((k,p['spouse'])))]=f.value(k,'spouse')[1]
    def share(self,a,b):
        """The parent two people have in common, and how sure that is."""
        if self.one(a)==self.one(b):return None
        both=[(min(self.parents[a][x][1],self.parents[b][x][1]),x) for x in self.parents[a] if x in self.parents[b]]
        return max(both,default=None)
    def bond(self,a,b):
        """Whether two children of one parent are known to share the other too: full, half, or part when the research can't say."""
        def of(k,role):return {self.one(v) for v,(r,_) in self.parents[k].items() if r==role}
        both=[(of(a,r),of(b,r),r) for r in ('father','mother')]
        if all(x&y for x,y,_ in both):return 'full'
        return 'half' if any(x and y and not x&y or x&self.out[b,r] or y&self.out[a,r] for x,y,r in both) else 'part'
    def above(self,k,most=12):
        """Every ancestor, with the shortest way up to each."""
        out,wait={k:[k]},[k]
        for x in wait:
            if len(out[x])>most:continue
            for v in self.parents[x]:
                if v not in out:
                    out[v]=out[x]+[v]
                    wait.append(v)
        return out

def key(*ids):return '-'.join(i.replace(':','') for i in ids)

def role_word(f,k):
    """Son or daughter only when the research says which. Otherwise child."""
    return next(('brother' if r=='father' else 'sister' for x in f.up.values() for r,(v,_,_) in x.items() if v==k and r in ('father','mother')),'sibling')

def together(words):
    a,b=words
    return dict(brother='brothers',sister='sisters')[a] if a==b and a!='sibling' else 'siblings'

def child_links(f,kin,k,x):return f.parent_fact(k,kin.parents[k][x][0],x)

def pairs(f,kin):
    """Two siblings who married two siblings."""
    done=set()
    for (a,b),(c,d) in itertools.combinations(sorted(kin.couples),2):
        for x,y in ((c,d),(d,c)):
            if len({kin.one(i) for i in (a,b,x,y)})<4:continue
            top,low=kin.share(a,x),kin.share(b,y)
            if not (top and low) or frozenset((a,b,c,d)) in done:continue
            done.add(frozenset((a,b,c,d)))
            links=[child_links(f,kin,k,p) for k,p in ((a,top[1]),(x,top[1]),(b,low[1]),(y,low[1]))]
            wed=lambda z:z['id'].split('.')[-1].startswith('marriage')
            told=[z for one,other in ((a,b),(x,y)) for i in (one,other) for z in f.facts(i) if not (wed(z) and i==other and any(map(wed,f.facts(one))))]
            couple=lambda i:next((' and '.join(f.name(z) for z in sorted(p,key=lambda z:z!=i)) for p in kin.couples if i in p),f.name(i))
            one,two=together([role_word(f,a),role_word(f,x)]),together([role_word(f,b),role_word(f,y)])
            bonds=[kin.bond(a,x),kin.bond(b,y)]
            by=[kin.parents[i][p[1]][0] for i,p in ((a,top),(b,low))]
            one,two=[dict(full=w,half='half-'+w,part='children of one '+r)[h] for h,w,r in zip(bonds,(one,two),by)]
            if 'part' in bonds:lede='Children of the two marriages are related on both sides. '+' and '.join(f'{f.name(i)} and {f.name(j)}' for h,i,j in zip(bonds,(a,b),(x,y)) if h=='part')+' share one parent on file, and nobody has shown whether they share the other.'
            elif 'half' in bonds:lede=f"Children of the two marriages are related on both sides, and share {number(4-bonds.count('half'))} grandparents."
            else:lede='Children of the two marriages share all four grandparents, not two.'
            if min(top[0],low[0])<2:lede='If the links here hold: '+lede[0].lower()+lede[1:]
            fig=dict(type='pairs',alt=f'{f.name(a)} and {f.name(x)} joined by marriage to {f.name(b)} and {f.name(y)}',top=dict(n=couple(top[1]) if bonds[0]=='full' else f.name(top[1]),c=f.country(top[1])),bottom=dict(n=couple(low[1]) if bonds[1]=='full' else f.name(low[1]),c=f.country(low[1])),
                     left=dict(a=f.name(a),b=f.name(b),la=links[0]['l'],lb=links[2]['l']),right=dict(a=f.name(x),b=f.name(y),la=links[1]['l'],lb=links[3]['l']))
            yield dict(id='pairs-'+key(a,b,x,y),kind='pairs',title=f'Two {one} married two {two}',why=f'{f.name(a)} and {f.name(b)}, {f.name(x)} and {f.name(y)}',
                       lede=lede,
                       people=[a,b,x,y],need=links,facts=links+told,fig=fig)

def loops(f,kin):
    """A husband and wife who share an ancestor. In the direct line this is also one couple holding two places in the tree."""
    names=['','Siblings','First cousins','Second cousins','Third cousins','Fourth cousins','Fifth cousins']
    for (a,b),married in sorted(kin.couples.items()):
        A,B=kin.above(a),kin.above(b)
        both=[(len(A[x])+len(B[x]),x) for x in A if x in B]
        if not both or a in B or b in A:continue
        far=min(both)[0]
        x=min((x for n,x in both if n==far),key=lambda x:(-min([kin.parents[c][p][1] for w in (A[x],B[x]) for c,p in zip(w,w[1:])]),x))
        left,right=A[x],B[x]
        if len({kin.one(i) for i in left+right})<len(left)+len(right)-1:continue
        links=[child_links(f,kin,c,p) for w in (left,right) for c,p in zip(w,w[1:])]
        facts={z['id']:z for z in links+[z for i in (a,b) for z in f.facts(i) if z['id'].split('.')[-1] in ('birth','baptism','marriage')]+f.facts(x)}
        i,j=len(left)-1,len(right)-1
        if min(i,j)<2:term='An uncle or aunt and their kin' if i!=j else names[1]
        else:term=(names[min(i,j)] if min(i,j)<len(names) else 'Distant cousins')+(f", {abs(i-j)} generation{'s' if abs(i-j)>1 else ''} apart" if i!=j else '')
        mates=[z for z,_ in [(next(o for o in p if o!=x),0) for p in kin.couples if x in p] if z in A and z in B and len(A[z])==len(left) and len(B[z])==len(right)]
        top=f.name(x)+(f' and {f.name(mates[0])}' if mates else '')
        column=lambda w:[dict(n=f.name(c),c=f.country(c),l=kin.parents[c][p][1]) for c,p in zip(w,w[1:])][::-1]
        yield dict(id='loop-'+key(a,b),kind='loop',title='A husband and wife with the same ancestor'+'s'*bool(mates) if min(i,j)!=2 or not mates else f'{term} who married',why=f'{f.name(a)} and {f.name(b)} both descend from {top}',
                   lede=f'{f.name(a)} and {f.name(b)} both descend from {top}.' if min(z["l"] for z in links)==2 else f'{f.name(a)} and {f.name(b)} may both descend from {top}.',
                   people=[a,b],need=links,facts=list(facts.values()),fig=dict(type='loop',alt=f'{f.name(a)} and {f.name(b)} both descend from {top}',top=dict(n=top,c=f.country(x)),left=column(left),right=column(right)))

LOST=re.compile(r'\b(lost (?:at|on|with|in)|drown\w*|shipwreck\w*|wreck\w*|sank|sunk|went down|missing)\b',re.I)
def scatter(f,kin):
    """Siblings who ended up in different countries."""
    done=set()
    for x in sorted(kin.kids):
        by={}
        for k in sorted(kin.kids[x]):by.setdefault(kin.one(k),[]).append(k)
        who=[]
        own=lambda k:f.value(k,'birth_place') or f.value(k,'baptism_place')
        homes=[h[0] for ks in by.values() for k in ks if (h:=own(k))] or [h[0] for h in [own(x)] if h] or [z['what'] for z in f.people[x].get('residence',[])]
        homes=[h for h in homes if country(h)]
        if not homes:continue
        home=country(max(sorted(homes),key=homes.count))
        town=max(sorted(homes),key=homes.count).split(',')[0]
        for ks in by.values():
            went=[]
            for k in ks:
                if f.living(k):continue
                p=f.people[k]
                for z in p.get('event',[]):
                    # An event with no place says nothing about where someone was, unless they were lost on the way.
                    if country(z.get('where')):went.append((country(z['where']),z['where'],z['when'],k,LEVEL[z['grade']],z['claim'],0))
                    elif LOST.search(z['what']):went.append((z['what'],z['what'],z['when'],k,LEVEL[z['grade']],z['claim'],1))
                for z in p.get('residence',[]):went.append((country(z['what']),z['what'],z['when'],k,LEVEL[z['grade']],z['claim'],0))
                for e in ('marriage','death','burial'):
                    if p.get(e+'_place'):went.append((country(p[e+'_place']),p[e+'_place'],p.get(e+'_date') or '',k,f.value(k,e+'_place')[1],f'{k}.{e}',0))
            away=[z for z in went if z[0]!=home]
            if away:who.append(max(away,key=lambda z:(z[6],z[4],year(z[2]) or 0)))
        if len({z[0] for z in who})<2 or len(who)<2:continue
        same=frozenset(z[3] for z in who)
        if same in done:continue
        done.add(same)
        who.sort(key=lambda z:year(z[2]) or 0)
        links=[child_links(f,kin,z[3],x) for z in who]
        facts=links+[y for z in who for y in f.facts(z[3])]
        n=len(who)
        count=number(n).capitalize()
        words={role_word(f,z[3]) for z in who}
        kind=words.pop()+'s' if len(words)==1 else 'siblings'
        places=[z[0] for z in who]
        yield dict(id='scatter-'+key(*sorted(same)),kind='scatter',title=f"{count} {'siblings' if kind=='siblings' else kind}, {number(len(set(places)))} ways out of {town}",why=', '.join(f'{f.name(z[3])}: {z[1]}' for z in who),
                   lede='. '.join(f"{f.name(z[3])}: {z[1]}{' '+dated(z[2]) if z[2] else ''}" for z in who)+'.',
                   people=[z[3] for z in who],need=links+[y for z in who for y in f.facts(z[3]) if y['id']==z[5]],facts=facts,
                   fig=dict(type='scatter',alt=f'{n} siblings from {town}',**{'from':dict(n=town,c=home)},who=[dict(n=f.name(z[3]),to=z[1]+(f', {year(z[2])}' if year(z[2]) else ''),c=z[0],l=min(z[4],kin.parents[z[3]][x][1])) for z in who]))

FINDERS=(pairs,scatter,loops)
def find(f):
    """Every story, rarest kind and nearest the direct line first. The order never depends on how the files were read."""
    kin=Kinship(f)
    line=set(f.order)
    out=[]
    for n,finder in enumerate(FINDERS):
        for s in finder(f,kin):
            s['l']=min(x['l'] for x in s['need'])
            s['near']=bool(set(s['people'])&line)
            s['facts']=list({x['id']:x for x in s['facts']}.values())
            out.append((n,s))
    return [s for n,s in sorted(out,key=lambda x:(not x[1]['near'],x[0],-x[1]['l'],x[1]['id']))]

# ---- what a writer is given, and what they may hand back ----
def pack(f,s):
    """Everything a writer may use, and nothing else."""
    records={r:f.R[r] for x in s['facts'] for r in x['records']}
    return dict(id=s['id'],title=s['title'],found=s['why'],
                facts=[dict(id=x['id'],says=x['text'],standing=('only a lead','not proven','supported')[x['l']],records=x['records']) for x in s['facts']],
                records={r:{k:v for k,v in dict(title=x['title'],date=plain(x['date']) if 'date' in x else None,place=x.get('place'),text=x.get('translation') or x.get('transcription')).items() if v} for r,x in records.items()},
                hand_back=dict(title='A few words',lede='One or two sentences',paragraphs=[dict(text='…',facts=['the id of every fact it uses'])]),
                rules=['Use only these facts and the records they cite. Every name, place, date and number is checked against them.',
                       'List every fact a paragraph uses. A paragraph is shown as only as sure as its weakest fact.',
                       'Where a fact is not proven, say so in that paragraph, with a word such as may, perhaps or unproven. Probably and likely say too much.',
                       'The list of what is not proven is added for you.'])

HEDGE=re.compile(r"\b(may|might|perhaps|maybe|possibly|apparently|seems?|appears?|suggests?|unproven|uncertain|unsure|unclear|if|whether|nobody knows|not (?:proven|certain|known|settled))\b",re.I)
SURE=re.compile(r'\b(probably|likely|surely|certainly|clearly|undoubtedly|no doubt|must have)\b',re.I)
MONTH='|'.join(calendar.month_name[1:])
DATE=re.compile(rf'\b(?:\d{{1,2}} )?(?:{MONTH})(?: \d{{4}})?\b')
NUMBERS={w:n for n,w in enumerate('zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty'.split())}
NUMBERS.update(thirty=30,forty=40,fifty=50,sixty=60,seventy=70,eighty=80,ninety=90,hundred=100)
OPENERS=set('''a about after all already also although an and another anyone as at because before both but by children each eight either even every everyone
few first five for four from half he her here hers his how however i if in instead it its just last later little many married maybe most much neither never nine no nobody
none nor not nothing now of on once one only or other others our out perhaps possibly probably seven she since six so some someone sometimes soon still ten that the their
then there these they this those though three through to today together two under until we what when where whether which while who whose why with within without years yet
brothers sisters siblings cousins father mother parents husband wife son sons daughter daughters born baptized buried nearly almost between during records'''.split())

def vocabulary(facts,R):
    text=' '.join([x['text'] for x in facts]+[' '.join(str(R[r].get(k,'')) for k in ('title','place','transcription','translation','names'))+' '+(plain(R[r]['date']) if 'date' in R[r] else '')
                                             +' '+' '.join(e['name'] for e in R[r].get('entries',[])) for x in facts for r in x['records']])
    return fold(text),set(re.findall(r"[^\W_]+",fold(text)))

def outside(text,facts,R,people):
    """Names, dates and numbers in a passage that its facts and their records do not give."""
    whole,words=vocabulary(facts,R)
    bad=[]
    for m in DATE.finditer(text):
        if fold(m[0]) not in whole and not (m[0]=='May' or m[0]=='March'):bad.append(m[0])
    for m in re.finditer(r"[^\W_]+(?:['’][^\W_]+)?",text):
        w=re.split("['’]",m[0])[0]
        low=fold(w)
        before=text[:m.start()].rstrip(' "“‘(')
        opens=not before or before[-1] in '.!?:'
        if w.isdigit():ok=w in words
        elif low in NUMBERS and NUMBERS[low]>1:ok=low in words or str(NUMBERS[low]) in words or NUMBERS[low]<=people
        elif w[0].isupper():ok=low in words or opens and low in OPENERS or w=='I'
        else:ok=True
        if not ok:bad.append(w)
    return list(dict.fromkeys(bad))

def faults(f,s,draft):
    """Why a draft cannot be used, all at once."""
    if not isinstance(draft,dict) or set(draft)-{'title','lede','paragraphs','id','by','date','seen'}:return ['A story is an object with title, lede and paragraphs']
    out,facts=[],{x['id']:x for x in s['facts']}
    for k in ('title','lede'):
        if not isinstance(draft.get(k),str) or not draft[k].strip():out.append(f'It needs a {k}')
        elif bad:=outside(draft[k],s['facts'],f.R,len(s['people'])):out.append(f"The {k} uses {', '.join(bad)}, which no fact here gives")
    if s['l']<2 and isinstance(draft.get('lede'),str) and (m:=SURE.search(draft['lede'])):out.append(f'The lede says {m[0]}, which is more than possible evidence allows')
    parts=draft.get('paragraphs')
    if not isinstance(parts,list) or not parts:return out+['It needs paragraphs']
    if not out and s['l']<2 and not HEDGE.search(draft['lede']):out.append('The lede tells it as settled. Something it rests on is not proven, so say so')
    for n,p in enumerate(parts,1):
        if not isinstance(p,dict) or set(p)!={'text','facts'} or not isinstance(p['text'],str) or not isinstance(p['facts'],list) or not p['facts']:
            out.append(f'Paragraph {n} needs text, and the facts it uses')
            continue
        if missing:=[i for i in p['facts'] if i not in facts]:
            out.append(f"Paragraph {n} cites {', '.join(map(str,missing))}, which is not among the facts")
            continue
        used=[facts[i] for i in p['facts']]
        if bad:=outside(p['text'],used,f.R,len(s['people'])):out.append(f"Paragraph {n} uses {', '.join(bad)}, which the facts it cites do not give")
        if min(x['l'] for x in used)<2 and (m:=SURE.search(p['text'])):out.append(f'Paragraph {n} says {m[0]}, which is more than possible evidence allows')
        if min(x['l'] for x in used)<2 and not HEDGE.search(p['text']):out.append(f'Paragraph {n} rests on something not proven and does not say so')
    told={i for p in parts if isinstance(p,dict) for i in p.get('facts',[]) if isinstance(i,str)}
    if left:=[x['id'] for x in s['need'] if x['l']<2 and x['id'] not in told]:out.append(f"It leaves out {', '.join(left)}, which the story rests on and nobody has proven")
    return out

def save(f,s,draft,folder,by):
    if bad:=faults(f,s,draft):raise Problem('Not saved. '+'. '.join(bad)+'.')
    seen={i:x['seen'] for x in s['facts'] for i in [x['id']] if any(i in p['facts'] for p in draft['paragraphs']) or x in s['need']}
    folder.mkdir(parents=True,exist_ok=True)
    path=folder/(s['id']+'.json')
    path.write_text(json.dumps(dict(id=s['id'],title=draft['title'],lede=draft['lede'],paragraphs=draft['paragraphs'],by=by,date=date.today().isoformat(),seen=seen),ensure_ascii=False,indent=1)+'\n')
    return path

def written(f,s,folder):
    """The saved telling, and why it can't be used if a fact has moved since."""
    path=folder/(s['id']+'.json')
    if not path.is_file():return None,'Nobody has written it yet'
    draft=json.loads(path.read_text())
    now={x['id']:x['seen'] for x in s['facts']}
    if moved:=[i for i,h in draft['seen'].items() if now.get(i)!=h]:return None,'Out of date. Changed since it was written: '+', '.join(moved)
    if bad:=faults(f,s,draft):return None,'Out of date. '+'. '.join(bad)
    return draft,None

def page(f,s,folder):
    """The page as it is drawn. Without a telling that still holds, the facts speak for themselves."""
    draft,why=written(f,s,folder)
    facts={x['id']:x for x in s['facts']}
    names=list(dict.fromkeys(r for x in s['facts'] for r in x['records']))
    def cited(xs):return [names.index(r)+1 for r in dict.fromkeys(r for x in xs for r in x['records'])]
    if draft:body=[dict(l=min(facts[i]['l'] for i in p['facts']),r=cited([facts[i] for i in p['facts']]),t=p['text']) for p in draft['paragraphs']]
    else:
        by=defaultdict(list)
        for x in s['facts']:
            if s['kind']!='loop' or x not in s['need']:by[x['who']].append(x)  # The figure of a loop already gives every link.
        body=[dict(l=min(x['l'] for x in xs),r=cited(xs),t=f.name(k)+'. '+'. '.join(x['short'] for x in xs)+'.') for k,xs in by.items()]
    weak=[x for x in s['facts'] if x['l']<2 and (x in s['need'] or draft and any(x['id'] in p['facts'] for p in draft['paragraphs']))]
    gaps=[dict(t=x['text'],next=brief(x['next'])) for x in weak]
    if len(gaps)>5:
        links=[x for x in s['need'] if x['l']<2]
        gaps=[dict(t=(f"None of the {number(len(links))} links this rests on is proven." if len(links)==len(s['need']) else f"{number(len(links)).capitalize()} of the {number(len(s['need']))} links this rests on are not proven. They are dashed in the figure."),next='')]+[g for g in gaps if g['next']][:3]
    return dict(id=s['id'],l=s['l'],title=(draft or s)['title'],why=s['why'],lede=(draft or s)['lede'],fig=s['fig'],body=body,told=bool(draft),
                open=gaps,sources=[f.R[r]['title']+(f' ({r})') for r in names])
