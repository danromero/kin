"""The research store: records, people and questions as small typed files, checked together and read through SQLite."""
import hashlib, json, os, re, sqlite3, unicodedata
from collections import defaultdict
from copy import deepcopy
from datetime import date
from pathlib import Path
from letters import STEPS as REQUEST_STEPS, now as request_now
from settings import COMPANIES, ROOTS

GRADES=('proven','probable','possible','speculative','disproven','unreviewed')
KIN=('father','mother','spouse')
MANY=('residence','event')  # A person can have any number of these. Each has a date, so they never compete for one value.
EVENTS=('birth','baptism','marriage','death','burial')
FIELDS=KIN+tuple(e+s for e in EVENTS for s in ('_date','_place'))+('name','alias','spouse_name','occupation','identity')+MANY
TYPES=('birth','baptism','confirmation','marriage','death','burial','gravestone','census','directory','electoral','tax',
       'membership','passenger','military','naturalization','permit','court','probate','notarial','land','school','newspaper',
       'gazette','book','compiled','catalogue','map','photograph','chart','account')
COPIES=('image','excerpt','transcript','index','unavailable')
RESULTS=('found','read_in_full','partly_read','blocked','gap')
STATUSES=('open','parked','settled')
FOLDERS=dict(S='records',Q='questions',L='requests')

class Problem(ValueError):
    """Something the person or agent at the keyboard can fix. The message says how."""

# Dates follow the Extended Date/Time Format (ISO 8601-2): 1804-05-06, 1780~, 144X~, 1780/1781, 1625/.., ../1801
ONE=r'(?:\d{4}(?:-\d\d(?:-\d\d)?)?|\d{3}X)~?'
def is_date(v):
    if not isinstance(v,str) or not re.fullmatch(rf'{ONE}|{ONE}/(?:{ONE}|\.\.)|\.\./{ONE}',v):return False
    for part in re.findall(r'\d{4}-\d\d(?:-\d\d)?',v):
        try:date.fromisoformat((part+'-01')[:10])
        except ValueError:return False
    return True

def said(v):
    """A stored date in plain words."""
    def one(x):
        about='c. ' if x.endswith('~') else ''
        x=x.rstrip('~')
        return about+(x[:3]+'0s' if x.endswith('X') else x)
    if '/' not in v:return one(v)
    a,b=v.split('/')
    return 'after '+one(a) if b=='..' else 'before '+one(b) if a=='..' else one(a)+'–'+one(b)

# ---- types ----
def text(v):return None if isinstance(v,str) and v.strip() else 'needs text'
def flag(v):return None if v is True else 'is true or left out'
def count(v):return None if type(v) is int and v>0 else 'needs a whole number'
def when(v):return None if is_date(v) else 'needs a date such as 1804-05-06, 1780~ or 1780/1781'
def day(v):return None if isinstance(v,str) and re.fullmatch(r'\d{4}-\d\d-\d\d',v) and is_date(v) else 'needs a full date'
def like(pattern,example):
    return lambda v:None if isinstance(v,str) and re.fullmatch(pattern,v) else 'should look like '+example
def one_of(*choices):return lambda v:None if v in choices else 'must be one of '+', '.join(choices)
def many(kind,empty=False):
    def check(v):
        if not isinstance(v,list) or not v and not empty:return 'needs at least one entry, or leave it out'
        for i,x in enumerate(v,1):
            why=kind(x) if callable(kind) else next(iter(faults(x,kind)),None)
            if why:return f'entry {i} {why}'
    return check
record_id=like(r'S\d{4}','S9042')
person_id=like(r'[A-Z]:[A-Za-z0-9]+','A:41')
question_id=like(r'Q\d{3}','Q012')
request_id=like(r'L\d{3}','L012')
sha=like(r'[0-9a-f]{64}','a SHA-256')
country=like(r'[a-z]{2}','a two-letter country code such as ca')

NEED,MAY=True,False
CITE=dict(record=(NEED,record_id),entry=(MAY,count),information=(MAY,one_of('primary','secondary','unknown')),
          evidence=(MAY,one_of('direct','indirect','negative')),expected=(MAY,text),coverage=(MAY,text))
READING=dict(by=(NEED,text),date=(NEED,day),sha256=(NEED,sha),text=(NEED,text),agrees=(MAY,one_of('yes','no')),differs=(MAY,many(count,empty=True)),note=(MAY,text))
CLAIM=dict(id=(NEED,text),field=(NEED,one_of(*FIELDS)),value=(NEED,text),when=(MAY,when),where=(MAY,text),said=(MAY,text),grade=(NEED,one_of(*GRADES)),label=(MAY,text),
           cites=(MAY,many(CITE)),reason=(MAY,text),next=(MAY,text),search=(MAY,text),analysis=(MAY,text),resolution=(MAY,text),
           addresses=(MAY,many(text)),supersedes=(MAY,text),event_record=(MAY,record_id),open_conflicts=(MAY,many(text)),
           by=(MAY,many(text)),cleared=(MAY,flag))
