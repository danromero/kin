"""Turn a person's sources into pages the tree can show: a quick preview, the full scan, saved text and any reading."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import quote
import json, os, re, shutil, subprocess, tempfile

IMAGES=('.jpg','.jpeg','.png','.webp')
SMALL=700_000
LIMIT=6

# Draws the cited page of each PDF, or the first few pages when none is cited.
RENDER='''
import Foundation
import PDFKit
import AppKit
let jobs = try! JSONSerialization.jsonObject(with: Data(contentsOf: URL(fileURLWithPath: CommandLine.arguments[1]))) as! [[String: Any]]
for job in jobs {
  guard let doc = PDFDocument(url: URL(fileURLWithPath: job["path"] as! String)) else { continue }
  let cited = job["page"] as! Int, out = job["out"] as! String
  let pages = cited > 0 ? [cited] : Array(1...max(1, min(doc.pageCount, job["limit"] as! Int)))
  for n in pages { autoreleasepool {
    guard let page = doc.page(at: n - 1) else { return }
    let b = page.bounds(for: .cropBox), turned = page.rotation % 180 != 0
    let w = turned ? b.height : b.width, h = turned ? b.width : b.height, s = 2600 / max(w, h)
    let picture = page.thumbnail(of: NSSize(width: w * s, height: h * s), for: .cropBox)
    guard let tiff = picture.tiffRepresentation, let map = NSBitmapImageRep(data: tiff),
          let jpeg = map.representation(using: .jpeg, properties: [.compressionFactor: 0.8]) else { return }
    try? jpeg.write(to: URL(fileURLWithPath: "\\(out)-\\(n).jpg"), options: .atomic)
  } }
}
'''

def cited_page(url):
    m=re.search(r'#page=(\d+)$',url or '')
    return int(m[1]) if m else 0

def readings(text):
    """File name to reading, from a Readings.md: a heading linking the scan, then the notes up to the source link."""
    found={}
    for part in re.split(r'^### ',text,flags=re.M)[1:]:
        m=re.match(r'\[.*?\]\(([^)]+)\)\s*\n(.*)',part,re.S)
        if not m:continue
        body=re.split(r'^\[Source image\]|^## ',m[2],flags=re.M)[0].strip()
        found[m[1]]=re.sub(r'\[([^\]]+)\]\([^)]+\)',r'\1',body).replace('`','')
    return found

def spoken(source):
    """Transcription and translation as filed. A summary is labelled a reading, and a repeated title is not shown as either."""
    text=(source.get('transcription') or '').strip()
    gap=source.get('gap') or ''
    summary='description or reading only' in gap
    out=[]
    if text and text!=source['title'].strip():out.append(['Reading' if summary else 'Transcription',text])
    if source.get('translation'):out.append(['Translation',source['translation']])
    return out,('' if summary else gap)

def clean(title):
    return re.sub(r' in ~/\S+/(?= )','',title)

def link(path,dest):
    return quote(os.path.relpath(path,dest))

def preview(path,out):
    if out.is_file():return
    part=out.with_suffix('.part.jpg')
    subprocess.run(['sips','-s','format','jpeg','-s','formatOptions','75','-Z','1800',str(path),'--out',str(part)],
                   check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    part.replace(out)

def draw(jobs):
    jobs=[j for j in jobs if not list(Path(j['out']).parent.glob(Path(j['out']).name+'-*.jpg'))]
    if not jobs or not shutil.which('swift'):return
    with tempfile.TemporaryDirectory() as tmp:
        code,plan=Path(tmp)/'render.swift',Path(tmp)/'jobs.json'
        code.write_text(RENDER);plan.write_text(json.dumps(jobs))
        subprocess.run(['swift',str(code),str(plan)],check=False,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)

def documents(sources,paths,dest,notes,places,newer=None):
    """notes maps a file hash to its reading. places and newer map a source to the entry's spot on its first page and its latest reading."""
    newer=newer or {}
    shared={h:said for s in sources.values() if (said:=spoken(s)[0]) for h in s.get('files',[])}
    folder=dest/'scans'
    folder.mkdir(exist_ok=True)
    can=bool(shutil.which('sips'))
    previews,jobs={},{}
    for source in sources.values():
        for h in source.get('files',[]):
            path=paths.get(h)
            if not path:continue
            kind=path.suffix.lower()
            if can and (kind=='.jp2' or kind in IMAGES and path.stat().st_size>SMALL):previews[h]=(path,folder/(h[:16]+'.jpg'))
            elif kind=='.pdf':
                page=cited_page(source.get('url'))
                stem=folder/f'{h[:16]}-{"p" if page else "all"}{page or ""}'
                jobs[(h,page)]=dict(path=str(path),page=page,out=str(stem),limit=LIMIT)
    with ThreadPoolExecutor(4) as pool:list(pool.map(lambda x:preview(*x),previews.values()))
    draw(list(jobs.values()))
    out,kept={},set()
    for sid,source in sources.items():
        pages=[]
        for h in source.get('files',[]):
            path=paths.get(h)
            if not path:continue
            kind,href=path.suffix.lower(),link(path,dest)
            if kind=='.txt':found=[dict(x=path.read_text(errors='replace').strip())]
            elif kind=='.pdf':
                stem=Path(jobs[(h,cited_page(source.get('url')))]['out']).name
                drawn=sorted(folder.glob(stem+'-*.jpg'),key=lambda p:int(p.stem.rsplit('-',1)[1]))
                kept.update(p.name for p in drawn)
                number=cited_page(source.get('url'))
                found=[dict(v='scans/'+p.name) for p in drawn] or [dict(x='')]
                for f in found:f['d']=href+(f'#page={number}' if number else '')
            elif h in previews:
                name=previews[h][1].name
                kept.add(name)
                found=[dict(v='scans/'+name,**({} if kind=='.jp2' else dict(f=href)))]
            elif kind in IMAGES:found=[dict(v=href,f=href)]
            else:continue
            heard=[['Reading',notes[h]]] if h in notes else [] if spoken(source)[0] else shared.get(h,[])
            if not pages and sid in newer:heard=[['Latest reading',newer[sid]]]+[['Earlier reading' if n=='Reading' else n,t] for n,t in heard]
            if heard:found[0]['r']=heard
            pages+=found
        if pages and sid in places:pages[0]['a']=places[sid]
        item=dict(t=clean(source['title']))
        said,gap=spoken(source)
        if pages:
            item['p']=pages
            if said and not all('x' in p and p['x'] for p in pages):item['r']=said
            if gap:item['g']=gap
        if re.match(r'https?://',source.get('url') or ''):item['u']=source['url']
        out[sid]=item
    for old in folder.iterdir():
        if old.name not in kept:old.unlink()
    return out
