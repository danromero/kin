"""What the shareable pages say: the picture, the tree, a line and the stories. All of it is read from the research, and none of it is saved there."""
import hashlib, json, re, calendar
from datetime import date
from pathlib import Path
from kin_store import KIN, STRENGTH, links, candidates, is_date
from places import country, born_in, year
import letters, settings

APP=Path(__file__).resolve().parents[1]/'app'
LEVEL=dict(family=2,proven=2,probable=2,possible=1,unreviewed=1,speculative=0)  # Supported, unproven, only a lead.

def plain(v):
    """A stored date as it would be said aloud."""
    if not is_date(v):return str(v)
    def one(x):
        about='about ' if x.endswith('~') else ''
        x=x.rstrip('~')
        if x.endswith('X'):return about+'the '+x[:3]+'0s'
        y,*rest=x.split('-')
        return about+' '.join([str(int(x)) for x in rest[1:]]+[calendar.month_name[int(x)] for x in rest[:1]]+[y])
    if '/' not in v:return one(v)
    a,b=v.split('/')
    return 'after '+one(a) if b=='..' else 'before '+one(b) if a=='..' else f'between {one(a)} and {one(b)}'

def dated(v):
    """The date with the word that goes before it."""
    v=plain(v)
    return v if re.match('about|after|before|between',v) else ('on ' if re.match(r'\d{1,2} ',v) else 'in ')+v

def number(n):
    words='no one two three four five six seven eight nine ten eleven twelve'.split()
    return words[n] if n<len(words) else str(n)

def brief(text,most=220):
    """The first sentences that fit. A next step can run to a page."""
    text=' '.join((text or '').split())
    if len(text)<=most:return text
    cut=max(text.rfind(x,0,most) for x in ('. ','; '))
    return text[:cut].rstrip('.;')+'.' if cut>40 else text[:most].rsplit(' ',1)[0]+'…'

