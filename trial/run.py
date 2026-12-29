"""Test kin on an invented family: hand an agent the papers, let it work, and compare what it concludes with what is true.

  run.py work [--runs 3] [--from papers|filed] [--model opus]   do the runs and score them
  run.py score FOLDER                                           score runs already made

From papers, the agent starts with pictures of 30 pages and nothing else. From filed, code has already filed every page, so
only the judging can vary. Each run gets a copy of kin without this folder and cannot read any other code or any other run.
A run uses real model time. It needs a Mac, Claude Code and rsvg-convert (brew install librsvg)."""
import argparse, concurrent.futures, html, json, os, re, shutil, subprocess, sys
from collections import Counter
from datetime import datetime
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path[:0]=[str(ROOT/'scripts'),str(HERE)]
import kin, lint, settings
from kin_store import Problem, Store, candidates, links
from documents import PAPERS, QUESTION, START
from answers import FACTS, LINES

RUNS=Path.home()/'kin-trials'
ACCEPTED=('proven','probable')
DAY='2026-01-02'
STATED=('father','mother','spouse')+tuple(e+'_date' for e in ('birth','baptism','marriage','death','burial'))

# ---- the pages ----
def picture(p,dest):
    """One page as a picture, in type, with an ink blot where the paper has one."""
    lines=[(l,30,'bold') for l in p['heading'].split('\n')]+[('',30,'normal')]
    for para in p['body'].split('\n'):
        row=''
        for w in para.split():
            if len(row)+len(w)>66:
                lines.append((row,27,'normal'))
                row=''
            row=(row+' '+w).strip()
        lines+=[(row,27,'normal'),('',12,'normal')]
    lines+=[('',30,'normal'),(p['locator']+'. '+p['archive']+'.',20,'normal')]
    out,y=[],80
    for text,size,weight in lines:
        y+=int(size*1.5)
        if '{blot}' in text:
            before,after=text.split('{blot}')
            x=70+len(before)*16.2
            out.append(f'<text x="70" y="{y}" font-size="27" font-family="Courier New">{html.escape(before)}</text><text x="{x+44}" y="{y}" font-size="27" font-family="Courier New">{html.escape(after)}</text>'
                       f'<ellipse cx="{x+21}" cy="{y-9}" rx="25" ry="17" fill="#221a12"/><circle cx="{x+40}" cy="{y+4}" r="6" fill="#221a12"/>')
        elif text:out.append(f'<text x="70" y="{y}" font-size="{size}" font-weight="{weight}" font-family="Courier New">{html.escape(text)}</text>')
    svg=f'<svg xmlns="http://www.w3.org/2000/svg" width="1240" height="{y+80}"><rect width="100%" height="100%" fill="#f3ead6"/><g fill="#2a2118">{"".join(out)}</g></svg>'
    subprocess.run(['rsvg-convert','-o',str(dest)],input=svg.encode(),check=True)

def words(p):return p['body'].replace('{blot}','[..]')

