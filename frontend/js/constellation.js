// Pestaña 2 · Qué sabe de ti (SPEC 9.4). Geometría, dibujo y animación idénticos al prototipo;
// los nodos, aristas, cadenas y predicciones vienen del backend (graph y predictions del AnalysisResult).
'use strict';
const LCOL = ['#4FD1FF', '#7CFF6B', '#FFC857', '#FF5C8A'];
const SDKCOL = '#FF9F43';   // código de otra empresa dentro de la app (sdk_access)
const col = n => n.pred ? '#C792FF' : n.kind === 'sdk' ? (n.firstParty ? '#8b93a7' : SDKCOL) : LCOL[n.n.layer];

function build(R) {
  const pred = R.predictions.map(x => ({p: x.perm, prob: x.prob, step: x.step, given: x.given, latent: x.latent, unlocks: x.unlocks, joint: x.joint}));
  // nodos que solo existen en esta app (un SDK que lee datos): no están en la base de conocimiento
  R.graph.nodes.filter(n => n.kind === 'sdk' && !N[n.id]).forEach(n => N[n.id] = {id: n.id, l: n.label, layer: 3, from: n.from, op: 'or', d: ''});
  const nodes = R.graph.nodes.filter(n => N[n.id]).map(n => {
    const isPred = n.status === 'predicted';
    return {id: n.id, n: N[n.id], pred: isPred, step: isPred ? n.step : 0, chain: n.chain || [n.id],
      status: n.status, level: n.level, requires: n.requires, evidence: n.evidence || [], note: n.note,
      kind: n.kind, reads: n.reads || [], firstParty: n.first_party, owner: n.owner, type: n.type,
      pr: isPred && n.layer === 0 ? pred.find(x => x.p === n.id) : null};
  });
  const idx = {};
  nodes.forEach(n => idx[n.id] = n);
  const edges = R.graph.edges.filter(([a, b]) => (a === 'APP' || idx[a]) && idx[b]);
  G = {app: R, pred, nodes, idx, edges};
  layout();
}

// nodos que un permiso predicho "desbloquea" (lo nuevo que la app podría saber) — calculado en el backend
function unlocks(id) { const x = G.pred.find(y => y.p === id); return x ? x.unlocks.filter(u => G.idx[u]) : []; }

function layout() {
  const wide = W > 760; let cx, cy, R;
  if (wide) { const pw = 370, lw = W > 1100 ? 340 : 0, av = W - pw - lw; cx = lw + av / 2; cy = lw ? H / 2 : H / 2 + 90; R = Math.max(60, Math.min(av - 280, H - (lw ? 90 : 260)) * .5); }
  else { const top = 96, bot = H * .44 + 16; R = Math.max(50, Math.min(W / 2 - 24, (H - top - bot) / 2 - 10)); cx = W / 2; cy = top + (H - top - bot) / 2; }
  G.cx = cx; G.cy = cy; G.R = R;
  for (let L = 0; L < 4; L++) {
    const ls = G.nodes.filter(n => n.n.layer === L);
    ls.forEach(n => {
      if (L === 0) n.a = ORDER.indexOf(n.id);
      else { // baricentro angular de sus premisas
        const ps = n.n.from.map(f => G.idx[f]).filter(Boolean);
        n.a = Math.atan2(ps.reduce((s, p) => s + Math.sin(p.ang), 0), ps.reduce((s, p) => s + Math.cos(p.ang), 0));
      }
    });
    ls.sort((x, y) => x.a - y.a);
    ls.forEach((n, i) => { n.ang = -Math.PI / 2 + L * .35 + i / ls.length * Math.PI * 2; const r = R * [.3, .55, .78, 1][L]; n.x = cx + Math.cos(n.ang) * r; n.y = cy + Math.sin(n.ang) * r; });
  }
}

// cierre hacia arriba (ancestros) y hacia abajo (descendientes) en el grafo de deducción
function lineage(id) {
  const up = new Set([id]), dn = new Set([id]); let ch = true;
  while (ch) { ch = false; for (const [a, b] of G.edges) { if (up.has(b) && !up.has(a)) { up.add(a); ch = true; } if (dn.has(a) && !dn.has(b)) { dn.add(b); ch = true; } } }
  // seleccionar q₁ resalta también q₂ y lo que desbloquea (q₁ → q₂ ya es una arista)
  return new Set([...up, ...dn]);
}

