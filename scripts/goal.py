"""The goal: every great-great-grandparent of each side, what each one rests on, and the next step."""
from kin_store import STRENGTH, ceiling, links
from letters import about as requests_for, short
from settings import ROOTS

PARENTS=('father','mother')
DEPTH=4
SOLID=('proven','probable')
STATES=dict(record='Settled, with the parent link graded on records',family='Settled on the family’s word, with no record graded for the link',
            weak='Named, and the path is too weak to count',missing='No name yet')

def places(data,db):
    """One row for each place in the pedigree, so a parent nobody has named still shows."""
    shown=links(db,{i for i,p in data['people'].items() if p.get('recent')})
    out=[]
    def climb(key,path):
        if len(path)==DEPTH:
            out.append(dict(person=key,path=path))
            return
        for role in PARENTS:
            parent,grade=shown.get((key,role),(None,None))
            if parent:climb(parent,path+[dict(child=key,role=role,parent=parent,grade=grade)])
            else:
                for more in range(2**(DEPTH-len(path)-1)):out.append(dict(person=None,path=path,gap=dict(child=key,role=role,parent=None,grade=None)))
    for root in ROOTS:
        if root in db['people']:climb(root,[])
    for x in out:
        # The weakest link holds a place back. Between equals, the one nearest the great-great-grandparent.
        x['link']=x.get('gap') or min(reversed(x['path']),key=lambda l:STRENGTH[l['grade']])
        x['side']=x['link']['child'][0]
        if 'gap' in x:x['state']='missing'
        elif any(l['grade'] not in SOLID+('family',) for l in x['path']):x['state']='weak'
        else:x['state']='record' if x['path'][-1]['grade'] in SOLID else 'family'
    return out

def basis(link,data):
    """The claim behind a link: the graded one, or the imported statement if nobody has graded it."""
    said=[c for c in data['people'][link['child']].get('claims',[]) if c['field']==link['role'] and c['value']==link['parent']]
    want=link['grade'] if link['grade']!='family' else 'unreviewed'
    return next((c for c in reversed(said) if c['grade']==want),None)

def question(link,data):
    """The open question about this link, and otherwise the nearest one that names the child."""
    asked=[(k,q) for k,q in data['questions'].items() if q['status']=='open' and 'family' not in q and link['child'] in q.get('people',[])]
    asked.sort(key=lambda x:(len(x[1]['people']),x[1].get('rank') or 999,x[0]))
    exact=[x for x in asked if link['parent'] in x[1]['people']] if link['parent'] else []
    return (exact or asked or [(None,None)])[0]+(bool(exact),)

def detail(x,data,db,held):
    """What the place rests on, then what to do about it."""
    link=x['link']
    name=lambda i:f"{db['people'][i]['name']} ({i})"
    out=[]
    if x['state']=='missing':out.append('No parent on file here')
    else:
        c=basis(link,data)
        cites=sorted({t['record'] for t in c.get('cites',[])}) if c else []
        about='' if link is x['path'][-1] else f"Weakest link is lower down: {name(link['child'])}, {link['role']} {name(link['parent'])}. "
        out.append(about+(f"Cites {', '.join(cites)}" if cites else 'Cites no record')+('' if link['grade'] not in ('family','unreviewed') or not cites else ', never graded'))
        if cites and link['grade'] not in SOLID:
            top,why=ceiling(c,data['records'],link['child'])
            out.append(f'Held at {top}: {why}' if top not in SOLID else f'Evidence on file could carry {top}. Judge it')
        if c and 'next' in c:out.append('Check: '+c['next'])
    k,q,exact=question(link,data)
    if not k:return out+['No question covers this. Add one with kin ask']
    n=len(q.get('searches',[]))
    said=f"{k}, {n or 'no'} search{'es' if n!=1 else ''} logged"+(f", held by {held[k]['by']}" if k in held else '')
    return out+[(said if exact else f'No question covers this link. Nearest is {said}')+(f". Next: {q['next']}" if q.get('next') else '')]+[f"Request {short(y)}: {y['title']}" for y in requests_for(k,data)]

def score(rows):
    n={s:[x for x in rows if x['state']==s] for s in STATES}
    done=len(n['record'])+len(n['family'])
    return (f"{done} of {len(rows)} great-great-grandparents settled: {len(n['record'])} with the parent link graded on records, {len(n['family'])} on the family’s word with no record graded. "
            f"{len(n['weak'])} named but too weak. {len(n['missing'])} with no name.")

def report(data,db,held,side=None):
    everyone=places(data,db)
    rows=[x for x in everyone if not side or x['side']==side]
    out=[score(rows)]
    name=lambda i:f"{db['people'][i]['name']} ({i})"
    bare=[x for x in rows if x['state']=='family' and not (basis(x['link'],data) or {}).get('cites')]
    if bare:out.append(f"{len(bare)} of those cite no record at all: "+', '.join(name(x['person']) for x in bare)+'.')
    for state,title in STATES.items():
        here=[x for x in rows if x['state']==state]
        if not here:continue
        out+=['',f'{title}: {len(here)}']
        before=None
        for x in here:
            link=x['link'] if state=='missing' else x['path'][-1]
            head=f"  {name(x['person']) if x['person'] else 'Not named'}, "
            far=DEPTH-len(x['path'])-1 if state=='missing' else 0  # A gap lower down leaves several places empty.
            head+=(f"{link['role']} of " if not far else f"above the unknown {link['role']} of ")+name(link['child'])+(f"  {x['link']['grade']}" if x['link']['grade'] else '')
            said=detail(x,data,db,held)
            # A couple held back by the same thing says it once, under both names.
            if (link['child'],said)==before:out.insert(len(out)-len(said),head)
            else:out+=[head]+['      '+line for line in said]
            before=(link['child'],said)
    return '\n'.join(out)
