"""kin: the only way to change the family research. Each question is worked in its own draft and saved whole or not at all."""
import argparse, contextlib, fcntl, hashlib, json, os, re, shutil, sqlite3, stat, subprocess, sys
from datetime import date
from pathlib import Path
from kin_store import *
from kin_store import FOLDERS
import blind, letters, settings

ROOT=Path(__file__).resolve().parents[1]
ARCHIVE_NAME=re.compile(r'\d{4,9}(?:_\w+)*_\d{3,5}(?: \(\d+\))?\.(?:jpe?g|png|tiff?|jp2|pdf)$',re.I)  # Named by image group and number, as FamilySearch and most archives do.
PICTURES=('.jpg','.jpeg','.png','.tif','.tiff','.jp2','.heic','.webp')

def git(where,*args,check=True):
    env={k:v for k,v in os.environ.items() if not k.startswith('GIT_')}
    done=subprocess.run(['git','-c','user.name=kin','-c','user.email=kin@localhost','-c','commit.gpgsign=false','-c','core.hooksPath=/dev/null',
                         '-c','core.quotePath=false','-C',str(where),*args],capture_output=True,text=True,env=env)
    if check and done.returncode:raise Problem(f"git {args[0]} failed: {(done.stderr or done.stdout).strip()}")
    return done.stdout.strip() if check else done

def today():return date.today().isoformat()

def put(path,obj):
    """Replace a small file in one step."""
    part=path.with_name(path.name+'.part')
    part.write_text(json.dumps(obj))
    os.replace(part,path)

def fit(obj):
    bad=faults(obj,KINDS[folder(obj['id'])])
    if bad:raise Problem(obj['id']+' '+'. It '.join(bad))

class Kin:
    def __init__(self,home):
        self.home=Path(home)
        self.main,self.scans,self.drafts,self.out,self.inbox=(self.home/n for n in ('kin','scans','drafts','out','inbox'))

    # ---- the store and its drafts ----
    @contextlib.contextmanager
    def lock(self):
        """One writer at a time. Whatever the last one was stopped in the middle of is settled first."""
        self.home.mkdir(parents=True,exist_ok=True)
        with open(self.home/'.kin.lock','w') as f:
            fcntl.flock(f,fcntl.LOCK_EX)
            self.settled={}
            if (self.main/'.git').exists():self.recover()
            yield

    def ready(self):
        if not (self.main/'.git').exists():raise Problem('There is no family folder at '+str(self.home)+' yet. Start one with kin init')

    def recover(self):
        """A stopped write is undone, because it was never reported as saved. A stopped finish or drop is completed."""
        note=self.home/'.writing.json'
        if note.exists():
            w=json.loads(note.read_text())
            where=Path(w['where'])
            if where.exists():
                for lock in (self.main/'.git').rglob('index.lock'):lock.unlink()
                if git(where,'rev-parse','HEAD')==w['head']:
                    git(where,'reset','-q','--hard',w['head'])
                    git(where,'clean','-fdq')
                self.mark(where,w['name'])
            note.unlink()
            self.seal(True)
        for folder in sorted(self.drafts.glob('*')):
            if not re.fullmatch(r'Q\d{3}',folder.name):shutil.rmtree(folder,ignore_errors=True)  # Already saved or dropped, and renamed for removal.
            elif (folder/'saving.json').exists():self.complete(folder.name)
            elif (folder/'dropping.json').exists():self.release(folder.name)
            elif not (folder/'holder.json').exists():self.tidy(folder.name)  # A start that was stopped. Nothing had been entered.

    def mark(self,where,name):
        """Remember the version kin itself wrote, so a hand-made commit shows up too."""
        git(self.main,'update-ref','refs/kin/'+name,git(where,'rev-parse','HEAD'))

    def clean(self,where,name):
        """Only kin writes here, so anything it did not commit was changed by hand."""
        label='The store' if name=='main' else f'The {name} draft'
        dirty=git(where,'status','--porcelain')
        if dirty:raise Problem(f'{label} was edited by hand, outside kin:\n{dirty}\nCompare it with git -C {where} diff. Undo it there, then enter the change with a kin command.')
        if git(where,'rev-parse','HEAD')!=git(self.main,'rev-parse','refs/kin/'+name):
            raise Problem(f'{label} has a commit that kin did not make.\nCompare it with git -C {where} log -p refs/kin/{name}..HEAD. Go back with git -C {where} reset --hard refs/kin/{name}, then enter the change with a kin command.')

    @contextlib.contextmanager
    def writing(self,where,name,why):
        """One write, committed whole. If it stops half-way the next command puts things back."""
        self.clean(where,name)
        put(self.home/'.writing.json',dict(where=str(where),name=name,head=git(where,'rev-parse','HEAD')))
        if name=='main':self.seal(False)
        try:
            yield
            git(where,'add','-A')
            if git(where,'status','--porcelain'):git(where,'commit','-qm',why)
        except Exception:
            self.recover()
            raise
        self.mark(where,name)
        if name=='main':self.seal(True)
        (self.home/'.writing.json').unlink()

    def seal(self,on):
        for path in self.main.glob('*/*.json'):path.chmod(0o400 if on else 0o600)

    def held(self):
        """Question to who holds it."""
        return {f.parent.name:json.loads(f.read_text()) for f in sorted(self.drafts.glob('Q*/holder.json'))}

    def draft(self,q,look=False):
        """The draft of a question, brought up to date with everything saved since it began."""
        if question_id(q):raise Problem(f'{q} is not a question. '+question_id(q).capitalize())
        folder=self.drafts/q
        if not (folder/'holder.json').is_file():raise Problem(f'{q} is not open. Begin with kin start {q} --as NAME')
        where=folder/'store'
        self.clean(where,q)
        if not look and git(where,'merge-base','--is-ancestor','main','HEAD',check=False).returncode:
            self.clean(self.main,'main')
            with self.writing(where,q,f'{q} brought up to date'):git(where,'merge','-q','--no-edit','main')
        return Store(where)

    def changed(self,q):
        """What a draft has touched, by ID."""
        names=git(self.drafts/q/'store','diff','--name-only','main...HEAD').splitlines()
        return {Path(n).stem if n[0]!='p' else Path(n).stem.replace('-',':',1) for n in names}

    def claim_for(self,q,key):
        """One draft at a time may change a file."""
        for other,who in self.held().items():
            if other!=q and key in self.changed(other):raise Problem(f"{key} is being changed under {other} by {who['by']}. Wait for that draft to finish, or work on something else")

    def save(self,q,objs,why):
        store=Store(self.drafts/q/'store')
        for o in objs:
            self.claim_for(q,o['id'])
            fit(o)
        with self.writing(store.root,q,why):
            for o in objs:store.write(o)

    def save_main(self,obj,why):
        fit(obj)
        with self.writing(self.main,'main',why):Store(self.main).write(obj)

    def number(self,kind,used):
        """The next number. One given out is never given again, even if its draft was dropped."""
        path=self.home/'.numbers.json'
        given=json.loads(path.read_text()) if path.exists() else {}
        given[kind]=max([given.get(kind,0),*used])+1
        put(path,given)
        return given[kind]

    def stores(self):return [self.main]+[d/'store' for d in self.drafts.glob('Q*')]

    def new_id(self,letter):
        n=self.number(letter,[int(p.stem[1:]) for r in self.stores() for p in (r/FOLDERS[letter]).glob(letter+'*.json')])
        return f"{letter}{n:0{4 if letter=='S' else 3}d}"

    # ---- the end of a draft. Each can be stopped anywhere and run again. ----
    def complete(self,q):
        folder=self.drafts/q
        plan=json.loads((folder/'saving.json').read_text())
        for name,sha in plan['scans'].items():
            dest=self.scans/name
            if dest.exists():continue
            dest.parent.mkdir(parents=True,exist_ok=True)
            part=dest.with_name('.'+dest.name+'.part')
            part.unlink() if part.exists() else None
            shutil.copyfile(folder/'scans'/name,part)
            if digest(part)!=sha:raise Problem(f'{name} did not copy cleanly. Run the command again')
            part.chmod(0o400)
            os.replace(part,dest)
        for lock in (self.main/'.git').glob('index.lock'):lock.unlink()
        self.seal(False)
        git(self.main,'reset','-q','--hard',plan['tip'])  # The store was clean when this plan was written, under the same lock.
        self.mark(self.main,'main')
        self.seal(True)
        self.empty(plan['scans'])
        self.tidy(q)
        self.settled[q]='saved, '+plan['status']

    def release(self,q):
        folder=self.drafts/q
        plan=json.loads((folder/'dropping.json').read_text())
        if plan['work']:git(self.main,'update-ref',f"refs/dropped/{q}-{plan['head'][:8]}",plan['head'])
        keep=self.home/'dropped'/f"{q}-{plan['head'][:8]}"
        if any(p.is_file() for p in (folder/'scans').rglob('*')):
            keep.parent.mkdir(exist_ok=True)
            os.replace(folder/'scans',keep)
        self.tidy(q)
        self.settled[q]='dropped'

    def tidy(self,q):
        git(self.main,'worktree','remove','--force',str(self.drafts/q/'store'),check=False)
        shutil.rmtree(self.drafts/q/'store',ignore_errors=True)
        git(self.main,'worktree','prune')
        git(self.main,'branch','-D',q,check=False)
        git(self.main,'update-ref','-d','refs/kin/'+q)
        done=self.drafts/('.done-'+q)
        shutil.rmtree(done,ignore_errors=True)
        os.replace(self.drafts/q,done)
        shutil.rmtree(done,ignore_errors=True)

    # ---- the inbox: downloads nobody has filed yet ----
    def waiting(self):
        """Every download in the inbox. The source.txt beside them says where they came from."""
        return [p for p in sorted(self.inbox.rglob('*')) if p.is_file() and p.name!='source.txt' and not any(x.startswith('.') for x in p.relative_to(self.inbox).parts)]

    def empty(self,scans):
        """A download leaves the inbox once the same bytes are saved in the scans folder, and not before."""
        sizes={}
        for name,sha in scans.items():sizes.setdefault((self.scans/name).stat().st_size,{})[sha]=name
        for p in self.waiting():
            name=sizes.get(p.stat().st_size,{}).get(digest(p)) if p.stat().st_size in sizes else None
            if name and digest(self.scans/name)==scans[name]:p.unlink()

    def unfiled(self,data):
        """What is still waiting, in plain words: the inbox, and pictures left loose in the workspace."""
        out,files=[],self.waiting()
        filed={s['sha256']:i for i,r in data['records'].items() for s in r.get('scans',[])}
        sizes={(self.scans/s['name']).stat().st_size for r in data['records'].values() for s in r.get('scans',[])}
        have=lambda p:filed.get(digest(p)) if p.stat().st_size in sizes else None
        if files:
            folders=sorted({p.parent for p in files})
            out.append(f"The inbox holds {len(files)} unfiled download{'s'*(len(files)>1)}, {sum(p.stat().st_size for p in files)/1e6:,.0f} MB.")
            for f in folders:
                here=[p for p in files if p.parent==f]
                said=next((g/'source.txt' for g in (f,*f.parents) if g.is_relative_to(self.inbox) and (g/'source.txt').is_file() and (g/'source.txt').read_text().strip()),None)
                out.append(f"  {f.relative_to(self.home)}: {len(here)}"+('' if said else '. Nothing says where these came from. Add a source.txt with the archive, link and image numbers'))
            out+=[f'  {p.relative_to(self.home)} is already filed under {i}, so it can go' for p in files if (i:=have(p))]
        desk=self.home/'workspace'
        loose=[p for p in sorted(desk.rglob('*')) if p.is_file() and p.suffix.lower() in PICTURES and p.relative_to(desk).parts[0] not in ('share','Archive') and not have(p)]
        out+=[f'{p.relative_to(self.home)} is not filed. Move it to the inbox or file it' for p in loose]
        if settings.REST['downloads']:
            away=[p for p in sorted(Path(settings.REST['downloads']).expanduser().glob('*')) if p.is_file() and ARCHIVE_NAME.match(p.name) and not have(p)]
            out+=[f'{p.parent.name}/{p.name} looks like an archive image and is not filed. Move it to the inbox' for p in away]
        return out

    def main_records(self):
        """Records already saved. Anything newer can still be typed over."""
        return {p.stem for p in (self.main/'records').glob('*.json')}

    def scan_folders(self,q=None):
        return [self.scans]+([self.drafts/q/'scans'] if q else [])

    # ---- checks ----
    def verify(self,data,q=None):
        bad=references(data)
        if bad:raise Problem('\n'.join(bad))
        return build_graph(data)

    def views(self,data,db,notes):
        """The database, always. The tree, GEDCOM and reports unless kin.json turns them off."""
        self.out.mkdir(exist_ok=True)
        write_sqlite(data,db,self.out/'kin.db')
        if not settings.REST['reports']:return
        from exports import export
        paths={s['sha256']:self.scans/s['name'] for r in data['records'].values() for s in r.get('scans',[])}
        readings={s['sha256']:r['reading'] for r in data['records'].values() if 'reading' in r for s in r.get('scans',[])}
        pages=[dict(q['page'],id=k) for k,q in data['questions'].items() if 'page' in q]
        db['imported_leads']=[dict(person=k,**{a:b for a,b in n.items() if a!='label'}) for k,p in data['people'].items() for n in p.get('notes',[]) if n['label']=='imported lead']
        export(db,notes,historical(data),paths,readings,pages,self.home/'workspace/family.json',self.out)

    def database(self):
        self.ready()
        path,head=self.out/'kin.db',self.version()
        mark=self.out/'kin.db.version'
        if not path.exists() or not mark.exists() or mark.read_text()!=head:
            with self.lock():self.rebuild()
        con=sqlite3.connect(f'file:{path}?mode=ro',uri=True)
        con.row_factory=sqlite3.Row
        return con

    def version(self):
        """The saved research and the rules it was read with. A change to either makes the database again."""
        rules=hashlib.sha256((Path(__file__).with_name('kin_store.py')).read_bytes()+json.dumps([ROOTS,settings.REST]).encode()).hexdigest()
        return git(self.main,'rev-parse','HEAD')+' '+rules[:16]

    def rebuild(self):
        self.clean(self.main,'main')
        data=Store(self.main).load()
        db,notes=self.verify(data)
        (self.out/'kin.db.version').unlink() if (self.out/'kin.db.version').exists() else None
        self.views(data,db,notes)
        (self.out/'kin.db.version').write_text(self.version())
        return data,db,notes