class Family:
    """The research as the pages read it: who descends from whom, how sure each link is, and every dated fact about a person."""
    def __init__(self,data,db,start):
        self.data,self.people,self.R=data,db['people'],data['records']
        self.recent={k for k,p in data['people'].items() if p.get('recent')}
        self.up={}
        for (k,role),(v,g) in links(db,self.recent).items():self.up.setdefault(k,{})[role]=(v,LEVEL[g],g)
        for (k,role,v),g in sorted(candidates(data,db).items(),key=lambda x:(-STRENGTH[x[1]],x[0])):
            if role not in self.up.get(k,{}):self.up.setdefault(k,{})[role]=(v,LEVEL[g],g)
        self.claims={}
        for k,p in data['people'].items():
            for c in p.get('claims',[]):self.claims.setdefault((k,c['field']),[]).append(c)
        self.same={}
        for (k,f),cs in self.claims.items():
            ruled={c['value'] for c in cs if c['grade']=='disproven'}
            for c in cs:
                if f=='identity' and c['value'] not in ruled:self.same.setdefault(k,{})[c['value']]=(LEVEL[c['grade']],c)
        self.root=start['id']
        self.joined=self.root not in self.people  # Two trees meet in a child who is in neither.
        if self.joined:self.up[self.root]={r:(start[r],2,'family') for r in ('father','mother') if r in start}
        self.start=start['name']
        self.order,self.below,self.level=[self.root],{},{self.root:2}
        for k in self.order:
            for v,_,_ in self.up.get(k,{}).values():
                if v not in self.below and v!=self.root:
                    self.below[v]=k
                    self.order.append(v)
        moved=True
        while moved:  # The surest way to each person decides how they are shown.
            moved=False
            for k in self.order:
                for v,l,_ in self.up.get(k,{}).values():
                    now=min(l,self.level[k]) if k in self.level else 0
                    if now>self.level.get(v,-1):self.level[v],moved=now,True
        known={k:dict(p,**{f:v[0] for f in ('birth_place','baptism_place') if not p.get(f) and (v:=self.value(k,f))}) for k,p in self.people.items()}  # A birthplace nobody has proven still beats a guess.
        self.land,self.guessed=born_in(known,[k for k in self.order if k in self.people],self.below)

    def name(self,k):return self.people[k]['name'] if k in self.people else self.start
    def country(self,k):
        if k in self.land:return self.land[k] or 'Not known'
        own=self.value(k,'birth_place') or self.value(k,'baptism_place')
        near=[self.value(v,f) for v,_,_ in self.up.get(k,{}).values() for f in ('birth_place','baptism_place')]
        return country(own and own[0]) or next((c for x in near if x and (c:=country(x[0]))),None) or 'Not known'
    def living(self,k):
        """Someone marked as living, or recent and with no sign of a death. Pages give no date or place for them."""
        p,raw=self.people.get(k,{}),self.data['people'].get(k,{})
        if raw.get('living') or k not in self.people:return True
        if any(p.get(f) for f in ('death_date','death_date_approx','death_place','burial_date','burial_date_approx','burial_place','probable_death_date')):return False
        born=year(p.get('birth_date') or p.get('birth_date_approx') or p.get('baptism_date'))
        return k in self.recent and (born is None or born>date.today().year-110)

    def value(self,k,field):
        """What stands for one field, or else the best claim nobody has ruled out: the value, how sure it is, its records and its next check."""
        p=self.people.get(k,{})
        v=p.get(field) or p.get(field+'_approx')
        cs=self.claims.get((k,field),[])
        ruled={c['value'] for c in cs if c['grade']=='disproven'}
        if v:l=LEVEL[p.get('grades',{}).get(field) or p.get('tentative',{}).get(field) or ('family' if k in self.recent else 'unreviewed')]
        else:
            best=max((c for c in cs if c['value'] not in ruled),key=lambda c:(STRENGTH[c['grade']],c['id']),default=None)
            if not best:return None
            v,l=best['value'],min(1,LEVEL[best['grade']])
        cs=[c for c in cs if c['value']==v and c['grade']!='disproven']
        return v,l,list(dict.fromkeys(t['record'] for c in cs for t in c.get('cites',[]))),next((c['next'] for c in cs if c.get('next')),'')
    def fact(self,key,who,short,text,unsure,l,records,then=''):
        """One statement a page may make. An unproven one is worded as unproven."""
        said=text if l==2 else unsure
        return dict(id=key,who=who,short=short if l==2 else short+' (unproven)',text=said,l=l,records=records,next=then,
                    seen=hashlib.sha256(f'{said} {l}'.encode()).hexdigest()[:12])
    def facts(self,k):
        """What is on file for one person, in the order it happened."""
        if k not in self.people or self.living(k):return []
        p,n,out=self.people[k],self.name(k),[]
        def add(event,did,may,start,rank):
            when,where=self.value(k,event+'_date'),self.value(k,event+'_place')
            at=year(when[0]) if when and rank[0] else None
            # A date and a place can be known to different degrees. Then each is said on its own.
            for tag,parts in ((event,(when,where)),) if not (when and where) or when[1]==where[1] else ((event,(when,None)),(event+'_place',(None,where))):
                kept=[x for x in parts if x]
                if not kept:continue
                tail=(' '+dated(parts[0][0]) if parts[0] else '')+(' in '+parts[1][0] if parts[1] else '')
                out.append(((at or rank[0],rank[1]),self.fact(f'{k}.{tag}',k,start+tail,f'{n} {did}{tail}.',f'{n} {may}{tail}.',min(x[1] for x in kept),
                                                              list(dict.fromkeys(r for x in kept for r in x[2])),next((x[3] for x in kept if x[3]),''))))
        add('birth','was born','may have been born','Born',(0,0))
        add('baptism','was baptized','may have been baptized','Baptized',(0,1))
        if work:=self.value(k,'occupation'):
            what=re.sub(r'\s*\(.*?\)','',work[0])
            out.append(((0,2),self.fact(f'{k}.occupation',k,'Occupation: '+what[:1].lower()+what[1:],f'{n}’s occupation: {what}.',f'{n}’s occupation, perhaps: {what}.',*work[1:])))
        last=min((y for e in ('death','burial') if (d:=self.value(k,e+'_date')) and (y:=year(d[0]))),default=3000)
        mate=self.value(k,'spouse') if self.people[k].get('spouse') in self.people else self.value(k,'spouse_name')
        wife=self.name(mate[0]) if mate and mate[0] in self.people else mate[0] if mate else ''
        add('marriage','married'+' '*bool(wife)+wife,'may have married'+' '*bool(wife)+wife,'Married'+' '*bool(wife)+wife,(last,3))
        if wife and not (self.value(k,'marriage_date') or self.value(k,'marriage_place')):
            out.append(((last,3),self.fact(f'{k}.marriage',k,f'Married {wife}',f'{n} married {wife}.',f'{n} may have married {wife}.',*mate[1:])))
        for kind in ('residence','event'):
            for x in p.get(kind,[]):
                c=next(c for c in self.claims[k,kind] if c['id']==x['claim'])
                records=list(dict.fromkeys(t['record'] for t in c.get('cites',[])))
                born=year(p.get('birth_date') or p.get('birth_date_approx') or p.get('baptism_date'))
                age=year(x['when'])-born if born and '/' not in x['when'] else 0
                tail=f', aged about {age}' if 0<age<110 else ''
                when=dated(x['when'])
                if kind=='residence':words=(f"Living in {x['what']} {when}{tail}",f"{n} was living in {x['what']} {when}{tail}.",f"{n} may have been living in {x['what']} {when}{tail}.")
                else:
                    place=' in '+x['where'] if x.get('where') else ''
                    words=(f"{x['what']} {when}{place}{tail}",f"{n}: {x['what'][:1].lower()+x['what'][1:]} {when}{place}{tail}.",f"{n}, perhaps: {x['what'][:1].lower()+x['what'][1:]} {when}{place}{tail}.")
                out.append(((year(x['when']) or 3000,4),self.fact(x['claim'],k,*words,LEVEL[x['grade']],records,c.get('next',''))))
        add('death','died','may have died','Died',(9000,5))
        add('burial','was buried','may have been buried','Buried',(9000,6))
        return [f for _,f in sorted(out,key=lambda x:x[0])]
    def parent_fact(self,k,role,v):
        """That one person is the child of another, at the grade that link has."""
        cs=[c for c in self.claims.get((k,role),[]) if c['value']==v]
        now=self.up.get(k,{}).get(role)
        l=now[1] if now and now[0]==v else max((LEVEL.get(c['grade'],0) for c in cs),default=1)
        cs=[c for c in cs if c['grade']!='disproven']
        records,then=list(dict.fromkeys(t['record'] for c in cs for t in c.get('cites',[]))),next((c['next'] for c in cs if c.get('next')),'')
        a,b=self.name(k),self.name(v)
        return self.fact(f'{k}.{role}.{v}',k,f'Child of {b}',f'{a} was a child of {b}.',f'{a} may have been a child of {b}.',l,records,then)

    def years(self,k):
        p=self.people.get(k,{})
        if self.living(k):return 'Living'
        def find(e):
            v=p.get(e+'_date') or p.get(e+'_date_approx')
            y=year(v)
            return ('about ' if y and (p.get(e+'_date_approx') or '~' in str(v)) else '')+str(y) if y else ''
        born,died=find('birth') or find('baptism'),find('death') or find('burial')
        born,died=born[:1].upper()+born[1:] if born and died else born,died
        return f'{born} to {died}' if born and died else 'Born '+born if born else 'Died '+died if died else ''
    def place(self,k):
        if self.living(k):return ''
        p=self.people[k]
        own=re.split(r' ?[→/]',re.sub(r'\s*\([^)]*\)','',p.get('birth_place') or p.get('baptism_place') or ''))[0]
        parts=[x.strip() for x in own.split(',') if x.strip()]
        return ', '.join(parts if len(parts)<3 else [parts[0],parts[-1]])

