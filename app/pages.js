const NS='http://www.w3.org/2000/svg',$=s=>document.querySelector(s);
const esc=s=>String(s??'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const LEVEL=['Lead','Unproven','Supported'];
const VIEWS=[['picture','Picture'],['tree','Tree'],['line','Lines'],['stories','Stories']].filter(([k])=>F[k]);
let state={v:VIEWS[0][0],id:null};

/* Color is country, and the same country keeps its color on every page of a family. The commonest eight have one. */
const slot=c=>{const i=F.colors.indexOf(c);return i<0?8:i},color=c=>`var(--c${slot(c)})`;

/* One mark everywhere: full is supported, half-lit is unproven, a ring is only a lead. */
const dot=(x,y,r,col,l=2,more='')=>`<g ${more}><circle cx="${x}" cy="${y}" r="${r}" fill="${col}"/>${l==2?'':`<circle cx="${x}" cy="${y}" r="${r*.6}" fill="var(--bg)" fill-opacity="${l==1?.55:1}"/>`}</g>`;
const mark=(l=2,col='var(--dim)')=>`<svg class="mark" viewBox="0 0 16 16" role="img" aria-label="${LEVEL[l]}">${dot(8,8,8,col,l)}</svg>`;

/* First place each ancestor appears, and an extra line for the second. */
const N=F.picture?.nodes||{},root=F.picture?.root,up={},extra=[],depth={[root]:0},order=F.picture?[root]:[],count={};
for(const k of order){up[k]=[];for(const p of N[k].p){if(p in depth){extra.push([k,p]);continue}depth[p]=depth[k]+1;order.push(p);up[k].push(p);count[N[p].c]=(count[N[p].c]||0)+1}}
const deep=Math.max(1,...Object.values(depth)),sure=k=>N[k].l;
const about=k=>k===root?'The start of the tree':`${N[k].c}, ${depth[k]} generation${depth[k]>1?'s':''} back, ${LEVEL[sure(k)].toLowerCase()}`;
const hit=k=>`data-tip="${esc(about(k))}"`;

function clusters(pos,H){ // the highest or outermost dot of each country that holds together
  const top={},find=k=>top[k]===k?k:find(top[k]);order.forEach(k=>top[k]=k);
  order.forEach(k=>{const kin=up[k];kin.forEach(p=>{if(k!==root&&N[k].c===N[p].c)top[find(p)]=find(k)});if(kin.length==2&&N[kin[0]].c===N[kin[1]].c)top[find(kin[1])]=find(kin[0])});
  const g={};order.slice(1).forEach(k=>(g[find(k)]??=[]).push(k));
  return Object.values(g).filter(x=>x.length>1).sort((a,b)=>b.length-a.length);
}
function upright(W){
  const pack=k=>{if(!up[k].length)return[{[k]:0},[0],[0]];
    const parts=up[k].map(pack);let[at,L,R]=[{...parts[0][0]},[...parts[0][1]],[...parts[0][2]]],tops=[0];
    parts.slice(1).forEach(([a,l,r])=>{let s=-1e9;for(let i=0;i<Math.min(R.length,l.length);i++)s=Math.max(s,R[i]-l[i]+(i?1.2:1)+(depth[k]<4?.8:0));
      tops.push(s);for(const q in a)at[q]=a[q]+s;l.forEach((v,i)=>{if(i>=L.length)L.push(v+s);R[i]=r[i]+s})});
    const m=(tops[0]+tops.at(-1))/2;for(const q in at)at[q]-=m;at[k]=0;return[at,[0,...L.map(v=>v-m)],[0,...R.map(v=>v-m)]]};
  const[at,L,R]=pack(root),lo=Math.min(...L),hi=Math.max(...R),H=Math.max(320,Math.min(W*.52,680)),m=24;
  const sx=(W-2*m)/(hi-lo),sy=(H-64)/deep,r0=Math.max(2.2,Math.min(7,sx*.36)),pos={};
  order.forEach(k=>pos[k]=[m+(at[k]-lo)*sx,H-16-depth[k]*sy]);
  const link=(a,b)=>{const[x,y]=pos[a],[u,v]=pos[b],h=y-sy*.5,r=Math.min(8,Math.abs(u-x)/2,sy/2),s=u>x?1:-1;
    return Math.abs(u-x)<1?`M${x} ${y}V${v}`:`M${x} ${y}V${h+r}Q${x} ${h} ${x+s*r} ${h}H${u-s*r}Q${u} ${h} ${u} ${h-r}V${v}`};
  return draw(W,H,pos,link,k=>k===root?r0*1.5+2:r0+Math.max(0,3-depth[k])*.8,(k,w)=>[[pos[k][0]-w/2,pos[k][1]-r0-8],[pos[k][0]-w-r0-8,pos[k][1]+4],[pos[k][0]+r0+8,pos[k][1]+4]]);
}
function draw(W,H,pos,link,size,spots){
  let o='';const sw=k=>Math.max(1,3.2-depth[k]*.3);
  extra.forEach(([a,b])=>{const[x,y]=pos[a],[u,v]=pos[b];o+=`<path d="M${x} ${y}L${u} ${v}" stroke="${color(N[b].c)}" stroke-opacity=".35" fill="none"/>`});
  order.forEach(a=>up[a].forEach(b=>o+=`<path d="${link(a,b)}" stroke="${color(N[b].c)}" stroke-width="${sw(b)}" stroke-opacity=".6" fill="none"/>`));
  order.forEach(k=>o+=dot(pos[k][0],pos[k][1],size(k),k===root?'var(--ink)':color(N[k].c),k===root?2:sure(k),hit(k)));
  const taken=order.map(k=>[pos[k][0]-size(k)-2,pos[k][1]-size(k)-2,pos[k][0]+size(k)+2,pos[k][1]+size(k)+2]);
  order.forEach(a=>up[a].forEach(b=>{for(let i=1;i<8;i++){const x=pos[a][0]+(pos[b][0]-pos[a][0])*i/8,y=pos[a][1]+(pos[b][1]-pos[a][1])*i/8;taken.push([x-3,y-3,x+3,y+3])}}));
  const named={};
  clusters(pos).forEach(g=>{const c=N[g[0]].c;if(c=='Not known')return;const w=c.length*8+4;
    if((named[c]||[]).some(q=>g.some(k=>Math.hypot(pos[k][0]-q[0],pos[k][1]-q[1])<W*.16)))return;
    const far=[...g].sort((a,b)=>depth[b]-depth[a]);
    for(const k of far)for(const[x,y]of spots(k,w)){const b=[x-3,y-13,x+w,y+5];
      if(b[0]<0||b[2]>W||b[1]<0||b[3]>H||taken.some(t=>b[0]<t[2]&&t[0]<b[2]&&b[1]<t[3]&&t[1]<b[3]))continue;
      o+=`<text x="${x}" y="${y}" class="b">${esc(c)}</text>`;taken.push(b);(named[c]??=[]).push([x,y]);return}});
  return`<svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" role="img" aria-label="Ancestors as dots, colored by country of birth" style="margin:0 auto">${o}</svg>`;
}
const key=()=>{const named=F.colors.filter(c=>count[c]),rest=Object.keys(count).filter(c=>slot(c)==8&&c!='Not known').sort((a,b)=>count[b]-count[a]||(a<b?-1:1));
  const li=(c,t)=>`<li>${mark(2,color(c))}${esc(t)}</li>`,shown=[2,1,0].filter(l=>order.some(k=>k!==root&&sure(k)==l));
  return`<ul class="key">${named.map(c=>li(c,c)).join('')}${rest.length?li('','Elsewhere'):''}${count['Not known']?li('','Not known'):''}</ul>`+
    (rest.length?`<p class="small dim">Elsewhere is ${esc(rest.join(', '))}</p>`:'')+levels(shown)+
    (F.picture.guessed?`<p class="small dim">${F.picture.guessed} of ${order.length-1} birthplaces are not on file. Those follow where the person married or lived, or where their child was born.</p>`:'')};
const levels=l=>l.length<2&&l[0]==2?'':`<ul class="key">${l.map(l=>`<li>${mark(l)}${LEVEL[l]}</li>`).join('')}</ul>`;
const picture=W=>upright(W)+key();

const P=F.tree?.people||{},name=k=>P[k]?.name||'Not known yet';
const two=(s,n=22)=>{if(s.length<=n)return[s];const w=s.split(' ');let a='';while(w.length>1&&(a+' '+w[0]).trim().length<=n)a=(a+' '+w.shift()).trim();return[a,w.join(' ')]};
const wrap=(s,n)=>s.split(' ').reduce((o,w)=>(o.length&&(o.at(-1)+' '+w).length<=n?o[o.length-1]+=' '+w:o.push(w),o),[]);
const under=p=>[p.years,p.place].filter(Boolean).join(' · ');
const short=(p,n)=>[under(p),[p.years,p.place.split(',')[0]].filter(Boolean).join(' · ')].find(t=>t.length<=n)||p.years||p.place.slice(0,n);
function tree(W){
  const at=state.id||F.tree.start,high=(k,n)=>n&&P[k]?Math.max(0,...['f','m'].map(r=>P[k][r]?1+high(P[k][r][0],n-1):0)):0;
  const D=Math.max(1,high(at,4)),row=52,col=W<600?176:232,H=row*2**D+64,rows=[];
  const walk=(k,d,i,from)=>{const y=40+(i+.5)*row*2**(D-d),x=10+d*col;rows.push({k,d,x,y,from});
    if(d<D&&P[k])['f','m'].forEach((r,j)=>{const e=P[k][r];if(e||P[k].f||P[k].m)walk(e?e[0]:null,d+1,i*2+j,{x,y,l:e?e[1]:0,gap:!e})})};
  walk(at,0,0);
  let o=['','Parents','Grandparents','Great-grandparents','Great-great-grandparents'].slice(0,high(at,4)+1).map((t,d)=>`<text x="${22+d*col}" y="16" class="d">${t}</text>`).join('');
  rows.forEach(({x,y,from})=>{if(!from)return;const h=x-20;
    o+=`<path d="M${from.x+col-44} ${from.y}H${h-6}Q${h} ${from.y} ${h} ${from.y+(y>from.y?6:-6)}V${y+(y>from.y?-6:6)}Q${h} ${y} ${h+6} ${y}H${x-10}" fill="none" stroke="var(--dim)" stroke-opacity=".6" ${from.l<2?'stroke-dasharray="3 3"':''}/>`});
  rows.forEach(({k,x,y,from})=>{const p=P[k],t=two(name(k),W<600?17:22),l=from?from.l:2;
    o+=`<g ${p?`data-who="${k}" tabindex="0" role="button" style="cursor:pointer" aria-label="${esc(p.name)}"`:''}><rect x="${x-10}" y="${y-22}" width="${col-36}" height="48" fill="transparent"/>${dot(x,y,p?6:4,p?color(p.c):'var(--line)',p?l:0)}`+
      t.map((s,i)=>`<text x="${x+12}" y="${y+4+i*16}" class="${p?'b':'d'}">${esc(s)}</text>`).join('')+(p?`<text x="${x+12}" y="${y+4+t.length*16}" class="d">${esc(short(p,W<600?22:30))}</text>`:'')+'</g>'});
  return`<div class="scroll"><svg width="${col*(D+1)+40}" height="${H}" viewBox="0 0 ${col*(D+1)+40} ${H}" style="max-width:none">${o}</svg></div>${levels([2,1,0].filter(l=>rows.some(r=>r.from&&r.from.l==l)))}<div class="person" id="person">${card(at)}</div>`;
}
function card(k){const p=P[k],par=['f','m'].map((r,i)=>p[r]?`<p class="note">${mark(p[r][1])}<span>${['Father','Mother'][i]}, ${esc(name(p[r][0]))}. ${LEVEL[p[r][1]]}</span></p>`:'').join('');
  const at=state.id||F.tree.start,on=(F.line||[]).filter(l=>l.stops.some(s=>s.who===k)),go=(v,id,t)=>`<button class="link small" data-go="${v}" data-id="${esc(id)}">${esc(t)}</button>`;
  const more=[...(k!==at&&(p.f||p.m)?[go('tree',k,'Start the tree here')]:[]),...(at!==F.tree.start?[go('tree','',`Back to ${name(F.tree.start)}`)]:[]),...on.map(l=>go('line',l.id,l.title))];
  return`<h2>${esc(p.name)}</h2><p class="small dim">${esc(under(p))}</p>${par}${more.length?`<p class="more">${more.join('')}</p>`:''}`}

const back=(v,t)=>F[v].length>1?`<button class="back" data-go="${v}" data-id="">${t}</button>`:'';
const ask=q=>`<div class="q"><h3>${esc(q.q)}</h3><p>${esc(q.why)}</p><p class="small dim">Next: ${esc(q.next)}</p></div>`;
const cite=(x,S)=>`<div class="note">${mark(x.l)}<span>${esc(x.r.length?x.r.slice(0,3).map(i=>S[i-1]).join('. ')+(x.r.length>3?`. And ${x.r.length-3} more`:''):x.l==2?'Family knowledge':'No record cited')}</span></div>`;
function line(){
  const L=F.line.length>1?F.line.find(l=>l.id===state.id):F.line[0];
  if(!L)return`<h1>Lines</h1><ul class="rows">${F.line.map(l=>`<li><button class="row" data-go="line" data-id="${l.id}">${mark(Math.min(...l.stops.map(s=>s.l)),color(l.stops[0].c))}<span><h3>${esc(l.title)}</h3><span class="small dim">${esc(l.lede)}</span></span></button></li>`).join('')}</ul>`;
  return back('line','All lines')+`<h1>${esc(L.title)}</h1><p class="lede">${esc(L.lede)}</p><div class="rail">${L.stops.map(s=>`<section class="stop ${s.down<2?'weak':''}">${mark(s.l,color(s.c))}<h2>${esc(s.name)}</h2>${s.years?`<p class="small dim">${esc(s.years)}</p>`:''}${s.t?`<p>${esc(s.t)}</p>`:''}${L.asks.filter(q=>q.at===s.who).map(ask).join('')}</section>`).join('')}</div>`+
    (L.waiting.length?`<section class="part"><h2>Waiting on</h2>${L.waiting.map(w=>`<p>${esc(w)}</p>`).join('')}</section>`:'');
}

const FIG={
  pairs(f,W){const w=Math.min(W,560),H=304,a=w*.36,b=w*.64,m=w/2,y=[28,116,188,276],A=color(f.top.c),B=color(f.bottom.c);
    const dash=l=>l<2?'stroke-dasharray="4 4"':'',down=(x,l)=>`<path d="M${m} ${y[0]}V${y[0]+44}H${x}V${y[1]}" fill="none" stroke="${A}" stroke-width="2" ${dash(l)}/>`,rise=(x,l)=>`<path d="M${m} ${y[3]}V${y[3]-44}H${x}V${y[2]}" fill="none" stroke="${B}" stroke-width="2" ${dash(l)}/>`;
    const side=(t,x,yy,end)=>two(t,14).map((s,i,z)=>`<text class="b" x="${x+(end?-16:16)}" y="${yy+4+(i-(z.length-1)/2)*16}" text-anchor="${end?'end':'start'}">${esc(s)}</text>`).join('');
    return`<svg width="${w}" height="${H}" viewBox="0 0 ${w} ${H}" role="img" aria-label="${esc(f.alt)}">${down(a,f.left.la)}${down(b,f.right.la)}${rise(a,f.left.lb)}${rise(b,f.right.lb)}`+
      [a,b].map(x=>`<path d="M${x-2} ${y[1]}V${y[2]}M${x+2} ${y[1]}V${y[2]}" stroke="var(--ink)"/>`).join('')+
      `<text x="${m}" y="${y[0]-14}" text-anchor="middle">${esc(f.top.n)}</text><text x="${m}" y="${y[3]+24}" text-anchor="middle">${esc(f.bottom.n)}</text>`+
      dot(m,y[0],8,A)+dot(m,y[3],8,B)+dot(a,y[1],8,A)+dot(b,y[1],8,A)+dot(a,y[2],8,B)+dot(b,y[2],8,B)+
      side(f.left.a,a,y[1],1)+side(f.left.b,a,y[2],1)+side(f.right.a,b,y[1])+side(f.right.b,b,y[2])+
      `<text class="d" x="${m}" y="${(y[1]+y[2])/2+4}" text-anchor="middle">${w>420?'married':'m.'}</text></svg>`},
  scatter(f,W){const w=Math.min(W,560),row=W<480?96:72,H=row*f.who.length,x=Math.min(108,w*.3),m=w*.44,y=H/2;
    return`<svg width="${w}" height="${H}" viewBox="0 0 ${w} ${H}" role="img" aria-label="${esc(f.alt)}">${f.who.map((p,i)=>{const v=(i+.5)*row,nm=wrap(p.n,Math.floor((w-m-16)/8));return`<path d="M${x} ${y}C${(x+m)/2} ${y} ${(x+m)/2} ${v} ${m} ${v}" fill="none" stroke="${color(p.c)}" stroke-width="2" ${p.l<2?'stroke-dasharray="4 4"':''}/>`+dot(m,v,8,color(p.c),p.l)+`${nm.map((t,j)=>`<text class="b" x="${m+16}" y="${v-2+j*16}">${esc(t)}</text>`).join('')}${wrap(p.to,Math.floor((w-m-16)/6.8)).map((t,j)=>`<text class="d" x="${m+16}" y="${v+nm.length*16-2+j*16}">${esc(t)}</text>`).join('')}`}).join('')}${dot(x,y,8,color(f.from.c))}${two(f.from.n,12).map((t,i,z)=>`<text class="b" x="0" y="${y+4+(i-(z.length-1)/2)*16}">${esc(t)}</text>`).join('')}</svg>`},
  loop(f,W){const w=Math.min(W,560),row=W<480?72:56,rows=Math.max(f.left.length,f.right.length),m=w/2,xs=[w*.36,w*.64],y0=40;
    let o='';[f.left,f.right].forEach((side,j)=>{const x=xs[j],gap=(rows*row-8)/side.length;let was=[m,y0];
      side.forEach((p,i)=>{const y=y0+8+(i+1)*gap,h=i?null:y-gap/2,dash=p.l<2?'stroke-dasharray="4 4"':'';
        o+=`<path d="${i?`M${x} ${was[1]}V${y}`:`M${m} ${y0}V${h}H${x}V${y}`}" fill="none" stroke="${color(p.c)}" stroke-width="2" ${dash}/>`;was=[x,y];p.y=y});
      side.forEach(p=>o+=dot(x,p.y,8,color(p.c))+wrap(p.n,Math.floor((w*.36-16)/8)).map((s,i,z)=>`<text class="b" x="${x+(j?16:-16)}" y="${p.y+4+(i-(z.length-1)/2)*16}" text-anchor="${j?'start':'end'}">${esc(s)}</text>`).join(''))});
    const y=y0+8+rows*row-8;
    return`<svg width="${w}" height="${y+20}" viewBox="0 0 ${w} ${y+20}" role="img" aria-label="${esc(f.alt)}">${o}<path d="M${xs[0]+12} ${y-2}H${xs[1]-12}M${xs[0]+12} ${y+2}H${xs[1]-12}" stroke="var(--ink)"/>${dot(m,y0,8,color(f.top.c))}<text x="${m}" y="${y0-16}" text-anchor="middle">${esc(f.top.n)}</text></svg>`}
};
function stories(W){
  const s=F.stories.length>1?F.stories.find(s=>s.id===state.id):F.stories[0];
  if(!s)return`<h1>Stories</h1><ul class="rows">${F.stories.map(s=>`<li><button class="row" data-go="stories" data-id="${s.id}">${mark(s.l)}<span><h3>${esc(s.title)}</h3><span class="small dim">${esc(s.why)}</span></span></button></li>`).join('')}</ul>${levels([2,1,0].filter(l=>F.stories.some(s=>s.l==l)))}`;
  return back('stories','All stories')+`<div class="fig">${FIG[s.fig.type](s.fig,W)}</div><h1>${esc(s.title)}</h1><p class="lede">${esc(s.lede)}</p><div class="body">${s.body.map(x=>`<div><p>${esc(x.t)}</p>${cite(x,s.sources)}</div>`).join('')}</div>`+
    (s.open.length?`<section class="part"><h2>Not proven</h2>${s.open.map(x=>`<div class="gap"><p>${esc(x.t)}</p>${x.next?`<p class="small dim">Next: ${esc(x.next)}</p>`:''}</div>`).join('')}</section>`:'');
}

function render(){
  const m=$('#main'),bar=$('#bar');document.body.dataset.v=state.v;
  bar.hidden=VIEWS.length<2;
  bar.innerHTML=`<div class="seg">${VIEWS.map(([k,t])=>`<button data-go="${k}" aria-pressed="${k==state.v}">${t}</button>`).join('')}</div>`;
  const st=getComputedStyle(m),W=m.clientWidth-parseFloat(st.paddingLeft)-parseFloat(st.paddingRight);
  m.innerHTML=({picture,tree,line,stories})[state.v](W);$('#tip').hidden=true;
}
/* The address says which page is open, so Back works and a page can be linked to. */
const read=()=>{const[v,...id]=location.hash.slice(1).split('/');const k=VIEWS.some(x=>x[0]==v)?v:VIEWS[0][0],one=id.join('/');
  state={v:k,id:one&&(k!='tree'||P[one])?one:null};render()};
document.addEventListener('click',e=>{const b=e.target.closest('[data-go],[data-who]');if(!b)return;
  if(b.dataset.who){$('#person').innerHTML=card(b.dataset.who);return}
  const h='#'+b.dataset.go+(b.dataset.id?'/'+b.dataset.id:'');scrollTo(0,0);if(location.hash!==h)location.hash=h;else render()});
document.addEventListener('keydown',e=>{const b=e.target.closest?.('[data-who]');if(b&&(e.key=='Enter'||e.key==' ')){e.preventDefault();$('#person').innerHTML=card(b.dataset.who)}});
document.addEventListener('pointerover',e=>{const t=e.target.closest('[data-tip]'),p=$('#tip');if(!t){p.hidden=true;return}
  p.textContent=t.dataset.tip;p.hidden=false;const r=t.getBoundingClientRect(),w=p.offsetWidth;p.style.left=Math.max(8,Math.min(innerWidth-w-8,r.left+r.width/2-w/2))+'px';p.style.top=(r.top<44?r.bottom+8:r.top-36)+'px'});
addEventListener('hashchange',read);let was=innerWidth;addEventListener('resize',()=>{if(innerWidth!==was){was=innerWidth;render()}});read();
