"""FastAPI: rutas de la API (SPEC 8) y archivos estáticos del frontend.

    uvicorn backend.main:app --reload --reload-dir backend

Hay dos bases de comparación (ver store.py). Las rutas que comparan reciben ?base=demo|mine
(por defecto demo). Toda APK subida se agrega a Mi base, esté activa la base que esté.
"""
from __future__ import annotations

import logging
import os
import shutil
import tempfile
import threading
import time
import uuid
from pathlib import Path

from fastapi import Body, FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .analysis import knowledge as kb
from .analysis.category_hint import suggest as suggest_category_for
from .analysis.loader import ERRORS, FACTS_VERSION, STEPS, ApkError, analyze_apk, sha256_file, size_limit_text
from .analysis.prediction import predict
from .analysis.report import assemble, summary_counts
from .analysis.sets import difference, intersection, jaccard, ordered
from .analysis.similarity import features
from . import device
from .store import Bases

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
log = logging.getLogger("api")

ROOT = Path(__file__).resolve().parent.parent
FRONT = ROOT / "frontend"

app = FastAPI(title="Qué sabe tu APK")
bases = Bases()
JOBS: dict[str, dict] = {}
JOBS_LOCK = threading.Lock()
BASE_Q = Query(default="demo", pattern="^(demo|mine)$")


def _err(status: int, code: str, message: str | None = None):
    return JSONResponse(status_code=status, content={"error": {"code": code, "message": message or ERRORS.get(code, code)}})


def _set_job(job_id: str, **kw):
    with JOBS_LOCK:
        JOBS.setdefault(job_id, {"step": 0, "total": len(STEPS), "label": "", "done": False, "t": time.time()}).update(kw)
        for k in [k for k, v in JOBS.items() if time.time() - v["t"] > 3600]:  # limpieza
            JOBS.pop(k, None)


def _resolve(app_id: str) -> tuple[dict, str | None, bool]:
    base, cat, suggested = bases.find(app_id)
    if base is None:
        raise HTTPException(status_code=404, detail="App no encontrada")
    return base, cat, suggested


def _result(app_id: str, base_id: str, category: str | None = None) -> dict:
    """AnalysisResult de una app comparada contra la base elegida."""
    base, cat, suggested = _resolve(app_id)
    if category:
        cat, suggested = category, False
    return assemble(base, bases.get(base_id), cat, suggested, suggest_from=bases.suggestion_store(),
                    in_mine=app_id in bases.mine.by_id)


# ------------------------------------------------------------------ datos fijos
@app.get("/api/categories")
def categories():
    return kb.categories()


@app.get("/api/knowledge")
def knowledge():
    """Todos los nodos (permisos, datos, inferencias, consecuencias) con sus textos y reglas."""
    return {"nodes": [dict(n) for n in kb.nodes().values()], "order": list(kb.nodes())}


@app.get("/api/bases")
def bases_info():
    return {"demo": bases.demo.info(), "mine": bases.mine.info(),
            "max_upload_mb": kb.config()["max_upload_mb"], "max_upload_text": size_limit_text()}


@app.get("/api/galaxy")
def galaxy(base: str = BASE_Q):
    return bases.get(base).galaxy()


@app.get("/api/demos")
def demos(base: str = BASE_Q):
    """Inicio: 4 apps de ejemplo de la demostración, o las apps de Mi base (más recientes primero)."""
    s = bases.get(base)
    if base == "mine":
        out = []
        for a in sorted(s.apps, key=lambda a: a.get("added", ""), reverse=True):
            c = kb.category_by_id(a["cat"])
            out.append({"id": a["id"], "name": a["name"], "cat": a["cat"], "cat_name": c["name"],
                        "score": a["summary"]["score"], "added": a.get("added", "")})
        return out
    apps = s.apps
    if not apps:
        return []

    def best(cat, key, rev=True):
        pool = [a for a in apps if a["cat"] == cat] or apps
        return sorted(pool, key=key, reverse=rev)[0]

    def has_pred(a):
        return 1 if predict(a["perms"], s.stats.get(a["cat"], {}), a.get("latent", [])) else 0

    def mid(a):  # riesgo medio, con varios permisos
        sc = a["summary"]["score"]
        return (30 <= sc < 60, len(a["perms"]), a["summary"]["trackers"])

    picks = [
        best("linternas", lambda a: (has_pred(a), a["summary"]["excessive"] * 10 + a["summary"]["trackers"] + len(a["leaks"]))),
        best("prestamos", lambda a: (a["summary"]["score"], len(a["perms"]))),
        best("juegos", mid),
        best("fotos", lambda a: (-a["summary"]["score"], len(a["perms"]) >= 2, has_pred(a))),
    ]
    out = []
    for a in picks:
        c = kb.category_by_id(a["cat"])
        out.append({"id": a["id"], "name": a["name"], "cat": a["cat"], "cat_name": c["name"], "score": a["summary"]["score"]})
    return out