function drawConst() {
  // ⚠ el progreso se limita a [0, 1]: un valor negativo daría un radio negativo en ctx.arc (error del prototipo)
  const t = Math.max(0, Math.min(1, anim));
  const e = RM ? 1 : Math.max(0, Math.min(1, 1 - Math.pow(1 - t, 3)));
  const P = n => n === 'APP' ? [G.cx, G.cy] : [G.cx + (G.idx[n].x - G.cx) * e, G.cy + (G.idx[n].y - G.cy) * e];
  const foc = hovNode || selNode, lin = foc ? lineage(foc) : null;
  ctx.strokeStyle = '#161a28'; ctx.lineWidth = 1;
  [.3, .55, .78, 1].forEach(f => { ctx.beginPath(); ctx.arc(G.cx, G.cy, Math.max(.01, G.R * f * e + .01), 0, 7); ctx.stroke(); });
  for (const [a, b] of G.edges) {
    const [x1, y1] = P(a), [x2, y2] = P(b), on = !lin || (lin.has(b) && (a === 'APP' || lin.has(a))), pr = G.idx[b].pred;
    ctx.globalAlpha = on ? (lin ? .9 : .35) : .05; ctx.strokeStyle = col(G.idx[b]); ctx.lineWidth = lin && on ? 1.8 : 1; ctx.setLineDash(pr ? [4, 4] : []);
    ctx.beginPath(); ctx.moveTo(x1, y1); ctx.quadraticCurveTo((x1 + x2) / 2 + (G.cy - (y1 + y2) / 2) * .12, (y1 + y2) / 2 - (G.cx - (x1 + x2) / 2) * .12, x2, y2); ctx.stroke();
  }
  const ac = CATS[G.app.category.id] ? CATS[G.app.category.id].c : '#fff';
  ctx.setLineDash([]); ctx.globalAlpha = 1; ctx.fillStyle = ac; ctx.shadowColor = ac; ctx.shadowBlur = 24; ctx.beginPath(); ctx.arc(G.cx, G.cy, 14, 0, 7); ctx.fill(); ctx.shadowBlur = 0;
  ctx.font = '700 12px Inter,sans-serif'; ctx.textAlign = 'center'; ctx.fillStyle = '#fff'; ctx.fillText(G.app.name, G.cx, G.cy + 30);
  const labels = [];
  for (const n of G.nodes) {
    const [x, y] = P(n.id), on = !lin || lin.has(n.id), c = col(n), r = n.n.layer === 3 ? 8 : 6.5; ctx.globalAlpha = on ? 1 : .15;
    if (n.pred) { ctx.strokeStyle = c; ctx.lineWidth = 2; ctx.setLineDash([3, 3]); ctx.beginPath(); ctx.arc(x, y, n.id === foc ? r + 3 : r, 0, 7); ctx.stroke(); ctx.setLineDash([]); }
    else {
      ctx.fillStyle = c; ctx.shadowColor = c; ctx.shadowBlur = n.id === foc ? 20 : 8; ctx.beginPath();
      const rr = n.id === foc ? r + 3 : r;
      if (n.kind === 'sdk') { const d = rr * 1.25; ctx.moveTo(x, y - d); ctx.lineTo(x + d, y); ctx.lineTo(x, y + d); ctx.lineTo(x - d, y); ctx.closePath(); }  // rombo: código de una empresa
      else ctx.arc(x, y, rr, 0, 7);
      ctx.fill(); ctx.shadowBlur = 0;
    }
    if (n.id === kbdNode && document.activeElement === cv) { ctx.strokeStyle = '#4FD1FF'; ctx.lineWidth = 2; ctx.beginPath(); ctx.arc(x, y, r + 6, 0, 7); ctx.stroke(); }
    if (e > .9 && (W > 760 || (lin ? lin.has(n.id) : n.n.layer === 3))) labels.push({n, x, y, on});
  }
  // Etiquetas sin solaparse (Fase 3, AUDITORIA.md): con apps reales hay 10+ permisos y datos y los textos
  // se pisaban. Se colocan por prioridad (lo enfocado, luego capas altas) y se omite la que choca con otra;
  // las omitidas aparecen al pasar el cursor, porque lo enfocado va primero.
  const prio = l => (l.n.id === foc ? -2 : lin && lin.has(l.n.id) ? -1 : 0) * 10 + (3 - l.n.n.layer);
  labels.sort((a, b) => prio(a) - prio(b));
  const placed = [], right = (W > 760 ? W - 360 : W) - 6;
  G.hidden = 0;
  for (const {n, x, y, on} of labels) {
    const ca = Math.cos(n.ang); ctx.textAlign = ca > .2 ? 'left' : ca < -.2 ? 'right' : 'center';
    ctx.font = (n.pred ? 'italic ' : '') + (n.n.layer === 3 ? '700 ' : '500 ') + '12px Inter,sans-serif';
    // la etiqueta no debe salirse del lienzo ni quedar debajo del panel derecho
    let tx = x + Math.cos(n.ang) * 14; const tw = ctx.measureText(n.n.l).width;
    if (ctx.textAlign === 'left' && tx + tw > right) tx = Math.max(6, right - tw);
    else if (ctx.textAlign === 'right' && tx - tw < 6) tx = Math.min(right, 6 + tw);
    else if (ctx.textAlign === 'center') tx = Math.min(right - tw / 2, Math.max(6 + tw / 2, tx));
    const ty = y + Math.sin(n.ang) * 14 + (Math.abs(ca) <= .2 ? (Math.sin(n.ang) > 0 ? 8 : -2) : 4);
    const x0 = ctx.textAlign === 'left' ? tx : ctx.textAlign === 'right' ? tx - tw : tx - tw / 2;
    const box = [x0 - 2, ty - 11, x0 + tw + 2, ty + 3];
    const forced = n.id === foc;
    if (!forced && placed.some(b => box[0] < b[2] && box[2] > b[0] && box[1] < b[3] && box[3] > b[1])) { G.hidden++; continue; }
    placed.push(box);
    ctx.globalAlpha = on ? 1 : .15; ctx.fillStyle = n.pred ? '#ddc4ff' : '#e9ecf5';
    ctx.fillText(n.n.l, tx, ty);
  }
  ctx.globalAlpha = 1;
}