NOTE=dict(label=(NEED,text),text=(NEED,text),records=(MAY,many(record_id)),place=(MAY,text),next=(MAY,text),cleared=(MAY,flag))
PERSON=dict(id=(NEED,person_id),name=(NEED,text),recent=(MAY,flag),living=(MAY,flag),extracted=(MAY,flag),added=(MAY,flag),basis=(MAY,text),
            records=(NEED,many(record_id)),claims=(MAY,many(CLAIM)),notes=(MAY,many(NOTE)),cleared=(MAY,flag))
ENTRY=dict(n=(NEED,count),name=(NEED,text),role=(NEED,text),near=(MAY,person_id),page=(MAY,count),cleared=(MAY,flag))
FIX=dict(field=(NEED,text),was=(NEED,text),why=(NEED,text),by=(NEED,text),date=(NEED,day))
SCAN=dict(name=(NEED,text),sha256=(NEED,sha),was=(MAY,text))
RECORD=dict(id=(NEED,record_id),alias=(MAY,many(text)),title=(NEED,text),type=(NEED,one_of(*TYPES)),date=(MAY,when),country=(NEED,country),
            place=(MAY,text),names=(MAY,text),archive=(MAY,text),locator=(MAY,text),url=(MAY,text),call_number=(MAY,text),
            accessed=(MAY,day),kind=(MAY,one_of('original','derivative','authored')),copy=(MAY,one_of(*COPIES)),
            language=(MAY,text),transcription=(MAY,text),translation=(MAY,text),informant=(MAY,text),gap=(MAY,text),reading=(MAY,text),read_by=(MAY,many(text)),blind=(MAY,many(READING)),corrections=(MAY,many(FIX)),
            version_of=(MAY,record_id),entries=(MAY,many(ENTRY)),nobody=(MAY,text),scans=(MAY,many(SCAN)),incomplete=(MAY,flag),cleared=(MAY,flag))
SEARCH=dict(date=(NEED,day),what=(NEED,text),scope=(NEED,text),result=(NEED,one_of(*RESULTS)),note=(NEED,text),tested=(MAY,text),
            records=(MAY,many(record_id)),by=(MAY,text),cleared=(MAY,flag))
FAMILY=dict(parents=(NEED,many(person_id)),children=(MAY,many(person_id)),mentions=(MAY,many(text)),record=(NEED,record_id),scope=(MAY,text))
QUESTION=dict(id=(NEED,question_id),title=(NEED,text),status=(NEED,one_of(*STATUSES)),next=(MAY,text),people=(MAY,many(person_id)),
              records=(MAY,many(record_id)),rank=(MAY,count),family=(MAY,lambda v:next(iter(faults(v,FAMILY)),None)),
              searches=(MAY,many(SEARCH)),notes=(MAY,many(NOTE)),page=(MAY,lambda v:None if isinstance(v,dict) else 'needs an object'),
              cleared=(MAY,flag))
EVENT=dict(step=(NEED,one_of(*REQUEST_STEPS)),date=(NEED,day),by=(NEED,text),note=(NEED,text),again=(MAY,day),records=(MAY,many(record_id)),link=(MAY,text))
REQUEST=dict(id=(NEED,request_id),title=(NEED,text),to=(NEED,text),asks=(NEED,text),questions=(NEED,many(question_id)),cost=(MAY,text),text=(MAY,text),events=(NEED,many(EVENT)))
KINDS=dict(records=RECORD,people=PERSON,questions=QUESTION,requests=REQUEST)

def faults(obj,kind):
    if not isinstance(obj,dict):return ['needs an object']
    out=[f'has an unknown field, {k}' for k in obj if k not in kind]
    out+=[f'is missing {k}' for k,(need,_) in kind.items() if need and k not in obj]
    out+=[f'{k} {why}' for k,v in obj.items() if k in kind and (why:=kind[k][1](v))]
    return out

# ---- files ----
def digest(path):
    h=hashlib.sha256()
    with open(path,'rb') as f:
        for block in iter(lambda:f.read(1<<20),b''):h.update(block)
    return h.hexdigest()

def folder(key):
    return 'people' if ':' in key else FOLDERS[key[0]]

def filename(key):return key.replace(':','-')+'.json'

def ordered(obj,kind):
    """One field order everywhere, so a change shows only what changed."""
    nested=dict(claims=CLAIM,cites=CITE,blind=READING,corrections=FIX,notes=NOTE,entries=ENTRY,scans=SCAN,searches=SEARCH,family=FAMILY,events=EVENT)
    out={}
    for k in [k for k in kind if k in obj]+[k for k in obj if k not in kind]:
        v=obj[k]
        if k in nested and isinstance(v,list):v=[ordered(x,nested[k]) if isinstance(x,dict) else x for x in v]
        elif k in nested and isinstance(v,dict):v=ordered(v,nested[k])
        out[k]=v
    return out

def unique(pairs):
    out={}
    for k,v in pairs:
        if k in out:raise Problem('repeats the field '+k)
        out[k]=v
    return out