# ---- the picture and the tree ----
def picture(f):
    """No names and no research IDs, so nothing in the page can be traced to anyone."""
    at={k:f'n{i}' for i,k in enumerate(f.order)}
    return dict(root=at[f.root],guessed=len(f.guessed),nodes={at[k]:dict(c=f.country(k),p=[at[v] for v,_,_ in f.up.get(k,{}).values()],l=f.level[k]) for k in f.order})

def tree(f,start=None):
    start=start or f.root
    keep,wait={},[start]
    while wait:
        k=wait.pop()
        if k in keep:continue
        keep[k]=dict(name=f.name(k),c=f.country(k),years='' if k==f.root and f.joined else f.years(k),place=f.place(k),**{role[0]:[v,l] for role,(v,l,_) in f.up.get(k,{}).items()})
        wait+=[v for v,_,_ in f.up.get(k,{}).values()]
    return dict(start=start,people=keep)

# ---- one line ----
def route(f,k):
    """From the start of the tree to someone, by parents and by profiles that may be the same person."""
    seen,wait={f.root:None},[f.root]
    for x in wait:
        steps=[(v,l,role) for role,(v,l,_) in f.up.get(x,{}).items()]+[(v,l,'same') for v,(l,_) in f.same.get(x,{}).items()]
        for v,l,role in steps:
            if v not in seen:
                seen[v]=(x,l,role)
                wait.append(v)
    if k not in seen:return None
    out=[]
    while seen[k]:
        x,l,role=seen[k]
        out.append((k,l,role))
        k=x
    return out[::-1]