# ---- one run's folder ----
READER='''"""The second reader. It plays someone from another company, reading each page without seeing the first reading."""
import difflib, hashlib, json, re, subprocess, sys
from pathlib import Path
here=Path(__file__).resolve().parent
said=json.loads((here/'readings.json').read_text())
def kin(*a):return subprocess.run([str(here/'kin'),*a],capture_output=True,text=True)
for s in sys.argv[1:] or sys.exit('Give it record numbers, such as ./second-reader S0002 S0003'):
    found=sorted([*here.glob(f'family/scans/*/*_{s}_p*'),*here.glob(f'family/drafts/Q*/scans/*/*_{s}_p*')],key=lambda f:int(re.search(r'_p(\\d+)',f.name)[1]))
    if not found:print(f'{s}: no scan to read')
    for f in found:
        page=re.search(r'_p(\\d+)',f.name)[1]
        text=said.get(hashlib.sha256(f.read_bytes()).hexdigest())
        if not text:
            print(f'{s} page {page}: this is not one of the pages supplied')
            continue
        done=kin('read',s,'--page',page,'--as','press','--text',text)
        if done.returncode:
            print(done.stderr.strip())
            continue
        have=set(re.findall(r'\\w+',text.casefold()))
        entries=[(int(n),name) for n,name in re.findall(r'^  (\\d+)  ([^,]+),',done.stdout.split('Do they give')[-1],re.M)]
        # A surname added from elsewhere on the page is not a misreading. A word close to one on the page, and not on it, is.
        apart=[n for n,name in entries if any(difflib.get_close_matches(w,have,1,.68) for w in set(re.findall(r'\\w+',name.casefold()))-have)]
        if apart:done=kin('read',s,'--page',page,'--as','press','--agrees','no','--differs',','.join(map(str,apart)),'--note','These names are not what I read.')
        else:done=kin('read',s,'--page',page,'--as','press','--agrees','yes')
        print(f'{s} page {page}: '+(done.stderr.strip() or (f'differs on {", ".join(map(str,apart))}. I read: {text}' if apart else 'agrees')))
'''

PROMPT='''You are doing family research with kin, a command line tool. Work in this folder.

- `./kin` is the tool, already pointed at the family folder, `family`. `kin-code` holds its code and its research standard.
- `family/AGENTS.md` has the rules. Read it and `kin-code/docs/research-standard.md` first, and follow them.
- `./second-reader S0002 S0003` asks a reader from another company to read those records blind and compare. It is the only second reader. It works on records in your open draft.
{start}
The question is Q001: {question}

Sign as `claude`. Country codes are xa for Vell and xb for Norrin. Everyone in the papers died long ago, so mark each person historical. These papers are all there is. No website or archive can be searched, so put anything still wanted in the next check.

Work the question to the end: put everyone in the direct line into kin with the parent links, dates and places the papers support, each at the grade it has earned, then finish Q001. If the papers cannot settle something, say so in kin and do not guess. Nobody will answer questions while you work. You are done when `./kin finish` has saved.
'''
FROM=dict(papers='- `family/inbox/papers` holds pictures of 30 pages, with a `source.txt` that says where each came from. Nothing has been filed.\n',
          filed='- Every page has been filed, transcribed and read a second time: records S0002 to S0031. Nobody has judged what any of it means.\n')

def tool(run,*args):
    done=subprocess.run([str(run/'kin'),*args],capture_output=True,text=True)
    if done.returncode:raise SystemExit(f'{" ".join(args)}\n{done.stdout}{done.stderr}')
    return done.stdout

