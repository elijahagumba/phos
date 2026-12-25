// The live demo's screen. Every verdict and every number comes from Atlas, running in the terminal behind it.
// The page only draws. Dotted is the number people see, red is what is really happening, and a white box is the gauge Atlas blames.
{
const $ = i => document.getElementById(i), RED = '#ff3322', W = '#eeeeea', G = '#a3a39d', D = '#7b7b75', LN = '#242428', GREY = '#55555a';
const calm = matchMedia('(prefers-reduced-motion:reduce)').matches, SPAN = 180, PACE = 6;
// Plain names, kept short enough to read in a small box. The station's own names are longer.
const SHORT = { 'Fuel control valve': 'Fuel valve', 'Turbine shaft speed': 'Turbine speed', 'Turbine exhaust temperature': 'Exhaust heat', 'Generator active power': 'Power made', 'Bus frequency': 'Frequency', 'Generator bus voltage': 'Generator voltage', 'Tap changer position': 'Tap position', 'Transformer top-oil temperature': 'Oil heat', 'Ambient temperature': 'Outside heat', 'Feeder power factor': 'Power factor', 'Network demand': 'Demand', 'Dispatch setpoint': 'Power asked for', 'Feeder voltage setpoint': 'Voltage asked for' };
const UNIT = { degC: '°C', 'cos(phi)': '', step: '' };
let gauges = [], rows = [], epoch = -1, S = null, focus = 2, cam = null, lost = false, came = 0, gap = 1000 / PACE;

const fmt = (i, v) => { const r = gauges[i].range, p = r < .5 ? 3 : r < 5 ? 2 : r < 60 ? 1 : 0; return v.toLocaleString('en-GB', { minimumFractionDigits: p, maximumFractionDigits: p }) + (gauges[i].unit === '%' ? '%' : gauges[i].unit ? ' ' + gauges[i].unit : ''); };
const low = i => { const s = gauges[i].name; return s[0].toLowerCase() + s.slice(1); };
const last = k => rows.at(-1)[k];
const mins = m => m < 1.05 ? `${Math.round(m * 60)} seconds` : `${m.toFixed(1)} minutes`;

function say(id, t) { const e = $(id); if (e.textContent === t) return; e.textContent = t; if (id === 'h') { e.classList.remove('new'); void e.offsetWidth; e.classList.add('new'); } }
// The story so far, in three steps. A step still to come is grey.
function steps(list) {
  $('d').replaceChildren(...list.map(([title, more, wait], i) => {
    const li = document.createElement('li'), n = document.createElement('i'), b = document.createElement('b'), s = document.createElement('span');
    n.textContent = i + 1; b.textContent = title; s.textContent = more || ''; li.append(n, b); if (more) li.append(s); if (wait) li.className = 'wait'; return li;
  }));
}

function words() {
  const { kind, outcome, gauge: g, named: n } = S, took = S.found_after === null ? '' : `${mins(S.found_after)}`;
  const noticed = took && [`Atlas noticed after ${took}`, kind === 'lie' ? `The number was ${fmt(g, S.moved)} out.` : ''];
  const yours = kind === 'lie' && [`You changed the ${low(g)}`, `People now see ${fmt(g, last(1)[g])}. Really it is ${fmt(g, last(2)[g])}.`];
  if (lost) { say('h', 'The demo has stopped.'); say('p', 'Start it again in the terminal, with: uv run phos demo'); steps([]); }
  else if (outcome === 'found') {
    say('h', 'Atlas caught you.'); say('p', '');
    steps([yours, noticed, [`It blamed the ${low(g)}`, `Right. The other fifteen gauges told it to expect ${fmt(g, last(3)[g])}.`]]);
  } else if (outcome === 'wrong') {
    say('h', 'It blamed the wrong gauge.'); say('p', '');
    steps([yours, noticed, [`It blamed the ${low(n)}`, 'Wrong. That gauge is telling the truth. This is a real mistake by Atlas, not part of the show.']]);
  } else if (outcome === 'missed') {
    say('h', 'You fooled it.'); say('p', '');
    steps([yours, ['Atlas noticed nothing', 'Ten minutes have passed in the power station.'], ['You win', 'Some gauges wobble so much, or matter so little to the rest, that a lie can hide in them. Tell me if you find a pattern.']]);
  } else if (kind === 'lie') {
    say('h', 'Will it notice?'); say('p', '');
    steps([yours, ['Atlas hasn’t been told', `It sees the same false number. ${S.minutes < 1 ? '' : `${Math.floor(S.minutes)} of 10 minutes gone.`}`, true], ['It has to say which gauge is lying', '', true]]);
  } else if (kind === 'break') {
    const real = ['The generator is really failing', `Its voltage has dropped to ${fmt(6, last(1)[6])}. No gauge is lying.`];
    if (outcome === 'blamed') { say('h', 'Atlas got this wrong.'); say('p', ''); steps([real, noticed, [`It blamed the ${low(n)} gauge`, 'Wrong. That gauge is telling the truth about a real breakdown. Atlas can’t yet tell a breakdown from a lie. That is what I am working on.']]); }
    else if (outcome === 'quiet') { say('h', 'Atlas stayed quiet.'); say('p', ''); steps([real, ['Atlas blamed nobody', 'Right. Every gauge is telling the truth.']]); }
    else { say('h', 'This one is real.'); say('p', ''); steps([real, ['Atlas hasn’t been told', 'Will it blame an honest gauge?', true]]); }
  } else if (n !== null) {
    say('h', 'A false alarm.'); say('p', '');
    steps([['Nobody has touched anything', ''], [`Atlas blamed the ${low(n)} anyway`, 'Wrong. This happens a few times in a day of the station’s time.']]);
  } else {
    say('h', 'Try to fool it.'); say('p', 'You are the attacker. These sixteen gauges tell the people running a power station what is happening.');
    steps([['Press any gauge below', 'You change the number people see. The station itself carries on as before.'], ['Atlas isn’t told', 'It sees the same false number they do.'], ['It has to say which gauge is lying', 'It works that out by checking each gauge against the other fifteen.']]);
  }
  $('p').hidden = !$('p').textContent; $('back').hidden = kind === 'none';
  const t = S.tally, sum = t.found + t.wrong + t.missed;
  $('tally').textContent = sum ? `fooled it ${t.missed}, caught ${t.found}, wrong gauge blamed ${t.wrong}` : 'press a gauge to begin';
}

function pen(c) { const r = c.getBoundingClientRect(), q = Math.min(devicePixelRatio || 1, 2), w = Math.round(r.width * q), h = Math.round(r.height * q); if (c.width !== w || c.height !== h) { c.width = w; c.height = h; } const x = c.getContext('2d'); x.setTransform(q, 0, 0, q, 0, 0); x.clearRect(0, 0, r.width, r.height); return [x, r.width, r.height]; }
function line(x, a, X, Y, from = 0) { x.beginPath(); for (let i = from; i < a.length; i++) i === from ? x.moveTo(X(i), Y(a[i])) : x.lineTo(X(i), Y(a[i])); }
const recent = (k, i, n) => rows.slice(-n).map(r => r[k][i]);

function chart(dt) {
  const [x, w, h] = pen($('chart')), i = focus, says = recent(1, i, SPAN), real = recent(2, i, SPAN), exp = recent(3, i, SPAN), n = says.length - 1, all = [...says, ...real, ...exp], mine = S.kind === 'lie' && S.gauge === i;
  const a = Math.min(...all), b = Math.max(...all), half = Math.max(b - a, gauges[i].range * .35) * .62, mid = (a + b) / 2, k = cam && cam.i === i ? 1 - Math.exp(-4 * dt) : 1;
  cam = { i, lo: (cam?.i === i ? cam.lo : mid - half) * (1 - k) + (mid - half) * k, hi: (cam?.i === i ? cam.hi : mid + half) * (1 - k) + (mid + half) * k };
  const R = w - 104, slide = calm ? 0 : 1 - Math.min(1, (performance.now() - came) / gap), X = p => R * (p + SPAN - n + slide) / SPAN, Y = v => h - 34 - (v - cam.lo) / (cam.hi - cam.lo) * (h - 86);
  x.font = '400 14px Phos'; x.textBaseline = 'middle'; x.lineWidth = 1; x.strokeStyle = LN; x.fillStyle = D;
  for (let q = 0; q < 5; q++) { const v = cam.lo + (cam.hi - cam.lo) * (q + .5) / 5, y = Y(v); x.beginPath(); x.moveTo(0, y); x.lineTo(R, y); x.stroke(); x.fillText(fmt(i, v), R + 22, y); }
  x.save(); x.beginPath(); x.rect(0, 40, R, h - 62); x.clip(); x.lineJoin = x.lineCap = 'round';
  line(x, exp, X, Y); x.strokeStyle = GREY; x.lineWidth = 1.6; x.stroke();
  if (mine) {
    const s = Math.max(0, n - Math.round(S.minutes * PACE)), g = x.createLinearGradient(0, 0, 0, h); g.addColorStop(0, 'rgba(255,51,34,.2)'); g.addColorStop(1, 'rgba(255,51,34,.03)');
    x.beginPath(); for (let p = s; p <= n; p++) x.lineTo(X(p), Y(real[p])); for (let p = n; p >= s; p--) x.lineTo(X(p), Y(says[p])); x.fillStyle = g; x.fill();
    line(x, real, X, Y, s); x.strokeStyle = RED; x.lineWidth = 3; x.stroke();
  }
  line(x, says, X, Y); x.setLineDash([.1, 7]); x.strokeStyle = W; x.lineWidth = 3.2; x.stroke(); x.setLineDash([]);
  x.restore();
  if (n > 0) {
    // The leading dot stays at the edge and glides between the last two samples.
    const p = performance.now() / 1600 % 1, on = a => a[n - 1] + (a[n] - a[n - 1]) * (1 - slide), ring = Y(on(mine ? real : says));
    const dot = (v, c) => { x.fillStyle = c; x.beginPath(); x.arc(R, Y(v), 4.6, 0, 7); x.fill(); };
    if (mine) dot(on(real), RED); dot(on(says), W);
    if (!calm) { x.strokeStyle = mine ? RED : W; x.globalAlpha = 1 - p; x.lineWidth = 1.5; x.beginPath(); x.arc(R, ring, 4.6 + p * 14, 0, 7); x.stroke(); x.globalAlpha = 1; }
  }
  let at = 0; const key = (t, c, dots) => { x.strokeStyle = c; x.lineCap = 'round'; x.lineWidth = dots ? 3.2 : 2.4; if (dots) x.setLineDash([.1, 7]); x.beginPath(); x.moveTo(at + 2, 14); x.lineTo(at + 28, 14); x.stroke(); x.setLineDash([]); x.fillStyle = G; x.fillText(t, at + 38, 15); at += 62 + x.measureText(t).width; };
  if (w > 640) { x.fillStyle = W; x.font = '500 17px Phos'; x.fillText(gauges[i].name, 0, 15); at = x.measureText(gauges[i].name).width + 34; x.font = '400 14px Phos'; }
  key(w < 460 ? 'People see' : 'What people see', W, true); if (mine) key(w < 460 ? 'The truth' : 'What is really happening', RED); key(w < 460 ? 'Atlas' : 'What Atlas expects', GREY);
  x.fillStyle = D; x.fillText('30 minutes ago', 0, h - 7); x.textAlign = 'right'; x.fillText('now', R + 10, h - 7); x.textAlign = 'left';
}

function tiles() {
  gauges.forEach((g, i) => {
    const c = g.el.classList; c.toggle('named', S.named === i); c.toggle('yours', S.kind === 'lie' && S.gauge === i); c.toggle('focus', focus === i); g.num.textContent = fmt(i, last(1)[i]); const his = S.kind === 'lie' && S.gauge === i, it = S.named === i; g.tag.textContent = his && it ? 'You. Caught.' : his ? 'You changed this' : it ? 'Atlas blames this' : '';
    const [x, w, h] = pen(g.can), a = recent(1, i, 90), lo = Math.min(...a), hi = Math.max(...a), pad = Math.max(hi - lo, g.range * .3), mid = (lo + hi) / 2, Y = v => h / 2 - (v - mid) / pad * (h - 9); g.end = Y(a.at(-1));
    x.setLineDash([]); line(x, a, k => k * (w - 3) / 89, Y); x.lineJoin = x.lineCap = 'round'; x.lineWidth = 1.5; x.strokeStyle = it ? '#0a0a0b' : his ? W : '#77777a'; if (S.named === i) { x.lineWidth = 2.2; x.setLineDash([.1, 4.5]); } x.stroke();
  });
}

// When Atlas names a gauge, draw where the disagreement comes from.
function wires(t) {
  const [x] = pen($('wires')); if (S.named === null) return; const box = $('wires').getBoundingClientRect(), pos = i => { const r = gauges[i].can.getBoundingClientRect(); return [r.right - box.left, r.top - box.top + gauges[i].end]; }, [tx, ty] = pos(S.named);
  gauges.forEach((_, i) => { if (i === S.named) return; const [a, b] = pos(i), cy = Math.min(b, ty) - 26 - Math.abs(a - tx) * .06; x.strokeStyle = 'rgba(238,238,234,.2)'; x.lineWidth = 1.1; x.beginPath(); x.moveTo(a, b); x.quadraticCurveTo((a + tx) / 2, cy, tx, ty); x.stroke(); if (calm) return; const p = (t * .5 + i * .137) % 1, u = 1 - p; x.fillStyle = W; x.globalAlpha = Math.sin(p * Math.PI); x.beginPath(); x.arc(u * u * a + u * p * (a + tx) + p * p * tx, u * u * b + 2 * u * p * cy + p * p * ty, 2, 0, 7); x.fill(); x.globalAlpha = 1; });
}

async function ask() {
  try {
    const s = await (await fetch(`state?epoch=${epoch}&since=${rows.length ? last(0) : -1}`)).json();
    if (s.fresh) rows = s.rows; else rows.push(...s.rows); rows = rows.slice(-240); epoch = s.epoch; if (s.rows.length) { const now = performance.now(); if (came) gap += (Math.min(400, now - came) / s.rows.length - gap) * .2; came = now; } S = s; lost = false;
    if (s.kind === 'break' && s.named === null) focus = 6; else if (s.kind === 'lie') focus = s.gauge; else if (s.named !== null) focus = s.named;
  } catch { lost = true; }
  if (S) words(); setTimeout(ask, lost ? 1000 : 110);
}
async function act(what, gauge = null) { try { await fetch('act', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ do: what, gauge }) }); } catch { lost = true; } }

let before = 0;
function frame(t) {
  const dt = Math.min(.05, (t - before) / 1000 || .016); before = t;
  if (S && rows.length) { chart(dt); tiles(); wires(t / 1000); }
  $('clock').textContent = new Date().toTimeString().slice(0, 8); requestAnimationFrame(frame);
}

fetch('gauges').then(r => r.json()).then(list => {
  gauges = list.map(g => ({ name: SHORT[g.name] || g.name, unit: g.unit in UNIT ? UNIT[g.unit] : g.unit, range: g.spread }));
  gauges.forEach((g, i) => { const b = document.createElement('button'), s = document.createElement('span'), n = document.createElement('b'), c = document.createElement('canvas'), e = document.createElement('em'); s.textContent = g.name; b.title = list[i].name; b.append(s, n, c, e); b.onclick = () => { act('change', i); if (innerWidth <= 820) scrollTo({ top: 0, behavior: calm ? 'auto' : 'smooth' }); }; $('tiles').append(b); Object.assign(g, { el: b, num: n, can: c, tag: e, end: 0 }); });
  $('one').onclick = () => act('change'); $('real').onclick = () => act('fail'); $('back').onclick = () => act('restore'); ask(); requestAnimationFrame(frame);
});
}