class Store:
    def __init__(self,root):self.root=Path(root)

    def path(self,key):return self.root/folder(key)/filename(key)

    def read(self,key):
        path=self.path(key)
        if not path.is_file():raise Problem(f'{key} does not exist')
        return json.loads(path.read_text(),object_pairs_hook=unique)

    def write(self,obj):
        path=self.path(obj['id'])
        bad=faults(obj,KINDS[folder(obj['id'])])
        if bad:raise Problem(obj['id']+' '+'. It '.join(bad))
        path.parent.mkdir(parents=True,exist_ok=True)
        part=path.with_suffix('.part')
        part.write_text(json.dumps(ordered(obj,KINDS[folder(obj['id'])]),ensure_ascii=False,indent=1)+'\n')
        os.replace(part,path)

    def load(self):
        """Everything in memory, keyed by ID. Every file is type-checked and every problem is reported at once."""
        out,bad={},[]
        for name,kind in KINDS.items():
            out[name]={}
            for path in sorted((self.root/name).glob('*.json')):
                try:obj=json.loads(path.read_text(),object_pairs_hook=unique)
                except (ValueError,Problem) as e:
                    bad.append(f'{path.name} cannot be read: {e}')
                    continue
                wrong=faults(obj,kind)
                if not wrong and path.name!=filename(obj['id']):wrong=['is saved under the wrong file name']
                bad+=[f'{path.stem} {w}' for w in wrong]
                if not wrong:out[name][obj['id']]=obj
        if bad:raise Problem('\n'.join(bad))
        return out

# ---- whole-store checks ----
def references(data):
    """Every ID must resolve."""
    R,P=data['records'],data['people']
    bad,claims,scans=[],{},{}
    def need(ok,why):
        if not ok:bad.append(why)
    def known(ids,where,pool,what):
        for i in ids or []:need(i in pool,f'{where} names {i}, which is not a {what}')
    for k,r in R.items():
        known([r['version_of']] if 'version_of' in r else [],k,R,'record')
        need(r.get('version_of')!=k,k+' is a version of itself')
        numbers=[e['n'] for e in r.get('entries',[])]
        need(len(numbers)==len(set(numbers)),k+' numbers two entries alike')
        known([e['near'] for e in r.get('entries',[]) if 'near' in e],k,P,'person')
        for s in r.get('scans',[]):
            need(scans.setdefault(s['name'],s['sha256'])==s['sha256'],f"{k} gives {s['name']} a different fingerprint")
    aliases=[a for r in R.values() for a in r.get('alias',[])]
    need(len(aliases)==len(set(aliases)),'two records share an old ID')
    for k,p in P.items():
        known(p['records'],k,R,'record')
        for n in p.get('notes',[]):known(n.get('records'),k,R,'record')
        for c in p.get('claims',[]):
            here=c['id']
            need(here not in claims,here+' is used for two claims')
            claims[here]=c
            if c['field'] in KIN or c['field']=='identity':
                need(c['value'] in P,f"{here} points to {c['value']}, which is not a person")
                need(c['value']!=k,here+' points a person to themselves')
                need(c['value'][0]==k[0],f"{here} would join the two sides. {k} and {c['value']} stay apart")
            if c['field'].endswith('_date'):need(is_date(c['value']),f"{here} has an unreadable date, {c['value']}")
            need(('when' in c)==(c['field'] in MANY),here+(' needs a date, with --when' if c['field'] in MANY else f" is a {c['field']}, which takes no --when"))
            need('where' not in c or c['field']=='event',here+' has a place of its own, and only an event takes --where')
            known([c['event_record']] if 'event_record' in c else [],here,R,'record')
            for t in c.get('cites',[]):
                known([t['record']],here,R,'record')
                if 'entry' in t and t['record'] in R:
                    need(t['entry'] in [e['n'] for e in R[t['record']].get('entries',[])],f"{here} cites {t['record']}.{t['entry']}, which that record does not list")
    for k,p in P.items():
        for c in p.get('claims',[]):known(c.get('addresses'),c['id'],claims,'claim')
    for k,q in data['questions'].items():
        known(q.get('people'),k,P,'person')
        need(len({i[0] for i in q.get('people',[])})<2,k+' mixes the two sides')
        known(q.get('records'),k,R,'record')
        for s in q.get('searches',[])+q.get('notes',[]):known(s.get('records'),k,R,'record')
        f=q.get('family')
        if f:
            known(f['parents']+f.get('children',[]),k,P,'person')
            known([f['record']],k,R,'record')
    for k,x in data.get('requests',{}).items():
        known(x['questions'],k,data['questions'],'question')
        for e in x['events']:known(e.get('records'),k,R,'record')
    return bad

def root_record(R,key):
    """Versions of one entry are one witness."""
    seen=set()
    while 'version_of' in R[key] and key not in seen:
        seen.add(key)
        key=R[key]['version_of']
    return min(seen|{key}) if key in seen else key

FULL=('archive','locator','accessed','kind','copy','informant')
def record_gaps(r):
    out=[f'has no {k}' for k in FULL if k not in r]
    if not (r.get('url','').startswith('https://') or r.get('call_number')):out.append('has no web address or call number')
    if r.get('copy') in ('image','excerpt','transcript') and not r.get('scans'):out.append('says it is an image or text but has no file')
    if r.get('copy') in ('image','excerpt','transcript') and 'transcription' not in r:out.append('has no transcription')
    if r.get('copy') not in (None,'image') and 'gap' not in r:out.append('is not an image, so it needs a gap saying what is still unseen')
    if r.get('language','English')!='English' and 'translation' not in r:out.append('needs a translation')
    return out