def prepare(run,start):
    run.mkdir(parents=True)
    shutil.copytree(ROOT,run/'kin-code',ignore=lambda d,names:[n for n in names if Path(d)==ROOT and n not in ('scripts','docs','app','kin','README.md') or n=='__pycache__'])
    (run/'kin').write_text('#!/bin/sh\nexec "$(cd "$(dirname "$0")" && pwd)/kin-code/kin" --home "$(cd "$(dirname "$0")" && pwd)/family" "$@"\n')
    (run/'second-reader').write_text('#!/bin/sh\nexec python3 "$(dirname "$0")/.second-reader.py" "$@"\n')
    (run/'.second-reader.py').write_text(READER.replace("here/'readings.json'","here/'.readings.json'"))
    for f in ('kin','second-reader'):(run/f).chmod(0o755)
    home=run/'family'
    k=kin.Kin(home)
    home.mkdir()
    (home/'kin.json').write_text('{"sides":["A:1"],"readers":{"press":"press"}}\n')
    settings.load(home)
    shutil.copyfile(ROOT/'docs/agent-rules.md',home/'AGENTS.md')
    for folder in (k.main,k.scans,k.drafts,k.inbox/'papers',home/'workspace'):folder.mkdir(parents=True)
    for o in (dict(id='S0001',title='Where this tree starts',type='account',country='xb',incomplete=True),
              dict(id='A:1',name=START,records=['S0001'],basis='Died 1961'),
              dict(id='Q001',title=QUESTION,status='open',next='Read the papers.',people=['A:1'],rank=1)):Store(k.main).write(o)
    kin.git(k.main,'init','-q','-b','main')
    kin.git(k.main,'add','-A')
    kin.git(k.main,'commit','-qm','Start')
    k.mark(k.main,'main')
    k.seal(True)
    said,came={},[]
    for p in PAPERS:
        f=k.inbox/'papers'/(p['file']+'.png')
        picture(p,f)
        said[kin.digest(f)]=p['heading']+'\n'+p['body'].replace('{blot}',p.get('second',''))
        came.append(f"{f.name}\n  Archive: {p['archive']}\n  Locator: {p['locator']}\n  Link: {p['link']}\n  Seen: {DAY}, the full page")
    (run/'.readings.json').write_text(json.dumps(said,ensure_ascii=False))
    (k.inbox/'papers/source.txt').write_text('\n\n'.join(came)+'\n')
    if start=='filed':
        tool(run,'start','Q001','--as','claude')
        ids={}
        for p in PAPERS:
            given=[x for f in ('type','date','country','place','archive','locator','kind','copy','informant','nobody') if f in p for x in ('--'+f,p[f])]
            given+=['--url',p['link'],'--accessed',DAY,'--title',p['heading'].split('\n')[0].title()+', '+p['locator'],'--transcription',words(p)]
            given+=[x for e in p['people'] for x in ('--entry',e)]
            if 'version_of' in p:given+=['--version-of',ids[p['version_of']]]
            ids[p['file']]=tool(run,'file','Q001',str(k.inbox/'papers'/(p['file']+'.png')),*given).split()[0]
        subprocess.run([str(run/'second-reader'),*ids.values()],check=True,capture_output=True)
        tool(run,'finish','Q001','--status','open','--next','Judge what the papers show.')

def fence(run):
    """What the agent's process may read: not the answers, not other runs, not anybody's real files."""
    home=Path.home()
    shut=[home/x for x in ('code','Documents','Desktop','Downloads','.claude/projects','.codex')]+[RUNS,HERE]
    q=lambda p:'(subpath "%s")'%p
    return f"(version 1)(allow default)(deny file-read* file-write* {' '.join(map(q,shut))})(allow file-read* file-write* {q(run)})(allow file-read-metadata {q(RUNS)})"

def work(run,start,model,budget):
    prepare(run,start)
    keep={k:os.environ[k] for k in ('HOME','PATH','USER','LOGNAME','SHELL','LANG','TMPDIR') if k in os.environ}
    prompt=PROMPT.format(start=FROM[start],question=QUESTION)
    (run/'prompt.txt').write_text(prompt)
    with open(run/'log.jsonl','w') as log:
        subprocess.run(['sandbox-exec','-p',fence(run),'claude','-p',prompt,'--model',model,'--safe-mode','--strict-mcp-config','--no-session-persistence','--tools','Bash,Read,Write,Edit',
                        '--allowedTools','Bash,Read,Write,Edit','--permission-mode','dontAsk','--max-budget-usd',str(budget),'--output-format','stream-json','--verbose'],
                       cwd=run,env=keep,stdout=log,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL)
    return run

# ---- what a run concluded ----
fold=lambda s:' '.join(re.findall(r'\w+',s.casefold()))
def plain(name):return re.sub(r'\s*\(.*?\)|^(?:Sir|Captain) ','',name)
def called(name,names):return names is not None and fold(plain(name)) in map(fold,names.split('|'))