def value(v):
    """Text, or @file for long text."""
    if v and v.startswith('@'):
        path=Path(v[1:]).expanduser()
        if not path.is_file():raise Problem('No such file: '+str(path))
        return path.read_text().strip()
    return v

def split(v):return [x.strip() for x in v.split(',') if x.strip()] if v else []

# ---- reading ----
def cmd_next(k,a):
    held=k.held()
    con=k.database()
    rows=con.execute("select * from question where status='open' and kind=? order by rank is null,rank,id",('family' if a.families else 'research',)).fetchall()
    for r in rows[:a.count]:
        who=held.get(r['id'])
        print(f"{r['id']}  {r['title']}"+(f"  [held by {who['by']} since {who['since']}]" if who else ''))
        print('      '+(r['next'] or ''))
        for x in con.execute("select r.* from request r join request_question on request=r.id where question=? and step!='withdrawn' order by r.id",(r['id'],)):
            print(f"      Already {'asked' if x['step']!='drafted' else 'drafted'}: {x['id']} to {x['recipient']}, {x['step']} {x['since']}")
    print(f"\n{len(rows)} open. Work the first one nobody holds: kin start {next((r['id'] for r in rows if r['id'] not in held),'Q…')} --as NAME")

def cite_text(t,R):
    r=R[t['record']]
    who=next((e['name'] for e in r.get('entries',[]) if e['n']==t.get('entry')),None)
    return t['record']+(f".{t['entry']} {who}" if who else '')+f" ({', '.join(x for x in (r['type'],said(r['date']) if 'date' in r else '',t.get('information'),t.get('evidence')) if x)})"

def cmd_show(k,a):
    k.ready()
    key,q=a.id,a.draft
    data=(k.draft(q,look=True) if q else Store(k.main)).load()
    R,P,Q=data['records'],data['people'],data['questions']
    name=lambda i:f"{P[i]['name']} ({i})" if i in P else i
    key=next((i for i,r in R.items() if key in r.get('alias',[])),key)  # Old source names still work.
    where=next((x for x in data.values() if key in x),None)
    if where is None:raise Problem(f'{key} does not exist')
    x=where[key]
    if key in data['requests']:print(letters.full(x,data,today()))
    elif key in P:
        print(f"{x['name']}  {key}"+('  Recent, private.' if x.get('recent') else '')+('  A name in a record, not a settled person.' if x.get('extracted') else ''))
        db,_=k.verify(data)
        shown=links(db,{i for i,p in P.items() if p.get('recent')})
        for role in ('father','mother'):
            if (key,role) in shown:print(f'  {role}: {name(shown[key,role][0])}, {shown[key,role][1]}')
            waiting=[f'{name(b)}, {g}' for (c,f,b),g in candidates(data,db).items() if (c,f)==(key,role)]
            if waiting:print(f'  {role}, proposed and not in the tree: '+'; '.join(waiting))
            elif (key,role) not in shown:print(f'  {role}: none known')
        children=[name(c)+', '+g for (c,_),(b,g) in shown.items() if b==key]
        if children:print('  children: '+'; '.join(children))
        graded={(c['field'],c['value']) for c in x.get('claims',[]) if c['grade']!='unreviewed'}
        for c in sorted(x.get('claims',[]),key=lambda c:(c['field'],-STRENGTH.get(c['grade'],0))):
            what=name(c['value']) if c['field'] in KIN+('identity',) else c.get('said',c['value'])
            print(f"\n  {c['id']}  {c['field']}: {what}{told(c)[len(c['field']+c['value'])+1:]}  [{c['grade']}{', imported as '+c['label'] if 'label' in c else ''}]")
            if c['grade']=='unreviewed' and (c['field'],c['value']) in graded:continue
            if not x.get('recent'):
                top,why=ceiling(c,R,key)
                if STRENGTH[c['grade']]<=STRENGTH[top] and top!='unreviewed':print(f'      evidence on file can carry: {top}'+(f', and no higher because {why}' if top!='proven' else ''))
                elif c['grade']!='disproven':print(f'      nothing on file can carry this yet: {why}' if top=='unreviewed' else f'      graded above the evidence on file, which can carry {top}: {why}')
            for label in ('reason','next','search','analysis','resolution'):
                if label in c:print(f'      {label}: {c[label]}')
            for t in c.get('cites',[]):print('      cites '+cite_text(t,R))
        for n in x.get('notes',[]):print(f"\n  Note, {n['label']}: {n['text']}"+(f" Next: {n['next']}" if 'next' in n else ''))
        about=[i for i,c in Q.items() if key in c.get('people',[])]
        for i in about:
            print(f"\n  {i} {Q[i]['title']} [{Q[i]['status']}]")
            for s in Q[i].get('searches',[]):print(f"      searched {s['date']}, {s['result']}: {s['scope']}")
        print('\n  Records: '+', '.join(x['records']))
    elif key in R:
        print(f"{key}  {x['title']}\n  stage: {stage(x)}, {MEANS[stage(x)]}")
        for f in ('type','date','country','place','archive','locator','url','call_number','accessed','kind','copy','language','informant','gap','version_of','transcription','translation','reading'):
            if f in x:print(f'  {f}: {x[f]}')
        for e in x.get('entries',[]):print(f"  {key}.{e['n']}  {e['name']}, {e['role']}"+(f" [near {name(e['near'])}]" if 'near' in e else ''))
        folders=k.scan_folders(q)
        for s in x.get('scans',[]):print('  scan: '+str(next((f/s['name'] for f in folders if (f/s['name']).exists()),s['name'])))
        for b in x.get('blind',[]):print(f"  read blind by {b['by']} on {b['date']}{dict(yes=', agrees',no=', DIFFERS',none=', not yet compared')[b.get('agrees','none')]}{'' if 'differs' not in b else ' on entry '+', '.join(map(str,b['differs'])) if b['differs'] else ' outside its entries'}: {b['text']}"+(f"\n    {b['note']}" if b.get('note') else ''))
        for c in x.get('corrections',[]):print(f"  {c['field']} corrected by {c['by']} on {c['date']}, {c['why']}. It said: {c['was']}")
        if x.get('incomplete'):print('  Incomplete. It '+'. It '.join(record_gaps(x) or ['needs a check'])+f'. Finish it with kin file QUESTION --record {key}')
        used=[c['id'] for p in P.values() for c in p.get('claims',[]) if any(t['record']==key for t in c.get('cites',[]))]
        if used:print('  cited by '+', '.join(used))
    else:
        print(f"{key}  {x['title']}  [{x['status']}]")
        if 'next' in x:print('  next: '+x['next'])
        for i in x.get('people',[]):print('  about '+name(i))
        f=x.get('family')
        if f:
            print('  parents: '+', '.join(name(i) for i in f['parents'])+f"\n  from {f['record']}")
            for i in f.get('children',[]):print('  child: '+name(i))
            for m in f.get('mentions',[]):print('  child not yet identified: '+m)
        for s in x.get('searches',[]):print(f"\n  {s['date']} {s['what']}\n      {s['scope']}\n      {s['result']}: {s['note']}"+(f"\n      tested: {s['tested']}" if 'tested' in s else '')+(f" [{', '.join(s['records'])}]" if 'records' in s else ''))
        for y in letters.about(key,data):print(f"\n  request {letters.short(y)}: {y['title']}")
        for n in x.get('notes',[]):print(f"\n  {n['text']}")

