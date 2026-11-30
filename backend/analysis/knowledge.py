"""Carga de los archivos de datos (base de conocimiento, firmas, configuración).

Todos los textos que ve el usuario salen de estos JSON: el frontend no inventa textos.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def load_json(name: str):
    with open(DATA_DIR / name, encoding="utf-8") as f:
        return json.load(f)


@lru_cache(maxsize=None)
def config() -> dict:
    return load_json("config.json")


@lru_cache(maxsize=None)
def categories() -> list[dict]:
    return load_json("categories.json")["categories"]


def category_by_id(cat_id: str) -> dict | None:
    for c in categories():
        if c["id"] == cat_id:
            return c
    return None


@lru_cache(maxsize=None)
def permissions() -> list[dict]:
    return load_json("permissions.json")["permissions"]


@lru_cache(maxsize=None)
def perm_ids() -> tuple[str, ...]:
    """Orden fijo de los permisos (también el orden angular de la constelación)."""
    return tuple(p["id"] for p in permissions())


@lru_cache(maxsize=None)
def perm_by_id() -> dict[str, dict]:
    return {p["id"]: p for p in permissions()}


@lru_cache(maxsize=None)
def android_to_perm() -> dict[str, str]:
    """'android.permission.READ_SMS' -> 'SMS'."""
    out = {}
    for p in permissions():
        for name in p["android"]:
            out[name] = p["id"]
    return out


@lru_cache(maxsize=None)
def rules() -> list[dict]:
    return load_json("rules.json")["nodes"]


@lru_cache(maxsize=None)
def nodes() -> dict[str, dict]:
    """Todos los nodos de la base de conocimiento (capas 0 a 3), en orden."""
    out: dict[str, dict] = {}
    for p in permissions():
        out[p["id"]] = {"id": p["id"], "label": p["label"], "layer": 0, "op": "or", "from": [],
                        "desc": p["desc"], "api": p["api"], "android": p["android"],
                        "source": p.get("source", "")}
    for r in rules():
        out[r["id"]] = dict(r)
    return out


@lru_cache(maxsize=None)
def trackers() -> list[dict]:
    """Firmas propias (revisadas a mano, prioridad) + las de Exodus Privacy (ODbL 1.0, trackers_exodus.json).

    Una firma de Exodus se omite si repite el nombre o algún prefijo de una propia, o si cae dentro de un
    prefijo propio: así nuestras exclusiones (p. ej. gms.ads.identifier) no quedan anuladas."""
    own = [{**t, "source": "proyecto"} for t in load_json("trackers.json")["trackers"]]
    norm = lambda s: "".join(ch for ch in s.lower().replace("google", "").replace("firebase", "") if ch.isalnum())
    names = {norm(t["name"]) for t in own}
    pref = [p for t in own for p in t["prefixes"]]
    inside = lambda p: any(p == q or p.startswith(q + ".") for q in pref)
    try:
        ext = load_json("trackers_exodus.json")["trackers"]
    except FileNotFoundError:
        ext = []
    extra = [{**t, "source": "exodus"} for t in ext
             if norm(t["name"]) not in names and not any(inside(p) for p in t["prefixes"])]
    return own + extra


@lru_cache(maxsize=None)
def secret_patterns() -> dict:
    return load_json("secret_patterns.json")


@lru_cache(maxsize=None)
def sources_sinks() -> dict:
    return load_json("sources_sinks.json")