# ------------------------------------------------------------------ informes
@app.get("/api/app/{app_id}")
def get_app(app_id: str, base: str = BASE_Q, category: str | None = None):
    return _result(app_id, base, category)


@app.post("/api/app/{app_id}/category")
def set_category(app_id: str, body: dict = Body(...), base: str = BASE_Q):
    """Corrige la categoría. Si la app está en Mi base, se guarda y Mi base se recalcula."""
    cat = body.get("category")
    if not kb.category_by_id(cat or ""):
        return _err(400, "bad_category", "Categoría desconocida")
    _resolve(app_id)
    if app_id in bases.mine.by_id:
        bases.mine.set_category(app_id, cat)
        return _result(app_id, base)
    return _result(app_id, base, cat)   # app de la demostración: solo para esta vista


@app.delete("/api/mine/{app_id}")
def remove_from_mine(app_id: str):
    if not bases.mine.remove(app_id):
        raise HTTPException(status_code=404, detail="La app no está en tu base")
    return bases.mine.info()


@app.get("/api/compare")
def compare(a: str, b: str, base: str = BASE_Q):
    """Comparación de dos apps: Jaccard sobre F = permisos ∪ rastreadores, y P∩Q, P\\Q, Q\\P."""
    s = bases.get(base)
    out, facts = {}, {}
    for key, app_id in (("a", a), ("b", b)):
        f, cat, _ = _resolve(app_id)
        if not cat:
            cat, _ = suggest_category_for(f, bases.suggestion_store().apps)
        counts = summary_counts(f, s.stats.get(cat, {}), s.synthetic)
        c = kb.category_by_id(cat)
        out[key] = {"id": f["id"], "name": f["name"], "cat": cat, "cat_name": c["name"] if c else "", **counts}
        facts[key] = f
    Fa = features(facts["a"]["perms"], [t["name"] for t in facts["a"]["trackers"]])
    Fb = features(facts["b"]["perms"], [t["name"] for t in facts["b"]["trackers"]])
    order = kb.perm_ids()
    Pa, Pb = facts["a"]["perms"], facts["b"]["perms"]
    out.update({
        "similarity": round(jaccard(Fa, Fb), 4),
        "shared": ordered(intersection(Pa, Pb), order),
        "only_a": ordered(difference(Pa, Pb), order),
        "only_b": ordered(difference(Pb, Pa), order),
    })
    return out


# ------------------------------------------------------------------ análisis de un APK subido
@app.get("/api/analyze/{job_id}/progress")
def progress(job_id: str):
    j = JOBS.get(job_id)
    if not j:
        return {"step": 0, "total": len(STEPS), "label": "", "done": False}
    return {k: v for k, v in j.items() if k != "t"}


def _add_to_mine(facts: dict, category: str | None) -> None:
    """Toda APK real subida entra a Mi base: con la categoría que eligió el usuario o, si no eligió, la sugerida."""
    if facts["id"] in bases.mine.by_id:
        if category and bases.mine.by_id[facts["id"]]["cat"] != category:
            bases.mine.set_category(facts["id"], category)
        elif not category:
            bases.mine.upsert(facts, bases.mine.by_id[facts["id"]]["cat"], suggested=False)  # hechos actualizados
        return
    if category:
        bases.mine.upsert(facts, category, suggested=False)
    else:
        cat, _ = suggest_category_for(facts, bases.suggestion_store().apps)
        bases.mine.upsert(facts, cat, suggested=True)


def _analyze_file(tmp: str, filename: str, job_id: str, base: str, category: str | None):
    """Analiza un APK ya guardado en tmp (subido o copiado del celular) y lo agrega a Mi base.
    Devuelve el AnalysisResult o una respuesta de error. Quien llama borra tmp."""
    try:
        sha = sha256_file(tmp)
        cached = bases.cached(sha)
        if cached and cached["base"].get("facts_version", 1) >= FACTS_VERSION:
            log.info("caché: %s", sha[:12])
            facts = cached["base"]
        else:
            facts = analyze_apk(tmp, filename, progress=lambda i, s: _set_job(job_id, step=i, label=s), sha=sha)
            bases.save_cache(sha, facts)
        _set_job(job_id, step=len(STEPS), label=STEPS[-1])
        _add_to_mine(facts, category)
        result = _result(sha, base)
        _set_job(job_id, done=True)
        return result
    except ApkError as e:
        _set_job(job_id, done=True, error=e.code)
        return _err(400 if e.code != "too_large" else 413, e.code, e.message)
    except Exception:
        log.exception("fallo inesperado")
        _set_job(job_id, done=True, error="analysis_failed")
        return _err(500, "analysis_failed")