def cmd_find(k,a):
    """Look before filing or adding anyone."""
    con=k.database()
    words=[slug(w).replace('-','') for w in a.words]
    con.create_function('plain',1,lambda v:slug(v or '').replace('-',''))
    for table,cols in (('person','name'),('request',"title||' '||recipient"),('record',"title||' '||coalesce(names,'')||' '||coalesce(place,'')||' '||coalesce(date,'')"),('question','title')):
        rows=con.execute(f"select id,{'name' if table=='person' else 'title'} t{',birth b,death d' if table=='person' else ''} from {table} where "+' and '.join([f'plain({cols}) like ?']*len(words))+' order by id',[f'%{w}%' for w in words]).fetchall()
        for r in rows:print(f"{r['id']}  {r['t']}"+(f"  {r['b'] or '?'} – {r['d'] or '?'}" if table=='person' else ''))

ORDER=('family','proven','probable','possible','speculative','unreviewed')
def cmd_tree(k,a):
    con=k.database()
    floor=STRENGTH[a.min]
    for side in split(a.side) or settings.sides():
        rows=con.execute('select * from person where side=? and generation is not null order by generation,id',(side,)).fetchall()
        if not rows:continue
        count={g:sum(r['path_strength']==g for r in rows) for g in ORDER}
        print(f"Side {side}: {len(rows)} direct ancestors. "+', '.join(f"{n} {'known to the family' if g=='family' else g}" for g,n in count.items() if n))
        for r in rows:
            if STRENGTH[r['path_strength']]>=floor:print(f"  {r['generation']:>2}  {r['name']} ({r['id']})  {r['birth'] or '?'} – {r['death'] or '?'}  {r['path_strength']}")

def read_pages(k):
    """The research as the pages read it."""
    from family_view import start
    from pages import Family
    k.ready()
    data=Store(k.main).load()
    db,_=k.verify(data)
    child=start(db,k.home/'workspace/family.json')
    if not child:raise Problem('There is nobody to start from. Name them under sides in kin.json')
    return Family(data,db,child)

def cmd_page(k,a):
    """Draw pages to look at or send to someone. Each is one file in out/pages."""
    import pages,stories
    f=read_pages(k)
    told=k.home/'workspace/stories'
    if a.id and a.what in (None,'picture'):raise Problem('An ID goes with tree, line or story')
    if a.id and a.what in ('tree','line') and a.id not in f.people:raise Problem(f'{a.id} is not a person')
    view=dict(title='The family',colors=pages.colors(f))
    if a.what in (None,'picture'):view['picture']=pages.picture(f)
    if a.what in (None,'tree'):view['tree']=pages.tree(f,a.id)
    if a.what in (None,'line'):
        view['line']=[pages.line(f,a.id,next((t for t,i in settings.REST['lines'].items() if i==a.id),None))] if a.id else pages.all_lines(f)
        if view['line']==[None]:raise Problem(f'{a.id} is not on a line that leads to {f.start}')
    if a.what in (None,'story'):
        found=stories.find(f)
        if a.id:
            found=[s for s in found if s['id']==a.id]
            if not found:raise Problem(f'There is no story {a.id}. See kin story')
        view['stories']=[stories.page(f,s,told) for s in found]
    if a.what and not view['stories' if a.what=='story' else a.what]:raise Problem('Nothing in the research makes a '+a.what+' yet')
    view={x:v for x,v in view.items() if v or x=='colors'}
    if a.what=='tree':view['title']=f.name(a.id or f.root)
    if a.what in ('line','story') and a.id:view['title']=view['line' if a.what=='line' else 'stories'][0]['title']
    dest=k.out/'pages'/((a.what or 'all')+('-'+a.id.replace(':','') if a.id else '')+'.html')
    pages.write(view,dest)
    print(dest)
    if a.what!='picture':
        named=[i for i in f.order if i in f.people and f.living(i)]
        if named:print(f'It may name some of the {len(named)} living people in this tree. The picture alone names nobody.')
    if a.what in (None,'picture') and any(f.land.values()):
        print('Read as countries: '+', '.join(sorted({c for c in f.land.values() if c}))+'. If one is a town or a state, put it right under countries in kin.json')

def cmd_story(k,a):
    """List what the research holds, give a writer the facts for one, or check and save what they wrote."""
    import stories
    f=read_pages(k)
    folder=k.home/'workspace/stories'
    found=stories.find(f)
    if not a.id:
        for s in found:
            _,why=stories.written(f,s,folder)
            print(f"{s['id']}\n      {s['title']}. {s['why']}\n      {('Only a lead','Not proven','Supported')[s['l']]}. {why or 'Written'}")
        print(f'\n{len(found)} found.'+(' See the facts with kin story ID, and the page with kin page story ID' if found else ''))
        return
    s=next((s for s in found if s['id']==a.id),None)
    if not s:raise Problem(f'There is no story {a.id}. See kin story')
    if not a.text:
        print(json.dumps(stories.pack(f,s),ensure_ascii=False,indent=1))
        return
    if not a.agent or company(a.agent) not in COMPANIES.values():raise Problem('Say who wrote it: --as '+', '.join(COMPANIES))
    try:draft=json.loads(value(a.text))
    except ValueError as e:raise Problem(f'The story is not JSON: {e}')
    print(stories.save(f,s,draft,folder,a.agent))

def cmd_goal(k,a):
    from goal import places,report,score
    k.ready()
    data=Store(k.main).load()
    db,_=k.verify(data)
    if a.score:print(score([x for x in places(data,db) if a.side in (None,x['side'])]))
    else:print(report(data,db,k.held(),a.side))

def cmd_sql(k,a):
    con=k.database()
    if not a.query:
        for r in con.execute("select sql from sqlite_master where type='table'"):print(r['sql'])
        return
    try:rows=con.execute(a.query).fetchall()
    except sqlite3.Error as e:raise Problem(str(e))
    if rows:print('\t'.join(rows[0].keys()))
    for r in rows:print('\t'.join('' if v is None else str(v) for v in r))

def second_look(r):
    """What a sourced file waits for: a blind reading, a comparison to settle, or nothing more."""
    first=first_readers(r)
    by={b['sha256']:b for b in latest(r) if company(b['by']) not in first}
    got=[by.get(s['sha256']) for s in pages(r)]
    if not all(got):return 'check'
    return 'settle' if any(b.get('agrees')!='yes' and b.get('differs')!=[] for b in got) else None

def disputed(r):
    names={e['n']:e['name'] for e in r.get('entries',[])}
    out=sorted({n for b in latest(r) if b.get('agrees')=='no' for n in b.get('differs',[])})
    return 'entry '+', '.join(f"{n} {names.get(n,'')}".strip() for n in out) if out else 'not compared, or nobody said which entries'