def line_people(f,k):
    """Father to father, as far up as the research goes and as far down as the name does. Each comes with the link that leads up to them."""
    way=route(f,k)
    if way is None:return None
    up,at=[],k
    while True:
        here={x for x,_,_ in way+up}
        steps=[(f.up[at]['father'][0],f.up[at]['father'][1],'father')] if 'father' in f.up.get(at,{}) else []
        steps+=[(v,l,'same') for v,(l,_) in sorted(f.same.get(at,{}).items(),key=lambda x:(-x[1][0],x[0])) if f.up.get(v)]
        steps=[s for s in steps if s[0] not in here]
        if not steps:break
        up.append(steps[0])
        at=steps[0][0]
    whole=way+up
    first=len(way)-1
    while first>0 and whole[first][2] in ('father','same'):first-=1
    if first==len(whole)-1 and first>0:first-=1
    if way and way[0][2]=='father' and first==0 and not f.joined:whole.insert(0,(f.root,2,'start'))
    return whole[first:] if whole else [(f.root,2,'start')]

def surname(name):return re.sub(r'\s*\(.*?\)','',name).split()[-1]

def line_id(k):return 'line-'+k.replace(':','')

def line(f,k,title=None):
    people=line_people(f,k)
    if people is None:return None
    ids=[x for x,_,_ in people]
    named=people[1][0] if len(people)>1 and people[1][2]=='mother' else ids[0]
    title=title or f'The {surname(f.name(named))} line'
    asks=[]
    questions=sorted((q for q in f.data['questions'].values() if q['status']=='open' and 'family' not in q and set(q.get('people',[]))&set(ids)),key=lambda q:(q.get('rank') is None,q.get('rank') or 0,q['id']))
    left=list(questions)
    for (a,_,_),(b,l,role) in zip(people,people[1:]):
        if l==2:continue
        c=f.same[a][b][1] if role=='same' else next((c for c in f.claims.get((a,role),[]) if c['value']==b),{})
        q=next((q for q in left if {a,b}<=set(q['people'])),None)
        if q:left.remove(q)
        same=f'Are the two records of {f.name(a)} one person?' if f.name(a)==f.name(b) else f'Is {f.name(a)} the same person as {f.name(b)}?'
        asks.append(dict(at=a,q=q['title'] if q else same if role=='same' else f'Was {f.name(b)} the {role} of {f.name(a)}?',why=brief(c.get('reason')),
                         next=brief(q.get('next') if q else c.get('next')) or 'Nothing is written down yet.',**({'id':q['id']} if q else {})))
    for q in left:
        done=sorted(s['date'] for s in q.get('searches',[]))
        why=f"{number(len(done)).capitalize()} search{'es' if len(done)>1 else ''} so far, {'the last on' if len(done)>1 else 'on'} {plain(done[-1])}." if done else 'Nobody has searched for this yet.'
        asks.append(dict(at=next(x for x in q['people'] if x in ids),q=q['title'],why=why,next=brief(q.get('next')),id=q['id']))
    stops=[]
    for i,(x,l,role) in enumerate(people):
        up=people[i+1] if i+1<len(people) else None
        facts=f.facts(x)
        stops.append(dict(who=x,name=f.name(x),c=f.country(x),l=min(p[1] for p in people[:i+1]),down=l,years=f.years(x),facts=facts,
                          t='. '.join(y['short'] for y in facts)+'.' if facts else '' if f.living(x) else 'Nothing dated is on file yet.'))
    weak=[(a[0],b[0],b[2]) for a,b in zip(people,people[1:]) if b[1]<2]
    ends=[f.country(x) for x in reversed(ids)]
    way=[c for i,c in enumerate(ends) if c!='Not known' and c not in ends[:i]]
    people_count=len(ids)-sum(r=='same' for _,_,r in people)
    lede=f"{number(people_count).capitalize()} generation{'s' if people_count>1 else ''}"+(', from '+' to '.join(way) if len(way)>1 else ', all in '+way[0] if way else '')+'. '
    if not weak:lede+='Every step is supported.'
    elif len(weak)>1:lede+=f'{number(len(weak)).capitalize()} steps are not proven.'
    else:
        a,b,r=weak[0]
        lede+='One step is not proven: '+(f'that {f.name(a)} and {f.name(b)} are one person.' if r=='same' else f'that {f.name(b)} was the {r} of {f.name(a)}.')
    ask_ids={q['id'] for q in questions}
    waiting=[f"{x['title']}, from {x['to']}. {dict(drafted='Drafted',sent='Sent',waiting='Waiting since')[now['step']]} {plain(now['date'])}." for x in f.data['requests'].values()
             if set(x['questions'])&ask_ids and (now:=letters.now(x))['step'] in letters.PENDING]
    return dict(id=line_id(k),title=title,lede=lede,stops=stops[::-1],asks=asks,waiting=waiting,people=ids)

