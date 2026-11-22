// Estado, navegación, inicio (subida real y progreso) e interacción con el lienzo.
'use strict';
const cv = $('cv'), ctx = cv.getContext('2d'), tip = $('tip'), panel = $('panel');
let cur = null, view = 'home', W = 0, H = 0, dpr = 1, G = null, anim = 1, selNode = null, hovNode = null, hover = null,
  cam = {k: 1, ox: 0, oy: 0}, cmp = null, needCenter = true, kbdNode = null, busy = false;
const STEP_LABELS = ['Descomprimiendo el APK…', 'Leyendo el AndroidManifest.xml…', 'Buscando rastreadores…',
  'Buscando datos expuestos…', 'Recorriendo el grafo de llamadas…', 'Deduciendo qué puede saber de ti…'];
const ERR_SUB = {
  invalid_apk: 'Revisa que sea el archivo .apk de una app de Android (no .apks ni .xapk).',
  too_large: 'Prueba con una app más pequeña.',
  analysis_failed: 'El código puede estar protegido, ofuscado o dañado. Prueba con otra app.',
};

// ================= Inicio =================
async function init() {
  try {
    const [kbDoc, cats] = await Promise.all([API.knowledge(), API.categories()]);
    kbDoc.nodes.forEach(n => N[n.id] = {id: n.id, l: n.label, layer: n.layer, from: n.from || [], op: n.op || 'or', d: n.desc || '', api: n.api, android: n.android});
    ORDER = kbDoc.order;
    cats.forEach(c => CATS[c.id] = {id: c.id, n: c.name, c: c.color});
    $('upCat').insertAdjacentHTML('beforeend', cats.map(c => `<option value="${c.id}">${esc(c.name)}</option>`).join(''));
    await refreshBase();
  } catch (err) {
    console.error(err);
    showError('analysis_failed', 'No se pudo conectar con el servidor de análisis.', '¿Está corriendo uvicorn backend.main:app?');
  }
}