STEPS=dict(read='Read these pages. Transcribe them with kin file QUESTION --record ID --transcription @reading.txt --entry …, or --nobody WHY when a page names nobody',
           source='Finish these citations with kin file QUESTION --record ID',
           check='Read these blind, as an agent from another company, with kin read ID --as NAME',
           settle='Two companies read these differently. Enlarge the disputed words, then record what is left with kin read ID --as NAME --agrees yes, or no with --differs',
           lower='These sit above what their evidence can carry. Do the step named, then judge again, or lower the grade',
           grade='Judge these. The evidence on file can carry a grade and nobody has given one',
           raise_='These sit below what their evidence can carry. Judge whether they have earned the next grade',
           cite='A page on file names this person and the statement cites nothing. See whether the page supports it, then grade it',
           extend='A page on file names a parent who is not in the tree. Add them with kin person, then the link, at the grade the page can carry',
           find='Find a copy. These people rest on something nobody has saved')
def missing_parents(p,records):
    """Parents that a page on file names for this person and nobody has added."""
    known={c['field'] for c in p.get('claims',[]) if c['grade']!='disproven'}
    out=[]
    for i,r in records.items():
        E=r.get('entries',[])
        for e in E:
            if e.get('near')!=p['id']:continue
            first,role=e['name'].split()[0].casefold(),e['role'].casefold()
            called=[first]+[w for w in ('groom','bride','child','deceased') if re.match(w+r'\b',role)]
            for x in E:
                m=re.match(r'(?:the |late |deceased )*(father|mother) of (.*)',x['role'].casefold())
                if m and not x.get('near') and m[1] not in known and any(re.search(rf'\b{re.escape(w)}\b',m[2]) for w in called):out.append((m[1],x['name'],f"{i}.{x['n']}"))
    return out
def cmd_queue(k,a):
    """Every file and claim by how far it has come, and the next step for each, most ancestors first."""
    k.ready()
    data=Store(k.main).load()
    R,P=data['records'],data['people']
    db,_=k.verify(data)
    recent={i for i,p in P.items() if p.get('recent')}
    best=paths(db,recent)
    above={}
    def climb(i):
        if i not in above:
            above[i]=set()
            above[i]={x for role in ('father','mother') if (b:=db['people'][i].get(role)) for x in {b}|climb(b)}
        return above[i]
    behind=lambda i:len(climb(i))+1 if i in best else 0
    at={i:stage(r) for i,r in R.items()}
    weight={i:0 for i in R}
    work={s:[] for s in STEPS}
    tops={}
    on={}
    for i,r in R.items():
        for e in r.get('entries',[]) if at[i] in ('sourced','checked') else []:
            if e.get('near'):on.setdefault(e['near'],[]).append(f"{i}.{e['n']}")
    for i,p in P.items():
        if p.get('recent'):continue
        if found:=missing_parents(p,{j:r for j,r in R.items() if at[j] in ('sourced','checked')}):
            work['extend'].append((min(behind(i),1),i,p['name'],'; '.join(f'{role} {name} in {where}' for role,name,where in found[:4])))
        judged={(c['field'],c['value']):c['grade'] for c in p.get('claims',[]) if c['grade']!='unreviewed'}
        settled={f for f,_ in judged}
        used={t['record'] for c in p.get('claims',[]) if c['grade']!='unreviewed' for t in c.get('cites',[])}
        unused=[x for x in on.get(i,[]) if x.split('.')[0] not in used]  # Pages that name them and have not been weighed yet.
        spent=[x for x in on.get(i,[]) if x not in unused]
        replaced={c.get('supersedes') for c in p.get('claims',[])}-{None}
        for c in p.get('claims',[]):
            top,why=ceiling(c,R,i)
            now=c['grade']
            if now=='unreviewed' and (c['field'],c['value']) in judged:continue
            tops[now,top]=tops.get((now,top),0)+1
            n=behind(i) if c['field'] in ('father','mother') else min(behind(i),1)
            for t in c.get('cites',[]):weight[t['record']]=max(weight[t['record']],n)
            line=(n,c['id'],f"{p['name']}, {c['field']} {P[c['value']]['name'] if c['value'] in P else c['value']}")
            if now=='unreviewed' and STRENGTH[top]>=STRENGTH['possible']:work['grade'].append(line+(f'up to {top}',))
            elif now=='unreviewed' and not c.get('cites') and unused and c['field']!='spouse':
                if c['field'] not in settled:work['cite'].append(line+('named in '+', '.join(unused[:4])+(f"; check {', '.join(spent[:3])} too, already cited for something else" if spent else ''),))
            elif now=='unreviewed' and n:work['find'].append(line+(why,)) if 'filed' not in why.split() else None
            elif now in ('possible','probable','proven') and STRENGTH[now]>STRENGTH[top]:work['lower'].append(line+(f'{now} now, up to {top}: {why}',))
            elif now!='disproven' and STRENGTH[now]<STRENGTH[top] and top!='proven' and not {c['id'],c['value']}&replaced:work['raise_'].append(line+(f'{now} now, up to {top}',))
    for i,r in R.items():
        step=dict(filed='read',read='source',sourced='check').get(at[i])
        if step=='check':step=second_look(r)
        if step=='check' and (not pages(r) or any(P[j].get('recent') for j in P if i in P[j]['records']) and not r.get('cleared')):continue  # Nothing to look at, or it names someone living.
        if step:work[step].append((weight[i],i,r['title'][:90],', '.join(record_gaps(r)) if step=='source' else disputed(r) if step=='settle' else ''))
    if not a.step:
        waiting=len(k.waiting())
        print('Files:  '+', '.join(f"{n} {s}" for s,n in [('waiting in the inbox',waiting)]+[(s,sum(x==s for x in at.values())) for s in STAGES] if n))
        for s in STAGES:print(f'  {s}: {MEANS[s]}')
        print('\nClaims about people who are not living, by grade now and the most the evidence on file can carry')
        cols=('unreviewed','speculative','possible','probable','proven')
        print('  '+'now'.ljust(13)+''.join(('nothing' if c=='unreviewed' else c).rjust(13) for c in cols))
        for g in GRADES:
            if any(x==g for x,_ in tops):print('  '+g.ljust(13)+''.join(str(tops.get((g,c),0) or '·').rjust(13) for c in cols))
        print()
    for step,why in STEPS.items():
        name=step.strip('_')
        if a.step and a.step!=name:continue
        rows=sorted(work[step],key=lambda x:(-x[0],x[1]))
        print(f"{name}: {len(rows)}"+(f", {sum(1 for x in rows if x[0])} of them on the direct line" if rows else ''))
        if rows:print('  '+why)
        for n,i,what,more in rows[:a.count]:print(f"  {i}  {what}"+(f'  [{n} ancestors rest on it]' if n>1 else '')+(f'  {more}' if more else ''))
    if not a.step:print('\nSee more of one step with kin queue read 30')

def cmd_check(k,a):
    k.ready()
    with k.lock():
        data,db,notes=k.rebuild()
        bad=verify_scans(data,[k.scans])
        if bad:raise Problem('\n'.join(bad))
    R,P=data['records'],data['people']
    recent={i for i,p in P.items() if p.get('recent')}
    grades=[g for _,g in links(db,recent).values()]
    waiting=[c for i,p in P.items() for c in p.get('claims',[]) if c['field'] in ('father','mother','identity') and c['grade'] in ('proven','probable') and unread(c,R,c['grade'],i)]
    print(f"{len(P)} people, {len(R)} records, {sum(len(p.get('claims',[])) for p in P.values())} claims, {len(data['questions'])} questions. Every ID resolves and every scan matches.")
    print('Parent links: '+', '.join(f"{grades.count(g)} {'known to the family' if g=='family' else g}" for g in ORDER if g in grades)+f'. {len(candidates(data,db))} more are proposed and stay out of the tree until accepted')
    print(f"{len(waiting)} accepted links still need a blind second reading. {sum(1 for r in R.values() if r.get('incomplete'))} records have an incomplete citation. {len(notes)} review flags.")
    for q,h in k.held().items():print(f"{q} is held by {h['by']} since {h['since']}")
    for line in k.unfiled(data):print(line)

def cmd_lint(k,a):
    """What the pages on file say that no claim has dealt with. The same points stop a finish."""
    import lint
    k.ready()
    if a.q:
        data,before=k.draft(a.q,look=True).load(),Store(k.main).load()
        who={i for i,p in data['people'].items() if p.get('claims')!=before['people'].get(i,{}).get('claims')}
    else:data,who=Store(k.main).load(),None
    found=lint.points(data,who)+lint.missing(data,who)
    for _,_,why in found:print('- '+why)
    print(f"{len(found)} loose end{'s'*(len(found)!=1)}")

# ---- writing ----
def cmd_ask(k,a):
    k.ready()
    with k.lock():
        k.clean(k.main,'main')
        store=Store(k.main)
        data=store.load()
        if any(q['title'].casefold()==a.title.casefold() for q in data['questions'].values()):raise Problem('That question already exists. Try kin find')
        q=dict(id=k.new_id('Q'),title=a.title,status='open',next=value(a.next))
        if a.people:q['people']=split(a.people)
        if a.parents:
            q['family']=dict(parents=split(a.parents),record=a.record)
            q.setdefault('people',split(a.parents))
        elif a.rank:q['rank']=a.rank
        data['questions'][q['id']]=q
        k.verify(data)
        k.save_main(q,f"{q['id']} asked: {a.title}")
    print(q['id'])

def cmd_requests(k,a):
    k.ready()
    if a.q and question_id(a.q):raise Problem(f'{a.q} is not a question')
    print(letters.report(Store(k.main).load(),today(),a.q,a.all))

