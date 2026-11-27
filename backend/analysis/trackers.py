"""TEORÍA DE CONJUNTOS — rastreadores (SPEC 5.4).

    C       = nombres de clase presentes en el código
    Pref(C) = todos los prefijos de paquete de C
              (com.a.b.Clase  →  {com, com.a, com.a.b, com.a.b.Clase})
    Firma(r)= prefijos de paquete del rastreador r

    Detectados = { r : Firma(r) ∩ Pref(C) ≠ ∅ }

Es la definición "∃ c ∈ C que empieza con un prefijo de r", pero escrita como
una intersección de conjuntos, que además es O(|C|·profundidad) y no O(|C|·|firmas|).

Si la firma tiene `exclude`, se usa C − {clases de los subpaquetes excluidos} (diferencia de
conjuntos): p. ej. com.google.android.gms.ads.identifier no prueba AdMob (AUDITORIA.md).
Cada detección guarda su evidencia: cuántas clases la respaldan y algunos ejemplos.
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


def _starts(c: str, prefixes: Iterable[str]) -> bool:
    return any(c == p or c.startswith(p + ".") for p in prefixes)


def detect_trackers(class_names: Iterable[str], signatures: list[dict] | None = None) -> list[dict]:
    sigs = kb.trackers() if signatures is None else signatures
    class_names = list(class_names)
    pref = package_prefixes(class_names)
    found = []
    for t in sigs:
        hit = intersection(t["prefixes"], pref)
        if not hit:
            continue
        excl = t.get("exclude", [])
        evidence = [c for c in class_names if _starts(c, t["prefixes"]) and not _starts(c, excl)]
        if not evidence:
            continue          # solo había clases de subpaquetes excluidos
        hit = intersection(t["prefixes"], package_prefixes(evidence))
        found.append({"name": t["name"], "type": t["type"], "desc": t["desc"],
                      "matched_prefix": sorted(hit)[0], "n_classes": len(evidence),
                      "examples": sorted(evidence)[:3]})
    return found


def tracker_for_class(java_class: str, signatures: list[dict] | None = None) -> str | None:
    """Nombre del rastreador al que pertenece una clase (para marcar sumideros)."""
    sigs = kb.trackers() if signatures is None else signatures
    for t in sigs:
        if _starts(java_class, t["prefixes"]) and not _starts(java_class, t.get("exclude", [])):
            return t["name"]
    return None