// ================= Base de comparación: Demostración o Mis apps =================
// Recarga lo que depende de la base activa: tamaños, galaxia y la lista del inicio.
async function refreshBase() {
  const [b, gal, list] = await Promise.all([API.bases(), API.galaxy(), API.demos()]);
  BASES = b;
  setGalaxy(gal);
  renderSwitches();
  renderHomeList(list);
}
function renderSwitches() {
  const opts = [['demo', 'Demostración'], ['mine', 'Mis apps']];
  document.querySelectorAll('[data-sw]').forEach(el => el.innerHTML = opts.map(([id, l]) =>
    `<button role="radio" aria-checked="${BASE === id}" data-base="${id}">${l}<span>${BASES[id].size}</span></button>`).join(''));
  const m = BASES.mine.size;
  $('baseNote').textContent = BASE === 'demo'
    ? `Las apps se comparan con ${BASES.demo.size} apps simuladas (datos de demostración). Las APKs que subas se guardan igual en «Mis apps».`
    : m ? `Las apps se comparan solo con ${m === 1 ? 'la app real que has subido' : `las ${m} apps reales que has subido`}.`
      : 'Tu base está vacía: cada APK que subas se agrega aquí.';
  $('galInfo').textContent = BASE === 'demo' ? 'Comparación con datos de demostración (apps simuladas).'
    : `Comparación con tus apps (${m}).`;
}
function renderHomeList(list) {
  const risk = s => s >= 60 ? 'alto' : s >= 30 ? 'medio' : 'bajo';
  if (BASE === 'demo') {
    $('listTitle').textContent = 'Apps de ejemplo';
    $('demoNote').textContent = 'Apps simuladas del dataset de demostración, generadas para mostrar la interfaz.';
    $('demos').innerHTML = list.map(a => `<button class="demo" data-id="${esc(a.id)}">${esc(a.name)}.apk<span>${esc(a.cat_name)} · riesgo ${risk(a.score)}</span></button>`).join('');
  } else {
    $('listTitle').textContent = `Tus apps (${list.length})`;
    $('demoNote').textContent = 'Solo se guarda el resultado del análisis de cada APK, nunca el archivo.';
    $('demos').innerHTML = list.length
      ? list.map(a => `<button class="demo" data-id="${esc(a.id)}">${esc(a.name)}.apk<span>${esc(a.cat_name)} · riesgo ${risk(a.score)}${a.added ? ' · ' + esc(a.added) : ''}</span></button>`).join('')
      : '<div class="empty">Aún no has agregado apps. Sube arriba la primera APK de tu celular: se guardará aquí y aparecerá en la galaxia.</div>';
  }
}
document.addEventListener('click', e => { const b = e.target.closest('[data-sw] button'); if (b && b.dataset.base !== BASE) setBase(b.dataset.base); });
async function setBase(b) {
  BASE = b; saveBase(); cmp = null; cmpToken++;
  try {
    await refreshBase();
    if (!cur) return;
    if (cur.synthetic && BASE === 'mine') { cur = null; resetHome(); show('home'); return; }  // una app simulada no se compara con tus apps
    const v = view;
    setCurrent(await API.app(cur.id));
    needCenter = true;
    renderReport();
    show(v);
  } catch (err) { console.error(err); }
}
async function removeFromMine(id) {
  await API.removeMine(id);
  await refreshBase();
  if (BASE === 'mine' || !cur) { cur = null; resetHome(); show('home'); }
  else { setCurrent(await API.app(id)); renderReport(); }
}
$('demos').onclick = e => { const b = e.target.closest('.demo'); if (b) openAppById(b.dataset.id); };
$('again').onclick = () => { resetHome(); show('home'); };
$('center').onclick = () => { if (me) { centerOn(me); draw(); } };
$('tabs').onclick = e => { const b = e.target.closest('button'); if (b) show(b.dataset.v); };
$('pick').onclick = () => $('file').click();
$('file').onchange = e => { const f = e.target.files[0]; e.target.value = ''; if (f) upload(f); };
$('retry').onclick = () => resetHome();
const drop = $('drop');
['dragenter', 'dragover'].forEach(t => drop.addEventListener(t, e => { e.preventDefault(); drop.classList.add('over-drop'); }));
['dragleave', 'drop'].forEach(t => drop.addEventListener(t, e => { e.preventDefault(); drop.classList.remove('over-drop'); }));
drop.addEventListener('drop', e => { const f = e.dataTransfer.files[0]; if (f) upload(f); });
// soltar fuera de la zona no debe abrir el archivo en el navegador
window.addEventListener('dragover', e => e.preventDefault());
window.addEventListener('drop', e => e.preventDefault());

function resetHome() { $('drop').hidden = false; $('prog').hidden = true; $('err').hidden = true; busy = false; }
function showError(code, msg, sub) {
  $('drop').hidden = true; $('prog').hidden = true; $('err').hidden = false;
  $('errMsg').textContent = msg || {invalid_apk: 'Ese archivo no es un APK válido', too_large: 'El archivo pesa más de 200 MB'}[code] || 'No pudimos analizar esta app (puede estar protegida u ofuscada)';
  $('errSub').textContent = sub || ERR_SUB[code] || '';
  busy = false;
}
function setProgress(step, label) {
  const total = STEP_LABELS.length, s = Math.max(1, Math.min(total, step));
  $('progLabel').textContent = label || STEP_LABELS[s - 1];
  $('progBar').firstElementChild.style.width = Math.round(s / total * 100) + '%';
  $('progBar').setAttribute('aria-valuenow', s);
  $('progSteps').innerHTML = STEP_LABELS.map((t, i) => `<li class="${i + 1 < s ? 'ok' : i + 1 === s ? 'on' : ''}">${esc(t)}${i + 1 < s ? ' ✓' : ''}</li>`).join('');
}