def cmd_request(k,a):
    """Add a request, or say what has happened to one. It goes straight in, because replies do not wait for a question to be free."""
    k.ready()
    if company(a.agent) not in COMPANIES.values():raise Problem('Say who you are: --as '+', '.join(COMPANIES))
    old=not request_id(a.what)
    given=[f for f in ('to','asks','questions','cost','text') if getattr(a,f)]
    if old and given:raise Problem(f"{a.what} is already on file, so --{given[0]} cannot change. Withdraw it and add a new one if it was wrong")
    if old and not a.now:raise Problem(f'Say what has happened to {a.what}: --now '+' or '.join(s for s in letters.STEPS if s!='drafted'))
    if not old and a.now:raise Problem('Add the request first. Then use its number, such as kin request L012 --now '+a.now)
    if not old and not (a.to and a.asks and a.questions):raise Problem('A new request needs --to, --asks and --questions')
    event=dict(step=a.now or 'drafted',date=a.date or today(),by=a.agent,note=value(a.note))
    if a.again:event['again']=a.again
    if a.records:event['records']=split(a.records)
    if a.link:event['link']=a.link
    if a.again and event['step'] not in ('sent','waiting'):raise Problem('--again is for a request that is sent or waiting')
    if event['step']!='answered' and a.records:raise Problem('--records is for an answer. File what came back first')
    with k.lock():
        k.clean(k.main,'main')
        data=Store(k.main).load()
        if old:
            x=data['requests'].get(a.what)
            if not x:raise Problem(a.what+' does not exist')
            if day(event['date']):raise Problem('--date '+day(event['date']))
            why=letters.step_fault(x,event,today())
            if why:raise Problem(why)
            x['events'].append(event)
        else:
            if event['date']>today():raise Problem(f"{event['date']} has not come yet")
            if any(y['title'].casefold()==a.what.casefold() for y in data['requests'].values()):raise Problem('That request already exists. See kin requests --all')
            x=dict(title=a.what,to=a.to,asks=value(a.asks),questions=split(a.questions),events=[event])
            if a.cost:x['cost']=a.cost
            if a.text:
                path=Path(a.text.split('#')[0]).expanduser().resolve()
                if not path.is_file():raise Problem('No such file: '+str(path))
                if not path.is_relative_to(k.home):raise Problem(f'Keep the text of a request under {k.home}/workspace')
                x['text']=str(path.relative_to(k.home))+a.text[len(a.text.split('#')[0]):]
            fit(dict(x,id='L000'))  # Checked before a number is given out.
            bad=references(dict(data,requests={'L000':x}))
            if bad:raise Problem('\n'.join(bad))
            x=dict(id=k.new_id('L'),**x)
            data['requests'][x['id']]=x
        fit(x)
        k.verify(data)
        k.save_main(x,f"{x['id']} {event['step']}: {x['title']}")
        same=[y for y in data['requests'].values() if y['id']!=x['id'] and y['to'].casefold()==x['to'].casefold() and letters.now(y)['step'] in letters.PENDING]
    print(letters.short(x))
    if event['step']=='drafted':print('Nothing has been sent. It needs '+settings.possessive()+' yes first.')
    if not old and same:print('Also open with them: '+'; '.join(f"{y['id']} {y['title']}, {letters.now(y)['step']}" for y in same))
    if event['step']=='answered':print('Now put what it says to use on '+', '.join(x['questions'])+': file any record, log the search and set the next check.')

def cmd_start(k,a):
    k.ready()
    if question_id(a.q):raise Problem(f'{a.q} is not a question. '+question_id(a.q).capitalize())
    if company(a.agent) not in COMPANIES.values():raise Problem('Say who you are: --as '+', '.join(COMPANIES))
    with k.lock():
        k.clean(k.main,'main')
        Store(k.main).read(a.q)
        who=k.held().get(a.q)
        if who:
            if who['by']!=a.agent or not a.resume:raise Problem(f"{a.q} is held by {who['by']} since {who['since']}. If that is you and this session, add --resume")
        else:
            folder=k.drafts/a.q
            (folder/'scans').mkdir(parents=True)
            git(k.main,'worktree','add','-q','-b',a.q,str(folder/'store'))
            k.mark(folder/'store',a.q)
            put(folder/'holder.json',dict(by=a.agent,since=today()))  # Last, so a draft without one was never started.
    a.id,a.draft=a.q,a.q
    cmd_show(k,a)

def cmd_file(k,a):
    if a.clear and a.keep_back:raise Problem('Choose --clear or --keep-back')
    with k.lock():
        store=k.draft(a.q)
        data=store.load()
        if a.record:
            if a.record not in data['records']:raise Problem(a.record+' does not exist')
            r=data['records'][a.record]
        else:r=dict(id=k.new_id('S'))
        me=k.held()[a.q]['by']
        for f in RECORD_TEXT:
            v=value(getattr(a,f))
            if not v or r.get(f)==v:continue
            if f in r and a.record in k.main_records():
                if not a.correct:raise Problem(f'{a.record} already has a {f}: {r[f]}\nTo replace it, say why with --correct. The old text is kept')
                r.setdefault('corrections',[]).append(dict(field=f,was=r[f],why=a.correct,by=me,date=today()))
            r[f]=v
        for f in ('type','country','title'):
            if f not in r:raise Problem(f'A new record needs --{f}')
        saved={e['n'] for e in Store(k.main).load()['records'].get(r['id'],{}).get('entries',[])}
        for v in a.entry or []:
            name,_,rest=v.partition(';')
            role,near,page=(rest.split(';')+['',''])[:3]
            redo=re.match(r'(\d+)=',name)
            n=int(redo[1]) if redo else max((e['n'] for e in r.get('entries',[])),default=0)+1
            old=next((e for e in r.get('entries',[]) if e['n']==n),None)
            if redo and not old:raise Problem(f"{r['id']} has no entry {n} to put right")
            if redo and n in saved:raise Problem(f"{r['id']}.{n} is already saved, so it stays. Add the right entry beside it")
            e=dict(n=n,name=name[redo.end() if redo else 0:].strip(),role=role.strip())
            if near.strip():e['near']=near.strip()
            if page.strip():
                if not page.strip().isdigit():raise Problem(f'{page.strip()} is not a page number')
                e['page']=int(page)
            if old:r['entries'][r['entries'].index(old)]=e
            else:r.setdefault('entries',[]).append(e)
        known={s['sha256']:(i,s['name']) for i,x in data['records'].items() for s in x.get('scans',[])}
        for d,_ in k.held().items():
            for i,x in Store(k.drafts/d/'store').load()['records'].items():
                for s in x.get('scans',[]):known.setdefault(s['sha256'],(i,s['name']))
        if a.transcription or a.translation or a.entry or a.scans:
            if me not in r.get('read_by',[]):r.setdefault('read_by',[]).append(me)
        if r.get('nobody') and r.get('entries'):raise Problem(f"{r['id']} lists people, so --nobody does not fit")
        # Everything is checked before a scan is copied.
        fit(r)
        data['records'][r['id']]=r
        bad=references(data)
        if bad:raise Problem('\n'.join(bad))
        for src in (p if p.is_file() else k.inbox/p for p in map(Path,a.scans or [])):
            if not src.is_file() or not src.stat().st_size:raise Problem(f'{src} is missing or empty')
            h=digest(src)
            if h in known:raise Problem(f'{src.name} is already filed as {known[h][1]} under {known[h][0]}')
            page=len(r.get('scans',[]))+1
            s=dict(name=scan_name(r,page,src.suffix),sha256=h,was=src.name)
            dest=k.drafts/a.q/'scans'/s['name']
            dest.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(src,dest)
            if digest(dest)!=h:raise Problem(f'{src.name} did not copy cleanly')
            r.setdefault('scans',[]).append(s)
            known[h]=(r['id'],s['name'])
        if a.clear:
            r['cleared']=True
            for e in r.get('entries',[]):e['cleared']=True
        if a.keep_back:
            for x in [r]+r.get('entries',[]):x.pop('cleared',None)
        gaps=record_gaps(r)
        if gaps:r['incomplete']=True
        else:r.pop('incomplete',None)
        k.save(a.q,[r],f"{a.q} files {r['id']}")
    print(r['id'])
    for e in r.get('entries',[]):print(f"  {r['id']}.{e['n']}  {e['name']}, {e['role']}")
    for s in r.get('scans',[]):print('  '+s['name'])
    print(f"  Now {stage(r)}: {MEANS[stage(r)]}.")
    if gaps:print(('  Still to do: it ' if unread_yet(r) and set(gaps)<=set(READING_GAPS) else '  Before finish, it ')+'. It '.join(gaps))

def mark_historical(k,a,data):
    """Someone already on file who can be shown not to be living. The reason is kept with them."""
    if a.name or a.side or a.records or a.living or a.extracted or a.separate:raise Problem('--person changes someone already on file, so it takes only --historical and --clear')
    if a.person not in data['people']:raise Problem(a.person+' does not exist')
    p=data['people'][a.person]
    if p.get('living'):raise Problem(f"{a.person} {p['name']} is marked as living, so stays private")
    why=(value(a.historical) or '').strip()
    if p.get('recent'):
        if not why:raise Problem(f"{a.person} {p['name']} is kept private. Say why they are not living with --historical")
        p.pop('recent')
        p['basis']=why
    elif why:raise Problem(f"{a.person} {p['name']} is already historical"+(f": {p['basis']}" if 'basis' in p else ''))
    elif not a.clear:raise Problem('Say what to change: --historical WHY, --clear, or both')
    if a.clear:p['cleared']=True
    k.verify(data)
    k.save(a.q,[p],f"{a.q} marks {a.person} historical"+(' and cleared' if a.clear else ''))
    print(f"{a.person}  {p['name']}, historical"+(', may be exported' if p.get('cleared') else ''))

