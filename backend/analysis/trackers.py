"""TEORÍA DE CONJUNTOS — rastreadores (SPEC 5.4).

    C       = nombres de clase presentes en el código
    Pref(C) = todos los prefijos de paquete de C
              (com.a.b.Clase  →  {com, com.a, com.a.b, com.a.b.Clase})
    Firma(r)= prefijos de paquete del rastreador r

    Detectados = { r : Firma(r) ∩ Pref(C) ≠ ∅ }

Es la definición "∃ c ∈ C que empieza con un prefijo de r", escrita como intersección de conjuntos.
Si la firma tiene `exclude`, se usa C − {clases de los subpaquetes excluidos}: p. ej.
com.google.android.gms.ads.identifier no prueba AdMob (AUDITORIA.md).

Implementación: con ~440 firmas (16 propias + las de Exodus Privacy, COMPARACION.md) y ~160 000 clases
no se puede recorrer firma por firma. Se indexan los prefijos en un diccionario y, para cada clase, se
buscan SUS prefijos (a lo sumo su profundidad): O(|C|·profundidad). Si dos firmas comparten una clase,
gana el prefijo más largo (el más específico).

Cada detección guarda su evidencia (cuántas clases, ejemplos) y si el SDK es de la MISMA empresa que la
app (first_party): en Facebook, el código de Meta no es un rastreador de terceros.
"""
from __future__ import annotations

from functools import lru_cache
from typing import Iterable

from . import knowledge as kb

# Raíces de paquete → empresa. Sirve para reconocer SDKs de la misma empresa que la app.
OWNERS = {
    "com.facebook": "Meta", "com.instagram": "Meta", "com.whatsapp": "Meta", "com.meta": "Meta", "com.oculus": "Meta",
    "com.google": "Google", "com.android.vending": "Google",
    "com.bytedance": "ByteDance", "com.ss.android": "ByteDance", "com.zhiliaoapp": "ByteDance", "com.pgl": "ByteDance",
    "com.pangle": "ByteDance", "com.lemon": "ByteDance",
    "com.twitter": "X", "com.amazon": "Amazon", "com.microsoft": "Microsoft", "com.yandex": "Yandex",
    "com.tencent": "Tencent", "com.huawei": "Huawei", "com.samsung": "Samsung", "com.snapchat": "Snap", "com.snap": "Snap",
}


def owner_of(name: str | None) -> str | None:
    if not name:
        return None
    best = None
    for root, company in OWNERS.items():
        if (name == root or name.startswith(root + ".")) and (best is None or len(root) > len(best[0])):
            best = (root, company)
    return best[1] if best else None


def dalvik_to_java(name: str) -> str:
    """'Lcom/google/ads/AdView;' → 'com.google.ads.AdView'."""
    if name.startswith("L") and name.endswith(";"):
        name = name[1:-1]
    return name.replace("/", ".")


def class_prefixes(c: str) -> list[str]:
    """Prefijos de una clase, del más largo al más corto."""
    parts = c.split(".")
    return [".".join(parts[:i]) for i in range(len(parts), 0, -1)]


def package_prefixes(class_names: Iterable[str]) -> set[str]:
    pref = set()
    for c in class_names:
        pref.update(class_prefixes(c))
    return pref


class Index:
    def __init__(self, sigs: list[dict]):
        self.sigs = sigs
        self.by_prefix: dict[str, int] = {}
        self.excl: dict[int, set[str]] = {}
        for i, t in enumerate(sigs):
            for p in t["prefixes"]:
                self.by_prefix.setdefault(p, i)      # el primero gana: las firmas propias van antes
            if t.get("exclude"):
                self.excl[i] = set(t["exclude"])

    def tracker_of(self, cls: str) -> tuple[int, str] | None:
        prefs = class_prefixes(cls)
        for p in prefs:                              # el prefijo más largo (más específico) primero
            i = self.by_prefix.get(p)
            if i is not None:
                if i in self.excl and any(q in self.excl[i] for q in prefs):
                    return None
                return i, p
        return None


@lru_cache(maxsize=1)
def _default_index() -> Index:
    return Index(kb.trackers())


def detect_trackers(class_names: Iterable[str], signatures: list[dict] | None = None,
                    package: str | None = None) -> list[dict]:
    idx = _default_index() if signatures is None else Index(signatures)
    hits: dict[int, list] = {}
    for c in class_names:
        r = idx.tracker_of(c)
        if r:
            hits.setdefault(r[0], []).append((c, r[1]))
    app_owner = owner_of(package)
    found = []
    for i in sorted(hits, key=lambda i: (-len(hits[i]), i)):
        t, ev = idx.sigs[i], hits[i]
        prefixes = sorted({p for _, p in ev})
        trk_owner = owner_of(t["prefixes"][0])
        item = {"name": t["name"], "type": t["type"], "desc": t["desc"], "matched_prefix": prefixes[0],
                "n_classes": len(ev), "examples": sorted(c for c, _ in ev)[:3], "source": t.get("source", "proyecto")}
        if app_owner and trk_owner == app_owner:
            item["first_party"] = True
            item["owner"] = trk_owner
        found.append(item)
    return found


def tracker_for_class(java_class: str, signatures: list[dict] | None = None) -> str | None:
    """Nombre del rastreador al que pertenece una clase (para marcar sumideros)."""
    idx = _default_index() if signatures is None else Index(signatures)
    r = idx.tracker_of(java_class)
    return idx.sigs[r[0]]["name"] if r else None


def third_party(trackers: list[dict]) -> list[dict]:
    """Rastreadores de OTRA empresa (los que cuentan en el puntaje)."""
    return [t for t in trackers if not t.get("first_party")]


def sdk_data_access(used: dict[str, Iterable[str]], trackers: list[dict], signatures: list[dict] | None = None) -> list[dict]:
    """Qué datos lee el código de cada rastreador DENTRO de esta app.

    En Android todo el código de un APK comparte los permisos de la app: si le das la ubicación, también la
    tiene el SDK de AppsFlyer que va dentro. `used` = {permiso: clases que llaman a la API que lo exige}
    (grafo de llamadas). Aquí se atribuye cada clase a su rastreador por prefijo de paquete:

        Lee(r) = { p : ∃ c ∈ used[p], c ∈ Firma(r) }

    Es evidencia de código (la llamada existe en el APK), no prueba de que se ejecute ni de que se envíe."""
    idx = _default_index() if signatures is None else Index(signatures)
    meta = {t["name"]: t for t in trackers}
    acc: dict[int, dict[str, list[str]]] = {}
    for pid, classes in used.items():
        for c in classes:
            r = idx.tracker_of(c)
            if r:
                acc.setdefault(r[0], {}).setdefault(pid, []).append(c)
    out = []
    for i, per in acc.items():
        sig = idx.sigs[i]
        t = meta.get(sig["name"], {})
        out.append({"name": sig["name"], "type": sig["type"],
                    "first_party": bool(t.get("first_party")), "owner": t.get("owner"),
                    "data": [{"perm": p, "n_classes": len(cs), "examples": sorted(cs)[:3]} for p, cs in sorted(per.items())]})
    out.sort(key=lambda x: (x["first_party"], -len(x["data"]), x["name"]))
    return out