# ---- how far a file has come, and what it can carry. Worked out from what is on file, never typed. ----
STAGES=('named','filed','read','sourced','checked')
MEANS=dict(named='cited somewhere, with no copy on file',filed='a copy is saved, and nobody has transcribed it and listed who it names',read='transcribed, with the citation unfinished',
           sourced='transcribed and fully cited',checked='and a second company read every page and agrees')
READING_GAPS=('has no transcription','needs a translation','has no informant')

def stage(r):
    if 'transcription' not in r:return 'filed' if r.get('scans') else 'named'
    # A line saying what a page is about is not a reading. It is read once its people are listed, or someone says it names nobody.
    if pages(r) and not r.get('entries') and 'nobody' not in r:return 'filed'
    if record_gaps(r):return 'read'
    looked=pages(r)
    first=first_readers(r)
    agreed={b['sha256'] for b in latest(r) if b.get('agrees')=='yes' and company(b['by']) not in first}
    return 'checked' if looked and all(s['sha256'] in agreed for s in looked) else 'sourced'

def unread_yet(r):
    """Saved with its origin before anyone transcribed it. That is a proper place to stop, and it cannot support a finding."""
    return stage(r)=='filed'

def ceiling(c,R,who=None):
    """The highest grade the evidence on file can carry, and what holds it there. A person still has to judge."""
    cites=[t for t in c.get('cites',[]) if t.get('evidence')!='negative'] or c.get('cites',[])
    if not cites:return 'unreviewed','cites no record'
    at={t['record']:stage(R[t['record']]) for t in cites}
    named=lambda *which:', '.join(sorted(i for i,s in at.items() if s in which))
    if not named('read','sourced','checked'):
        return 'speculative',f"{named('filed')} is filed and unread" if named('filed') else f"no copy of {named('named')} is on file"
    if named('named','filed','read'):return 'possible',f"the citation or reading of {named('named','filed','read')} is unfinished"
    if all(R[i].get('kind')=='authored' for i in at):return 'possible','rests only on accounts someone compiled. Find a record behind them'
    if c['field'] in ('father','mother','identity') and (why:=unread(c,R,'probable',who)):return 'possible',why[0].split(' probable ',1)[-1].replace('until ','it must wait until ',1)
    if len({root_record(R,i) for i in at})<2:return 'probable','rests on one record'
    return 'proven','needs a written case: search, analysis and resolution'

def kept(data,before):
    """Nothing filed may vanish. Corrections add to the record."""
    bad=[]
    for name in KINDS:
        for k in before[name]:
            if k not in data[name]:bad.append(k+' has been removed')
    for k,p in before['people'].items():
        now=data['people'].get(k,{})
        claims={c['id']:c for c in now.get('claims',[])}
        for c in p.get('claims',[]):
            if c['id'] not in claims:bad.append(c['id']+' has been removed')
            elif c['grade']=='unreviewed' and claims[c['id']]!=c:bad.append(c['id']+' is an imported statement and stays as it was. Add a graded claim beside it')
        bad+=[f'{k} has lost a note' for n in p.get('notes',[]) if n not in now.get('notes',[])]
        bad+=[f'{k} has lost {i} from its records' for i in p['records'] if i not in now.get('records',[])]
    for k,r in before['records'].items():
        now=data['records'].get(k,{})
        read=lambda r:[(b['by'],b['date'],b['sha256'],b['text']) for b in r.get('blind',[])]
        bad+=[f'{k} has lost a scan' for x in r.get('scans',[]) if x not in now.get('scans',[])]
        bad+=[f'{k} has lost or changed a blind reading' for x in read(r) if x not in read(now)]
        words=lambda e:{a:b for a,b in e.items() if a!='cleared'}  # Clearing a page changes nothing it says.
        bad+=[f"{k} has lost or changed its entry {e['n']}" for e in r.get('entries',[]) if words(e) not in map(words,now.get('entries',[]))]
        bad+=[f'{k} has lost a correction' for x in r.get('corrections',[]) if x not in now.get('corrections',[])]
        fixed={(x['field'],x['was']) for x in now.get('corrections',[])}
        bad+=[f'{k} has a new {f} with no note of the old one' for f,v in r.items() if isinstance(v,str) and now.get(f)!=v and (f,v) not in fixed]
    for k,q in before['questions'].items():
        now=data['questions'].get(k,{})
        bad+=[f'{k} has lost a search' for x in q.get('searches',[]) if x not in now.get('searches',[])]
    for k,x in before['requests'].items():
        if data['requests'].get(k,{}).get('events',[])[:len(x['events'])]!=x['events']:bad.append(k+' has lost or changed a step')
    return bad