def cmd_person(k,a):
    with k.lock():
        store=k.draft(a.q)
        data=store.load()
        if a.person:return mark_historical(k,a,data)
        if not (a.name and a.side and a.records):raise Problem('A new person needs a name, --side and --records. To mark someone on file as historical, use --person A:41 --historical WHY')
        records=split(a.records)
        others=[f"{i} {p['name']}" for i,p in data['people'].items() if slug(p['name'])==slug(a.name)]
        if others and not a.separate:raise Problem(f"Already here: {', '.join(others)}. Use that profile, or add --separate to keep this one apart until they are shown to be the same person")
        used=[int(m[1]) for r in k.stores() for p in (r/'people').glob(a.side+'-N*.json') if (m:=re.fullmatch(r'[A-Z]-N(\d+)',p.stem))]
        p=dict(id=f'{a.side}:N{k.number(a.side,used)}',name=a.name,records=records,added=True)
        if a.living or not a.historical:p['recent']=True
        if a.living:p['living']=True
        if a.historical:p['basis']=a.historical
        if a.extracted:p['extracted']=True
        if a.clear:p['cleared']=True
        k.save(a.q,[p],f"{a.q} adds {p['id']}")
    print(p['id'])

def told(c):
    """A claim in a few words, with its date and place when it has its own."""
    return f"{c['field']} {c['value']}"+(f", {said(c['when'])}" if 'when' in c else '')+(f", {c['where']}" if 'where' in c else '')

def citation(v,a):
    m=re.fullmatch(r'(S\d{4})(?:\.(\d+))?:(primary|secondary|unknown):(direct|indirect|negative)',v)
    if not m:raise Problem(f'{v} should look like S9042.3:primary:direct')
    t=dict(record=m[1],information=m[3],evidence=m[4])
    if m[2]:t['entry']=int(m[2])
    if m[4]=='negative':
        for f in ('expected','coverage'):
            if getattr(a,f):t[f]=value(getattr(a,f))
    return t

def cmd_claim(k,a):
    with k.lock():
        store=k.draft(a.q)
        data=store.load()
        if a.person not in data['people']:raise Problem(a.person+' does not exist')
        p=data['people'][a.person]
        claims=p.setdefault('claims',[])
        same=[c for c in claims if (c['field'],c['value'],c.get('when'),c.get('where'))==(a.field,a.value,a.when,a.where) and c['grade']!='unreviewed']
        if a.revise:
            c=next((c for c in claims if c['id']==a.revise),None)
            if not c:raise Problem(f'{a.person} has no claim {a.revise}')
            if c['grade']=='unreviewed':raise Problem(f'{a.revise} is an imported statement and stays as it was. Leave out --revise to add a graded claim beside it')
            if (c['field'],c['value'],c.get('when'),c.get('where'))!=(a.field,a.value,a.when or c.get('when'),a.where or c.get('where')):raise Problem(f"{a.revise} says {told(c)}. Add a new claim for a different answer")
        else:
            if same:raise Problem(f"{same[0]['id']} already says that. Change it with --revise {same[0]['id']}")
            numbers=[int(m[1]) for c in claims if (m:=re.search(r'/c(\d+)$',c['id']))]
            c=dict(id=f'{a.person}/c{max(numbers,default=0)+1}',field=a.field,value=a.value,**{f:getattr(a,f) for f in ('when','where') if getattr(a,f)})
            fit(dict(p,claims=[dict(c,grade=a.grade)]))
            claims.append(c)
        me=k.held()[a.q]['by']
        c.update(grade=a.grade,by=c.get('by',[])+[me]*(me not in c.get('by',[])))
        for f in ('reason','next','search','analysis','resolution','supersedes','event_record'):
            v=value(getattr(a,f))
            if v:c[f]=v
        if a.addresses:c['addresses']=split(a.addresses)
        if a.cite:c['cites']=[citation(v,a) for v in a.cite]
        c.pop('cleared',None)
        if a.clear:c['cleared']=True
        bad=references(data)
        if bad:raise Problem('\n'.join(bad))
        missing=claim_gaps(c,data['records'])
        # A citation can be finished and a scan read later in the draft. Anything else is wrong now.
        firm=[m for m in missing if 'incomplete' not in m and 'another company' not in m and 'compared and agree' not in m]
        if firm:raise Problem(c['id']+' '+'. It '.join(firm))
        k.verify(data)
        k.save(a.q,[p],f"{a.q} {c['id']} {a.field} {a.grade}")
    print(f"{c['id']}  {told(c)}, {a.grade}")
    for m in missing:print('  Before finish: it '+m)

def cmd_note(k,a):
    with k.lock():
        data=k.draft(a.q).load()
        if a.person not in data['people']:raise Problem(a.person+' does not exist')
        p=data['people'][a.person]
        n=dict(label=a.label,text=value(a.text))
        if a.records:n['records']=split(a.records)
        for f in ('place','next'):
            if getattr(a,f):n[f]=getattr(a,f)
        if a.label=='lead' and not ('place' in n and 'next' in n and 'records' in n):raise Problem('A lead needs --place, --next and --records')
        if 'records' not in n:raise Problem('A note needs --records')
        p.setdefault('notes',[]).append(n)
        fit(p)
        k.verify(data)
        k.save(a.q,[p],f'{a.q} notes {a.person}')

def cmd_family(k,a):
    with k.lock():
        data=k.draft(a.q).load()
        q=data['questions'][a.q]
        if 'family' not in q:raise Problem(f'{a.q} is not a family question. Make one with kin ask --parents')
        f=q['family']
        for i in a.child or []:f.setdefault('children',[]).append(i)
        for i in a.unsure or []:
            if i not in f.get('children',[]):raise Problem(f'{i} is not listed as a child in {a.q}')
            f['children'].remove(i)
            f.setdefault('mentions',[]).append(f"{data['people'][i]['name']} ({i}). The parent links are not accepted.")
        for m in a.mention or []:f.setdefault('mentions',[]).append(m)
        for m in a.identified or []:
            if m not in f.get('mentions',[]):raise Problem('No such mention: '+m)
            f['mentions'].remove(m)
        for x in ('children','mentions'):
            if not f.get(x,True):del f[x]
        k.verify(data)
        k.save(a.q,[q],f'{a.q} family')

def cmd_search(k,a):
    with k.lock():
        data=k.draft(a.q).load()
        q=data['questions'][a.q]
        s=dict(date=today(),what=a.what,scope=value(a.scope),result=a.result,note=value(a.note),by=k.held()[a.q]['by'])
        if a.tested:s['tested']=value(a.tested)
        if a.records:s['records']=split(a.records)
        if a.result=='found' and not a.records:raise Problem('A find needs --records. File what you found first')
        q.setdefault('searches',[]).append(s)
        k.verify(data)
        k.save(a.q,[q],f'{a.q} search')
    if a.result=='partly_read' and not a.records and not a.tested:print('Would this search have found them? Run it the same way for someone known to be in the collection, and log that with --tested.')
    if a.result=='partly_read':print('If any page here looked useful, capture it in the inbox now, with its link in source.txt. A screenshot will do if you cannot download it.')

def cmd_read(k,a):
    """A blind second reading. Shows a plain copy of the scan and nothing anyone has said about it, in words, in its name or inside the file."""
    k.ready()
    if company(a.agent) not in COMPANIES.values():raise Problem('Say who you are: --as '+', '.join(COMPANIES))
    if record_id(a.record):raise Problem(f'{a.record} is not a record')
    with k.lock():
        q=next((q for q in k.held() if a.record in k.changed(q)),None)
        if q:store=k.draft(q)
        else:
            k.clean(k.main,'main')
            store=Store(k.main)
        r=store.read(a.record)
        scans=pages(r)
        if not scans:raise Problem(a.record+' has no scan to read')
        if not 1<=a.page<=len(scans):raise Problem(f'{a.record} has {len(scans)} pages')
        s=scans[a.page-1]
        if company(a.agent) in first_readers(r):print('Your company already read this record when it was filed, so this will not count as the second reading.')
        if a.agrees:
            mine=[b for b in r.get('blind',[]) if b['by']==a.agent and b['sha256']==s['sha256']]
            if not mine:raise Problem(f'{a.agent} has not read page {a.page} of {a.record} yet. Read it blind first')
            if a.agrees=='no' and not a.note:raise Problem('Say what differs: --note')
            known={e['n'] for e in r.get('entries',[])}
            if a.differs and a.agrees!='no':raise Problem('--differs goes with --agrees no')
            differs=None if not a.differs else [] if a.differs=='none' else sorted({int(x) for x in a.differs.split(',')}) if re.fullmatch(r'\d+(,\d+)*',a.differs) else [0]
            if differs and set(differs)-known:raise Problem(f'--differs takes entry numbers from {a.record}, such as 2,5, or none if only something outside its entries differs')
            if a.agrees=='yes' and mine[-1].get('agrees')=='no' and not a.note:raise Problem('Say how the difference was settled: --note')
            mine[-1]['agrees']=a.agrees
            mine[-1].pop('differs',None)
            if differs is not None:mine[-1]['differs']=differs
            if a.note:mine[-1]['note']=value(a.note)
        elif not a.text:
            leaf=tuple(int(x) for x in (a.leaf.split('-')*2)[:2]) if re.fullmatch(r'\d+(-\d+)?',a.leaf or '') else (0,0)
            try:copies=blind.copy(next(f/s['name'] for f in k.scan_folders(q) if (f/s['name']).exists()),s['sha256'],leaf)
            except blind.TooMany as e:raise Problem(f'This PDF has {e} pages. Ask whoever wants it read which of them to read, up to 60 at a time: --leaf 12, or --leaf 12-14')
            except ValueError as e:raise Problem(f'Page {a.page} of {a.record} cannot be copied without its details ({e}). Save a plain screenshot of it, file that with the record, and have that read')
            print('\n'.join(map(str,copies)))
            print(f"Page {a.page} of {len(scans)}. This copy leaves out the file's name, its details and where it came from, because they can give the answer away.\nRead only this copy. Do not open the record, its scan, the claims or the notes. Copy every name, date, age, relationship and place as written, and mark what you cannot read."+(f"\nSubmitting any page shows the earlier reading of all {len(scans)}. Read every page you mean to read before you submit the first." if len(scans)>1 else '')+f"\nThen: kin read {a.record} --page {a.page} --as {a.agent} --text @reading.txt")
            return
        else:r.setdefault('blind',[]).append(dict(by=a.agent,date=today(),sha256=s['sha256'],text=value(a.text)))
        blind.clear(s['sha256'])
        why=f'{a.record} '+(f"readings compared by {a.agent}: {'agree' if a.agrees=='yes' else 'differ'}" if a.agrees else f'read blind by {a.agent}')
        if q:k.save(q,[r],why)
        else:k.save_main(r,why)
    if a.agrees:print('Saved.')
    else:print('Saved. The earlier reading, to compare:\n'+(r.get('transcription') or r.get('reading') or 'none on file')+f"\nDo they give the same names, dates, relationships and places? Then: kin read {a.record} --page {a.page} --as {a.agent} --agrees yes, or --agrees no --note \"what differs\" --differs with the numbers of the entries whose name, age, place or relationship differs, or none"+''.join(f"\n  {e['n']}  {e['name']}, {e['role']}" for e in r.get('entries',[])))