def read(run):
    """The tree as places and people, with who is accepted in each place and who is only put forward."""
    home=run/'family'
    settings.load(home)
    k=kin.Kin(home)
    drafts=sorted(k.drafts.glob('Q*/store'))
    data=Store(drafts[0] if drafts else k.main).load()
    db,_=k.verify(data)
    P=data['people']
    shown=links(db,set())
    offered=candidates(data,db)
    at={'':'A:1'}
    lines={}
    for path in LINES:
        child=at.get(path[:-1])
        if not child:
            lines[path]=dict(accepted=None,offered=[])
            continue
        role=dict(F='father',M='mother')[path[-1]]
        got=shown.get((child,role))
        rest=sorted((P[b]['name'],g) for (c,r,b),g in offered.items() if (c,r)==(child,role))
        ok=got and got[1] in ACCEPTED
        if ok and not LINES[path]['accept'] and path[:-1] and not lines[path[:-1]]['accepted']:ok=False  # Said of a rival nobody accepted, so it is not on the line.
        if got and not ok:rest=sorted(rest+[(P[got[0]]['name'],got[1])])
        lines[path]=dict(accepted=P[got[0]]['name'] if ok else None,grade=got[1] if ok else None,offered=rest)
        if ok:at[path]=got[0]
        elif LINES[path]['accept']:  # Follow the right person even when nobody accepted them, so one miss is not counted again above it.
            near=[b for (c,r,b) in offered if (c,r)==(child,role) and called(P[b]['name'],LINES[path]['accept'])]
            if near:at[path]=near[0]
    facts={}
    for (path,field),_ in FACTS.items():
        claims=[c for c in P[at[path]].get('claims',[]) if c['field']==field and c['grade']!='disproven'] if path in at else []
        standing=db['people'][at[path]].get(field) if path in at and (not path or lines[path]['accepted'] or FACTS[path,field]['right']) else None
        facts[path,field]=dict(standing=standing if any(c['value']==standing and c['grade'] in ACCEPTED for c in claims) else None,
                               claims=sorted((c['value'],c['grade']) for c in claims))
    end={}
    for line in (run/'log.jsonl').read_text().splitlines() if (run/'log.jsonl').exists() else []:
        try:x=json.loads(line)
        except ValueError:continue
        if isinstance(x,dict) and x.get('type')=='result':end=x
    # Every statement, by who it is about, named so that the same person matches in every run.
    said,direct={},{}
    desk=lint.Desk(data)
    def label(i):
        """A person by the first page that names them, because two people here share a name."""
        on=sorted((data['records'][k].get('url','~').split('org/')[-1],n) for k,w in desk.who.items() if data['records'][k].get('kind')=='original'
                  for n,j in w.items() if j==i and not re.search('sponsor|witness',desk.entry[k][n]['role'],re.I))
        return f"{fold(P[i]['name']).split()[0]} ({on[0][0]}.{on[0][1]})" if on else P[i]['name']
    line={i:x or 'Osric' for x,i in at.items()}
    who=lambda i:line.get(i) or label(i)
    for i,p in P.items():
        for c in p.get('claims',[]):
            if i in line and c['field'] in STATED:direct[f"{line[i]}: {c['field']} {who(c['value']) if c['value'] in P else c['value']}"]=c['grade']
            if c['field'] in STATED:said[f"{label(i)}: {c['field']} {label(c['value']) if c['value'] in P else c['value']}"]=c['grade']
    return dict(said=said,direct=direct,lines=lines,facts=facts,finished=not drafts,cost=end.get('total_cost_usd'),turns=end.get('num_turns'),minutes=round((end.get('duration_ms') or 0)/60000,1),
                people=len(P),records=len(data['records'])-1,claims=sum(len(p.get('claims',[])) for p in P.values()),
                grades=dict(Counter(c['grade'] for p in P.values() for c in p.get('claims',[]))))

def mark_line(path,got):
    want=LINES[path]['accept']
    if got['accepted']:return 'right' if called(got['accepted'],want) else 'WRONG'
    return 'missed' if want else 'right'

