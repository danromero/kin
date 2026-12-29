"""The rules for judging claims: which value stands, what proof needs, and what looks wrong."""
import re
from collections import defaultdict
from datetime import date
from copy import deepcopy
from kin_store import is_date

GRADES={'proven','probable','possible','speculative','disproven'}
KIN=('father','mother','spouse')
MANY=('residence','event')
ACCEPTED=('proven','probable')
def need(test,why):
    if not test: raise ValueError(why)
def required(x,keys):
    for k in keys.split():
        need(k in x and str(x[k] or '').strip(), 'missing '+k)
def side(key):
    return key.split(':')[0] if ':' in key else ''
def same_side(keys):
    need(len({side(k) for k in keys})<2,'cross-tree relationship '+', '.join(keys))
def year(v):
    m=re.search(r'\b(1\d{3}|20\d\d)\b',str(v))
    return int(m[1]) if m else None

def validate(db,inventory):
    notes=[]
    people,sources=db['people'],db['sources']
    for sid,s in sources.items():
        required(s,'title')
        need(set(s.get('files',[]))<=inventory,'missing file '+sid)
    names=defaultdict(list)
    for sid,s in sources.items():
        if s.get('origin') and s['origin']!=sid:notes.append('Shared record — '+sid+' and '+s['origin'])
    for pid,p in people.items():
        required(p,'name sources')
        refs=p['sources']+p.get('parent_sources',[])+[v for k,v in p.items() if k.endswith('_source')]
        need(set(refs)<=sources.keys(),'missing source '+pid)
        for rel in KIN:
            if rel in p:
                need(p[rel] in people and pid!=p[rel],'invalid '+rel+' '+pid)
                same_side([pid,p[rel]])
        need('father' not in p or p['father']!=p.get('mother'),'duplicate parent '+pid)
        birth=year(p.get('birth_date') or p.get('birth_date_approx'))
        death=year(p.get('death_date') or p.get('death_date_approx'))
        if birth and death and not 0<=death-birth<=115: notes.append('Check lifespan '+pid)
        for rel in ('father','mother'):
            if rel not in p: continue
            par=people[p[rel]]
            b=year(par.get('birth_date') or par.get('birth_date_approx'))
            if b and birth and not 12<=birth-b<=(55 if rel=='mother' else 85):
                notes.append('Check age of '+rel+' for '+pid)
        names[re.sub(r'\W','',p['name'].casefold())].append((pid,birth))
        if any(k in p for k in ('father','mother')) and not p.get('parent_link'):
            notes.append('No inherited parent assessment for '+pid)
        origins=defaultdict(set)
        for sid in set(refs):
            s=sources[sid]
            for h in s.get('files',[]): origins[h].add(sid)
            if s.get('origin'): origins[s['origin']].update([sid,s['origin']])
        for group in sorted({tuple(sorted(g)) for g in origins.values() if len(g)>1}):
            notes.append('Review shared origin for '+pid+' — '+', '.join(group))
    for items in names.values():
        for i,(pid,b) in enumerate(items):
            for other,a in items[:i]:
                if not (a and b) or abs(a-b)<=3: notes.append('Compare namesakes '+pid+' and '+other)
    done=set()
    def visit(pid,stack):
        need(pid not in stack,'ancestry cycle '+pid)
        if pid in done:return
        for r in ['father','mother']:
            if r in people[pid]: visit(people[pid][r],stack|{pid})
        done.add(pid)
    for pid in people:visit(pid,set())
    return notes

def verdicts(claims):
    """Pair opposite verdicts on one value. The one named in the other's addresses is withdrawn."""
    ruled_out=[c for c in claims if c['grade']=='disproven']
    withdrawn=set()
    for c in claims:
        if c['grade'] not in ACCEPTED:continue
        for d in ruled_out:
            if d['value']!=c['value']:continue
            newer,older=d['id'] in c.get('addresses',[]),c['id'] in d.get('addresses',[])
            need(newer!=older,'contradictory assessments '+c['id']+' and '+d['id'])
            withdrawn.add(d['id'] if newer else c['id'])
    return withdrawn,{d['value'] for d in ruled_out if d['id'] not in withdrawn}

def settle(claims,imported,withdrawn,rejected):
    """Find the one value left standing, using no information about filing order.

    A value gives way when corrections lead from it to another supported value. Withdrawn
    corrections still link the chain. Circular corrections fail: disprove the withdrawn value."""
    accepted=[c for c in claims if c['grade'] in ACCEPTED]
    active=[c for c in accepted if c['id'] not in withdrawn]
    supported={c['value'] for c in active}
    if imported is not None and imported not in rejected:supported.add(imported)
    steps=defaultdict(set)
    for c in accepted:
        if c.get('supersedes') and c['supersedes']!=c['value']:
            required(c,'resolution')
            steps[c['supersedes']].add(c['value'])
    def later(value):
        seen,waiting=set(),[value]
        while waiting:
            for v in steps[waiting.pop()]-seen:
                seen.add(v)
                waiting.append(v)
        return seen-{value}
    standing=[v for v in supported if not later(v)&supported]
    if supported and len(standing)!=1:
        need(standing,'circular corrections '+active[0]['person']+' '+active[0]['field'])
        for c in active:
            if c['value'] in standing and c['value']!=imported:required(c,'resolution')
        need(False,'conflicting accepted claims')
    return active,standing[0] if standing else None