def strict(data,before):
    """Rules for new work. Imported material is exempt until someone changes it."""
    R=data['records']
    bad=kept(data,before)
    old_claims={c['id']:c for p in before['people'].values() for c in p.get('claims',[])}
    for k,r in R.items():
        old=before['records'].get(k)
        if r==old:continue
        if old is None or not old.get('incomplete'):bad+=[k+' '+g for g in record_gaps(r) if not (unread_yet(r) and g in READING_GAPS)]
    for p in data['people'].values():
        for c in p.get('claims',[]):
            if c==old_claims.get(c['id']):continue
            bad+=[c['id']+' '+w for w in claim_gaps(c,R,p['id'])]
    for k,q in data['questions'].items():
        if q==before['questions'].get(k):continue
        if q['status']=='open' and not q.get('next'):bad.append(k+' is open and needs a next check')
        for x in q.get('searches',[]):
            if x['result']=='found' and not x.get('records') and x not in before['questions'].get(k,{}).get('searches',[]):bad.append(k+' logs a find with no record')
    return bad

def claim_gaps(c,R,who=None):
    grade,out=c['grade'],[]
    if grade=='unreviewed':return ['cannot be saved without a grade']
    if 'reason' not in c:out.append('needs a reason')
    if not c.get('cites'):return out+['needs a citation']
    for t in c['cites']:
        if 'information' not in t or 'evidence' not in t:out.append(f"must say whether {t['record']} is primary or secondary, and direct, indirect or negative")
        if t.get('evidence')=='negative' and not ('expected' in t and 'coverage' in t):out.append(f"cites silence in {t['record']}, so it needs what was expected and what was covered")
    if grade in ('possible','probable','proven') and STRENGTH[grade]>STRENGTH[(top:=ceiling(c,R,who))[0]]==STRENGTH['speculative']:
        out.append(f'can be speculative at most, because {top[1]}. Read the record first')
    elif grade in ('probable','proven') and top[1].startswith('rests only on accounts'):out.append(f'can be possible at most, because it {top[1]}')
    if grade in ('proven','disproven'):
        out+=[f'is {grade}, so it needs {k}' for k in ('search','analysis','resolution') if k not in c]
        if c.get('open_conflicts'):out.append(f'cannot be {grade} with a conflict still open')
    elif 'next' not in c:out.append('needs a next check')
    if c['field'] in ('father','mother') and grade!='disproven' and not any('entry' in t for t in c['cites']):
        out.append('is a parent link, so it must cite the named entry, such as S9042.4')
    if grade in ('proven','probable'):
        out+=[f"cites {t['record']}, whose citation is incomplete. Finish it with kin file --complete" for t in c['cites'] if R[t['record']].get('incomplete')]
        if c['field'] in ('father','mother','identity'):
            out+=unread(c,R,grade,who)
        if grade=='proven' and len({root_record(R,t['record']) for t in c['cites']})<2 and 'one record' not in c.get('analysis','').casefold():
            out.append('rests on one record. Versions of an entry count once. Say in the analysis why one record is enough')
    return out

def pages(r):
    """The scans someone can look at. Saved text is not a scan."""
    return [s for s in r.get('scans',[]) if not s['name'].endswith(('.txt','.md','.csv'))]

def latest(r):
    """Each company's last reading of each page. Reading a page again replaces what that company said before, which stays on file."""
    return list({(company(b['by']),b['sha256']):b for b in r.get('blind',[])}.values())

def first_readers(r,c=None):
    """Companies whose reading is already on file, so a reading by them is not a second one."""
    return {company(b) for b in r.get('read_by') or (c or {}).get('by',[])[:1]}

# A sponsor or witness filed beside a profile was at that event. The entry says nothing about who the person is.
ATTENDING=re.compile(r'(?:(?:baptismal|baptism|wedding|marriage|reported|remembered|stand-in) )*(?:sponsor|witness|godfather|godmother|godparent)',re.I)

def unread(c,R,grade,who=None):
    """Every scan an accepted parent or identity rests on needs a blind reading by another company.
    When the readers differ, only the entries they dispute are held back: the one cited, and any for the same person or for who."""
    out,seen=[],0
    for t in c['cites']:
        if t.get('evidence')=='negative':continue
        r=R[t['record']]
        if not pages(r):continue
        page=next((e.get('page') for e in r.get('entries',[]) if e['n']==t.get('entry')),None)
        wanted=pages(r) if page is None or page>len(pages(r)) else [pages(r)[page-1]]
        if 'entry' not in t:out.append(f"must cite the named entry in {t['record']}, such as {t['record']}.2")
        first=first_readers(r,c)
        second=[b for b in latest(r) if company(b['by']) not in first]
        at=lambda ws:', '.join(str(pages(r).index(w)+1) for w in ws)
        entries=r.get('entries',[])
        people={who}|{e.get('near') for e in entries if e['n']==t.get('entry')}
        rests={e['n'] for e in entries if e['n']==t.get('entry') or e.get('near') in people-{None} and not ATTENDING.match(e['role'])}
        settled={b['sha256'] for b in second if b.get('agrees')=='yes' or b.get('agrees')=='no' and 'entry' in t and 'differs' in b and not rests&set(b['differs'])}
        left=[w for w in wanted if w['sha256'] not in {b['sha256'] for b in second}]
        apart=[w for w in wanted if w['sha256'] not in settled and w not in left]
        if apart:out.append(f"cannot be {grade} until the two readings of {t['record']}, page {at(apart)}, are compared and agree. See kin show {t['record']}, then kin read {t['record']} --agrees yes or no")
        if left:out.append(f"cannot be {grade} until an agent from another company has read {t['record']}, page {at(left)}. Save it as possible and ask for kin read {t['record']}")
        seen+=1
    if not seen:out.append(f'cannot be {grade} on records with no scan')
    return out

