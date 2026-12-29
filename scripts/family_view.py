"""Join both sides under one child and write the local tree app. Reads the evidence graph, never changes it."""
import json, re
from pathlib import Path
from leverage import PARENTS,checks,solid,status
from scans import documents
import settings

ROOT=Path(__file__).resolve().parents[1]
FACTS=('birth','baptism','marriage','death','burial')

def years(p):
    """Compact life dates. Approximate dates keep their marker."""
    def find(*keys):
        for k in keys:
            m=re.search(r'\b(1[0-9]{3}|20[0-9]{2})\b',str(p.get(k,'')))
            if m:return ('c. ' if k.endswith('approx') else '')+m[1]
    born=find('birth_date','birth_date_approx','baptism_date')
    died=find('death_date','death_date_approx','burial_date')
    if born and died:return born+'–'+died
    return 'b. '+born if born else 'd. '+died if died else ''

def about(when):
    """Mark a bare approximate date, so the panel never shows it as exact."""
    return 'c. '+when if when and re.fullmatch(r'[\d–-]+',when) else when

def place(text):
    """Town and region only. Qualified places keep their wording, because "(settled)" is not a birthplace."""
    parts=[x.strip() for x in text.split(',')]
    if parts[-1]=='Canada' and len(parts)>2:parts.pop()
    return text if re.search(r'[(/→]',text) or len(parts)<3 else parts[0]+', '+parts[-1]

def origin(p):
    """Birth year and place for the line under a name. A baptism stands in only when marked as one."""
    for f,mark in (('birth',''),('baptism','bap. ')):
        exact=re.search(r'\b\d{4}\b',str(p.get(f+'_date','')))
        rough=re.search(r'\b\d{4}\b',str(p.get(f+'_date_approx','')))
        year=exact[0] if exact else 'c. '+rough[0] if rough else ''
        where=place(p.get(f+'_place') or '')
        if year or where:return mark+' · '.join(x for x in (year,where) if x)
    return ''

def person(db,key):
    p=db['people'][key]
    facts=[]
    for f in FACTS:
        when=p.get(f+'_date') or about(p.get(f+'_date_approx')) or ''
        where=p.get(f+'_place') or ''
        if when or where:facts.append([f,when,where])
    spouse=db['people'].get(p.get('spouse'),{}).get('name') or p.get('spouse_name') or ''
    return dict(name=p['name'],years=years(p),origin=origin(p),facts=facts,spouse=spouse,docs=p['sources'])

def reasons(db,key,role,historical):
    """What is on file for one parent link: its grade, the reasoning, the next check and the records cited for it."""
    p=db['people'][key]
    parent=p[role]
    grade=status(p,role)
    why,docs=[],{}
    for c in db.get('claims',[]):
        if c['person']!=key or c['field']!=role:continue
        name=db['people'][c['value']]['name']
        ruled_out=c['grade']=='disproven'
        if c['value']==parent and not ruled_out:
            why.insert(0,['Why',c['reason']])
            for t in c['citations']:docs.setdefault(t['source'],t['evidence'])
        else:why.append([('Ruled out: ' if ruled_out else 'Also considered: ')+name,c['reason']])
    if not any(h=='Why' for h,_ in why) and p.get('parent_note'):why.insert(0,['Why',p['parent_note']])
    for s in p.get('parent_sources',[]):docs.setdefault(s,'')
    out=dict(g='recent' if grade=='unassessed' and key not in historical else grade,why=why,
             next=[n for n in checks(db,key,role) if n!=p.get('parent_note')])
    if not any(h=='Why' for h,_ in why) and p.get('evidence'):out['about']=p['evidence']
    if not docs:
        docs={s:'' for s in p['sources']}
        out['own']=1  # Nothing is cited for the link itself, so these are the child's records.
    out['docs']=[[s,kind] for s,kind in docs.items()]
    return out

def pedigree(db,child,historical):
    """One slot per ancestral path, father before mother. A slot is firm only if every link below it is."""
    people=db['people']
    slots,used,links=[dict(p=child['id'],c=-1,r='',d=0,ok=1,w=-1)],{},{}
    def climb(at,key):
        for role in PARENTS:
            parent=child.get(role) if at==0 else people[key].get(role)
            if not parent:continue
            grade='family' if at==0 else status(people[key],role)
            firm=at==0 or solid(grade,key,historical)
            below=slots[at]
            i=len(slots)
            weak=below['w'] if not below['ok'] else (-1 if firm else i)
            slots.append(dict(p=parent,c=at,r=role[0],d=below['d']+1,ok=int(below['ok'] and firm),w=weak))
            used[parent]=1
            if at:links.setdefault(key+':'+role[0],reasons(db,key,role,historical))
            climb(i,parent)
    climb(0,child['id'])
    everyone={child['id']:dict(name=child['name'],years='',origin='',facts=[],spouse='',docs=[])}
    everyone.update({k:person(db,k) for k in used})
    return dict(title=child.get('short') or child['name'],slots=slots,people=everyone,links=links)

def start(db,family):
    """The person at the bottom of the page: the child named in family.json, or else whoever the sides start from."""
    if family.is_file():return next(iter(json.loads(family.read_text())['children']),None)
    roots=[r for r in settings.ROOTS if r in db['people']]
    if len(roots)==2:return dict(id='T:child',name=settings.REST['child'] or 'The next generation',father=roots[0],mother=roots[1])
    if roots:
        p=db['people'][roots[0]]
        return dict(id=roots[0],name=p['name'],**{r:p[r] for r in PARENTS if r in p})

def write_tree(db,historical,paths,notes,pages,family,dest):
    """paths and notes map a scan's fingerprint to its file and its reading. pages are the written-up questions. family names the child."""
    child=start(db,family)
    if not child:return
    app=ROOT/'app'
    looked=[e for q in pages for e in q['evidence']]
    places={e['source']:e['region'] for e in looked if e.get('region')}
    newer={e['source']:e['says'] for e in looked if e.get('says')}
    view=pedigree(db,child,historical)
    cited={s:db['sources'][s] for p in view['people'].values() for s in p['docs']}
    cited.update({s:db['sources'][s] for x in view['links'].values() for s,_ in x['docs']})
    view['docs']=documents(cited,paths,dest,notes,places,newer)
    data=json.dumps(view,ensure_ascii=False,separators=(',',':')).replace('</','<\\/')
    html=(app/'index.html').read_text()
    for mark,text in (('/*tokens*/',(app/'tokens.css').read_text()),('/*style*/',(app/'tree.css').read_text()),
                      ('/*data*/','const DATA='+data+';'),('/*viewer*/',(app/'viewer.js').read_text()),('/*script*/',(app/'tree.js').read_text())):
        html=html.replace(mark,text,1)
    (dest/'tree.html').write_text(html)