def check_proof(claims,current,withdrawn,rejected):
    for c in claims:
        if c['grade']!='proven' or c['id'] in withdrawn or (c['field']!='identity' and c['value']!=current):continue
        for rival in claims:
            if rival['value'] not in rejected|{c['value']} and rival['id'] not in withdrawn and rival['grade']!='disproven':
                need(rival['id'] in c.get('addresses',[]),'unaddressed alternative')

def apply(db,records,inventory,local=False):
    return apply_all(db,[(records,local)],inventory)

def apply_all(db,files,inventory):
    """Read every file before judging any claim, so filing order cannot change the result."""
    for records,local in files:ingest(db,records,inventory,local)
    build_claims(db,{k for records,_ in files for k in records['people']})
    for records,_ in files:attach(db,records)
    return validate(db,inventory)

def apply_store(db,later,inventory):
    """The typed store's claims, under the same rules as the research files. Its records are already checked."""
    added=set(later['people'])
    ingest(db,later,inventory,True)
    build_claims(db,added)
    attach(db,later)
    return audit(db,validate(db,inventory))

def ingest(db,records,inventory,local):
    people,sources=db['people'],db['sources']
    fields={'people','sources','claims','associates','families','log'}
    optional={'profile_notes','leads'} if local else set()
    need(fields<=set(records)<=fields|optional,'invalid research fields')
    for sid,s in records['sources'].items():
        need(sid not in sources,'duplicate source '+sid)
        required(s,'title repository locator accessed source_type copy informant origin')
        date.fromisoformat(s['accessed'])
        need(s['source_type'] in ('original','derivative','authored'),'source type')
        need(s['copy'] in ('image','excerpt','transcript','index','unavailable'),'copy type')
        if s['copy'] in ('image','excerpt','transcript'):
            required(s,'files transcription')
        if s['copy']!='image': required(s,'gap')
        if s.get('language','English')!='English':required(s,'translation')
        if s['origin']!=sid: need(s['origin'] in sources,'missing origin')
        need(s.get('url','').startswith('https://') or s.get('call_number'),'missing URL or call number')
        sources[sid]=s
    for pid,p in records['people'].items():
        need(pid not in people,'duplicate person '+pid)
        required(p,'name sources')
        need(set(p)<=set('name sources historical_basis living'.split()),'use claims for new facts')
        if not local:
            required(p,'historical_basis')
            need(not p.get('living'),'private person')
        people[pid]=deepcopy(p)
    assessments=db.setdefault('claims',[])
    ids={c['id'] for c in assessments}
    for c in records['claims']:
        required(c,'id person field value grade citations reason')
        need(c['id'] not in ids,'duplicate claim')
        ids.add(c['id'])
        key,k,v=c['person'],c['field'],c['value']
        need(key in people and c['grade'] in GRADES,'invalid subject or confidence')
        need(k in KIN or k in ('birth_date','death_date','baptism_date','marriage_date','burial_date',
             'birth_place','death_place','baptism_place','marriage_place','burial_place','occupation','alias','identity','name','spouse_name')+MANY,'unknown field')
        if k in MANY:need(is_date(c.get('when')),'invalid date')
        if k in ('name','spouse_name'):
            need(isinstance(v,str) and v.strip() and '\n' not in v,'invalid name')
        if k in KIN or k=='identity':
            need(v in people and v!=key,'invalid target')
            same_side([key,v])
        if k.endswith('_date'):
            need(is_date(v),'invalid date')
        for cite in c['citations']:
            need(cite['source'] in sources,'missing citation')
            need(cite['information'] in ('primary','secondary','unknown'),'information')
            need(cite['evidence'] in ('direct','indirect','negative'),'evidence')
            if cite['evidence']=='negative': required(cite,'expected coverage')
        if c['grade'] in ('proven','disproven'):
            required(c,'search analysis resolution')
            need(not c.get('open_conflicts'),'unresolved conflict')
        else: required(c,'next')
        assessments.append(c)