def company(who):
    word=re.split('[^a-z]',who.casefold())[0]
    return COMPANIES.get(word,who.casefold())

# ---- the graph the views and older rules read ----
def graph(data,names=None):
    """The combined graph. names maps record IDs to other names, used to compare with the old build."""
    R=data['records']
    n=(lambda k:names.get(k,k)) if names else (lambda k:k)
    db=dict(people={},sources={})
    put=dict(archive='repository',kind='source_type')
    for k,r in R.items():
        s={put.get(a,a):r[a] for a in ('title','archive','locator','url','call_number','accessed','kind','copy','language','transcription','translation','informant','gap') if a in r}
        s['files']=[f['sha256'] for f in r.get('scans',[])]
        if 'kind' in r:s['origin']=n(r.get('version_of',k))
        db['sources'][n(k)]=s
    later=dict(people={},sources={},claims=[],associates=[],families=[],log=[],profile_notes=[],leads=[])
    for k,p in data['people'].items():
        x=dict(name=p['name'],sources=[n(s) for s in p['records']])
        if 'basis' in p:x['historical_basis']=p['basis']
        if p.get('added'):
            later['people'][k]=x
        else:db['people'][k]=x
        if p.get('living'):x['living']=True
        for c in p.get('claims',[]):
            cites=[n(t['record']) for t in c.get('cites',[])]
            if c['grade']=='unreviewed':
                f=c['field']
                x[f+'_approx' if 'said' in c else f]=c.get('said',c['value'])
                if f in ('father','mother'):
                    if 'label' in c:x['parent_link']=c['label']
                    if cites:x['parent_sources']=cites
                elif cites:
                    slot=f.rsplit('_',1)[0]+'_source'
                    dated=any(slot[:-7]+t in x for t in ('_date','_date_approx'))
                    if f.endswith('_place') and dated and x.get(slot)!=cites[0]:x[f+'_source']=cites[0]
                    else:x[slot]=cites[0]
                continue
            y={a:c[a] for a in ('id','field','value','when','where','grade','reason','next','search','analysis','resolution','addresses','supersedes','open_conflicts') if a in c}
            y['person']=k
            if 'event_record' in c:y['event_source']=n(c['event_record'])
            y['citations']=[dict({a:b for a,b in t.items() if a not in ('record','entry')},source=n(t['record'])) for t in c.get('cites',[])]
            later['claims'].append(y)
        for t in p.get('notes',[]):
            src=[n(s) for s in t.get('records',[])]
            if t['label'] in ('summary','note'):later['profile_notes'].append(dict(person=k,text=t['text'],sources=src,kind=t['label']))
            elif t['label']=='lead':later['leads'].append(dict(person=k,place=t['place'],evidence=t['text'],verification=t['next'],sources=src))
            elif t['label']=='research':x.setdefault('research_notes',[]).append(dict(text=t['text'],sources=src))
            elif t['label']=='imported lead':pass  # Shown by kin show. The old build left these in its originals.
            elif t['label']=='parent_sources':x['parent_sources']=src
            elif t['label'].endswith('_source'):x[t['label']]=src[0]
            else:x[t['label']]=t['text']
    for k,r in R.items():
        for e in r.get('entries',[]):
            if 'near' in e:later['associates'].append(dict(person=e['near'],name=e['name'],source=n(k),role=e['role']))
    for k,q in data['questions'].items():
        if 'family' in q:
            f=q['family']
            later['families'].append(dict(parents=f['parents'],children=f.get('children',[]),mentions=f.get('mentions',[]),source=n(f['record']),
                                          status='reviewed' if q['status']=='settled' else 'open',next=q.get('next') or 'Parked.',**({'scope':f['scope']} if 'scope' in f else {})))
        for s in q.get('searches',[]):
            later['log'].append(dict(date=s['date'],question=s['what'],scope=s['scope'],result=s['result'],note=s['note'],sources=[n(i) for i in s.get('records',[])]))
    return db,later

def historical(data):return {k for k,p in data['people'].items() if not p.get('recent')}

def build_graph(data,names=None):
    """Apply every claim under the shared rules. Raises on a contradiction. Returns the graph and its review flags."""
    import tree
    db,later=graph(data,names)
    try:notes=tree.apply_store(db,later,{f for s in db['sources'].values() for f in s['files']})
    except (ValueError,KeyError) as e:raise Problem(str(e))
    for p in db['people'].values():
        # An accepted date may be approximate. The views keep those apart from exact ones.
        for f in [f for f in p if f.endswith('_date') and not re.fullmatch(r'[\d-]+',str(p[f]))]:p[f+'_approx']=said(p.pop(f))
    return db,notes

def personal(r,private):
    """A page that lists someone private, or is under 100 years old. Its full text can name them in ways no list of names catches."""
    years=[int(y) for y in re.findall(r'\d{4}',r.get('date',''))]
    return any(e.get('near') in private for e in r.get('entries',[])) or bool(years) and max(years)>date.today().year-100

