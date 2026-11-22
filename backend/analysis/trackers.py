"""TEORÍA DE CONJUNTOS — rastreadores (SPEC 5.4).

    C       = nombres de clase presentes en el código
    Pref(C) = todos los prefijos de paquete de C
              (com.a.b.Clase  →  {com, com.a, com.a.b, com.a.b.Clase})
    Firma(r)= prefijos de paquete del rastreador r

    Detectados = { r : Firma(r) ∩ Pref(C) ≠ ∅ }

Es la definición "∃ c ∈ C que empieza con un prefijo de r", pero escrita como
una intersección de conjuntos, que además es O(|C|·profundidad) y no O(|C|·|firmas|).
"""
from __future__ import annotations

from typing import Iterable

from . import knowledge as kb
from .sets import intersection


def dalvik_to_java(name: str) -> str:
    """'Lcom/google/ads/AdView;' → 'com.google.ads.AdView'."""
    if name.startswith("L") and name.endswith(";"):
        name = name[1:-1]
    return name.replace("/", ".")


def package_prefixes(class_names: Iterable[str]) -> set[str]:
    pref = set()
    for c in class_names:
        parts = c.split(".")
        acc = ""
        for part in parts:
            acc = part if not acc else acc + "." + part
            pref.add(acc)
    return pref


def detect_trackers(class_names: Iterable[str], signatures: list[dict] | None = None) -> list[dict]:
    sigs = kb.trackers() if signatures is None else signatures
    pref = package_prefixes(class_names)
    found = []
    for t in sigs:
        hit = intersection(t["prefixes"], pref)
        if hit:
            found.append({"name": t["name"], "type": t["type"], "desc": t["desc"],
                          "matched_prefix": sorted(hit)[0]})
    return found


def tracker_for_class(java_class: str, signatures: list[dict] | None = None) -> str | None:
    """Nombre del rastreador al que pertenece una clase (para marcar sumideros)."""
    sigs = kb.trackers() if signatures is None else signatures
    for t in sigs:
        for p in t["prefixes"]:
            if java_class == p or java_class.startswith(p + "."):
                return t["name"]
    return None