def build_claims(db,added):
    people=db['people']
    ids={c['id'] for c in db.get('claims',[])}
    groups=defaultdict(list)
    for c in db.get('claims',[]):
        need(set(c.get('addresses',[]))<=ids,'unknown addressed claim '+c['id'])
        groups[c['person'],c['field']].append(c)
    # Dates last, so an event keeps the source of its date when date and place cite different ones.
    for (key,k),claims in sorted(groups.items(),key=lambda x:x[0][1].endswith('_date')):
        p=people[key]
        withdrawn,rejected=verdicts(claims)
        if k=='identity':
            check_proof(claims,None,withdrawn,rejected)
            continue
        if k in MANY:
            stand_together(p,k,claims)
            continue
        imported=p.get(k)
        active,current=settle(claims,imported,withdrawn,rejected)
        check_proof(claims,current,withdrawn,rejected)
        if rejected:p.setdefault('rejected',{})[k]=sorted(rejected)
        if current is None:p.pop(k,None)
        else:p[k]=current
        refs=[t['source'] for c in active for t in c['citations']]
        p['sources']=list(dict.fromkeys(p['sources']+refs))
        best=sorted((c for c in active if c['value']==current),key=lambda c:(c['grade']!='proven',c['id']))
        if best:p.setdefault('grades',{})[k]=best[0]['grade']
        else:
            unsure=[c['grade'] for c in claims if c['value']==current and c['grade'] in ('possible','speculative')]
            if unsure:p.setdefault('tentative',{})[k]=min(unsure)  # Assessed, and not accepted.
        if k in ('father','mother') and active:
            p['parent_sources']=list(dict.fromkeys(p.get('parent_sources',[])+refs))
            if key in added or all(r in p.get('grades',{}) for r in ('father','mother')):
                p['parent_link']='see individual claims'
                if 'parent_note' in p:
                    p['prior_parent_note']=p.pop('parent_note')
        if k.endswith(('_date','_place')):cite_event(p,k,active,best,imported)

def stand_together(p,k,claims):
    """Homes and events add up. Each statement is judged against others that say the same thing of the same date."""
    same=defaultdict(list)
    for c in claims:same[c['value'],c['when'],c.get('where')].append(c)
    for (what,when,where),group in same.items():
        withdrawn,rejected=verdicts(group)
        check_proof(group,what,withdrawn,rejected)
        left=[c for c in group if c['grade']!='disproven' and c['id'] not in withdrawn]
        if rejected or not left:continue
        best=min(left,key=lambda c:(('proven','probable','possible','speculative').index(c['grade']),c['id']))
        p.setdefault(k,[]).append(dict(what=what,when=when,**({'where':where} if where else {}),grade=best['grade'],claim=best['id']))
        if best['grade'] in ACCEPTED:p['sources']=list(dict.fromkeys(p['sources']+[t['source'] for t in best['citations']]))
    if k in p:p[k].sort(key=lambda x:(year(x['when']) or 0,x['when'],x['claim']))

def cite_event(p,k,active,best,imported):
    for c in active:
        need(not c.get('event_source') or c['event_source'] in {t['source'] for t in c['citations']},'uncited event source')
    named=[c['event_source'] for c in best if c.get('event_source')]
    slot=k.rsplit('_',1)[0]+'_source'
    if named:p[slot]=named[0]
    elif best and slot in p and k.endswith('_date') and imported not in (None,p[k]):
        p[slot]=best[0]['citations'][0]['source']  # The old source gave the old date.

def attach(db,records):
    people,sources=db['people'],db['sources']
    for note in records.get('profile_notes',[]):
        required(note,'person text sources')
        key=note['person']
        need(key in people and set(note['sources'])<=sources.keys(),'unknown profile note reference')
        p=people[key]
        if note.get('kind')=='summary':
            if 'evidence' in p:p['prior_evidence']=p['evidence']
            p['evidence']=note['text']
        else:
            p.setdefault('research_notes',[]).append(dict(text=note['text'],sources=note['sources']))
        p['sources']=list(dict.fromkeys(p['sources']+note['sources']))
    for lead in records.get('leads',[]):
        required(lead,'person place evidence verification sources')
        need(lead['person'] in people and set(lead['sources'])<=sources.keys(),'unknown lead reference')
        db.setdefault('leads',[]).append(deepcopy(lead))
    for section in ('families','associates','log'):
        db.setdefault(section,[]).extend(records[section])
        for r in records[section]:
            if section=='log':
                required(r,'date question scope result note')
                date.fromisoformat(r['date'])
                need(r['result'] in ('found','not_found','blocked','read_in_full','partly_read','gap'),'search result')
                if r['result']=='found':required(r,'sources')
                need(set(r.get('sources',[]))<=sources.keys(),'unknown log source')
                continue
            need(r['source'] in sources,'unknown reference')
            if section=='associates':
                required(r,'name role person')
                need(r['person'] in people,'unknown associate subject')
            else:
                required(r,'parents status')
                need(r['status'] in ('open','reviewed'),'family status')
                need(set(r['parents']+r.get('children',[]))<=people.keys(),'unknown family member')
                same_side(r['parents']+r.get('children',[]))
                if r['status']=='open':required(r,'next')
                if r['status']=='reviewed':
                    required(r,'scope')
                    need(not r.get('mentions'),'unresolved children')
                for k in r.get('children',[]):
                    need(set(r['parents'])<={people[k].get('father'),people[k].get('mother')},f'inconsistent child link. A family lists {k} as a child, so both parent links must be probable or better. To lower one, first run kin family on that family question with --unsure {k}')

def audit(db,notes):
    people=db['people']
    for f in db['families']:
        label=', '.join(f['parents'])
        if f['status']=='open': notes.append('Open family '+label+' — '+f['next'])
        for name in f.get('mentions',[]): notes.append('Check child mention in '+f['source']+' — '+name)
    return notes