def cleared(data):
    """What may leave this computer: cleared people and records, and only the parts of them that name nobody else."""
    R={k:r for k,r in data['records'].items() if r.get('cleared')}
    P={k:p for k,p in data['people'].items() if p.get('cleared') and not (p.get('recent') or p.get('living')) and set(p['records'])&set(R)}
    private={k for k,p in data['people'].items() if p.get('recent') or p.get('living')}
    out=dict(records={},people={},questions={})
    keep=lambda ids:[i for i in ids or [] if i in R]
    def tidy(x):return {k:v for k,v in x.items() if v not in ([],None)}
    for k,r in R.items():
        if personal(r,private):r={f:v for f,v in r.items() if f not in ('transcription','translation','informant','gap')}
        r=dict(r,entries=[e for e in r.get('entries',[]) if e.get('cleared') and e.get('near',next(iter(P),None)) in P])
        r['scans']=[dict(name=s['name'],sha256=s['sha256']) for s in r.get('scans',[])]
        if r.get('version_of') not in R:r.pop('version_of',None)
        for f in ('alias','reading','blind','read_by','corrections'):r.pop(f,None)
        out['records'][k]=tidy(r)
    # A claim that rests only on records kept back stays back with them.
    held=lambda c:not c.get('cleared') or bool(c.get('cites')) and not any(t['record'] in R for t in c['cites'])
    claims={c['id'] for p in P.values() for c in p.get('claims',[]) if not held(c)}
    for k,p in P.items():
        found=[]
        for c in p.get('claims',[]):
            if held(c) or (c['field'] in KIN+('identity',) and c['value'] not in P) or c.get('event_record',next(iter(R),None)) not in R:continue
            c=dict(c,cites=[t for t in c.get('cites',[]) if t['record'] in R],addresses=[i for i in c.get('addresses',[]) if i in claims])
            entries={(i,e['n']) for i,r in out['records'].items() for e in r.get('entries',[])}
            c.pop('by',None)
            if c['field'] in KIN+('identity',) and c.get('supersedes') not in P:c.pop('supersedes',None)
            c['cites']=[{a:b for a,b in t.items() if a!='entry' or (t['record'],b) in entries} for t in c['cites']]
            found.append(tidy(c))
        out['people'][k]=tidy(dict(p,records=keep(p['records']),claims=found,notes=[dict(n,records=keep(n.get('records'))) for n in p.get('notes',[]) if n.get('cleared')]))
    return out

def verify_scans(data,folders,only=None):
    """Every scan a record lists must exist with the same bytes. Extra files are reported too."""
    bad,known=[],{}
    for k,r in data['records'].items():
        for s in r.get('scans',[]):
            if s['name'] in known:continue
            known[s['name']]=k
            path=next((f/s['name'] for f in folders if (f/s['name']).is_file()),None)
            if not path:bad.append(f"{k} is missing its scan {s['name']}")
            elif (only is None or k in only) and digest(path)!=s['sha256']:bad.append(f"{k}: {s['name']} has changed since it was filed")
    for f in folders:
        for path in sorted(f.rglob('*')):
            if path.is_file() and not path.name.startswith('.') and str(path.relative_to(f)) not in known:
                bad.append(f'{path.relative_to(f)} was put in the scans folder by hand. File it with kin file')
    return bad

# ---- names ----
def slug(v):
    v=''.join(ch for ch in unicodedata.normalize('NFKD',v.replace('œ','oe').replace('Œ','Oe').replace('ø','o').replace('Ø','O').replace('æ','ae').replace('ß','ss')) if not unicodedata.combining(ch))
    return re.sub(r'[^a-z0-9]+','-',v.casefold()).strip('-')

def scan_name(r,page,suffix):
    """ie/1804-05-06_bally-test_marriage_test-sample_S9042_p1.jpg"""
    d=re.search(r'\d{4}(-\d\d){0,2}|\d{3}X',r.get('date',''))
    parts=[d[0].replace('X','0') if d else 'undated',slug(r['place']) if 'place' in r else 'no-place',r['type'],
           slug(r['names'])[:60].strip('-') if 'names' in r else 'no-names',r['id'],f'p{page}']
    return r['country']+'/'+'_'.join(parts)+suffix.lower()

# ---- questions asked of the whole tree ----
def links(db,recent):
    """Every parent link with its own grade."""
    out={}
    for k,p in db['people'].items():
        for role in ('father','mother'):
            if role in p:
                grade=p.get('grades',{}).get(role) or p.get('tentative',{}).get(role)
                known=k in recent and p.get('parent_link','supported')!='proposed'
                out[k,role]=(p[role],grade or ('family' if known else 'unreviewed'))
    return out

def candidates(data,db):
    """Parents someone has proposed in a claim that the tree does not show."""
    out={}
    for k,p in data['people'].items():
        for c in p.get('claims',[]):
            if c['field'] in ('father','mother') and c['grade'] not in ('disproven','unreviewed') and db['people'][k].get(c['field'])!=c['value']:
                out[k,c['field'],c['value']]=c['grade']
    return out

