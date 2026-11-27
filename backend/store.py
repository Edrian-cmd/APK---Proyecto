"""Las dos bases de comparación y la caché de resultados.

- Base de demostración ("demo"): las ~800 apps sintéticas de data/apps.json. Fija.
- Mi base ("mine"): las APKs reales que sube el equipo, en data/mine/. Empieza vacía y crece:
  cada APK subida se agrega SIEMPRE, esté activa la base que esté. Cada vez que cambia
  (agregar, quitar, cambiar categoría) se recalculan stats.json y galaxy.json.

Las dos bases nunca se mezclan: así las frecuencias de cada una son coherentes.
La caché (data/cache/{sha}.json) guarda los hechos base de cada APK analizada, para no
volver a abrirla. Los APKs nunca se guardan.
"""
from __future__ import annotations

import json
import os
import threading
import time
from pathlib import Path

from .analysis import knowledge as kb
from .analysis.galaxy_layout import compute_galaxy
from .analysis.prediction import build_stats
from .analysis.report import summary_counts
from .analysis.similarity import features

DATA = kb.DATA_DIR
DERIVED = ("F", "x", "y", "cluster", "summary")   # campos calculados que no se guardan en apps.json


def mine_dir() -> Path:
    return Path(os.environ.get("QSTA_MINE_DIR") or DATA / "mine")


def cache_dir() -> Path:
    return Path(os.environ.get("QSTA_CACHE_DIR") or DATA / "cache")


class Store:
    def __init__(self, data_dir: Path, base_id: str, label: str, editable: bool = False):
        self.data_dir = Path(data_dir)
        self.base_id = base_id
        self.label = label
        self.editable = editable
        self.lock = threading.RLock()
        self.reload()

    def reload(self):
        d = self.data_dir
        apps_doc = _read(d / "apps.json", {"synthetic": False, "apps": []})
        self.synthetic = bool(apps_doc.get("synthetic"))
        self.apps: list[dict] = apps_doc["apps"]
        self.stats: dict = _read(d / "stats.json", {})
        gal = _read(d / "galaxy.json", {"points": [], "labels": []})
        pos = {p["id"]: p for p in gal.get("points", [])}
        self.labels = gal.get("labels", [])
        self.by_id: dict[str, dict] = {}
        for a in self.apps:
            a["F"] = features(a["perms"], [t["name"] for t in a["trackers"]])
            p = pos.get(a["id"])
            if p:
                a["x"], a["y"], a["cluster"] = p["x"], p["y"], p.get("cluster", 0)
            a["summary"] = summary_counts(a, self.stats.get(a["cat"], {}), self.synthetic)
            self.by_id[a["id"]] = a

    def info(self) -> dict:
        per_cat = {}
        for a in self.apps:
            per_cat[a["cat"]] = per_cat.get(a["cat"], 0) + 1
        return {"id": self.base_id, "label": self.label, "size": len(self.apps), "synthetic": self.synthetic,
                "editable": self.editable, "per_category": per_cat,
                "min_category_apps": kb.config()["min_category_apps"]}

    def galaxy(self) -> dict:
        pts = []
        for a in self.apps:
            if "x" not in a:
                continue
            pts.append({"id": a["id"], "name": a["name"], "cat": a["cat"], "x": round(a["x"], 4), "y": round(a["y"], 4),
                        "perms_count": len(a["perms"]), "trackers_count": len(a["trackers"]),
                        "cluster": a.get("cluster", 0)})
        return {"base": self.info(), "synthetic": self.synthetic, "points": pts, "labels": self.labels}

    # ---------------- solo Mi base ----------------
    def upsert(self, base: dict, cat: str, suggested: bool) -> dict:
        """Agrega la app (o la actualiza si ya estaba) y recalcula la base."""
        assert self.editable
        with self.lock:
            rec = {k: v for k, v in base.items() if k not in DERIVED}
            old = self.by_id.get(base["id"])
            rec["cat"] = old["cat"] if old else cat
            rec["cat_suggested"] = old.get("cat_suggested", False) if old else suggested
            rec["added"] = old.get("added") if old else time.strftime("%Y-%m-%d %H:%M")
            self.apps = [a for a in self.apps if a["id"] != base["id"]] + [rec]
            self._recompute()
            return self.by_id[base["id"]]

    def set_category(self, app_id: str, cat: str) -> None:
        assert self.editable
        with self.lock:
            a = self.by_id[app_id]
            a["cat"] = cat
            a["cat_suggested"] = False
            self._recompute()

    def remove(self, app_id: str) -> bool:
        assert self.editable
        with self.lock:
            if app_id not in self.by_id:
                return False
            self.apps = [a for a in self.apps if a["id"] != app_id]
            self._recompute()
            return True

    def _recompute(self) -> None:
        """Mi base cambió: frecuencias (stats) y galaxia nuevas, y se guardan en disco."""
        self.data_dir.mkdir(parents=True, exist_ok=True)
        apps = [{k: v for k, v in a.items() if k not in DERIVED} for a in self.apps]
        stats = build_stats(apps)
        gal = compute_galaxy(apps)
        _write(self.data_dir / "apps.json", {"synthetic": False, "apps": apps})
        _write(self.data_dir / "stats.json", stats)
        _write(self.data_dir / "galaxy.json", gal)
        self.reload()


class Bases:
    def __init__(self):
        self.demo = Store(DATA, "demo", "Demostración")
        self.mine = Store(mine_dir(), "mine", "Mis apps", editable=True)
        self.cache_lock = threading.Lock()

    def get(self, base_id: str | None) -> Store:
        return self.mine if base_id == "mine" else self.demo

    def suggestion_store(self) -> Store:
        """Para sugerir la categoría de una app nueva: Mi base si ya es grande, si no, la de demostración."""
        return self.mine if len(self.mine.apps) >= 30 else self.demo

    def cached(self, sha: str) -> dict | None:
        return _read(cache_dir() / f"{sha}.json", None)

    def save_cache(self, sha: str, base: dict) -> None:
        with self.cache_lock:
            _write(cache_dir() / f"{sha}.json", {"base": base})

    def find(self, app_id: str) -> tuple[dict | None, str | None, bool]:
        """(hechos base, categoría, categoría sugerida). Busca en las dos bases y en la caché."""
        for s in (self.mine, self.demo):
            a = s.by_id.get(app_id)
            if a:
                return a, a["cat"], bool(a.get("cat_suggested"))
        c = self.cached(app_id)
        if c:
            return c["base"], None, True
        return None, None, False


def _read(path: Path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return default


def _write(path: Path, doc) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False)
    os.replace(tmp, path)
