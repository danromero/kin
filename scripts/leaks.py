"""Stop private family details from reaching this public code.

Everyone gets the general checks. Someone who also keeps a family folder runs `git config kin.family PATH` once, and then every
name, place, exact date and archive number in it is looked for as well. That list is built in memory each time and never saved.
A word that is harmless can go in leaks-allow.txt in the family folder, one to a line. It stays there, because a list of allowed
words kept here would itself say what the research holds.

  leaks.py files          every tracked file, as it stands
  leaks.py staged         what the next commit would hold
  leaks.py message FILE   a commit message
  leaks.py push           every commit about to be pushed, read from Git's pre-push input
"""
import json, re, subprocess, sys, unicodedata
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
WORD=re.compile(r"[^\W\d_]{4,}")
GENERAL=((r'(?i)/Users/(?!\w*/?[)|(\'"\\])[a-z]\w*|/home/[a-z]\w+','a path on someone’s computer'),
         (r'(?i)[\w.+-]+@(?!localhost\b|users\.noreply\.github\.com|noreply\.|anthropic\.com|example\.)[\w-]+\.[a-z.]{2,}','an email address'),
         (r'gh[pousr]_[A-Za-z0-9]{16,}|github_pat_\w{16,}|sk-[\w-]{20,}|-----BEGIN [A-Z ]*PRIVATE KEY-----','a key'),
         (r'\b\d{3}-\d{2}-\d{4}\b','an identity number'))
# Ordinary words this program needs and a small dictionary may lack. Never add one because it is in someone's research.
PLAIN=set('''baptisms baptized boundaries claude clerk copies email english entries marks marriages origins pages papers parishes
readings records registers remaining replies witnesses'''.split())
PICTURES={'sample/'+n+'.png' for n in ('baptism','marriage','iceland','italy','portugal','wales','brazil')}|{'docs/pictures/'+n for n in ('walkthrough.webp','picture.png','tree.png','line.png','story.png','how-it-works.png')}

def git(*args):return subprocess.run(['git','-C',str(ROOT),*args],capture_output=True,check=True).stdout
def fold(s):return ''.join(c for c in unicodedata.normalize('NFKD',s.replace('œ','oe').replace('Œ','Oe').replace('ß','ss')) if not unicodedata.combining(c)).casefold()

def english():
    """Ordinary words, which a surname or place may also be. A dictionary writes names with a capital."""
    path=Path('/usr/share/dict/words')
    return {fold(w) for w in path.read_text().split() if w[0].islower()} if path.is_file() else set()

def family():
    """Words and phrases that only the family folder should hold, each with what it is."""
    where=subprocess.run(['git','-C',str(ROOT),'config','kin.family'],capture_output=True,text=True).stdout.strip()
    if not where:return {},{}
    store=Path(where).expanduser()/'kin'
    files=sorted(store.glob('*/*.json'))+sorted(store.parent.glob('drafts/*/store/*/*.json'))
    if not files:raise SystemExit(f'kin.family is set to {where}, and there is no family there. Nothing was checked')
    words,phrases={},{}
    def names(v,what):
        for part in re.split(r'[;,/|]| and ',v or ''):
            tokens=WORD.findall(part)
            if len(re.findall(r"[^\W\d_]+",part))>1 and len(part.strip())>6:phrases[fold(' '.join(part.split()))]=what
            for t in tokens:words.setdefault(fold(t),what)
    def numbers(v):
        for d in re.findall(r'\b1[4-9]\d\d-\d\d-\d\d\b',v):phrases[d]='a date'
        for d in re.findall(r'\b\d{6,}\b',v):phrases[d]='an archive number'
    def walk(o):
        if isinstance(o,dict):
            for v in o.values():walk(v)
        elif isinstance(o,list):
            for v in o:walk(v)
        elif isinstance(o,str):numbers(o)
    for f in files:
        x=json.loads(f.read_text())
        walk(x)
        if f.parent.name=='people':
            names(x['name'],'a name')
            for c in x.get('claims',[]):
                if c['field'] in ('name','alias','spouse_name'):names(c['value'],'a name')
                if c['field'].endswith('_place'):names(c['value'],'a place')
        if f.parent.name=='records':
            names(x.get('names'),'a name')
            names(x.get('place'),'a place')
            for e in x.get('entries',[]):names(e['name'],'a name')
    allow=store.parent/'leaks-allow.txt'
    spare=english()|PLAIN|{fold(w) for w in (allow.read_text().split('\n') if allow.is_file() else [])}
    return {w:k for w,k in words.items() if w not in spare},{p:k for p,k in phrases.items() if p not in spare}

def look(where,text,private):
    words,phrases=private
    out,seen=[],set()
    whole=fold(text)
    joined=' '.join(re.sub(r'[_-]',' ',whole).split())
    here={p:k for p,k in phrases.items() if p in whole or p in joined}  # Most are nowhere in the text, so lines are only read for the few that are.
    for n,line in enumerate(text.splitlines(),1):
        out+=[f'{where}:{n} has {what}: {m[0]}' for pattern,what in GENERAL for m in re.finditer(pattern,line)]
        plain=fold(line)
        out+=[f'{where}:{n} has {words[w]} from the family folder: {w}' for w in sorted({fold(w) for w in WORD.findall(line)}) if w in words]
        spaced=' '.join(re.sub(r'[_-]',' ',plain).split())
        for p in here:seen.update({p} if p in plain or p in spaced else ())
        out+=[f'{where}:{n} has {what} from the family folder: {p}' for p,what in here.items() if p in plain or ' ' in p and re.search(rf'\b{re.escape(p)}\b',spaced)]
    out+=[f'{where} has {k} from the family folder, over two lines: {p}' for p,k in here.items() if p not in seen]
    return out

def blob(name,raw,private):
    out=look(name+' (its name)',name,private)
    if b'\0' in raw[:8000]:return out+([] if name in PICTURES else [name+' is not text. Only the invented pictures belong here'])
    return out+look(name,raw.decode('utf-8','replace'),private)

def main(argv):
    mode=argv[0] if argv else 'files'
    private=family()
    bad=[]
    if mode in ('files','staged'):
        for name in git('ls-files','-z').decode().split('\0')[:-1]:
            path=ROOT/name
            if mode=='files' and not path.is_file():continue
            bad+=blob(name,path.read_bytes() if mode=='files' else git('show',':'+name),private)
    elif mode=='message':bad=look('The commit message',Path(argv[1]).read_text(),private)
    elif mode=='push':
        for line in sys.stdin:
            ref,sha,dest,old=line.split()
            bad+=look('The branch name',dest,private)
            if not set(sha)-{'0'}:continue
            for c in git('rev-list',sha,'--not','--remotes').decode().split():
                bad+=look(f'Commit {c[:8]}',git('show','-s','--format=%an%n%ae%n%cn%n%ce%n%B',c).decode(),private)
                for name in git('ls-tree','-r','-z','--name-only',c).decode().split('\0')[:-1]:bad+=blob(name,git('show',f'{c}:{name}'),private)
    else:raise SystemExit(__doc__)
    if bad:
        print('\n'.join(dict.fromkeys(bad)),file=sys.stderr)
        raise SystemExit('Stopped. Use invented people, places and dates here.')
    print('No private details found.'+('' if private[0] else ' Only the general checks ran, because git config kin.family is not set.'))
if __name__=='__main__':main(sys.argv[1:])