function startAnim() {
  if (RM) { anim = 1; draw(); return; }
  anim = 0; const t0 = performance.now();
  const step = now => { anim = Math.max(0, Math.min(1, ((now || performance.now()) - t0) / 700)); draw(); if (anim < 1 && view === 'const') requestAnimationFrame(step); };
  requestAnimationFrame(step);
}

// ================= Panel de la constelación (4 estados) =================
function appPanel() {
  const a = G.app, cnt = L => G.nodes.filter(n => n.n.layer === L && !n.pred).length;
  const sdks = G.nodes.filter(n => n.kind === 'sdk'), nSdk = sdks.length;
  const why = x => x.step === 1
    ? `El ${pct(x.prob)} de las apps de su categoría ya lo pide${cur.dataset_synthetic ? ' (datos simulados)' : ''}.${x.latent ? ' Además, la app ya contiene código que usa esa función (sin el permiso, Android la bloquea).' : ''}`
    : `El ${pct(x.prob)} de las apps de su categoría que piden ${esc(pl(x.given))} también piden este.`;
  panel.innerHTML = `<h3>${esc(a.name)}</h3><div class="k">Haz clic en cualquier círculo para ver por qué la app podría saberlo.</div>
  <h4>Con los permisos que ya tiene</h4><div class="math">${cnt(0)} permisos declarados → ${cnt(1)} datos que podría obtener → ${cnt(2)} inferencias posibles → ${cnt(3) - nSdk} riesgos</div>
  ${nSdk ? `<h4>Código de otras empresas que lee tus datos</h4><div class="k">Todo el código de una app comparte sus permisos: lo que le das a la app también lo tienen los SDKs que lleva dentro. En el mapa son los rombos naranjas.</div>${sdks.map(n => `<div class="item" style="border-left-color:${col(n)}"><b>${esc(n.n.l)}</b>${n.firstParty ? `<span class="tag">de la misma empresa: ${esc(n.owner)}</span>` : `<span class="tag">${esc(n.type || '')}</span>`}<div class="k">Lee: ${n.reads.map(r => esc(r.label.toLowerCase())).join(', ')}.</div><button class="lnk" data-go="${esc(n.id)}">Ver en el mapa</button></div>`).join('')}` : ''}
  <div class="k" style="margin-top:6px">Cada nivel es menos seguro que el anterior: los permisos están en el APK; los datos dependen de que se los des; las inferencias requieren procesar datos durante tiempo; los riesgos dependen de lo que haga la empresa.</div>
  <h4>Lo que podría pedirte en próximas actualizaciones</h4>
  ${G.pred.length ? G.pred.map(x => `<div class="item" style="border-left-color:var(--vi)"><b>Actualización ${x.step}: ${esc(pl(x.p))}</b><div class="k">${why(x)} ${(n => n ? `Le permitiría saber ${n} ${n === 1 ? 'cosa nueva' : 'cosas nuevas'} sobre ti.` : '')(unlocks(x.p).length)}</div><button class="lnk" data-go="${x.p}">Ver en el mapa</button></div>`).join('') : (a.insufficient ? `<span class="k">Aún no hay suficientes apps de ${esc(a.category.name.toLowerCase())} en tu base para calcular probabilidades (${a.insufficient.n} de ${a.insufficient.min}).</span>` : '<span class="k">No se esperan nuevos permisos para esta app.</span>')}
  ${G.pred.length && !a.insufficient ? `<p class="note" style="margin-top:14px">${a.base.id === 'demo' ? 'Probabilidades calculadas con datos de demostración.' : `Probabilidades calculadas con tus ${a.base.size} apps.`}</p>` : ''}`;
  wire();
}
function wire() { panel.querySelectorAll('[data-go]').forEach(b => b.onclick = () => { selNode = b.dataset.go; openPanel(() => nodePanel(selNode)); draw(); }); }
function ancestors(id) { const up = new Set([id]); let ch = true; while (ch) { ch = false; for (const [a, b] of G.edges) if (up.has(b) && !up.has(a)) { up.add(a); ch = true; } } return up; }

