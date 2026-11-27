// Pestaña 3 · Comparar (SPEC 9.5). Galaxia en lienzo, como en el prototipo, con posiciones reales
// (layout por fuerzas calculado offline) y comparación calculada en el backend (Jaccard y conjuntos).
'use strict';
let GAL = {points: [], labels: [], synthetic: false};
let GBY = {};          // id -> punto
let NB = [];           // los 8 vecinos (puntos)
let NBset = new Set();
let me = null;         // punto de "tu app" en la galaxia

function setGalaxy(doc) {
  GAL = doc;
  GBY = {};
  GAL.points.forEach(p => { p.c = CATS[p.cat] ? CATS[p.cat].c : '#fff'; GBY[p.id] = p; });
}

function galaxyForCurrent() {
  // si la app está en el dataset se usa su punto; si es nueva, se ubica donde dice el backend
  me = GBY[cur.id] || {id: cur.id, name: cur.name, cat: cur.category.id, c: CATS[cur.category.id].c,
    x: cur.position.x, y: cur.position.y, perms_count: cur.permissions.all.length, trackers_count: cur.trackers.length, isNew: true};
  if (me.isNew) me.c = CATS[cur.category.id].c;
  NB = cur.neighbors.map(n => GBY[n.id]).filter(Boolean);
  NBset = new Set(NB);
}

// centro en el espacio libre entre el bloque izquierdo (360px si W > 1100) y la reserva de 380px para el panel
const gx = () => { const l = W > 1100 ? 360 : 0, r = W > 760 ? 380 : 0, fw = W - l - r; return {cx: l + fw / 2, cy: H / 2, b: Math.min(fw, H) * .46}; };
const toS = (x, y) => { const g = gx(); return [g.cx + cam.ox + x * g.b * cam.k, g.cy + cam.oy + y * g.b * cam.k]; };
function centerOn(a) { const g = gx(); cam.k = 1.4; cam.ox = -a.x * g.b * cam.k; cam.oy = -a.y * g.b * cam.k; }

function drawGal() {
  ctx.globalCompositeOperation = 'lighter'; const r = Math.max(1.6, 2.2 * Math.sqrt(cam.k));
  if (me) {
    const [cx, cy] = toS(me.x, me.y); ctx.lineWidth = 1.2;
    for (const b of NB) { const [bx, by] = toS(b.x, b.y); ctx.strokeStyle = 'rgba(255,255,255,.35)'; ctx.beginPath(); ctx.moveTo(cx, cy); ctx.lineTo(bx, by); ctx.stroke(); }
    if (cmp) { const [bx, by] = toS(cmp.x, cmp.y); ctx.strokeStyle = cmp.c; ctx.lineWidth = 2.5; ctx.beginPath(); ctx.moveTo(cx, cy); ctx.lineTo(bx, by); ctx.stroke(); }
  }
  for (const a of GAL.points) {
    const [sx, sy] = toS(a.x, a.y); if (sx < -10 || sy < -10 || sx > W + 10 || sy > H + 10) continue;
    ctx.globalAlpha = .85; ctx.fillStyle = a.c; ctx.beginPath();
    ctx.arc(sx, sy, a === hover || a === cmp ? r * 2.6 : NBset.has(a) ? r * 1.9 : r, 0, 7); ctx.fill();
  }
  if (me && me.isNew) { const [sx, sy] = toS(me.x, me.y); ctx.globalAlpha = 1; ctx.fillStyle = me.c; ctx.beginPath(); ctx.arc(sx, sy, r * 1.9, 0, 7); ctx.fill(); }
  ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1; ctx.font = '700 13px Inter,sans-serif'; ctx.textAlign = 'center';
  for (const lb of GAL.labels) {
    const c = CATS[lb.cat]; if (!c) continue; let [sx, sy] = toS(lb.x, lb.y);
    if (me) { const [mx, my] = toS(me.x, me.y); if (Math.abs(sy - 10 - my) < 26 && Math.abs(sx - mx) < 140) sy = Math.min(sy, my) - 16; } // no tapar el anillo de tu app
    ctx.fillStyle = 'rgba(0,0,0,.7)'; ctx.fillText(c.n, sx + 1, sy - 9); ctx.fillStyle = '#fff'; ctx.fillText(c.n, sx, sy - 10);
  }
  if (me) {
    const [sx, sy] = toS(me.x, me.y); ctx.strokeStyle = '#fff'; ctx.lineWidth = 2; ctx.beginPath(); ctx.arc(sx, sy, 11, 0, 7); ctx.stroke();
    ctx.font = '700 13px Inter,sans-serif'; ctx.textAlign = 'left'; ctx.fillStyle = '#fff'; ctx.fillText('Tu app: ' + cur.name, sx + 16, sy + 4);
  }
}

// Panel de comparación: se llena primero y solo se muestra si tiene contenido (error del prototipo)
let cmpToken = 0;
async function openCompare(b) {
  const token = ++cmpToken;
  try {
    const C = await API.compare(cur.id, b.id);
    if (token !== cmpToken || cmp !== b || view !== 'gal') return;
    openPanel(() => cmpPanel(b, C));
  } catch (err) { console.error(err); if (token === cmpToken) panel.style.display = 'none'; }
}

function cmpPanel(b, C) {
  const A = C.a, B = C.b, chips = arr => arr.map(p => `<span class="chip">${esc(pl(p))}</span>`).join('') || '<span class="k">Ninguno</span>';
  const row = (t, x, y) => `<div>${t}</div><div class="v${x > y ? ' w' : ''}">${x}</div><div class="v${y > x ? ' w' : ''}">${y}</div>`;
  panel.innerHTML = `<h3>Comparación</h3><div class="k">${esc(cur.name)} frente a ${esc(B.name)} · ${esc(B.cat_name)}</div>
  <h4>Se parecen en un ${pct(C.similarity)}</h4>
  <div class="cmp"><div class="h"></div><div class="h v">Tu app</div><div class="h v">Esta app</div>${row('Puntaje de riesgo', cur.score.value, B.score)}${row('Permisos excesivos', cur.stats_valid ? cur.permissions.excessive.length : '—', cur.stats_valid ? B.excessive : '—')}${row('Rastreadores', A.trackers, B.trackers)}${row('Datos expuestos', A.secrets, B.secrets)}${row('Caminos de datos', A.leaks, B.leaks)}${row('Riesgos con evidencia', A.risks ?? '—', B.risks ?? '—')}${row('Config. insegura', A.config, B.config)}</div>
  <h4>Permisos que comparten</h4><div class="chips">${chips(C.shared)}</div>
  <h4>Solo los pide tu app</h4><div class="chips">${chips(C.only_a)}</div>
  <h4>Solo los pide esta app</h4><div class="chips">${chips(C.only_b)}</div>
  <div style="display:grid;gap:8px;margin-top:18px"><button id="full">Ver informe completo de ${esc(B.name)}</button><button id="cls">Cerrar comparación</button></div>`;
  $('full').onclick = () => openAppById(b.id);
  $('cls').onclick = () => { cmp = null; panel.style.display = 'none'; draw(); };
}
