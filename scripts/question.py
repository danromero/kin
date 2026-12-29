"""One private page per open question, generated from the question file and the filed scans."""
from html import escape
from pathlib import Path
import base64, json, os, subprocess, tempfile
from leverage import summary,ROOTS

STYLE='''
:root{color-scheme:light dark;--bg:#fbfaf7;--ink:#1d1c1a;--dim:#66625a;--line:#dcd8cf;--panel:#fff;--mark:#8a4b12}
@media(prefers-color-scheme:dark){:root{--bg:#171614;--ink:#eeebe4;--dim:#a8a297;--line:#38352f;--panel:#201e1b;--mark:#e0a163}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.5 -apple-system,system-ui,sans-serif}
main{max-width:1080px;margin:0 auto;padding:32px 24px 48px}
h1{font-size:28px;line-height:1.2;margin:0 0 8px}
h2{font-size:20px;line-height:1.2;margin:48px 0 16px}
h3{font-size:16px;margin:0 0 8px}
p{margin:0 0 8px;max-width:70ch}
ul{margin:0 0 16px;padding-left:16px}
.dim{color:var(--dim)}
.status{border-left:4px solid var(--mark);padding:4px 16px;margin:24px 0 0}
.pair{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,320px),1fr));gap:16px}
.card,.record{background:var(--panel);border:1px solid var(--line);border-radius:8px;padding:16px}
.record{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:24px;margin-bottom:16px;align-items:start}
.crop img{display:block;width:100%;height:auto;border-radius:4px}
.record p:last-child,.card p:last-child{margin-bottom:0}
b{font-weight:600}
ol{margin:0;padding-left:24px}
li+li{margin-top:8px}
ol li+li{margin-top:16px}
a{color:var(--mark)}
@media(max-width:720px){main{padding:24px 16px 32px}.record{grid-template-columns:minmax(0,1fr);gap:16px}}
'''

def jpeg_size(path):
    data=path.read_bytes()
    i=2
    while i<len(data):
        marker,size=data[i+1],int.from_bytes(data[i+2:i+4],'big')
        if 0xC0<=marker<=0xCF and marker not in (0xC4,0xC8,0xCC):
            return int.from_bytes(data[i+7:i+9],'big'),int.from_bytes(data[i+5:i+7],'big')
        i+=2+size
    raise ValueError('unreadable image size '+path.name)

def crop(path,region,dest,label):
    """Embed the entry itself so the page works wherever it is opened. Link to the full scan."""
    w,h=jpeg_size(path)
    x,y,cw,ch=round(region[0]*w),round(region[1]*h),round(region[2]*w),round(region[3]*h)
    with tempfile.TemporaryDirectory() as tmp:
        out=Path(tmp)/'crop.jpg'
        subprocess.run(['sips','-c',str(ch),str(cw),'--cropOffset',str(y),str(x),str(path),'--out',str(out)],
                       check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        data=base64.b64encode(out.read_bytes()).decode()
    href=escape(os.path.relpath(path,dest),quote=True)
    return f'<a class="crop" href="{href}"><img width="{cw}" height="{ch}" src="data:image/jpeg;base64,{data}" alt="{escape(label,quote=True)}"></a>'

def page(q,db,paths,dest,historical):
    e=escape
    people=db['people']
    if q['person'] not in people:raise ValueError('unknown person in question '+q['id'])
    behind=0
    for root in ROOTS:
        if root in people:
            behind+=sum(w[0] for w in summary(db,root,historical)['weak'] if w[2]==q['person'])
    out=['<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">',
         f"<title>{e(q['title'])}</title><style>{STYLE}</style><main>",
         f"<h1>{e(q['title'])}</h1><p>{e(q['summary'])}</p>",
         f'<div class="status"><p><b>Where it stands.</b> {e(q["standing"])}</p>'
         f'<p class="dim">{behind} ancestor places depend on this answer.</p></div>',
         '<h2>Next checks</h2><ol>']
    for n in q['next']:out.append(f"<li><b>{e(n['do'])}</b><br>{e(n['why'])} <span class=\"dim\">{e(n['settles'])}</span></li>")
    out.append('</ol><h2>Competing explanations</h2><div class="pair">')
    for c in q['candidates']:
        out.append(f"<section class=\"card\"><h3>{e(c['name'])}</h3><p>{e(c['claim'])}</p>")
        for k,label in (('for','For'),('against','Against')):
            out.append(f'<p><b>{label}</b></p><ul>'+''.join(f'<li>{e(t)}</li>' for t in c[k])+'</ul>')
        out.append(f"<p><b>Ruled out by</b></p><p>{e(c['ruled_out_by'])}</p></section>")
    out.append('</div><h2>The records</h2>')
    for r in q['evidence']:
        source=db['sources'].get(r['source'])
        if not source:raise ValueError('unknown source in question '+r['source'])
        files=[paths[f] for f in source.get('files',[]) if f in paths]
        picture=crop(files[0],r['region'],dest,r['what']) if files else '<p class="dim">No scan on file.</p>'
        link=f" · <a href=\"{e(source['url'],quote=True)}\">source page</a>" if source.get('url') else ''
        out.append(f"<section class=\"record\">{picture}<div><h3>{e(r['when'])} · {e(r['what'])}</h3><p>{e(r['says'])}</p>"
                   f"<p><b>{e(r['bearing'])}</b></p><p class=\"dim\">{e(r['source'])}{link}</p></div></section>")
    out.append(f"<h2>Review</h2><p>{e(q['review'])}</p></main></html>")
    return '\n'.join(out)

def write_questions(db,historical,paths,pages,dest):
    dest=dest/'questions'
    dest.mkdir(exist_ok=True)
    for q in pages:(dest/(q['id']+'.html')).write_text(page(q,db,paths,dest,historical))
    for old in dest.glob('*.html'):
        if old.stem not in {q['id'] for q in pages}:old.unlink()
