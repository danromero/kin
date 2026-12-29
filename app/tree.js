(() => {
'use strict';
// One slot is one ancestral path. Both views are layouts of the same slots, so switching can glide.
const {slots, people, docs, links, title} = DATA;
const $ = id => document.getElementById(id);
const stage = $('stage'), ctx = stage.getContext('2d'), panel = $('panel');
const ROW = 51, CLOSE = 5, READ = .7, DEEP = 2.5, STRIDE = 3; // per slot: x, y, visible
const N = slots.length;
slots.forEach((s, i) => { s.i = i; s.f = -1; s.m = -1; if (i) slots[s.c][s.r] = i; });
const families = slots.filter(s => s.d === 2);
slots.forEach(s => { let a = s; while (a.d > 2) a = slots[a.c]; s.line = a.d === 2 ? families.indexOf(a) : -1; });
const surname = s => people[s.p].name.replace(/\s+(Jr|Sr)\.?$/, '').split(' ').pop();

const state = {view: 'tree', firm: false, sel: -1, link: false, hover: -1, over: -1, focus: 0}; // With link on, the selection is the line from sel to its child.
const cam = {x: 0, y: 0, k: 1};
let W = 0, H = 0, ink = {}, now = new Float32Array(N * STRIDE), from = now, to = now;
let labelAlpha = new Float32Array(N), labelWant = new Uint8Array(N);
let shown = [], bounds = null, morph = 1, flight = null, frame = 0, last = 0, placedAt = -1, idle = true, tight = false, fonts = {}, focus = {deep: 4, col: 220, span: 640};
const still = matchMedia('(prefers-reduced-motion: reduce)');

const visible = s => !state.firm || s.ok;
const kids = s => [s.f, s.m].filter(i => i >= 0 && visible(slots[i]));

// ---------- layouts
function layout() {
  const out = new Float32Array(N * STRIDE);
  shown = slots.filter(visible);
  const put = (i, x, y) => out.set([x, y, 1], i * STRIDE);
  if (state.view === 'tree') {
    // Branches only keep clear of each other generation by generation, so a deep one can use the space beside a short one.
    // Generations past CLOSE sit tighter unless everyone fits. Zooming in to DEEP gives them full rows.
    const y = new Float32Array(N); let far = 1;
    const place = s => { const k = kids(s), sub = k.map(i => place(slots[i])), lo = [], hi = [];
      let gap = 0;
      if (k.length === 2) { gap = sub[0].hi.length + sub[1].hi.length > 2 ? 1.2 : 1; const g = gap; gap = 0;
        for (let d = 0; d < Math.min(sub[0].hi.length, sub[1].lo.length); d++) gap = Math.max(gap, sub[0].hi[d] - sub[1].lo[d] + (s.d + 1 + d > CLOSE ? g * far : g)); }
      sub.forEach((c, n) => { const by = k.length === 2 ? (n ? gap / 2 : -gap / 2) : 0; y[k[n]] = by;
        c.lo.forEach((v, d) => { lo[d + 1] = Math.min(lo[d + 1] ?? 1e9, v + by); hi[d + 1] = Math.max(hi[d + 1] ?? -1e9, c.hi[d] + by); }); });
      lo[0] = -gap / 2; hi[0] = gap / 2; return {lo, hi}; };
    const pack = () => { const all = place(slots[0]); return Math.max(...all.hi) - Math.min(...all.lo) + 1; };
    let rows = pack(); if (!state.firm && rows * ROW * READ > H - 48) { far = .28; rows = pack(); }
    tight = far < 1;
    const settle = s => kids(s).forEach(i => { y[i] += y[s.i]; settle(slots[i]); });
    settle(slots[0]);
    const deep = Math.max(...shown.map(s => s.d)), need = new Float32Array(deep + 1).fill(72), at = new Float32Array(deep + 1);
    shown.forEach(s => { if (kids(s).length) need[s.d] = Math.max(need[s.d], (Math.min(215, span(s, true)) + 28) / READ); }); // A column fits its longest label at the opening zoom.
    for (let d = 1; d <= deep; d++) at[d] = at[d - 1] + need[d - 1] * (far < 1 && d > CLOSE + 1 ? .36 : 1);
    const tall = Math.min(64, Math.max(ROW, (H - 64) / rows));
    for (let i = 0; i < N; i++) y[i] *= tall;
    shown.forEach(s => put(s.i, at[s.d], y[s.i]));
  } else {
    if (!visible(slots[state.focus])) state.focus = 0;
    const f = slots[state.focus], [w, h] = room(), deep = W < 600 ? 2 : 4, back = f.i ? 1.3 : 0, keep = []; // Sized to the window, so names stay readable.
    const col = Math.min(240, (w - 32 - tail()) / (deep + back)), span = Math.min(h - 64, 2 ** deep * 56); focus = {deep, col, span};
    const place = (s, d, n) => { const x = d * col, y = ((n + .5) / 2 ** d - .5) * span;
      put(s.i, x, y); keep.push(s);
      if (d < deep) [s.f, s.m].forEach((i, j) => i >= 0 && visible(slots[i]) && place(slots[i], d + 1, n * 2 + j)); };
    place(f, 0, 0);
    if (f.i) { put(f.c, -col * back, 0); keep.push(slots[f.c]); }
    shown.forEach(s => { if (keep.includes(s)) return; // Hidden people wait beside the nearest visible relative.
      let a = s; while (a.i && !keep.includes(a)) a = slots[a.c];
      const o = a.i * STRIDE, x = keep.includes(a) ? out[o] : -col, y = out[o + 1]; out.set([x, y, 0], s.i * STRIDE); });
    shown = keep;
  }
  // People leaving the view collapse into the relative who stays.
  slots.forEach(s => { if (visible(s)) return; let a = s; while (!visible(a)) a = slots[a.c];
    const o = a.i * STRIDE; out.set([out[o], out[o + 1], 0], s.i * STRIDE); });
  bounds = box(shown);
  return out;
  function box(list) { let a = 1e9, b = 1e9, c = -1e9, d = -1e9;
    list.forEach(s => { const o = s.i * STRIDE; a = Math.min(a, out[o]); c = Math.max(c, out[o]); b = Math.min(b, out[o + 1]); d = Math.max(d, out[o + 1]); });
    return [a, b, c, d]; }
}

function relayout(fly = true) {
  from = now.slice(); to = layout(); morph = still.matches || !last ? 1 : 0;
  if (morph) now = to.slice();
  labelAlpha.fill(0); placedAt = -1;
  $('count').textContent = new Set(slots.filter(visible).map(s => s.p)).size + ' people';
  if (fly) home(); else wake();
}

// ---------- camera
const room = () => state.sel < 0 ? [W, H] : W <= 560 ? [W, H * .55] : [W - (viewer.open && W > 900 ? $('doc') : panel).offsetWidth, H];
const tail = () => state.view === 'focus' ? Math.min(270, room()[0] * .55) : Math.min(200, room()[0] * .4); // Room for the last column of names.
function fit(b, most = 1) {
  const [w, h] = room(), left = 32, right = tail(), edge = 32;
  const wide = Math.max(80, w - left - right), high = Math.max(80, h - 2 * edge);
  const k = Math.min(most, wide / Math.max(1, b[2] - b[0]), high / Math.max(1, b[3] - b[1]));
  fly({k, x: left + (wide - (b[2] - b[0]) * k) / 2 - b[0] * k, y: h / 2 - (b[1] + b[3]) / 2 * k});
}
function home() { // The tree opens on the close generations at a readable size. Scroll or zoom for the rest.
  if (state.view !== 'tree') return fit(bounds);
  if (state.sel >= 0) return reveal(state.sel, true);
  const [w, h] = room();
  const frame = d => { const ys = shown.filter(s => s.d <= d).map(s => to[s.i * STRIDE + 1]), top = Math.min(...ys), low = Math.max(...ys);
    return {mid: (top + low) / 2, k: Math.min(1, (h - 48) / Math.max(1, low - top))}; };
  let f = frame(CLOSE); if (f.k < READ) f = {mid: frame(2).mid, k: READ}; // Too tall to fit: center on the grandparents.
  fly({k: f.k, x: 32, y: h / 2 - f.mid * f.k});
}
function fly(goal) {
  if (still.matches || !last) { Object.assign(cam, goal); flight = null; }
  else flight = {a: {...cam}, b: goal, t: 0};
  wake();
}
function reveal(i, always) { // Move only if the person is out of sight or too small to read.
  const [w, h] = room(), o = i * STRIDE, k = Math.max(cam.k, state.view === 'tree' && slots[i].d > CLOSE && tight ? DEEP : .8);
  const c = (state.link ? slots[i].c : i) * STRIDE, px = (to[o] + to[c]) / 2, py = (to[o + 1] + to[c + 1]) / 2; // A line shows both its ends.
  const x = px * cam.k + cam.x, y = py * cam.k + cam.y;
  if (!always && k === cam.k && x > 40 && x < w - 160 && y > 40 && y < h - 40) return wake();
  fly({k, x: w * .4 - px * k, y: h / 2 - py * k});
}
function zoom(f, x, y) {
  const k = Math.min(3, Math.max(.08, cam.k * f)), r = k / cam.k; flight = null;
  cam.x = x - (x - cam.x) * r; cam.y = y - (y - cam.y) * r; cam.k = k; wake();
}

// ---------- drawing
const wide = text => ctx.measureText(text).width;
const lineage = () => { if (state.sel < 0) return null; if (state.link) return new Set([state.sel, slots[state.sel].c]); const set = new Set();
  for (let a = slots[state.sel]; ; a = slots[a.c]) { set.add(a.i); if (!a.i) break; }
  const up = s => [s.f, s.m].forEach(i => { if (i >= 0) { set.add(i); up(slots[i]); } });
  up(slots[state.sel]); return set; };
let kin = null;
const viewer = Viewer($('doc'), () => { if (state.sel >= 0) reveal(state.sel, true); });

const labels = new Map();
function label(s) { // Name, birth line and their widths, measured once per person.
  let l = labels.get(s.p); if (l) return l;
  const p = people[s.p]; l = {name: p.name, w: wide(p.name), sub: p.origin, sw: 0};
  if (l.sub) { ctx.font = fonts.small; const size = t => ctx.measureText(t).width; let t = l.sub;
    while (size(t) > 225) t = t.slice(0, -2).trimEnd() + '…'; // The panel has the full place.
    l.sub = t; l.sw = size(t); ctx.font = fonts.text; }
  labels.set(s.p, l); return l; }
const span = (s, two) => two ? Math.max(label(s).w, label(s).sw) : label(s).w;

function placeLabels() { // Map-style: text stays one size and appears where there is room. Nearest generations win.
  labelWant.fill(0); const placed = [], k = cam.k;
  const rank = s => (s.i === state.sel ? -200 : 0) + (kin && kin.has(s.i) ? -100 : 0) + s.d;
  const order = [...shown].sort((a, b) => rank(a) - rank(b));
  const block = (s, two) => { const o = s.i * STRIDE, w = span(s, two) / 2; return {i: s.i, x: to[o] * k + 10 + w, y: to[o + 1] * k, w: w + 5, h: two ? 16 : 8}; };
  for (const s of order) { const c = block(s); if (placed.every(q => apart(c, q))) { placed.push(c); labelWant[s.i] = 1; } }
  // Birth lines come second. They never cost anyone a name or cover a dot.
  for (const s of order) { if (!labelWant[s.i] || !label(s).sub) continue;
    const c = block(s, true), clear = shown.every(q => { const o = q.i * STRIDE; return q === s || Math.abs(to[o] * k - c.x) > c.w || Math.abs(to[o + 1] * k - c.y) > c.h + 1; });
    if (clear && placed.every(q => q.i === s.i || apart(c, q))) { placed[placed.findIndex(q => q.i === s.i)] = c; labelWant[s.i] = 2; } }
  placedAt = k;
}
const apart = (a, b) => Math.abs(a.x - b.x) > a.w + b.w || Math.abs(a.y - b.y) > a.h + b.h;

function draw(time) {
  frame = 0; const dt = last ? Math.max(0, time - last) : 16; last = time; let busy = false;
  if (morph < 1) { morph = Math.min(1, morph + dt / 320); const e = 1 - (1 - morph) ** 3; busy = true;
    for (let i = 0; i < now.length; i++) now[i] = from[i] + (to[i] - from[i]) * e; }
  if (flight) { flight.t = Math.min(1, flight.t + dt / 320); const e = 1 - (1 - flight.t) ** 3, {a, b} = flight;
    cam.k = a.k * (b.k / a.k) ** e; const m = Math.abs(b.k - a.k) < 1e-6 ? e : (cam.k - a.k) / (b.k - a.k);
    cam.x = a.x + (b.x - a.x) * m; cam.y = a.y + (b.y - a.y) * m; busy = flight.t < 1; if (!busy) flight = null; busy = true; }
  if (Math.abs(placedAt / cam.k - 1) > .001) placeLabels();
  const k = cam.k, X = i => now[i] * k + cam.x, Y = i => now[i] * k + cam.y;
  ctx.fillStyle = ink.bg; ctx.fillRect(0, 0, W, H); ctx.lineCap = 'round';
  if (state.view === 'focus' && morph === 1) ghosts();
  for (const s of slots) { // links
    const o = s.i * STRIDE, a = now[o + 2]; if (!s.i || a < .01) continue;
    const c = s.c * STRIDE, x0 = X(c), y0 = Y(c + 1), x1 = X(o), y1 = Y(o + 1);
    if (Math.max(x0, x1) < 0 || Math.min(x0, x1) > W || Math.max(y0, y1) < 0 || Math.min(y0, y1) > H) continue;
    const on = !kin || (state.link ? s.i === state.sel : kin.has(s.i)), hot = s.i === state.over || state.link && on;
    ctx.globalAlpha = a * (hot || on && s.ok ? 1 : on ? .7 : .16); ctx.lineWidth = hot ? 2.5 : kin && on ? 1.75 : 1.25;
    ctx.strokeStyle = s.line < 0 ? ink.faint : ink.lines[s.line]; ctx.setLineDash(s.ok ? [] : [2, 4]);
    ctx.beginPath(); elbow(x0, y0, x1, y1);
    ctx.stroke();
  }
  ctx.setLineDash([]);
  const r = Math.min(3.5, Math.max(1.5, 1.5 + k * 2));
  for (const s of slots) { // people
    const o = s.i * STRIDE, a = now[o + 2], x = X(o), y = Y(o + 1);
    if (a < .01 || x < -9 || y < -9 || x > W + 9 || y > H + 9) continue;
    ctx.globalAlpha = a * (!kin || kin.has(s.i) ? 1 : .25);
    const color = s.line < 0 ? ink.ink : ink.lines[s.line], big = s.i === state.sel || s.i === state.hover ? 1.5 : 0;
    ctx.beginPath(); ctx.arc(x, y, r + big, 0, 7);
    if (s.ok) { ctx.fillStyle = color; ctx.fill(); } else { ctx.fillStyle = ink.bg; ctx.fill(); ctx.lineWidth = 1.25; ctx.strokeStyle = color; ctx.stroke(); }
  }
  ctx.textBaseline = 'middle'; ctx.lineJoin = 'round';
  const settled = morph === 1;
  for (const s of slots) { // names
    const i = s.i, want = settled && (labelWant[i] || i === state.hover) && now[i * STRIDE + 2] > .5 ? 1 : 0;
    if (labelAlpha[i] !== want) { labelAlpha[i] += Math.sign(want - labelAlpha[i]) * Math.min(Math.abs(want - labelAlpha[i]), still.matches ? 1 : dt / 120); busy = true; }
    const x = X(i * STRIDE), y = Y(i * STRIDE + 1);
    if (labelAlpha[i] < .01 || x < -320 || y < -320 || x > W + 320 || y > H + 320) continue;
    const l = label(s), two = l.sub && (labelWant[i] === 2 || i === state.hover), at = x + 10, high = two ? 16 : 8;
    ctx.globalAlpha = labelAlpha[i]; ctx.fillStyle = ink.bg; ctx.fillRect(at - 4, y - high, span(s, two) + 8, high * 2);
    if (kin && !kin.has(i)) ctx.globalAlpha *= .35;
    ctx.fillStyle = s.ok ? ink.ink : ink.soft; ctx.fillText(l.name, at, y + (two ? -7 : 1));
    if (two) { ctx.font = fonts.small; ctx.fillStyle = ink.dim; ctx.fillText(l.sub, at, y + 9); ctx.font = fonts.text; }
  }
  ctx.globalAlpha = 1;
  idle = !busy; if (busy) wake();
}
function elbow(x0, y0, x1, y1) { // Up or down from the dot, one round corner, then straight across. It clears both lines of text.
  const dy = y1 - y0, r = Math.min(Math.abs(dy) * .75, 32, Math.abs(x1 - x0));
  ctx.moveTo(x0, y0); ctx.lineTo(x0, y1 - Math.sign(dy) * r); ctx.quadraticCurveTo(x0, y1, x0 + Math.sign(x1 - x0) * r, y1); ctx.lineTo(x1, y1); }
function ghosts() { // Focus shows its gaps, because a missing parent is the next thing to find.
  const f = slots[state.focus]; ctx.textBaseline = 'middle';
  for (const s of shown) { const d = s.d - f.d; if (d < 0 || d >= focus.deep) continue; const o = s.i * STRIDE;
    [s.f, s.m].forEach((i, j) => { if (i >= 0 && visible(slots[i])) return;
      const x0 = to[o] * cam.k + cam.x, y0 = to[o + 1] * cam.k + cam.y, x = (to[o] + focus.col) * cam.k + cam.x;
      const y = (to[o + 1] + (j ? 1 : -1) * focus.span / 2 ** (d + 2)) * cam.k + cam.y;
      ctx.globalAlpha = 1; ctx.strokeStyle = ink.line; ctx.lineWidth = 1.25; ctx.beginPath(); elbow(x0, y0, x, y);
      ctx.stroke();
      ctx.fillStyle = ink.faint; ctx.fillText(i >= 0 ? 'Not confirmed' : 'Unknown', x + 10, y + 1); }); }
}
function wake() { if (frame) return; if (idle && last) last = performance.now(); idle = false; frame = requestAnimationFrame(draw); } // Real time, so slow frames never stretch a glide.

// ---------- people
const relation = s => { if (!s.d) return ''; const base = s.r === 'f' ? 'father' : 'mother', t = s.d === 1 ? base : s.d === 2 ? 'grand' + base : (s.d > 3 ? s.d - 2 + '× ' : '') + 'great-grand' + base;
  return t[0].toUpperCase() + t.slice(1); };
const months = 'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split(' ');
const date = t => { const m = /^(\d{4})(?:-(\d\d))?(?:-(\d\d))?$/.exec(t); return m ? [m[3] && +m[3], m[2] && months[m[2] - 1], m[1]].filter(Boolean).join(' ') : t; };
const el = (tag, text, cls) => { const e = document.createElement(tag); if (text) e.textContent = text; if (cls) e.className = cls; return e; };
const link = i => { const b = el('button', people[slots[i].p].name); b.onclick = () => select(i, true); return b; };
const role = s => s.r === 'f' ? 'father' : 'mother', whose = s => people[slots[s.c].p].name + '’s ' + role(s);
const why = (i, text) => { const b = el('button', text, 'why'); b.onclick = () => select(i, true, true); if (text === 'Why?') b.setAttribute('aria-label', 'Evidence for ' + whose(slots[i])); return b; };
const words = {birth: 'Born', baptism: 'Baptized', marriage: 'Married', death: 'Died', burial: 'Buried'};

function select(i, move, asLink = false) {
  if (viewer.open) viewer.close(true);
  const was = state.sel; state.sel = i; state.link = asLink && i > 0; kin = lineage(); placedAt = -1;
  panel.hidden = i < 0;
  if (i >= 0) { (state.link ? explain : describe)(slots[i]);
    if (state.view === 'focus') { if (move && !state.link || !shown.includes(slots[i])) { state.focus = center(); save(); return relayout(); } }
    else if (move || was < 0) reveal(i); }
  else if (state.view === 'focus' && was >= 0) { save(); return relayout(); }
  save(); wake();
}
const center = () => Math.max(0, state.link ? slots[state.sel].c : state.sel); // Focus keeps both ends of a line in view.
function describe(s) {
  const p = people[s.p], list = el('dl'), tie = (i, line) => { const d = el('div', '', 'tie'); d.append(link(i), why(line, 'Why?')); return d; }; panel.replaceChildren(el('h2', p.name));
  if (s.d) panel.append(el('p', relation(s), 'dim'));
  const row = (label, ...parts) => { list.append(el('dt', label)); const d = el('dd'); parts.forEach((x, n) => { if (n) d.append(el('br')); d.append(x); }); list.append(d); };
  p.facts.forEach(([k, when, where]) => row(words[k], ...[date(when), k === 'marriage' && p.spouse, where].filter(Boolean)));
  if (p.spouse && !p.facts.some(f => f[0] === 'marriage')) row('Spouse', p.spouse);
  if (s.f >= 0) row('Father', tie(s.f, s.f)); if (s.m >= 0) row('Mother', tie(s.m, s.m));
  if (s.i) row('Child', tie(s.c, s.i));
  if (list.children.length) panel.append(list);
  if (!s.ok) { const q = el('p', '', 'weak dim'); q.append('Not confirmed. Depends on ', why(s.w, whose(slots[s.w])), '.'); panel.append(q); }
  papers(p.docs); panel.scrollTop = 0;
}
const grades = {proven: 'Proven', probable: 'Probable', supported: 'Imported as supported, not reviewed', possible: 'Possible', speculative: 'Speculative', proposed: 'Imported as proposed, not reviewed', unassessed: 'Not assessed yet', recent: 'Known to the family'};
function explain(s) { // One line: what it rests on, and what would settle it.
  const l = links[slots[s.c].p + ':' + s.r], list = el('dl'), firm = s.ok || s.w !== s.i, grade = grades[l ? l.g : 'recent'] || l.g, behind = new Set();
  const up = q => [q.f, q.m].forEach(i => { if (i >= 0) { behind.add(slots[i].p); up(slots[i]); } }); up(s);
  const row = (name, part) => { const d = el('dd'); d.append(part); list.append(el('dt', name), d); };
  panel.replaceChildren(el('h2', whose(s)), el('p', (firm ? 'Confirmed' : 'Not confirmed') + ' · ' + grade, 'dim'));
  row(role(s)[0].toUpperCase() + role(s).slice(1), link(s.i)); row('Child', link(s.c));
  if (!firm && behind.size) row('Behind it', behind.size + (behind.size > 1 ? ' more ancestors' : ' more ancestor'));
  panel.append(list);
  if (firm && !s.ok) { const q = el('p', '', 'weak dim'); q.append('The line below it still depends on ', why(s.w, whose(slots[s.w])), '.'); panel.append(q); }
  const say = (head, text) => panel.append(el('h3', head), el('p', text));
  if (!l) return say('Why', 'You know this link directly. No record is cited for it here.');
  l.why.forEach(([head, text]) => say(head, text));
  if (l.about) say('On file for ' + people[slots[s.c].p].name, l.about);
  l.next.forEach((text, n) => n ? panel.append(el('p', text)) : say('Next check', text));
  if (l.own) panel.append(el('h3', 'No record is cited for this link itself. These are ' + people[slots[s.c].p].name + '’s records.'));
  papers(l.docs.map(d => d[0]), Object.fromEntries(l.docs)); panel.scrollTop = 0;
}
function papers(ids, kinds = {}) {
  const held = ids.filter(d => docs[d].p), cited = ids.filter(d => !docs[d].p);
  const rows = (ids, make) => { const u = el('ul', '', 'docs'); ids.forEach((d, n) => { const l = el('li'), a = make(docs[d], n), [head, rest] = titled(docs[d].t), kind = kinds[d] && kinds[d][0].toUpperCase() + kinds[d].slice(1) + ' evidence'; a.title = docs[d].t;
    a.append(el('span', head)); const more = [kind, docs[d].p?.length > 1 && docs[d].p.length + ' pages', rest].filter(Boolean).join(' · '); if (more) a.append(el('small', more)); l.append(a); u.append(l); }); return u; };
  if (held.length) panel.append(rows(held, (d, n) => { const b = el('button'); b.onclick = () => { viewer.show(held.map(id => docs[id]), n); reveal(state.sel, true); }; return b; }));
  if (cited.length) panel.append(el('h3', 'Cited, no copy saved'), rows(cited, d => { const a = el(d.u ? 'a' : 'div'); if (d.u) { a.href = d.u; a.target = '_blank'; a.rel = 'noopener noreferrer'; } return a; }));
}

// ---------- controls
function setView(v) { if (v === state.view) return; state.view = v; if (v === 'focus') state.focus = center(); marks(); save(); relayout(); }
function setFirm(on) { state.firm = on; $('firm').checked = on;
  if (state.sel >= 0 && !visible(slots[state.sel])) { if (viewer.open) viewer.close(true); state.sel = -1; state.link = false; kin = null; panel.hidden = true; } save(); relayout(); }
function marks() { document.querySelectorAll('[data-view]').forEach(b => b.setAttribute('aria-checked', b.dataset.view === state.view)); }
function save() { const h = [state.view, state.firm ? 'confirmed' : 'all', state.sel >= 0 ? state.sel + (state.link ? '/why' : '') : ''].join('/'); try { history.replaceState(null, '', '#' + h); } catch {} }
document.querySelectorAll('[data-view]').forEach(b => b.onclick = () => setView(b.dataset.view));
$('firm').onchange = e => setFirm(e.target.checked);
families.forEach((s, n) => { const b = el('button'), dot = el('i'); dot.style.background = `var(--${['one', 'two', 'three', 'four'][n]})`; b.append(dot, surname(s));
  b.onclick = () => { if (state.view === 'focus') return select(s.i, true); let a = 1e9, t = 1e9, c = -1e9, d = -1e9;
    shown.filter(q => q.line === s.line).forEach(q => { const o = q.i * STRIDE; a = Math.min(a, to[o]); c = Math.max(c, to[o]); t = Math.min(t, to[o + 1]); d = Math.max(d, to[o + 1]); }); fit([a, t, c, d]); };
  $('lines').append(b); });

const near = (x, y) => { let best = -1, d = 14 * 14; for (const s of shown) { const o = s.i * STRIDE, dx = now[o] * cam.k + cam.x - x, dy = now[o + 1] * cam.k + cam.y - y, q = dx * dx + dy * dy; if (q < d) { d = q; best = s.i; } }
  if (best >= 0) return best;
  for (const s of shown) { if (labelAlpha[s.i] < .5) continue; const o = s.i * STRIDE, dx = x - now[o] * cam.k - cam.x, dy = y - now[o + 1] * cam.k - cam.y, two = labelWant[s.i] === 2;
    if (dx > 0 && dx < span(s, two) + 14 && Math.abs(dy) < (two ? 17 : 11)) return s.i; }
  return -1; };
const along = (x, y, most) => { let best = -1, d = most; for (const s of shown) { if (!s.i) continue; // The line under the pointer, both its upright and its flat part.
  const o = s.i * STRIDE, c = s.c * STRIDE, x0 = now[c] * cam.k + cam.x, y0 = now[c + 1] * cam.k + cam.y, x1 = now[o] * cam.k + cam.x, y1 = now[o + 1] * cam.k + cam.y;
  const gap = (v, a, b) => Math.max(Math.min(a, b) - v, 0, v - Math.max(a, b)), q = Math.min(Math.hypot(x - x0, gap(y, y0, y1)), Math.hypot(gap(x, x0, x1), y - y1));
  if (q < d) { d = q; best = s.i; } } return best; };
const points = new Map(); let moved = 0, pinch = 0;
const spot = e => { const b = stage.getBoundingClientRect(); return [e.clientX - b.left, e.clientY - b.top]; };
stage.onpointerdown = e => { stage.setPointerCapture(e.pointerId); points.set(e.pointerId, spot(e)); moved = 0; pinch = 0; flight = null; };
stage.onpointermove = e => { const [x, y] = spot(e), p = points.get(e.pointerId);
  if (!p) { const h = near(x, y), l = h < 0 ? along(x, y, 6) : -1; if (h !== state.hover || l !== state.over) { state.hover = h; state.over = l; stage.classList.toggle('over', h >= 0 || l >= 0); wake(); } return; }
  const dx = x - p[0], dy = y - p[1]; points.set(e.pointerId, [x, y]); moved += Math.abs(dx) + Math.abs(dy);
  if (points.size === 2) { const [a, b] = [...points.values()], d = Math.hypot(a[0] - b[0], a[1] - b[1]); if (pinch) zoom(d / pinch, (a[0] + b[0]) / 2, (a[1] + b[1]) / 2); pinch = d; cam.x += dx / 2; cam.y += dy / 2; }
  else if (moved > 3) { cam.x += dx; cam.y += dy; stage.classList.add('drag'); wake(); } };
stage.onpointerup = stage.onpointercancel = e => { const p = points.get(e.pointerId); points.delete(e.pointerId); stage.classList.remove('drag'); pinch = 0;
  if (e.type === 'pointerup' && p && moved <= 3) { const i = near(...p), l = i < 0 ? along(...p, e.pointerType === 'touch' ? 14 : 6) : -1; if (l > 0) select(l, false, true); else select(i, state.view === 'focus' && i >= 0); } };
stage.onpointerleave = () => { if (state.hover >= 0 || state.over >= 0) { state.hover = state.over = -1; wake(); } };
stage.ondblclick = e => { const [x, y] = spot(e); if (near(x, y) < 0 && along(x, y, 6) < 0) { const k = cam.k * 2; fly({k, x: x - (x - cam.x) * 2, y: y - (y - cam.y) * 2}); } };
stage.addEventListener('wheel', e => { e.preventDefault(); const [x, y] = spot(e), unit = e.deltaMode ? 16 : 1;
  if (e.ctrlKey || e.metaKey) zoom(Math.exp(-e.deltaY * unit * .01), x, y); else { flight = null; cam.x -= e.deltaX * unit; cam.y -= e.deltaY * unit; wake(); } }, {passive: false});

const palette = $('palette'), query = $('query'), hits = $('hits'); let found = [], pick = 0;
const plain = t => t.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
const index = []; { const seen = new Set(); [...slots].sort((a, b) => a.d - b.d).forEach(s => { if (!seen.has(s.p)) { seen.add(s.p); index.push([s, plain(people[s.p].name)]); } }); }
function search() { const q = plain(query.value).trim().split(/\s+/); pick = 0;
  found = index.filter(([s, t]) => visible(s) && q.every(w => t.includes(w))).slice(0, 50).map(x => x[0]); list(); }
function list() { hits.replaceChildren(...found.map((s, n) => { const l = el('li', people[s.p].name); l.append(el('span', people[s.p].years)); l.setAttribute('aria-selected', n === pick); l.onclick = () => choose(n); return l; }));
  hits.children[pick]?.scrollIntoView({block: 'nearest'}); }
function choose(n) { const s = found[n]; if (!s) return; palette.close(); stage.focus(); select(s.i, true); }
function open() { query.value = ''; palette.showModal(); search(); }
$('find').onclick = open; query.oninput = search;
palette.onclick = e => { if (e.target === palette) palette.close(); };
query.onkeydown = e => { const step = {ArrowDown: 1, ArrowUp: -1}[e.key]; if (step) { e.preventDefault(); pick = Math.max(0, Math.min(found.length - 1, pick + step)); list(); } else if (e.key === 'Enter') { e.preventDefault(); choose(pick); } };

addEventListener('keydown', e => {
  if ((e.metaKey || e.ctrlKey) && e.key === 'k') { e.preventDefault(); return palette.open ? palette.close() : open(); }
  if (palette.open || e.metaKey || e.ctrlKey || e.altKey) return;
  if (viewer.open && viewer.key(e)) return;
  const s = slots[Math.max(0, state.sel)], go = i => { e.preventDefault(); select(i, true); };
  if (e.key === '/') { e.preventDefault(); open(); }
  else if (e.key === 'Escape') select(-1);
  else if (e.key === 'c') setFirm(!state.firm);
  else if (e.key === 'e') { if (state.sel > 0) select(state.sel, false, !state.link); }
  else if (e.key === '0') fit(bounds);
  else if (e.key === 'h') { select(-1); home(); }
  else if ('12'.includes(e.key)) setView(['tree', 'focus'][e.key - 1]);
  else if (e.key === '+' || e.key === '=') zoom(1.3, W / 2, H / 2);
  else if (e.key === '-') zoom(1 / 1.3, W / 2, H / 2);
  else if (e.target.matches('input,button')) return;
  else if (e.key === 'ArrowRight') { if (state.sel < 0) return go(0); const k = kids(s); if (k.length) go(k[0]); }
  else if (e.key === 'ArrowLeft') { if (s.i) go(s.c); }
  else if (e.key === 'ArrowUp' || e.key === 'ArrowDown') { const peers = slots.filter(q => q.d === s.d && visible(q)), n = peers.indexOf(s) + (e.key === 'ArrowUp' ? -1 : 1); if (peers[n]) go(peers[n].i); }
});

// ---------- start
function theme() { const c = getComputedStyle(document.documentElement), v = n => c.getPropertyValue('--' + n).trim();
  ink = {bg: v('bg'), ink: v('ink'), dim: v('dim'), soft: v('dim'), faint: v('faint'), line: v('line'), lines: ['one', 'two', 'three', 'four'].map(v)}; wake(); }
function size() { const d = devicePixelRatio || 1, b = stage.parentElement.getBoundingClientRect(), first = !W; W = b.width; H = b.height; if (!W || !H) return;
  stage.width = Math.round(W * d); stage.height = Math.round(H * d); ctx.setTransform(d, 0, 0, d, 0, 0);
  const css = getComputedStyle(document.body); fonts = {text: css.font, small: `${css.fontWeight} ${css.getPropertyValue('--small').trim()} ${css.fontFamily}`}; ctx.font = fonts.text; if (first) begin(); else relayout(); }
function begin() { const [v, f, i, l] = location.hash.slice(1).split('/'); if (['tree', 'focus'].includes(v)) state.view = v; state.firm = f === 'confirmed'; $('firm').checked = state.firm; marks();
  const n = i ? +i : -1; if (n >= 0 && n < N && visible(slots[n])) { state.sel = n; state.link = l === 'why' && n > 0; state.focus = center(); kin = lineage(); panel.hidden = false; (state.link ? explain : describe)(slots[n]); } last = 0; relayout(); } // No glide on the first view.
document.title = title + '’s family tree'; $('title').firstChild.textContent = title; $('title').firstChild.onclick = () => { select(-1); home(); };
theme(); matchMedia('(prefers-color-scheme: dark)').addEventListener('change', theme);
new ResizeObserver(size).observe(stage.parentElement);
window.__tree = {state, cam, slots, draw, select, setView, setFirm, placeLabels, viewer, get shown() { return shown; }};
})();
