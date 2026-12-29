// Shows a person's documents beside the tree. Scroll pans and pinch zooms, the same as the tree.
const titled = t => { const m = /^(.+?) [·•] (.+)$/s.exec(t); return m ? [m[1], m[2]] : [t, '']; };

function Viewer(root, closed) {
  'use strict';
  const make = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text) e.textContent = text; return e; };
  const button = (text, name, act) => { const b = make('button', '', text); b.setAttribute('aria-label', name); b.title = name; b.onclick = act; return b; };
  const bar = make('div', 'bar'), title = make('h2'), count = make('span', 'dim'), sheet = make('div', 'sheet'), read = make('div', 'read');
  const back = button('‹', 'Previous page', () => go(at - 1)), next = button('›', 'Next page', () => go(at + 1));
  bar.append(title, count, back, next, button('×', 'Close', () => close())); root.append(bar, sheet, read);
  let list = [], at = 0, img = null, page = null, fit = [1, 1], v = {x: 0, y: 0, k: 1}, sharp = false;

  function show(docs, n) {
    list = []; let start = 0;
    docs.forEach((d, i) => { if (i === n) start = list.length; d.p.forEach((p, j) => list.push({d, p, j})); });
    root.hidden = false; api.open = true; at = -1; go(start); bar.lastChild.focus({preventScroll: true});
  }
  function close(quiet) { root.hidden = true; api.open = false; sheet.replaceChildren(); img = page = null; if (!quiet) closed(); }
  function go(n) {
    if (n < 0 || n >= list.length || n === at) return; at = n;
    const {d, p, j} = list[n], [head, rest] = titled(d.t); page = p; img = null; sharp = false;
    title.replaceChildren(head, make('span', 'dim', rest)); title.title = d.t;
    count.textContent = d.p.length > 1 ? `${j + 1} of ${d.p.length}` : ''; back.disabled = !n; next.disabled = n === list.length - 1;
    sheet.classList.toggle('words', !p.v); sheet.replaceChildren();
    if (p.v) picture(p); else sheet.append(make('pre', '', p.x || 'This file can’t be shown here.'));
    notes(d, p); const after = list[n + 1]?.p.v; if (after) new Image().src = after;
  }
  function notes(d, p) {
    const all = [...(p.r || []), ...(d.r || [])]; read.replaceChildren(); read.scrollTop = 0;
    all.forEach(([name, text]) => read.append(make('h3', '', name), make('p', '', text)));
    if (!all.length && p.v) read.append(make('p', 'dim', 'Not transcribed yet.'));
    if (d.g) read.append(make('p', 'dim', d.g));
    const links = make('p', 'links');
    [[p.d, 'Open the PDF'], [p.f, 'Open the full scan'], [d.u, 'See it online']].forEach(([href, text]) => { if (!href) return; const a = make('a', '', text); a.href = href; a.target = '_blank'; a.rel = 'noopener noreferrer'; links.append(a); });
    if (links.children.length) read.append(links);
  }
  function picture(p) {
    const i = make('img'); i.alt = title.title; i.draggable = false; i.style.visibility = 'hidden';
    i.onload = () => { if (page !== p || i !== img) return; if (!i.dataset.ready) { i.dataset.ready = 1; measure(); i.style.visibility = ''; } };
    i.onerror = () => { if (page === p) sheet.replaceChildren(make('p', 'dim', 'The scan didn’t load. Open this page in Chrome with make tree.')); };
    img = i; i.src = p.v; sheet.append(i);
  }
  const size = () => [sheet.clientWidth, sheet.clientHeight];
  function measure() { // Open on the entry when its place on the page is known, otherwise on the whole page.
    const [w, h] = size(), s = Math.min((w - 24) / img.naturalWidth, (h - 24) / img.naturalHeight);
    fit = [img.naturalWidth * s, img.naturalHeight * s]; img.style.width = fit[0] + 'px'; img.style.height = fit[1] + 'px';
    const a = page.a; if (!a) return whole();
    const k = Math.min(8, .94 * Math.min(w / (a[2] * fit[0]), h / (a[3] * fit[1])));
    v = {k, x: w / 2 - (a[0] + a[2] / 2) * fit[0] * k, y: h / 2 - (a[1] + a[3] / 2) * fit[1] * k}; place();
  }
  function whole() { v = {x: 0, y: 0, k: 1}; place(); }
  function place() {
    const [w, h] = size(), hold = (p, full, room) => full <= room ? (room - full) / 2 : Math.min(12, Math.max(room - full - 12, p));
    v.x = hold(v.x, fit[0] * v.k, w); v.y = hold(v.y, fit[1] * v.k, h);
    img.style.transform = `translate(${v.x}px,${v.y}px) scale(${v.k})`;
    if (!sharp && page.f && page.f !== page.v && fit[0] * v.k * devicePixelRatio > img.naturalWidth * 1.05) { // Load full detail only once it would show.
      sharp = true; const p = page, big = new Image(); big.src = p.f; big.decode().then(() => { if (page === p && img) img.src = p.f; }, () => {}); }
  }
  function zoom(f, x, y) { if (!img) return; const k = Math.min(12, Math.max(1, v.k * f)), r = k / v.k; v = {k, x: x - (x - v.x) * r, y: y - (y - v.y) * r}; place(); }

  const spot = e => { const b = sheet.getBoundingClientRect(); return [e.clientX - b.left, e.clientY - b.top]; }, held = new Map(); let pinch = 0;
  sheet.addEventListener('wheel', e => { if (!img) return; e.preventDefault(); const [x, y] = spot(e), u = e.deltaMode ? 16 : 1;
    if (e.ctrlKey || e.metaKey) zoom(Math.exp(-e.deltaY * u * .01), x, y); else { v.x -= e.deltaX * u; v.y -= e.deltaY * u; place(); } }, {passive: false});
  sheet.onpointerdown = e => { if (!img) return; sheet.setPointerCapture(e.pointerId); held.set(e.pointerId, spot(e)); pinch = 0; };
  sheet.onpointermove = e => { const p = held.get(e.pointerId); if (!p || !img) return; const [x, y] = spot(e); held.set(e.pointerId, [x, y]); const n = held.size;
    if (n === 2) { const [a, b] = [...held.values()], d = Math.hypot(a[0] - b[0], a[1] - b[1]); if (pinch) zoom(d / pinch, (a[0] + b[0]) / 2, (a[1] + b[1]) / 2); pinch = d; }
    v.x += (x - p[0]) / n; v.y += (y - p[1]) / n; place(); };
  sheet.onpointerup = sheet.onpointercancel = e => { held.delete(e.pointerId); pinch = 0; };
  sheet.ondblclick = e => { if (v.k > 1.01) { if (img) whole(); } else zoom(3, ...spot(e)); };
  new ResizeObserver(() => { if (img?.dataset.ready) measure(); }).observe(sheet);

  function key(e) { // True when the viewer used the key.
    const [w, h] = size(), act = {Escape: () => close(), ArrowRight: () => go(at + 1), ArrowLeft: () => go(at - 1), '+': () => zoom(1.4, w / 2, h / 2), '=': () => zoom(1.4, w / 2, h / 2), '-': () => zoom(1 / 1.4, w / 2, h / 2), 0: () => img && whole()}[e.key];
    if (act) { e.preventDefault(); act(); } return !!act || e.key === 'ArrowUp' || e.key === 'ArrowDown';
  }
  const api = {show, close, key, open: false}; return api;
}
