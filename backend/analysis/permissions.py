"""TEORÍA DE CONJUNTOS — permisos excesivos (SPEC 5.3).

    P = permisos sensibles que pide la app
    T = { p : freq[cat][p] ≥ 0.5 }      permisos típicos de su categoría
    Excesivos = P \\ T                   diferencia de conjuntos
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Iterable

from . import knowledge as kb
from .sets import difference, ordered


def effective(details: list[dict], reference_api: int | None = None) -> tuple[list[str], list[dict]]:
    """Separa los permisos que se piden en Android actual de los que solo se piden en versiones viejas.

    <uses-permission android:maxSdkVersion="23"> significa "pídelo solo hasta Android 6.0": en un
    celular con Android 14 la app NO tiene ese permiso. Devuelve (nombres vigentes, [{name, max_sdk}] antiguos).
    """
    ref = kb.config().get("reference_api", 34) if reference_api is None else reference_api
    now, legacy = [], []
    for d in details:
        if d.get("max_sdk") is not None and d["max_sdk"] < ref:
            legacy.append({"name": d["name"], "max_sdk": d["max_sdk"], "id": kb.android_to_perm().get(d["name"])})
        else:
            now.append(d["name"])
    return now, legacy


@lru_cache(maxsize=1)
def _aosp_levels() -> dict[str, str]:
    """Nivel de protección de cada permiso de Android: lista oficial de AOSP incluida en androguard
    (se usa la versión más nueva disponible, hoy la 36 = Android 16)."""
    try:
        import androguard
        folder = Path(androguard.__file__).parent / "core" / "api_specific_resources" / "aosp_permissions"
        newest = max(folder.glob("permissions_*.json"), key=lambda f: int(f.stem.split("_")[1]))
        data = json.loads(newest.read_text(encoding="utf-8"))["permissions"]
        return {k: (v or {}).get("protectionLevel") or "" for k, v in data.items()}
    except Exception:
        return {}


LEVEL_TEXT = {
    "dangerous": "Pide tu autorización",
    "special": "Acceso especial (se activa en Ajustes)",
    "normal": "Se concede sin preguntarte",
    "system": "Solo funciona en apps del sistema o del fabricante",
    "google": "De Google Play Services",
    "other": "De otra empresa o del fabricante del celular",
    "own": "Propio de la app",
    "unknown": "No figura en la lista oficial de Android",
}


def classify(raw: Iterable[str], package: str | None) -> list[dict]:
    """Clasifica TODOS los permisos declarados según quién los concede (fuente: lista oficial de AOSP)."""
    levels = _aosp_levels()
    table = kb.android_to_perm()
    own = (package or "") + "."
    out = []
    for name in raw:
        lv = levels.get(name)
        if lv is not None:
            parts = set(lv.split("|"))
            if "dangerous" in parts:
                kind = "dangerous"
            elif "appop" in parts and "signature" in parts:
                kind = "special"
            elif parts & {"signature", "privileged", "internal", "preinstalled", "role"} and "normal" not in parts:
                kind = "system"
            else:
                kind = "normal"
        elif package and name.startswith(own):
            kind = "own"
        elif name.startswith("com.google.android.gms.") or name.startswith("com.google.android.c2dm.")                 or name.startswith("com.android.vending.") or name.startswith("com.google.android.finsky."):
            kind = "google"
        elif name.startswith("android.permission."):
            kind = "unknown"   # no figura en la lista oficial: interno, retirado o muy nuevo
        else:
            kind = "other"
        out.append({"name": name, "short": name.rsplit(".", 1)[-1], "kind": kind, "kind_text": LEVEL_TEXT[kind],
                    "id": table.get(name)})
    return out


def map_permissions(raw: Iterable[str]) -> list[str]:
    """Convierte nombres crudos del Manifest al conjunto P de ids del proyecto (en orden fijo)."""
    table = kb.android_to_perm()
    P = set()
    for name in raw:
        pid = table.get(name)
        if pid:
            P.add(pid)
    return ordered(P, kb.perm_ids())


def typical(freq_cat: dict[str, float], threshold: float | None = None) -> list[str]:
    thr = kb.config()["typical_threshold"] if threshold is None else threshold
    T = set()
    for p, f in freq_cat.items():
        if f >= thr:
            T.add(p)
    return ordered(T, kb.perm_ids())


def excessive(P: Iterable[str], T: Iterable[str]) -> list[str]:
    return ordered(difference(P, T), kb.perm_ids())


def describe_excessive(exc: Iterable[str], freq_cat: dict[str, float]) -> list[dict]:
    by = kb.perm_by_id()
    return [{"id": p, "label": by[p]["label"], "api": by[p]["api"], "desc": by[p]["desc"],
             "category_freq": round(freq_cat.get(p, 0.0), 4)} for p in exc]