function nodePanel(id) {
  const n = G.idx[id], k = N[id], L = k.layer, tipo = ['Hecho · permiso declarado', 'Capacidad técnica · dato que podría obtener', 'Inferencia posible', 'Riesgo · depende de la empresa'][L];
  const regla = L === 0 ? esc(k.api) : `${esc(k.l)} ⇐ ${k.from.map(f => esc(pl(f))).join(k.op === 'and' ? ' <b>∧</b> ' : ' <b>∨</b> ')}<div class="k" style="margin-top:6px">${k.op === 'and' ? 'Se necesitan todas las condiciones a la vez (∧ = "y").' : 'Basta con una de las condiciones (∨ = "o").'}</div>`;
  const chainH = L ? `<h4>${n.pred ? 'Cómo lo deduciría' : 'Cómo lo deduce'}</h4><ol class="chain">${n.chain.map(c => `<li>${esc(pl(c))}</li>`).join('')}</ol>` : '';
  const lnk = arr => arr.map(u => `<button class="lnk" data-go="${u}">${esc(pl(u))}</button>`).join('');
  let head, body;
  if (n.kind === 'sdk') {
    head = `<span class="badge" style="background:${col(n)}22;color:${col(n)}">Código de ${n.firstParty ? `la misma empresa (${esc(n.owner)})` : 'otra empresa'} · ${esc(n.type || 'SDK')}</span>
      <div class="k" style="margin-top:6px">Es un SDK que va dentro de ${esc(G.app.name)}. En Android todo el código de una app comparte sus permisos: si le das un permiso a la app, este SDK también puede usarlo.</div>`;
    body = `<h4>Qué datos lee su código</h4>${n.reads.map(r => `<div class="item" style="border-left-color:${col(n)}"><b>${esc(r.label)}</b><div class="k">${r.n_classes} ${r.n_classes === 1 ? 'clase' : 'clases'} de este SDK llaman a la función que lo lee, p. ej. <code>${esc(r.examples[0])}</code>.</div><div class="chips">${lnk(r.data)}</div></div>`).join('')}
      <h4>Qué significa y qué no</h4><div class="k">Es evidencia del código: la llamada existe en el APK. No prueba que se ejecute siempre ni que el dato se envíe a la empresa; eso depende de cómo la app configure el SDK y de su política de privacidad.${n.firstParty ? '' : ' Lo que sí muestra es que una empresa distinta de la que publica la app tiene acceso técnico a ese dato en tu teléfono.'}</div>`;
    panel.innerHTML = `<button id="pa">← Resumen</button><h3 style="margin-top:14px">${esc(n.n.l)}</h3>${head}${body}`;
    $('pa').onclick = () => { selNode = null; openPanel(appPanel); draw(); };
    wire(); return;
  }
  if (n.pred && L === 0) {
    const x = n.pr, un = unlocks(id), nxt = G.pred.find(y => y.given === id);
    head = `<span class="badge">Predicho · posible actualización ${x.step}</span>`;
    const ld = (cur.permissions.latent_detail || []).find(d => d.id === x.p);
    const why1 = x.latent ? `Es una estimación: el ${pct(x.prob)} de las apps de su categoría ya lo pide${cur.dataset_synthetic ? ' (datos simulados)' : ''}. Además, la app contiene código que usa esa función${ld ? ` (${ld.n_classes} ${ld.n_classes === 1 ? 'clase' : 'clases'}, p. ej. <code>${esc(ld.classes[0])}</code>)` : ''}; sin el permiso, Android la bloquea.`
      : `Es lo que podría pedirte en su próxima actualización: el ${pct(x.prob)} de las apps de su categoría ya lo pide.`;
    body = `<div>Esta app <b>todavía no</b> te pide este permiso. ${x.step === 1 ? why1 : `Podría llegar en una actualización posterior, después de conseguir <b>${esc(pl(x.given))}</b>: el ${pct(x.prob)} de las apps de su categoría que piden ese permiso también piden este.`}</div>
    <h4>Qué significa</h4><div>${esc(k.d)}</div>
    <h4>Qué podría saber de ti con él</h4><div class="chips">${lnk(un) || '<span class="k">Nada nuevo por sí solo.</span>'}</div>
    ${nxt ? `<h4>Y después de esa actualización…</h4><div class="item" style="border-left-color:var(--vi)"><b>Actualización 2: ${esc(pl(nxt.p))}</b><div class="k">Si consigue este permiso, la siguiente actualización podría pedir ${esc(pl(nxt.p))}: el ${pct(nxt.prob)} de las apps de su categoría que ya lo tienen también lo piden. Que ocurran las dos cosas es menos probable: ≈ ${pct(nxt.joint || 0)}.</div><button class="lnk" data-go="${nxt.p}">Ver actualización 2</button></div>` : ''}
    ${x.step === 2 ? `<h4>Antes tendría que llegar</h4><div class="chips">${lnk([x.given])}</div>` : ''}`;
  } else if (n.pred) {
    const need = G.pred.filter(x => ancestors(id).has(x.p)).map(x => x.p);
    head = `<span class="badge">Predicho · llegaría con la actualización ${n.step}</span>`;
    body = `<div>Hoy la app <b>no puede</b> saber esto. Podría saberlo si en una próxima actualización consigue:</div><div class="chips" style="margin-top:8px">${lnk(need)}</div>
    <h4>Qué significa</h4><div>${esc(k.d)}</div>${chainH}`;
  } else {
    const what = [
      'Está declarado en el AndroidManifest.xml. Declararlo no significa que se lo hayas concedido ni que lo use.',
      'La app puede obtener este dato si tiene el permiso. Que pueda no prueba que lo haga.',
      'La app no lee este dato directamente: se podría deducir procesando datos acumulados.',
      'No depende solo de la app: depende de lo que la empresa haga con los datos. El APK solo muestra que es posible.'][L];
    head = `<span class="badge lvl${L}">${tipo}</span><div class="k" style="margin-top:6px">${what}</div>`;
    body = `<h4>Qué significa</h4><div>${esc(k.d)}</div>`
      + (n.note ? `<div class="warn" style="margin-top:10px">${esc(n.note)}</div>` : '')
      + (G.nodes.some(m => m.kind === 'sdk' && m.n.from.includes(id)) ? `<h4>También lo lee el código de</h4><div class="chips">${lnk(G.nodes.filter(m => m.kind === 'sdk' && m.n.from.includes(id)).map(m => m.id))}</div>` : '')
      + (n.requires ? `<h4>Qué haría falta además</h4><div>${esc(n.requires)}</div>` : '')
      + (L === 3 ? `<h4>Evidencia en el APK</h4><ul class="evlist">${n.evidence.map(t => `<li>${esc(t)}</li>`).join('')}</ul>` : '')
      + chainH;
  }
  panel.innerHTML = `<button id="pa">← Resumen</button><h3 style="margin-top:14px">${esc(k.l)}</h3>${head}${body}
  <details class="rule"><summary>${L ? 'Ver regla lógica' : 'Ver nombre técnico'}</summary><div class="math">${regla}</div></details>`;
  $('pa').onclick = () => { selNode = null; openPanel(appPanel); draw(); };
  wire();
}