STRENGTH=dict(family=5,proven=5,probable=4,possible=3,speculative=2,unreviewed=1)
def paths(db,recent,roots=ROOTS):
    """The strongest route to each direct ancestor. A route is as strong as its weakest link."""
    all_links,best=links(db,recent),{}
    def climb(key,depth,weakest):
        for role in ('father','mother'):
            if (key,role) not in all_links:continue
            parent,grade=all_links[key,role]
            now=min(weakest,grade,key=STRENGTH.get)
            if parent not in best or STRENGTH[now]>STRENGTH[best[parent][1]]:best[parent]=(depth+1,now)
            climb(parent,depth+1,now)
    for root in roots:
        if root in db['people']:
            best[root]=(0,'family')
            climb(root,0,'family')
    return best

SQL='''
create table record(id text primary key,title text not null,type text not null,date text,country text not null,place text,names text,
  archive text,locator text,url text,kind text,copy text,language text,transcription text,translation text,gap text,
  witness text not null,complete integer not null,blind_readings integer not null,stage text not null) strict;
create table scan(record text not null references record,name text not null,sha256 text not null,downloaded_as text) strict;
create table entry(record text not null references record,n integer not null,name text not null,role text not null,near text) strict;
create table person(id text primary key,side text not null,name text not null,birth text,birth_place text,death text,death_place text,
  father text,mother text,spouse text,recent integer not null,generation integer,path_strength text) strict;
create table claim(id text primary key,person text not null references person,field text not null,value text not null,dated text,place text,grade text not null,
  reason text,next text,by text,ceiling text not null,held_by text not null) strict;
create table citation(claim text not null references claim,record text not null references record,entry integer,information text,evidence text) strict;
create table link(child text not null references person,role text not null,parent text not null references person,grade text not null,shown integer not null) strict;
create table question(id text primary key,title text not null,status text not null,next text,kind text not null,rank integer) strict;
create table question_person(question text not null references question,person text not null references person) strict;
create table search(question text not null references question,date text not null,what text not null,scope text not null,result text not null,note text not null) strict;
create table request(id text primary key,title text not null,recipient text not null,asks text not null,cost text,step text not null,since text not null,again text,note text not null) strict;
create table request_question(request text not null references request,question text not null references question) strict;
create table note(person text not null references person,label text not null,text text not null,next text) strict;
'''
def write_sqlite(data,db,dest):
    """Rebuilt whole, then swapped in. Never edited."""
    R,P=data['records'],data['people']
    recent={k for k,p in P.items() if p.get('recent')}
    best=paths(db,recent)
    part=dest.with_suffix('.part')
    part.unlink(missing_ok=True) if part.exists() else None
    con=sqlite3.connect(part)
    con.execute('pragma foreign_keys=on')
    con.executescript(SQL)
    def add(table,rows):
        rows=list(rows)
        if rows:con.executemany(f"insert into {table} values({','.join('?'*len(rows[0]))})",rows)
    add('record',([k,*(r.get(f) for f in ('title','type','date','country','place','names','archive','locator','url','kind','copy','language','transcription','translation','gap')),
                   root_record(R,k),int(not r.get('incomplete')),len(r.get('blind',[])),stage(r)] for k,r in R.items()))
    add('scan',([k,s['name'],s['sha256'],s.get('was')] for k,r in R.items() for s in r.get('scans',[])))
    add('entry',([k,e['n'],e['name'],e['role'],e.get('near')] for k,r in R.items() for e in r.get('entries',[])))
    for k,p in P.items():
        x=db['people'][k]
        g=best.get(k,(None,None))
        add('person',[[k,k[0],x['name'],x.get('birth_date') or x.get('birth_date_approx'),x.get('birth_place'),x.get('death_date') or x.get('death_date_approx'),
                       x.get('death_place'),x.get('father'),x.get('mother'),x.get('spouse'),int(k in recent),*g]])
    con.execute('pragma defer_foreign_keys=on')
    for k,p in P.items():
        for c in p.get('claims',[]):
            add('claim',[[c['id'],k,c['field'],c['value'],c.get('when'),c.get('where'),c['grade'],c.get('reason'),c.get('next'),', '.join(c.get('by',[])) or None,*ceiling(c,R,k)]])
            add('citation',([c['id'],t['record'],t.get('entry'),t.get('information'),t.get('evidence')] for t in c.get('cites',[])))
        add('note',([k,t['label'],t['text'],t.get('next')] for t in p.get('notes',[])))
    add('link',([a,role,b,grade,1] for (a,role),(b,grade) in links(db,recent).items()))
    add('link',([a,role,b,grade,0] for (a,role,b),grade in candidates(data,db).items()))
    for k,q in data['questions'].items():
        add('question',[[k,q['title'],q['status'],q.get('next'),'family' if 'family' in q else 'research',q.get('rank')]])
        add('question_person',([k,i] for i in q.get('people',[])))
        add('search',([k,s['date'],s['what'],s['scope'],s['result'],s['note']] for s in q.get('searches',[])))
    for k,x in data.get('requests',{}).items():
        e=request_now(x)
        add('request',[[k,x['title'],x['to'],x['asks'],x.get('cost'),e['step'],e['date'],e.get('again'),e['note']]])
        add('request_question',([k,q] for q in x['questions']))
    con.commit()
    con.close()
    os.replace(part,dest)
