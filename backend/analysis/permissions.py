"""TEORÍA DE CONJUNTOS — permisos excesivos (SPEC 5.3).

    P = permisos sensibles que pide la app
    T = { p : freq[cat][p] ≥ 0.5 }      permisos típicos de su categoría
    Excesivos = P \\ T                   diferencia de conjuntos
"""
from __future__ import annotations

from typing import Iterable

from . import knowledge as kb
from .sets import difference, ordered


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