def _form_opts(job_id: str, base: str, category: str | None):
    job_id = job_id or uuid.uuid4().hex
    base = base if base in ("demo", "mine") else "demo"
    category = category if kb.category_by_id(category or "") else None   # vacío = detectar automáticamente
    return job_id, base, category


@app.post("/api/analyze")
def analyze(file: UploadFile = File(...), job_id: str = Form(default=""), base: str = Form(default="demo"),
            category: str = Form(default="")):
    job_id, base, category = _form_opts(job_id, base, category)
    _set_job(job_id, step=1, label=STEPS[0])
    filename = os.path.basename(file.filename or "app.apk")
    if not filename.lower().endswith(".apk"):
        _set_job(job_id, done=True, error="invalid_apk")
        return _err(400, "invalid_apk")
    max_bytes = kb.config()["max_upload_mb"] * 1024 * 1024
    fd, tmp = tempfile.mkstemp(suffix=".apk", prefix="qsta_")
    try:
        size = 0
        with os.fdopen(fd, "wb") as out:
            while chunk := file.file.read(1 << 20):
                size += len(chunk)
                if size > max_bytes:
                    _set_job(job_id, done=True, error="too_large")
                    return _err(413, "too_large")
                out.write(chunk)
        return _analyze_file(tmp, filename, job_id, base, category)
    finally:
        try:
            os.remove(tmp)  # nunca se guarda el APK subido
        except OSError:
            pass


# ------------------------------------------------------------------ apps del celular (adb)
def _device_err(e: device.DeviceError):
    return _err(e.status, e.code, e.message)


@app.get("/api/device/status")
def device_status():
    """¿Hay adb en la PC y un celular conectado y autorizado?"""
    try:
        return device.status()
    except device.DeviceError as e:
        return _device_err(e)


@app.get("/api/device/apps")
def device_apps(serial: str):
    """Apps instaladas por el usuario en el celular, con su nombre y si ya están en Mis apps."""
    try:
        pkgs = device.list_packages(serial)
    except device.DeviceError as e:
        return _device_err(e)
    mine = {}
    for a in bases.mine.apps:
        if a.get("package"):
            mine[a["package"]] = a
    out = []
    for p in pkgs:
        a = mine.get(p)
        out.append({"package": p, "label": a["name"] if a else device.guess_label(p),
                    "analyzed": bool(a), "id": a["id"] if a else None, "version": a.get("version") if a else None})
    out.sort(key=lambda x: (not x["analyzed"], x["label"].lower()))
    return out


@app.post("/api/device/analyze")
def device_analyze(body: dict = Body(...)):
    """Copia el base.apk de la app desde el celular, lo analiza igual que uno subido y lo borra."""
    job_id, base, category = _form_opts(str(body.get("job_id") or ""), str(body.get("base") or ""),
                                        str(body.get("category") or ""))
    serial, package = str(body.get("serial") or ""), str(body.get("package") or "")
    _set_job(job_id, step=1, label="Copiando la app desde tu celular…")
    tmpdir = tempfile.mkdtemp(prefix="qsta_dev_")
    try:
        try:
            path = device.pull_base(serial, package, Path(tmpdir) / "base.apk")
        except device.DeviceError as e:
            _set_job(job_id, done=True, error=e.code)
            return _device_err(e)
        if path.stat().st_size > kb.config()["max_upload_mb"] * 1024 * 1024:
            _set_job(job_id, done=True, error="too_large")
            return _err(413, "too_large")
        return _analyze_file(str(path), package + ".apk", job_id, base, category)
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)   # nunca se guarda el APK copiado


# ------------------------------------------------------------------ frontend
@app.get("/")
def index():
    return FileResponse(FRONT / "index.html", headers={"Cache-Control": "no-cache"})


class NoCacheStatic(StaticFiles):
    """El frontend cambia durante el desarrollo: el navegador debe revalidarlo siempre."""
    async def get_response(self, path, scope):
        resp = await super().get_response(path, scope)
        resp.headers["Cache-Control"] = "no-cache"
        return resp


app.mount("/", NoCacheStatic(directory=FRONT), name="front")