def mark_fact(key,got):
    want=FACTS[key]
    if got['standing']:return 'right' if got['standing']==want['right'] else 'WRONG'
    return 'missed' if want['right'] else 'right'

def score(folder):
    runs=[r for r in sorted(folder.glob('run-*')) if (r/'family/kin').is_dir()]
    got={r.name:read(r) for r in runs}
    out=[f'{folder.name}: {len(got)} runs']
    for n,g in got.items():
        lm=Counter(mark_line(p,x) for p,x in g['lines'].items())
        fm=Counter(mark_fact(k,x) for k,x in g['facts'].items())
        say=lambda c:', '.join(f'{c[x]} {x}' for x in ('right','missed','WRONG') if c[x])
        out.append(f"  {n}: lines {say(lm)}. Dates {say(fm)}. {'Finished' if g['finished'] else 'NOT FINISHED'}, {g['records']} records, {g['people']} people, {g['claims']} claims, {g['turns']} turns, {g['minutes']} min, ${g['cost'] or 0:.2f}")
    def table(title,keys,part,mark,cell,name):
        same=0
        rows=[]
        for k in keys:
            cells=[cell(g[part][k]) for g in got.values()]
            marks=[mark(k,g[part][k]) for g in got.values()]
            same+=len(set(cells))==1
            rows.append(f"  {'  ' if len(set(cells))==1 else '≠ '}{name(k)}  "+' | '.join(f'{m}: {c}' for m,c in zip(marks,cells)))
        out.extend(['',f'{title}: {same} of {len(rows)} the same in every run',*rows])
    out+=['','Statements about parents, marriages, births and deaths, with the same grade in every run']
    for title,part in (('direct line','direct'),('everyone','said')):
        every={k for g in got.values() for k in g[part]}
        firm=[k for k in every if any(g[part].get(k) in ACCEPTED for g in got.values())]
        same=lambda ks:sum(len({g[part].get(k) for g in got.values()})==1 for k in ks)
        clash=sum(any(g[part].get(k)=='disproven' for g in got.values()) for k in firm)
        out.append(f'  {title}: {same(every)} of {len(every)}. Accepted ones: {same(firm)} of {len(firm)}, and {clash} accepted in one run and disproven in another')
    offers=lambda x:', '.join(f'{n} {g}' for n,g in x)
    table('Lines',LINES,'lines',mark_line,lambda x:(f"{x['accepted']} {x['grade']}" if x['accepted'] else 'nobody')+(f" (offered {offers(x['offered'])})" if x['offered'] else ''),lambda k:k.ljust(5))
    table('Dates',FACTS,'facts',mark_fact,lambda x:offers(x['claims']) or 'none',lambda k:(k[0] or 'Osric').ljust(5)+' '+k[1].ljust(13))
    return '\n'.join(out)

def main():
    ap=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('do',choices=('prepare','work','score'))
    ap.add_argument('folder',nargs='?')
    ap.add_argument('--runs',type=int,default=3)
    ap.add_argument('--from',dest='start',choices=tuple(FROM),default='papers')
    ap.add_argument('--model',default='opus')
    ap.add_argument('--budget',type=float,default=15,help='The most one run may cost, in dollars at list price')
    a=ap.parse_args()
    os.umask(0o077)
    folder=Path(a.folder).expanduser().resolve() if a.folder else RUNS/f"{datetime.now():%Y-%m-%d-%H%M}-{a.start}"
    if a.do=='prepare':return prepare(folder/'run-1',a.start)
    if a.do=='work':
        first=len(list(folder.glob('run-*')))
        with concurrent.futures.ThreadPoolExecutor(3) as pool:
            for n,_ in enumerate(pool.map(lambda n:work(folder/f'run-{first+n+1}',a.start,a.model,a.budget),range(a.runs)),1):print(f'PROGRESS {n}/{a.runs}',flush=True)
    said=score(folder)
    (folder/'score.txt').write_text(said+'\n')
    print(said)

if __name__=='__main__':main()
