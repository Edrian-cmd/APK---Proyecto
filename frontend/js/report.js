// Pestaña 1 · Informe (SPEC 9.3). Misma estructura y estilos que el prototipo.
'use strict';

// Qué datos lee el código de un rastreador dentro de la app (sdk_access). Todo el código del APK comparte sus permisos.
function sdkReads(name) {
  const s = (cur.sdk_access || []).find(x => x.name === name);
  if (!s) return '';
  const ok = s.data.filter(d => d.available), no = s.data.filter(d => !d.available);
  const fmt = arr => arr.map(d => `${esc(d.label.toLowerCase())} (${d.n_classes} ${d.n_classes === 1 ? 'clase' : 'clases'})`).join(', ');
  return (ok.length ? `<div class="reads">Su código lee: <b>${fmt(ok)}</b>. Lo puede hacer porque la app tiene ese acceso.</div>` : '')
    + (no.length ? `<div class="k">Tiene código para leer ${fmt(no)}, pero la app no tiene el permiso: Android lo bloquea.</div>` : '');
}

function levelColor(v) { return v >= 60 ? 'var(--red)' : v >= 30 ? 'var(--amb)' : 'var(--gr)'; }

function renderReport() {
  const R = cur, sc = R.score.value, col = levelColor(sc);
  const lvl = R.score.label;
  const exc = R.permissions.excessive;
  const sec = (id, c, t, sub, body) => `<section class="sec" id="${id}"><h2><i style="background:${c}"></i>${t}</h2><p>${sub}</p>${body}</section>`;
  const catOpts = Object.values(CATS).map(c => `<option value="${c.id}"${c.id === R.category.id ? ' selected' : ''}>${esc(c.n)}</option>`).join('');
  const sink = l => l.sink === 'internet' ? 'internet' : `${esc(l.sink)} → internet`;
  const sinkCode = l => l.sink === 'internet' ? 'conexión de red' : `código de ${esc(l.sink)}`;
  const leakPath = l => `<details class="path"><summary>Ver el camino en el grafo de llamadas (${l.path.length} pasos)</summary><ol>${l.path.map(p => `<li>${esc(p)}</li>`).join('')}</ol></details>`;
  const analyzed = R.synthetic
    ? 'App de demostración: sus hallazgos son sintéticos, generados para mostrar la interfaz.'
    : 'Se analizaron el AndroidManifest.xml y el código descompilado (classes.dex).';
  const rawOthers = (R.permissions.raw || []).filter(p => !Object.values(N).some(n => n.layer === 0 && n.android && n.android.includes(p)));
  const sim = R.dataset_synthetic ? ' (en los datos simulados de la demostración)' : '';
  const cov = R.leaks_coverage;
  const secTot = R.secrets_total || {};
  const more = Object.entries(secTot).filter(([k]) => k !== 'cleartext_url_blocked').reduce((a, [k, n]) => a + Math.max(0, n - R.secrets.filter(s => s.kind === k).length), 0);
  const sevTag = s => s.severity ? `<span class="tag sev-${esc(s.severity)}">gravedad ${esc(s.severity)}</span>` : '';
  const permInfo = R.permissions.info || [];
  const byKind = {};
  permInfo.forEach(p => (byKind[p.kind_text] = byKind[p.kind_text] || []).push(p.short));
  const legacy = R.permissions.legacy || [];

  $('report').innerHTML = `<div class="wrap">
  <div class="head"><div><div class="k">Informe de auditoría · <select class="catsel" id="catsel" aria-label="Categoría de la app (puedes corregirla)">${catOpts}</select>${R.category.suggested ? '<span class="sug" title="La categoría se dedujo comparando la app con las 7 más parecidas. Puedes corregirla.">sugerida</span>' : ''}${R.category.suggested && R.in_mine ? '<span class="cathint">revísala: así se guarda en tu base</span>' : ''}</div><h1>${esc(R.name)}.apk</h1>
    <div class="k">${analyzed}</div>
    ${R.base.id === 'demo' ? '<span class="demo-note">Comparación con datos de demostración</span>' : `<span class="mine-note">Comparado con tus apps (${R.base.size})</span>`}</div>
    <div class="score" style="border-color:${col}"><div><strong style="color:${col}">${sc}</strong><span>${esc(lvl)}<br>de 100</span></div></div></div>
  <div class="sumrow">
    <a href="#s1"><strong style="color:var(--red)">${R.insufficient || R.stats_invalid_reason ? '—' : exc.length}</strong><span>Permisos excesivos</span></a>
    <a href="#s2"><strong style="color:var(--amb)">${R.trackers.filter(t => !t.first_party).length}</strong><span>Rastreadores de otras empresas</span></a>
    <a href="#s3"><strong style="color:var(--org)">${R.secrets.length}</strong><span>Datos expuestos en el código</span></a>
    <a href="#s4"><strong style="color:var(--vi)">${R.leaks.length}</strong><span>Caminos de datos a internet</span></a>
    <a href="#s5"><strong style="color:var(--cy)">${R.config.filter(c => !c.info_only).length}</strong><span>Configuración insegura</span></a></div>
  ${!R.synthetic && (R.facts_version || 1) < 5 ? '<div class="warn" style="margin-bottom:18px">Este resultado es de un análisis anterior a las últimas correcciones (auditoría y comparación con MobSF y Exodus), así que puede tener falsos positivos u omisiones. Vuelve a subir la APK para actualizarlo.</div>' : ''}
  ${scoreBox(R)}
  ${expoBox(R)}
  ${sec('s1', 'var(--red)', 'Permisos excesivos', `Permisos que pide esta app y que la mayoría de apps de su categoría (${esc(R.category.name.toLowerCase())}) no piden.`,
    R.stats_invalid_reason === 'base_simulada' && !R.insufficient ? `<div class="warn">Esta es una app real y la base activa es de demostración (apps simuladas): no se puede decir qué es normal en su categoría. Lo que sigue es solo ilustrativo y <b>no cuenta en el puntaje</b>. Para una comparación real, usa «Mis apps» cuando tenga al menos ${R.base.min_category_apps} apps de esta categoría.</div>` + exc.map(p => `<div class="item" style="border-left-color:var(--mute)"><b>${esc(p.label)}<span class="tag">${esc(p.api)}</span></b><div class="k">Solo ${pct(p.category_freq)} de las apps simuladas de su categoría lo pide.</div></div>`).join('') : R.insufficient ? `<div class="warn">Aún hay ${R.insufficient.n} ${R.insufficient.n === 1 ? 'app' : 'apps'} de ${esc(R.category.name.toLowerCase())} en tu base; se necesitan al menos ${R.insufficient.min} para saber qué permisos son normales en esa categoría. Por ahora no se marcan permisos excesivos.</div>` : exc.map(p => `<div class="item" style="border-left-color:var(--red)"><b>${esc(p.label)}<span class="tag">${esc(p.api)}</span></b><div class="k">${esc(p.desc)} Solo ${pct(p.category_freq)} de las apps de su categoría lo pide${sim}.</div></div>`).join('') || '<div class="ok">Ningún permiso fuera de lo normal para su categoría.</div>')}
  <details style="margin:-18px 0 30px"><summary class="note" style="cursor:pointer">Ver todos sus permisos (${R.permissions.all.length})</summary><p class="note">${R.permissions.all.map(p => esc(pl(p)) + (exc.some(e => e.id === p) ? ' (excesivo)' : '')).join(' · ') || 'Ninguno sensible'}</p>${legacy.length ? `<p class="note"><b>Solo en versiones antiguas de Android (no cuentan):</b> ${legacy.map(l => `${esc(l.name.split('.').pop())} hasta Android API ${l.max_sdk}`).join(' · ')}</p>` : ''}${permInfo.length ? `<p class="note"><b>Los ${permInfo.length} permisos que declara, según quién los concede:</b></p>${Object.entries(byKind).map(([k, v]) => `<p class="note">${esc(k)} (${v.length}): ${v.map(esc).join(' · ')}</p>`).join('')}` : (rawOthers.length ? `<p class="note">Otros permisos: ${rawOthers.map(p => esc(p.replace('android.permission.', ''))).join(' · ')}</p>` : '')}<p class="note">Declarar un permiso no significa que lo tenga: los que piden tu autorización solo funcionan si se los das.</p>${(R.permissions.latent_detail || []).length ? `<p class="note"><b>Código para funciones cuyo permiso no declara</b> (sin el permiso, Android las bloquea; es una posibilidad técnica, no un uso): ${R.permissions.latent_detail.map(d => `${esc(pl(d.id))} — ${d.n_classes} ${d.n_classes === 1 ? 'clase' : 'clases'} (${d.origin === 'propio' ? 'código de la app' : 'origen no identificable, puede ser una librería'}), p. ej. <code>${esc(d.classes[0])}</code>`).join(' · ')}</p>` : ''}</details>
  ${sec('s2', 'var(--amb)', 'Rastreadores encontrados en el código', 'Librerías de otras empresas incluidas en la app. Se detectan buscando sus nombres de paquete dentro del código (16 firmas propias y ~400 de Exodus Privacy, licencia ODbL).',
    R.trackers.map(t => `<div class="item" style="border-left-color:${t.first_party ? 'var(--mute)' : 'var(--amb)'}"><b>${esc(t.name)}<span class="tag">${esc(t.type)}</span>${t.first_party ? `<span class="tag">de la misma empresa: ${esc(t.owner)}</span>` : ''}</b><div class="k">${t.first_party ? `Es código de ${esc(t.owner)}, la misma empresa de la app: no comparte tus datos con un tercero, aunque sí puede usarlos para publicidad o analítica propia. ` : ''}${esc(t.desc)}${t.n_classes ? ` <span class="evid">Evidencia: ${t.n_classes} ${t.n_classes === 1 ? 'clase' : 'clases'} en <code>${esc(t.matched_prefix)}</code>${t.source === 'exodus' ? ' · firma de Exodus Privacy' : ''}.</span>` : ''}${sdkReads(t.name)}</div></div>`).join('') || '<div class="ok">Ninguno de los ~420 rastreadores conocidos (firmas del proyecto y de Exodus Privacy). Puede incluir otros que esas listas no reconocen.</div>')}
  ${sec('s3', 'var(--org)', 'Datos expuestos en el código', 'Claves, contraseñas o direcciones que el desarrollador dejó dentro de la app. Se encuentran con patrones (autómatas finitos).',
    (R.secrets.map(s => `<div class="item" style="border-left-color:var(--org)"><b>${esc(s.title)}${sevTag(s)}</b><div class="k"><code>${esc(s.masked)}</code> ${esc(s.desc)}</div></div>`).join('') || '<div class="ok">No se encontraron datos expuestos.</div>')
    + (more ? `<p class="note">Y ${more} hallazgos más del mismo tipo (se muestran 3 por tipo).</p>` : '')
    + (secTot.cleartext_url_blocked ? `<p class="note">${secTot.cleartext_url_blocked} direcciones http:// más no se cuentan: la configuración de red de la app obliga a usar https con esos dominios.</p>` : ''))}
  ${sec('s4', 'var(--vi)', 'Caminos de datos hacia internet', 'En el grafo de llamadas hay una secuencia de métodos que va desde donde la app lee un dato tuyo hasta código que se conecta a internet o a un rastreador. Muestra que el código está conectado, no que el dato se envíe: puede ser una función normal de la app.',
    R.leaks.map(l => `<div class="item" style="border-left-color:var(--vi)"><b>${esc(l.data_label)} → ${sink(l)}</b><div class="k"><code>${esc(l.source_api)}</code> → … → ${sinkCode(l)} → envío HTTP</div>${leakPath(l)}</div>`).join('') || (cov && !cov.network_sinks && !cov.tracker_sinks ? '<div class="warn">No se pudo evaluar: no se reconoció ninguna conexión de red en el código. La app puede usar una librería de red propia u ofuscada.</div>' : '<div class="ok">No se encontraron caminos de datos sensibles hacia la red.</div>'))}
  ${cov ? `<p class="note" style="margin:-18px 0 30px">Cobertura: ${cov.source_methods} métodos leen datos sensibles · ${cov.network_sinks} puntos de conexión de red y ${cov.tracker_sinks} de rastreadores reconocidos.</p>` : ''}
  ${sec('s5', 'var(--cy)', 'Configuración insegura', 'Ajustes del AndroidManifest.xml que dejan la app, y tus datos dentro de ella, más expuestos de lo necesario.',
    [...R.config.filter(c => !c.info_only), ...R.config.filter(c => c.info_only)].map(c => `<div class="item" style="border-left-color:${c.info_only ? 'var(--mute)' : 'var(--cy)'}"><b>${esc(c.title)}${c.info_only ? '<span class="tag">informativo</span>' : ''}</b><div class="k"><code>${esc(c.evidence)}</code> ${esc(c.desc)}</div></div>`).join('') || '<div class="ok">La configuración de la app no presenta problemas conocidos.</div>')}
  <div class="cta"><button data-v="const">Ver qué puede saber de ti →</button><button data-v="gal">Compararla con otras apps →</button></div>
  <div class="foot">Este análisis muestra lo que la app <b>puede</b> hacer según su código y sus permisos. No prueba que lo haga. Analiza solo apps propias, de código abierto o instaladas por ti, con fines educativos.
  ${R.in_mine ? '<div class="row"><span>Esta app está guardada en «Mis apps».</span><button class="danger" id="rmMine">Quitar de mi base</button></div>' : ''}</div></div>`;

  $('report').querySelector('.cta').onclick = e => { const b = e.target.closest('button'); if (b) show(b.dataset.v); };
  $('report').querySelectorAll('.sumrow a').forEach(x => x.onclick = e => { e.preventDefault(); $(x.getAttribute('href').slice(1)).scrollIntoView({behavior: RM ? 'auto' : 'smooth'}); });
  wireRemove();
  $('catsel').onchange = async e => {
    const sel = e.target;
    sel.disabled = true;
    try {
      const R2 = await API.setCategory(cur.id, sel.value);
      if (R2.in_mine) await refreshBase();   // Mi base se recalculó (frecuencias y galaxia)
      setCurrent(R2); renderReport();
    }
    catch (err) { console.error(err); sel.value = cur.category.id; sel.disabled = false; }
  };
}

// Modo exposición (tecla M): las fórmulas que el usuario normal no ve (SPEC 9.3). Apagado por defecto.
function wireRemove() {
  const b = $('rmMine');
  if (b) b.onclick = async () => {
    if (!confirm(`¿Quitar ${cur.name} de «Mis apps»? Dejará de contar para las comparaciones de tu base.`)) return;
    b.disabled = true;
    try { await removeFromMine(cur.id); } catch (err) { console.error(err); b.disabled = false; }
  };
}

// Desglose del puntaje (Fase 3): de dónde sale cada punto, por dimensión.
function scoreBox(R) {
  const S = R.score;
  if (!S.privacy) return '';
  const dim = (t, d, c) => `<div class="dim"><div class="dimh"><b>${t}</b><span style="color:${levelColor(d.value)}">${d.value}/100</span></div>
    <div class="dimbar"><i style="width:${d.value}%;background:${c}"></i></div>
    ${d.items.length ? `<ul>${d.items.map(i => `<li><span>${esc(i.label)} <em>(${esc(i.detail)})</em></span><b>${i.points}<small>/${i.max}</small></b></li>`).join('')}</ul>` : '<div class="note">Sin hallazgos.</div>'}</div>`;
  return `<details class="scorebox"><summary>¿De dónde sale el puntaje ${S.value}? <span class="note">60 % privacidad + 40 % seguridad</span></summary>
    <div class="dims">${dim('Privacidad', S.privacy, 'var(--vi)')}${dim('Seguridad', S.security, 'var(--cy)')}</div>
    <p class="note">Cada partida tiene un tope, así que ninguna sola lleva el total a 100. Los caminos de datos no suman: no prueban que un dato se envíe.</p></details>`;
}

function expoBox(R) {
  const P = R.permissions.all, T = R.permissions.typical, E = R.permissions.excessive.map(e => e.id);
  const set = a => '{' + a.join(', ') + '}';
  const n = [E.length, R.trackers.length, R.secrets.filter(s => (s.severity || 'media') !== 'baja').length, R.leaks.length, R.config.length];
  return `<div class="expo"><div class="math">
   <div><b>Conjuntos</b> · P = ${set(P)}</div>
   <div>T = { p : freq[cat][p] ≥ 0.5 } = ${set(T)}</div>
   <div>Excesivos = P \\ T = ${set(E)}</div>
   <div><b>Puntaje</b> = round(0.6 · privacidad ${R.score.privacy ? R.score.privacy.value : '?'} + 0.4 · seguridad ${R.score.security ? R.score.security.value : '?'}) = ${R.score.value}</div>
   <div><b>Categoría</b> ${R.category.suggested ? 'sugerida por k-vecinos (k = 7, Jaccard)' : 'elegida'} · ${R.category_size} apps en la categoría</div>
   <div class="note">Modo exposición (tecla M para ocultarlo)</div></div></div>`;
}