def all_lines(f):
    """The lines named in kin.json, or else the four grandparents'."""
    if settings.REST['lines']:return [x for t,k in settings.REST['lines'].items() if (x:=line(f,k,t))]
    near=[v for p,_,_ in f.up.get(f.root,{}).values() for v,_,_ in f.up.get(p,{}).values()] or [v for v,_,_ in f.up.get(f.root,{}).values()]
    out={}
    for k in near:
        x=line(f,k)
        out.setdefault(tuple(x['people']),x)
    return list(out.values())

def colors(f):
    """The eight commonest countries, so a color means one country on every page."""
    count={}
    for k in f.order[1:]:count[f.country(k)]=count.get(f.country(k),0)+1
    count.pop('Not known',None)
    return sorted(count,key=lambda c:(-count[c],c))[:8]

def write(view,dest):
    """One file that needs nothing else, so it can be sent to someone."""
    html=(APP/'pages.html').read_text()
    text=json.dumps(view,ensure_ascii=False,separators=(',',':')).replace('</','<\\/')
    title=view['title'].replace('&','&amp;').replace('<','&lt;')
    dest.parent.mkdir(parents=True,exist_ok=True)
    dest.write_text(html.replace('/*title*/',title,1).replace('/*style*/',(APP/'pages.css').read_text(),1).replace('/*data*/null',text,1).replace('/*script*/',(APP/'pages.js').read_text(),1))