async function upload(file) {
  if (busy) return;
  if (!/\.apk$/i.test(file.name)) return showError('invalid_apk');
  if (file.size > 200 * 1024 * 1024) return showError('too_large');
  busy = true;
  $('drop').hidden = true; $('err').hidden = true; $('prog').hidden = false; setProgress(1);
  const job = (crypto.randomUUID ? crypto.randomUUID() : String(Math.random()).slice(2)).replace(/-/g, '');
  let last = 1;
  const poll = setInterval(async () => {
    try { const p = await API.progress(job); if (p.step && p.step >= last) { last = p.step; setProgress(p.step, p.label); } } catch (e) { /* se reintenta */ }
  }, 500);
  try {
    const R = await API.analyze(file, job);
    clearInterval(poll);
    setProgress(6);
    busy = false;
    await refreshBase();   // la app se agregó a «Mis apps»: cambian los tamaños y, en esa base, la galaxia
    openApp(R);
    resetHome();
  } catch (err) {
    clearInterval(poll);
    if (!err.code) console.error(err);   // los errores esperados (APK inválido, muy grande…) solo se muestran en la tarjeta
    showError(err.code, null, null);
  }
}

// ================= Navegación =================
function setCurrent(R) { cur = R; G = null; cmp = null; selNode = null; galaxyForCurrent(); }
async function openAppById(id) {
  try { openApp(await API.app(id)); } catch (err) { console.error(err); }
}
function openApp(R) { setCurrent(R); needCenter = true; cam = {k: 1, ox: 0, oy: 0}; renderReport(); show('report'); }
function show(v) {
  if (v !== 'home' && !cur) v = 'home';
  view = v;
  $('home').hidden = v !== 'home'; $('report').hidden = v !== 'report';
  $('tabs').hidden = v === 'home'; $('again').hidden = v === 'home';
  document.querySelectorAll('#tabs button').forEach(b => b.setAttribute('aria-selected', b.dataset.v === v));
  const canvas = v === 'const' || v === 'gal'; cv.style.display = canvas ? 'block' : 'none';
  $('overConst').style.display = v === 'const' ? 'grid' : 'none'; $('overGal').style.display = v === 'gal' ? 'grid' : 'none';
  panel.style.display = 'none'; panel.scrollTop = 0; tip.style.display = 'none';
  if (v === 'report') $('report').scrollTop = 0;
  if (canvas && cur) {
    size();
    if (v === 'const') { build(cur); selNode = null; kbdNode = null; openPanel(appPanel); startAnim(); }
    else { if (needCenter) { centerOn(me); needCenter = false; } if (cmp) openCompare(cmp); draw(); }
  }
}
// El panel nunca se muestra vacío: se llena primero y solo se hace visible si tiene contenido.
function openPanel(fn) {
  try { fn(); panel.scrollTop = 0; panel.style.display = panel.innerHTML.trim() ? 'block' : 'none'; }
  catch (err) { console.error(err); panel.style.display = 'none'; }
}

// ================= Lienzo =================
function size() { dpr = window.devicePixelRatio || 1; W = cv.clientWidth; H = cv.clientHeight; if (!W) return; cv.width = W * dpr; cv.height = H * dpr; if (G) layout(); draw(); }
function draw() {
  if (!W) return; ctx.setTransform(dpr, 0, 0, dpr, 0, 0); ctx.clearRect(0, 0, W, H);
  try { if (view === 'gal') drawGal(); else if (view === 'const' && G) drawConst(); } catch (err) { console.error(err); }
}

