"""Private views and a GEDCOM 7 interchange copy. Retain full detail in JSON."""
from collections import defaultdict,Counter
from leverage import report as leverage
from question import write_questions
from family_view import write_tree
from settings import ROOTS,sides
import re,calendar,json

def save(path,obj):path.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n')

def direct(db,root):
    people=db['people']
    found={}
    def walk(key,uncertain):
        if key in found and (found[key]['conditional']==False or uncertain):return
        p=people[key]
        found[key]={'name':p['name'],'conditional':uncertain,'parents':{}}
        for k in ('father','mother'):
            if k in p:
                grade=p.get('grades',{}).get(k,p.get('parent_link','unassessed'))
                found[key]['parents'][k]=[p[k],grade]
                walk(p[k],uncertain or grade!='proven')
    walk(root,False)
    return found

def gedcom_date(when):
    if not re.fullmatch(r'\d{4}(-\d\d(-\d\d)?)?',when):return None
    parts=when.split('-')
    if len(parts)>1:parts[1]=calendar.month_abbr[int(parts[1])].upper()
    return ' '.join(reversed(parts))

def gedcom(db):
    people=db['people']
    ids={k:f'@I{i}@' for i,k in enumerate(people,1)}
    sid={k:f'@S{i}@' for i,k in enumerate(db['sources'],1)}
    families=defaultdict(list)
    for key,p in people.items():
        if 'mother' in p or 'father' in p:
            families[p.get('father'),p.get('mother')].append(key)
    for key,p in people.items():
        other=p.get('spouse')
        if other and (other,key) not in families: families.setdefault((key,other),[])
    out=['0 HEAD','1 GEDC','2 VERS 7.0']
    def put(level,tag,text):
        if not text:return
        for i,t in enumerate(str(text).splitlines()):
            t=t.strip()
            if t:out.append(f"{level+bool(i)} {'CONT' if i else tag} "+('@' if t.startswith('@') else '')+t)
    def event(tag,p,typ):
        when=p.get(typ+'_date')
        place=p.get(typ+'_place')
        if not (when or place):return
        out.append('1 '+tag)
        if when and gedcom_date(when):put(2,'DATE',gedcom_date(when))
        elif when:put(2,'NOTE',when)
        put(2,'PLAC',place)
        if typ+'_source' in p:out.append('2 SOUR '+sid[p[typ+'_source']])
    for key,p in people.items():
        out.append('0 '+ids[key]+' INDI')
        put(1,'NAME',p['name'].replace('/',' or '))
        put(1,'NOTE','Research ID '+key)
        for k in ['evidence','parent_note','notes','name_note','death_note','alternate_name','occupation','tree_status']:
            if p.get(k):put(1,'NOTE',k+' — '+str(p[k]))
        for k in ['birth_date_approx','death_date_approx','marriage_date_approx']:
            if k in p: put(1,'NOTE',k+' — '+p[k])
        for typ,tag in [('birth','BIRT'),('baptism','BAPM'),('death','DEAT'),('burial','BURI')]:event(tag,p,typ)
        for tag,kept in (('RESI','residence'),('EVEN','event')):
            for x in p.get(kept,[]):
                if tag=='RESI':out.append('1 RESI')
                else:
                    put(1,tag,x['what'])
                    put(2,'TYPE','Event')
                exact=gedcom_date(x['when'])
                put(2,'DATE',exact) if exact else put(2,'NOTE',x['when'])
                put(2,'PLAC',x.get('where') if tag=='EVEN' else x['what'])
                put(2,'NOTE',x['grade'])
        for note in p.get('research_notes',[]):
            if isinstance(note,dict):put(1,'NOTE',note.get('text'))
        for claim in db['claims']:
            if claim['person']==key:
                put(1,'NOTE',f"{claim['field']} {claim['value']} ({claim['grade']}). "+claim['reason'])
        for i,(couple,kids) in enumerate(families.items(),1):
            if key in couple:out.append(f'1 FAMS @F{i}@')
            if key in kids:
                out.append(f'1 FAMC @F{i}@')
                if p.get('parent_link')=='proposed':out.append('2 STAT CHALLENGED')
                put(2,'NOTE','Parent assessment — '+p.get('parent_link','unassessed'))
        for s in dict.fromkeys(p['sources']+p.get('parent_sources',[])):out.append('1 SOUR '+sid[s])
    for i,((a,b),kids) in enumerate(families.items(),1):
        out.append(f'0 @F{i}@ FAM')
        if a:out.append('1 HUSB '+ids[a])
        if b:out.append('1 WIFE '+ids[b])
        for k in kids:out.append('1 CHIL '+ids[k])
        if a and b:
            for k,other in [(a,b),(b,a)]:
                p=people[k]
                if p.get('spouse')==other and (p.get('marriage_date') or p.get('marriage_place')):
                    event('MARR',p,'marriage')
                    break
    for key,s in db['sources'].items():
        out.append('0 '+sid[key]+' SOUR')
        put(1,'TITL',key+' — '+s['title'])
        for field in ('url','repository','locator','accessed','gap'):put(1,'NOTE',s.get(field))
    return '\n'.join(out+['0 TRLR',''])

def export(db,notes,historical,paths,readings,pages,family,dest):
    dest.mkdir(exist_ok=True)
    save(dest/'database.json',db)
    save(dest/'expanded.json',db['people'])
    save(dest/'direct.json',{key:direct(db,key) for key in ROOTS if key in db['people']})
    save(dest/'associates.json',db['associates'])
    save(dest/'research.json',{'claims':db['claims'],'families':db['families'],'log':db['log'],
      'imported_leads':db.get('imported_leads',[]),
      'review_leads':db.get('leads',[]),
      'proposed':[key for key,p in db['people'].items() if p.get('parent_link')=='proposed']})
    (dest/'family.ged').write_text(gedcom(db))
    (dest/'leverage.md').write_text(leverage(db,historical))
    write_questions(db,historical,paths,pages,dest)
    write_tree(db,historical,paths,readings,pages,family,dest)
    report=['# Private evidence review','',
            'The archive preserves every imported statement. Proposed paths remain hypotheses. Review flags are questions, not verdicts.','',
            '## Parent assessments','']
    for side in sides():
        stats=Counter(p.get('parent_link','unassessed') for pid,p in db['people'].items()
              if pid.startswith(side+':') and ('father' in p or 'mother' in p))
        report.append('- '+side+' — '+', '.join(f'{k} {v}' for k,v in stats.items()))
    report+=['','## Checks to review','']+['- '+n for n in notes]
    report+=['','## Citations without a linked source file','',
             'Review access and type before backfilling. Accounts and references may never have a scan.','']
    for k,s in db['sources'].items():
        if not s.get('files'):report.append('- '+k+' — '+s['title'])
    report+=['','## Family groups','',
             'Known children include provisional attachments. A single child is a prompt to search, never proof of a missing sibling.','']
    groups=defaultdict(list)
    for k,p in db['people'].items():
        if 'father' in p or 'mother' in p:groups[p.get('father','?'),p.get('mother','?')].append(k)
    for (a,b),kids in groups.items():
        report.append('- '+a+' and '+b+' — '+', '.join(kids))
    (dest/'audit.md').write_text('\n'.join(report)+'\n')
