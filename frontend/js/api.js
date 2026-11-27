// Comunicación con el backend (SPEC 8). El frontend no inventa textos: todo sale de la API.
'use strict';
const API = {
  async json(url, opts) {
    const r = await fetch(url, opts);
    let body = null;
    try { body = await r.json(); } catch (e) { /* sin cuerpo JSON */ }
    if (!r.ok) {
      const err = new Error((body && body.error && body.error.message) || ('Error ' + r.status));
      err.code = (body && body.error && body.error.code) || (r.status === 413 ? 'too_large' : 'analysis_failed');
      throw err;
    }
    return body;
  },
  knowledge: () => API.json('/api/knowledge'),
  categories: () => API.json('/api/categories'),
  bases: () => API.json('/api/bases'),
  galaxy: () => API.json('/api/galaxy?base=' + BASE),
  demos: () => API.json('/api/demos?base=' + BASE),
  app: id => API.json('/api/app/' + encodeURIComponent(id) + '?base=' + BASE),
  setCategory: (id, category) => API.json('/api/app/' + encodeURIComponent(id) + '/category?base=' + BASE, {
    method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({category})}),
  removeMine: id => API.json('/api/mine/' + encodeURIComponent(id), {method: 'DELETE'}),
  compare: (a, b) => API.json('/api/compare?a=' + encodeURIComponent(a) + '&b=' + encodeURIComponent(b) + '&base=' + BASE),
  progress: job => API.json('/api/analyze/' + encodeURIComponent(job) + '/progress'),
  deviceStatus: () => API.json('/api/device/status'),
  deviceApps: serial => API.json('/api/device/apps?serial=' + encodeURIComponent(serial)),
  deviceAnalyze: (serial, pkg, job) => API.json('/api/device/analyze', {
    method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({serial, package: pkg, job_id: job, base: BASE, category: ($('upCat') && $('upCat').value) || ''})}),
  analyze(file, job) {
    const fd = new FormData();
    fd.append('file', file);
    fd.append('job_id', job);
    fd.append('base', BASE);
    fd.append('category', ($('upCat') && $('upCat').value) || '');   // vacío = detectar automáticamente
    return API.json('/api/analyze', {method: 'POST', body: fd});
  },
};

// Base de comparación activa: 'demo' (las ~800 apps simuladas) o 'mine' (tus APKs reales).
// Se recuerda en este navegador; si el almacenamiento no está disponible, se usa la demostración.
let BASE = 'demo';
try { if (localStorage.getItem('qsta.base') === 'mine') BASE = 'mine'; } catch (e) { /* sin almacenamiento */ }
function saveBase() { try { localStorage.setItem('qsta.base', BASE); } catch (e) { /* sin almacenamiento */ } }
let BASES = {demo: {size: 0}, mine: {size: 0, per_category: {}}};

// utilidades compartidas
const $ = id => document.getElementById(id);
const esc = t => String(t == null ? '' : t).replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
const pct = x => Math.round(x * 100) + '%';
const RM = matchMedia('(prefers-reduced-motion: reduce)').matches;
// base de conocimiento y categorías (se llenan al iniciar)
const N = {};          // id -> {id, l, layer, from, op, d, api}
let ORDER = [];
const CATS = {};       // id -> {id, n, c}
const pl = id => (N[id] ? N[id].l : id);