// ================= Interacción =================
function hit(mx, my) {
  if (view === 'gal') {
    let b = null, bd = 100;
    for (const a of GAL.points) { const [sx, sy] = toS(a.x, a.y), d = (sx - mx) ** 2 + (sy - my) ** 2; if (d < bd) { bd = d; b = a; } }
    if (me && me.isNew) { const [sx, sy] = toS(me.x, me.y); if ((sx - mx) ** 2 + (sy - my) ** 2 < bd) b = me; }
    return b;
  }
  if (!G) return null; let b = null, bd = 196;
  for (const n of G.nodes) { const d = (n.x - mx) ** 2 + (n.y - my) ** 2; if (d < bd) { bd = d; b = n.id; } }
  return b;
}
const loc = e => { const r = cv.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; };
let down = null, moved = false;
cv.addEventListener('pointerdown', e => { down = {x: e.clientX, y: e.clientY, ox: cam.ox, oy: cam.oy}; moved = false; cv.setPointerCapture(e.pointerId); });
cv.addEventListener('pointermove', e => {
  const [mx, my] = loc(e);
  if (down && view === 'gal') { const dx = e.clientX - down.x, dy = e.clientY - down.y; if (Math.abs(dx) + Math.abs(dy) > 4) { moved = true; cam.ox = down.ox + dx; cam.oy = down.oy + dy; tip.style.display = 'none'; draw(); return; } }
  const h = hit(mx, my);
  if (view === 'gal') {
    if (h !== hover) { hover = h; draw(); }
    if (h) {
      const c = CATS[h.cat];
      tip.style.display = 'block'; tip.innerHTML = `<b>${esc(h.name)}</b>${esc(c ? c.n : '')} · ${h.perms_count} permisos · ${h.trackers_count} rastreadores`;
      tip.style.left = Math.min(e.clientX + 14, innerWidth - 260) + 'px'; tip.style.top = (e.clientY + 14) + 'px';
    } else tip.style.display = 'none';
  } else { if (h !== hovNode) { hovNode = h; draw(); } cv.style.cursor = h ? 'pointer' : 'default'; }
});
cv.addEventListener('pointerup', e => {
  const [mx, my] = loc(e);
  if (down && !moved) {
    const h = hit(mx, my);
    if (view === 'gal') {
      if (h && h !== me && h.id !== cur.id) { cmp = h; openCompare(h); }
      else if (!h) { cmp = null; cmpToken++; panel.style.display = 'none'; }
      draw();
    } else if (view === 'const') {
      if (h) { selNode = h; openPanel(() => nodePanel(h)); } else { selNode = null; openPanel(appPanel); }
      draw();
    }
  }
  down = null;
});
cv.addEventListener('pointerleave', () => { hovNode = null; hover = null; tip.style.display = 'none'; draw(); });
cv.addEventListener('wheel', e => {
  if (view !== 'gal') return; e.preventDefault();
  const [mx, my] = loc(e), f = Math.exp(-e.deltaY * .0015), nk = Math.min(12, Math.max(.6, cam.k * f)), r = nk / cam.k;
  const g = gx(); cam.ox = mx - g.cx - (mx - g.cx - cam.ox) * r; cam.oy = my - g.cy - (my - g.cy - cam.oy) * r; cam.k = nk; draw();
}, {passive: false});
// Teclado en la constelación: Tab / flechas recorren los nodos, Enter abre el panel, Escape vuelve al resumen
cv.addEventListener('keydown', e => {
  if (view !== 'const' || !G) return;
  const ids = [...G.nodes].sort((a, b) => a.n.layer - b.n.layer || a.ang - b.ang).map(n => n.id);
  const i = ids.indexOf(kbdNode);
  if (e.key === 'Tab' || e.key === 'ArrowRight' || e.key === 'ArrowLeft') {
    const back = e.shiftKey || e.key === 'ArrowLeft';
    if (e.key === 'Tab' && ((back && i <= 0) || (!back && i === ids.length - 1))) { kbdNode = null; hovNode = null; draw(); return; }
    e.preventDefault();
    kbdNode = ids[back ? (i <= 0 ? ids.length - 1 : i - 1) : (i + 1) % ids.length]; hovNode = kbdNode; draw();
  } else if (e.key === 'Enter' && kbdNode) { selNode = kbdNode; openPanel(() => nodePanel(kbdNode)); draw(); }
  else if (e.key === 'Escape') { selNode = null; kbdNode = null; hovNode = null; openPanel(appPanel); draw(); }
});
cv.addEventListener('blur', () => { if (view === 'const') { hovNode = null; draw(); } });
// Modo exposición (oculto): tecla M
window.addEventListener('keydown', e => {
  if ((e.key === 'm' || e.key === 'M') && !e.ctrlKey && !e.metaKey && !e.altKey && !/input|select|textarea/i.test(e.target.tagName)) document.body.classList.toggle('expo-on');
});
const ro = new ResizeObserver(() => { if (view === 'const' || view === 'gal') size(); }); ro.observe(document.body);

init();