def cmd_finish(k,a):
    with k.lock():
        if a.q in k.settled:
            k.rebuild()
            print(f'An earlier finish of {a.q} had been interrupted. It is now {k.settled[a.q]}.')
            return
        k.clean(k.main,'main')
        store=k.draft(a.q)
        folder=k.drafts/a.q
        q=store.read(a.q)
        q['status']=a.status
        if a.next:q['next']=value(a.next)
        if a.status=='settled':q.pop('next',None)
        elif not a.next:raise Problem('Say what to do next: --next')
        if a.scope and 'family' in q:q['family']['scope']=value(a.scope)
        data,before=store.load(),Store(k.main).load()
        fit(q)
        data['questions'][a.q]=q
        bad=references(data) or strict(data,before)
        if not bad:
            import lint
            touched={i for i,p in data['people'].items() if p.get('claims')!=before['people'].get(i,{}).get('claims')}
            bad=[w for _,_,w in lint.points(data,touched)]
            if not a.leave_gaps:bad+=[w+', or leave it with --leave-gaps' for _,_,w in lint.missing(data,touched)]
            if a.status=='settled':bad+=[w+'. Finish as open or parked' for w in lint.unsettled(lint.Desk(data),touched)]
        if bad:raise Problem('Nothing was saved. Fix these first:\n'+'\n'.join('  '+b for b in bad))
        k.verify(data)
        scans={s['name']:s['sha256'] for i,r in data['records'].items() if r!=before['records'].get(i) for s in r.get('scans',[])}
        for name,sha in scans.items():
            path=next((f/name for f in (folder/'scans',k.scans) if (f/name).is_file()),None)
            if not path or digest(path)!=sha:raise Problem(f'Nothing was saved. {name} is missing or has changed')
            if (k.scans/name).exists() and digest(k.scans/name)!=sha:raise Problem(f'Nothing was saved. A different file is already called {name}')
        k.save(a.q,[q],f'{a.q} {a.status}')
        changes=git(store.root,'diff','--name-only','main','HEAD').splitlines()
        tip=git(store.root,'commit-tree','HEAD^{tree}','-p','main','-m',f"{a.q} {q['title']}\n\n{k.held()[a.q]['by']}: {len(changes)} files, now {a.status}.")
        put(folder/'saving.json',dict(tip=tip,status=a.status,scans=scans))  # From here it is saved, even if this stops.
        k.complete(a.q)
        k.rebuild()
    print(f'{a.q} saved, {a.status}.')

def cmd_drop(k,a):
    with k.lock():
        if a.q in k.settled:
            print(f'{a.q} is {k.settled[a.q]}.')
            return
        store=k.draft(a.q)
        who=k.held()[a.q]['by']
        if who!=a.agent and not a.anyway:raise Problem(f'{a.q} belongs to {who}. Add --anyway only if they have stopped')
        head=git(store.root,'rev-parse','HEAD')
        work=bool(k.changed(a.q))
        put(k.drafts/a.q/'dropping.json',dict(head=head,work=work))
        k.release(a.q)
    print(f'{a.q} is free. '+(f'Its unsaved work is kept: git -C {k.main} show refs/dropped/{a.q}-{head[:8]}, with any scans in {k.home/"dropped"}.' if work else 'Nothing had been entered.'))

def cmd_init(k,a):
    """A new family folder with the first person in it, or an invented family."""
    if (k.main/'.git').exists():raise Problem(f'{k.home} already holds a family')
    if k.home.exists() and any(p.name!='.DS_Store' for p in k.home.iterdir()):raise Problem(f'{k.home} is not empty')
    if bool(a.name)==a.sample:raise Problem('Give the name of the person the tree starts from, or --sample')
    if a.sample:
        if a.partner:raise Problem('--sample brings its own people')
        from sample import data,scans as pages_drawn
        start,objs=dict(sides=['A:1','B:1'],child='Pip Quillfeather',lines={'The Quillfeather line':'A:6','The Skogfinch line':'A:8','The Foglioverde line':'B:4','The Bramblecote line':'B:6'}),data()
        scans=pages_drawn()
    else:
        start,scans=dict(sides=['A:1']+['B:1']*bool(a.partner)),{}
        objs=[dict(id='S0001',title='What the family knows',type='account',country=a.country,incomplete=True)]
        objs+=[dict(id=i,name=n,recent=True,living=True,records=['S0001']) for i,n in (('A:1',a.name),('B:1',a.partner)) if n]
    for o in objs:fit(o)
    k.home.mkdir(parents=True,exist_ok=True)
    with k.lock():
        (k.home/settings.NAME).write_text(json.dumps(start,ensure_ascii=False,indent=1)+'\n')
        shutil.copyfile(ROOT/'docs/agent-rules.md',k.home/'AGENTS.md')
        (k.home/'CLAUDE.md').write_text('@AGENTS.md\n')
        for folder in (k.main,k.scans,k.drafts,k.inbox,k.home/'workspace'):folder.mkdir()
        for name,src in scans.items():
            (k.scans/name).parent.mkdir(exist_ok=True)
            shutil.copyfile(src,k.scans/name)
        for o in objs:Store(k.main).write(o)
        git(k.main,'init','-q','-b','main')
        git(k.main,'add','-A')
        git(k.main,'commit','-qm','Start')
        k.mark(k.main,'main')
        k.seal(True)
    settings.load(k.home)
    with k.lock():k.rebuild()
    print(f"{k.home} is ready. See kin tree and kin next, or open {k.out/'tree.html'}" if a.sample else f'{k.home} is ready. Ask a first question with kin ask, then work it with kin start')

def cmd_export(k,a):
    """The cleared, historical part only. Nothing private is named in it."""
    k.ready()
    from privacy import private_names,safe
    dest=(Path(a.to).expanduser() if a.to else k.home/settings.REST['export']).resolve()
    if dest.is_relative_to(ROOT):raise Problem('Keep family data out of the code folder. Give another place with --to')
    with k.lock():
        data,_,_=k.rebuild()
    out=cleared(data)
    named=[i for part in out.values() for i,x in part.items() if not safe(json.dumps(x,ensure_ascii=False),private_names(data))]
    if named:raise Problem('Nothing was written. These name someone private: '+', '.join(named))
    dest.parent.mkdir(parents=True,exist_ok=True)
    dest.write_text(json.dumps(out,ensure_ascii=False,indent=1,sort_keys=True)+'\n')
    print(', '.join(f'{len(v)} {n}' for n,v in out.items())+f' written to {dest}')

RECORD_TEXT=('type','date','country','title','place','names','archive','locator','url','call_number','accessed','kind','copy','language',
             'transcription','translation','informant','gap','version_of','nobody')

HOME=os.environ.get('KIN_HOME') or Path.home()/'kin-family'

def parser():
    ap=argparse.ArgumentParser(prog='kin',description=__doc__,epilog='Long text can come from a file: --transcription @reading.txt')
    ap.add_argument('--home',metavar='FOLDER',default=HOME,help='The family folder. KIN_HOME sets it too. Otherwise ~/kin-family')
    sub=ap.add_subparsers(dest='command',required=True,metavar='COMMAND')
    def add(name,run,why):
        p=sub.add_parser(name,help=why,description=why)
        p.set_defaults(run=run)
        return p
    p=add('next',cmd_next,'What to work on, most important first')
    p.add_argument('count',nargs='?',type=int,default=5)
    p.add_argument('--families',action='store_true',help='Families whose children are not all found')
    p=add('queue',cmd_queue,'How far every file and claim has come, and what would move each one up')
    p.add_argument('step',nargs='?',choices=[s.strip('_') for s in STEPS])
    p.add_argument('count',nargs='?',type=int,default=5)
    p=add('show',cmd_show,'Everything known about a person, record or question')
    p.add_argument('id')
    p.add_argument('--draft',metavar='Q012',help='As it stands in an open draft')
    p=add('find',cmd_find,'Search names, places and titles. Accents do not matter')
    p.add_argument('words',nargs='+')
    p=add('tree',cmd_tree,'Direct ancestors, each only as strong as the weakest link below it')
    p.add_argument('--min',choices=ORDER,default='unreviewed')
    p.add_argument('--side')
    p=add('page',cmd_page,'Draw the picture of where everyone came from, the tree, a line or the stories, to look at or to send')
    p.add_argument('what',nargs='?',choices=('picture','tree','line','story'),help='Leave it out for one page with everything')
    p.add_argument('id',nargs='?',help='Who the tree starts from, anyone on the line, or a story from kin story')
    p=add('story',cmd_story,'Stories the research holds, such as two siblings who married two siblings')
    p.add_argument('id',nargs='?',help='Give the facts a writer may use')
    p.add_argument('--text',metavar='@story.json',help='What they wrote. It is saved only if every name, place, date and number is in the facts it cites')
    p.add_argument('--as',dest='agent',help='Who wrote it')
    p=add('goal',cmd_goal,'The 32 great-great-grandparents: what each one rests on, and the next step')
    p.add_argument('--side',choices=settings.sides())
    p.add_argument('--score',action='store_true',help='Only the count')
    p=add('sql',cmd_sql,'Ask the database anything. Read only. No query lists the tables')
    p.add_argument('query',nargs='?')
    add('check',cmd_check,'Verify every file, link and scan, and rebuild the views')
    p=add('lint',cmd_lint,'What the pages say that no claim has dealt with. Finish refuses while the people you changed have any')
    p.add_argument('q',nargs='?',metavar='Q012',help='An open draft. Otherwise everything saved')
    p=add('ask',cmd_ask,'Add a question')
    p.add_argument('title')
    p.add_argument('--next',required=True)
    p.add_argument('--people',help='A:41,A:45')
    p.add_argument('--rank',type=int)
    p.add_argument('--parents',help='Track the children of this couple')
    p.add_argument('--record',help='The record that names the family')
    p=add('requests',cmd_requests,'Requests to archives and others: drafted, sent or waiting, and what each would help')
    p.add_argument('q',nargs='?',metavar='Q012')
    p.add_argument('--all',action='store_true',help='The answered and withdrawn ones too')
    p=add('request',cmd_request,'Add a request to an archive, clerk or library, or say what has happened to one. Nothing is sent')
    p.add_argument('what',metavar='TITLE or L012')
    p.add_argument('--as',dest='agent',required=True,help=', '.join(COMPANIES))
    p.add_argument('--note',required=True,help='What has happened, in a sentence')
    p.add_argument('--to',help='Who is asked')
    p.add_argument('--asks',help='The exact record or lookup wanted')
    p.add_argument('--questions',metavar='Q004,Q023',help='The questions an answer would help')
    p.add_argument('--cost',help='What they charge, and when that was seen')
    p.add_argument('--text',metavar='PATH',help='The drafted letter, in the workspace folder')
    p.add_argument('--now',choices=[s for s in letters.STEPS if s!='drafted'],help='waiting means they wrote back without an answer yet')
    p.add_argument('--date',help='The day it happened, if not today')
    p.add_argument('--again',metavar='DATE',help='When to look again')
    p.add_argument('--records',help='What came back, once it is filed')
    p.add_argument('--link',help='The message or web page')
    p=add('start',cmd_start,'Check out a question. Nobody else can hold it until you finish')
    p.add_argument('q',metavar='Q012')
    p.add_argument('--as',dest='agent',required=True,help=', '.join(COMPANIES)+'. Add a word to tell sessions apart, such as claude-two')
    p.add_argument('--resume',action='store_true',help='Carry on with a draft you already hold')
    p=add('file',cmd_file,'File a record with its scans, or complete one with --record')
    p.add_argument('q',metavar='Q012')
    p.add_argument('scans',nargs='*',help='Paths, or names inside the inbox. A download leaves the inbox when the question is finished')
    p.add_argument('--record',metavar='S9042')
    p.add_argument('--entry',action='append',metavar='"NAME; ROLE; A:41; 2"',help='Each person the record names. The profile they appear beside and the page are optional. Until you finish, start with 3= to put entry 3 right')
    p.add_argument('--correct',metavar='WHY',help='Replace text already on file. The old text is kept')
    for f in RECORD_TEXT:
        p.add_argument('--'+f.replace('_','-'),**({'choices':dict(type=TYPES,kind=('original','derivative','authored'),copy=COPIES)[f]} if f in ('type','kind','copy') else {}))
    p.add_argument('--keep-back',action='store_true',help='Undo --clear, so the record stays here and out of the export')
    p=add('person',cmd_person,'Add a person, or mark one on file as historical with --person')
    p.add_argument('q',metavar='Q012')
    p.add_argument('name',nargs='?')
    p.add_argument('--person',metavar='A:41',help='Someone already on file, to mark as historical with --historical WHY and perhaps --clear')
    p.add_argument('--side',choices=settings.sides())
    p.add_argument('--records')
    p.add_argument('--historical',metavar='WHY',help='Why this person is not living, such as "Buried 1851"')
    p.add_argument('--living',action='store_true')
    p.add_argument('--extracted',action='store_true',help='Only a name in a record, not yet identified')
    p.add_argument('--separate',action='store_true',help='A namesake exists and stays apart')
    p=add('claim',cmd_claim,'Say one thing about a person, with its grade and citations')
    p.add_argument('q',metavar='Q012')
    p.add_argument('person')
    p.add_argument('field',choices=FIELDS)
    p.add_argument('value')
    p.add_argument('--grade',required=True,choices=[g for g in GRADES if g!='unreviewed'])
    p.add_argument('--cite',action='append',metavar='S9042.3:primary:direct')
    p.add_argument('--when',metavar='1851-03-30',help='The date of a residence or an event. Both need one')
    p.add_argument('--where',metavar='PLACE',help='Where an event happened')
    p.add_argument('--revise',metavar='A:41/c2')
    for f in ('reason','next','search','analysis','resolution','supersedes','addresses','event-record','expected','coverage'):p.add_argument('--'+f)
    for x in ('file','person','claim'):sub.choices[x].add_argument('--clear',action='store_true',help='Historical, and may be exported')
    p=add('note',cmd_note,'Add a note or a lead to a person')
    p.add_argument('q',metavar='Q012')
    p.add_argument('person')
    p.add_argument('text')
    p.add_argument('--label',choices=('note','lead','summary'),default='note')
    p.add_argument('--records')
    p.add_argument('--place')
    p.add_argument('--next')
    p=add('family',cmd_family,'Record the children a family question has found')
    p.add_argument('q',metavar='Q012')
    p.add_argument('--child',action='append',metavar='A:41')
    p.add_argument('--unsure',action='append',metavar='A:41',help='Move a listed child back to the mentions, because a parent link is no longer accepted')
    p.add_argument('--mention',action='append',metavar='"Mary, baptized 1804"')
    p.add_argument('--identified',action='append',metavar='MENTION',help='Remove a mention now recorded as a child')
    p=add('search',cmd_search,'Log a search, above all one that found nothing')
    p.add_argument('q',metavar='Q012')
    p.add_argument('--what',required=True)
    p.add_argument('--scope',required=True,help='Collection, places, years, names and pages covered')
    p.add_argument('--result',required=True,choices=RESULTS)
    p.add_argument('--note',required=True)
    p.add_argument('--tested',metavar='"Found Ann, known to be on p. 4"',help='When nothing was found: the same search run for someone known to be in the collection, and whether it found them')
    p.add_argument('--records')
    p=add('read',cmd_read,'Read a scan blind, as the second reader')
    p.add_argument('record',metavar='S9042')
    p.add_argument('--as',dest='agent',required=True,help=', '.join(COMPANIES))
    p.add_argument('--page',type=int,default=1)
    p.add_argument('--text')
    p.add_argument('--leaf',metavar='12-14',help='Which pages inside a long PDF to copy out')
    p.add_argument('--agrees',choices=('yes','no'),help='After reading: do the two readings match on every name, date, relationship and place?')
    p.add_argument('--note',help='What differs, or how the difference was settled')
    p.add_argument('--differs',metavar='2,5',help='With --agrees no: the entries whose name, age, place or relationship differs, or none if only something outside them does. A link that rests on other entries is not held back')
    p=add('finish',cmd_finish,'Check the whole draft and save all of it, or none of it')
    p.add_argument('q',metavar='Q012')
    p.add_argument('--status',required=True,choices=STATUSES)
    p.add_argument('--next')
    p.add_argument('--leave-gaps',action='store_true',help='Save even though a page gives a date, spouse or parent nobody has entered. kin lint still lists them')
    p.add_argument('--scope',help='For a settled family: what was read to be sure of the children')
    p=add('drop',cmd_drop,'Give a question back without saving')
    p.add_argument('q',metavar='Q012')
    p.add_argument('--as',dest='agent',required=True)
    p.add_argument('--anyway',action='store_true')
    p=add('export',cmd_export,'Write a copy of the cleared, historical part')
    p.add_argument('--to',metavar='PATH')
    p=add('init',cmd_init,'Start a family folder')
    p.add_argument('name',nargs='?',help='The person the tree starts from')
    p.add_argument('--partner',metavar='NAME',help='Keep a second tree beside it, for the other parent of the same children')
    p.add_argument('--country',default='us',help='Two letters, for where they live')
    p.add_argument('--sample',action='store_true',help='An invented family, to try it out')
    return ap

def main(argv=None):
    os.umask(0o077)
    first=argparse.ArgumentParser(add_help=False,allow_abbrev=False)
    first.add_argument('--home',default=HOME)
    home=Path(first.parse_known_args(argv)[0].home).expanduser().resolve()
    wrong=settings.load(home)
    if home.is_relative_to(ROOT):wrong='Keep the family folder outside the code folder, so nobody can commit it'
    if wrong:
        print(wrong,file=sys.stderr)
        return 1
    a=parser().parse_args(argv)
    try:a.run(Kin(home),a)
    except Problem as e:
        print(e,file=sys.stderr)
        return 1
    except BrokenPipeError:return 0
    return 0
if __name__=='__main__':sys.exit(main())
