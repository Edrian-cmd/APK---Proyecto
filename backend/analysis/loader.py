"""Carga del APK con androguard y extracción de los hechos estáticos (SPEC 5.1 a 5.7).

El resultado ("hechos base") no depende de la categoría: con ellos, report.assemble()
calcula excesivos, puntaje, inferencias, predicciones y vecinos para cualquier categoría.

API de androguard verificada con la versión 4.1.4:
    androguard.core.apk.APK, androguard.core.dex.DEX, androguard.core.analysis.analysis.Analysis
    APK.get_android_manifest_xml() → lxml.Element; APK.get_all_dex(); Analysis.add(); create_xref()
    MethodAnalysis.get_xref_to(), .is_external(), .get_method(); Analysis.get_strings()
"""
from __future__ import annotations

import hashlib
import logging
import time
import zipfile
from pathlib import Path
from typing import Callable

from . import knowledge as kb
from .callgraph import CallGraph, find_leaks
from .config_checks import check_config
from .manifest_tree import walk_manifest
from .permissions import map_permissions
from .secrets_fsm import find_secrets
from .trackers import dalvik_to_java, detect_trackers, tracker_for_class

log = logging.getLogger(__name__)

STEPS = [
    "Descomprimiendo el APK…",
    "Leyendo el AndroidManifest.xml…",
    "Buscando rastreadores…",
    "Buscando datos expuestos…",
    "Recorriendo el grafo de llamadas…",
    "Deduciendo qué puede saber de ti…",
]


# Sube cuando cambian los hechos que se extraen: los resultados en caché más viejos se recalculan.
FACTS_VERSION = 2


class ApkError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


ERRORS = {
    "invalid_apk": "Ese archivo no es un APK válido",
    "too_large": "El archivo pesa más de 200 MB",
    "analysis_failed": "No pudimos analizar esta app (puede estar protegida u ofuscada)",
}


def sha256_file(path: str | Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def validate(path: str | Path, filename: str) -> None:
    max_mb = kb.config()["max_upload_mb"]
    if not filename.lower().endswith(".apk"):
        raise ApkError("invalid_apk", ERRORS["invalid_apk"])
    if Path(path).stat().st_size > max_mb * 1024 * 1024:
        raise ApkError("too_large", ERRORS["too_large"])
    if not zipfile.is_zipfile(path):
        raise ApkError("invalid_apk", ERRORS["invalid_apk"])
    try:
        with zipfile.ZipFile(path) as z:
            names = set(z.namelist())
    except zipfile.BadZipFile:
        raise ApkError("invalid_apk", ERRORS["invalid_apk"])
    if "AndroidManifest.xml" not in names:
        raise ApkError("invalid_apk", ERRORS["invalid_apk"])


def _quiet_androguard():
    try:
        from loguru import logger as lg
        lg.remove()
        lg.add(lambda m: None, level="ERROR")
    except Exception:  # pragma: no cover
        pass


def _java_name(cls_java: str, method: str, external: bool) -> str:
    if external:
        return cls_java.rsplit(".", 1)[-1].replace("$", ".") + "." + method
    return cls_java + "." + method


def build_callgraph(dx, dex_list) -> tuple[CallGraph, set[str]]:
    """Construye el grafo de llamadas y marca fuentes y sumideros. Devuelve (grafo, permisos leídos por el código)."""
    ss = kb.sources_sinks()
    src_methods: dict[tuple[str, str], tuple[str, str]] = {}
    src_any: dict[str, tuple[str, str]] = {}
    for s in ss["sources"]:
        api_short = s["class"].rsplit(".", 1)[-1].replace("$", ".")
        if s["methods"]:
            for m in s["methods"]:
                src_methods[(s["class"], m)] = (s["perm"], f"{api_short}.{m}")
        else:
            src_any[s["class"]] = (s["perm"], api_short)
    sink_methods = set()
    sink_any = set()
    for s in ss["sinks"]:
        if s["methods"]:
            for m in s["methods"]:
                sink_methods.add((s["class"], m))
        else:
            sink_any.add(s["class"])

    g = CallGraph()
    ids: dict[object, int] = {}
    tracker_cache: dict[str, str | None] = {}

    def node(ma) -> int:
        i = ids.get(ma)
        if i is not None:
            return i
        cls = dalvik_to_java(str(ma.get_method().get_class_name()))
        name = str(ma.get_method().get_name())
        ext = ma.is_external()
        i = g.add_method(_java_name(cls, name, ext), cls)
        ids[ma] = i
        if ext:
            if cls in sink_any or (cls, name) in sink_methods:
                g.sinks[i] = "internet"
        if cls not in tracker_cache:
            tracker_cache[cls] = tracker_for_class(cls)
        if tracker_cache[cls]:
            g.sinks[i] = tracker_cache[cls]
        return i

    used_perms: set[str] = set()
    for ma in dx.get_methods():
        if ma.is_external():
            continue
        a = node(ma)
        for _, callee, _ in ma.get_xref_to():
            b = node(callee)
            g.add_edge(a, b)
            if callee.is_external():
                cls = dalvik_to_java(str(callee.get_method().get_class_name()))
                mname = str(callee.get_method().get_name())
                hit = src_methods.get((cls, mname)) or src_any.get(cls)
                if hit:
                    g.source_calls.setdefault(a, [])
                    if hit not in g.source_calls[a]:
                        g.source_calls[a].append(hit)
                    used_perms.add(hit[0])

    # Fuentes que se usan como campo estático (p. ej. ContactsContract.Contacts.CONTENT_URI):
    # androguard no crea referencias a campos externos, así que se buscan las instrucciones sget.
    field_targets = {}
    strings = set()
    for d in dex_list:
        try:
            strings.update(str(s) for s in d.get_strings())
        except Exception:
            pass
    for cls, hit in src_any.items():
        desc = "L" + cls.replace(".", "/") + ";"
        if desc in strings:
            field_targets[desc] = hit
    if field_targets:
        deadline = time.time() + 25
        for ma in dx.get_methods():
            if ma.is_external() or time.time() > deadline:
                continue
            try:
                ins_iter = ma.get_method().get_instructions()
            except Exception:
                continue
            for ins in ins_iter:
                if not ins.get_name().startswith("sget"):
                    continue
                out = ins.get_output()
                for desc, hit in field_targets.items():
                    if desc in out:
                        a = node(ma)
                        g.source_calls.setdefault(a, [])
                        if hit not in g.source_calls[a]:
                            g.source_calls[a].append(hit)
                        used_perms.add(hit[0])
    return g, used_perms


def axplorer_permissions(dx, apilevel) -> set[str]:
    """Permisos que el código necesita según el mapeo API→permiso de androguard (Axplorer)."""
    out = set()
    table = kb.android_to_perm()
    try:
        for _meth, perms in dx.get_permissions(apilevel):
            for p in perms:
                if p in table:
                    out.add(table[p])
    except Exception as e:  # el mapeo no existe para todos los niveles de API
        log.info("sin mapeo Axplorer: %s", e)
    return out


def resource_strings(apk) -> list[tuple[str, str]]:
    out = []
    try:
        arsc = apk.get_android_resources()
        if arsc is None:
            return out
        for pkg in arsc.get_packages_names():
            xml = arsc.get_string_resources(pkg)
            if not xml:
                continue
            from lxml import etree
            root = etree.fromstring(xml)
            for el in root:
                if el.text:
                    out.append((el.text, "res/values/strings.xml"))
    except Exception as e:
        log.info("no se pudieron leer los recursos: %s", e)
    return out


def analyze_apk(path: str | Path, filename: str, progress: Callable[[int, str], None] | None = None,
                sha: str | None = None) -> dict:
    prog = progress or (lambda i, s: None)
    _quiet_androguard()
    from androguard.core.analysis.analysis import Analysis
    from androguard.core.apk import APK
    from androguard.core.dex import DEX

    prog(1, STEPS[0])
    validate(path, filename)
    sha = sha or sha256_file(path)
    t0 = time.time()
    try:
        apk = APK(str(path))
    except Exception as e:
        log.exception("APK no válido")
        raise ApkError("invalid_apk", ERRORS["invalid_apk"]) from e

    prog(2, STEPS[1])
    root = apk.get_android_manifest_xml()
    if root is None:
        raise ApkError("invalid_apk", ERRORS["invalid_apk"])
    info = walk_manifest(root)
    try:
        target = int(apk.get_effective_target_sdk_version())
    except Exception:
        target = info.target_sdk
    raw_perms = info.permissions or list(apk.get_permissions())
    P = map_permissions(raw_perms)
    config = check_config(info, target)
    try:
        name = apk.get_app_name() or info.package or Path(filename).stem
    except Exception:
        name = info.package or Path(filename).stem
    if not name or name.startswith("@"):
        name = Path(filename).stem

    prog(3, STEPS[2])
    try:
        dex_list = [DEX(raw) for raw in apk.get_all_dex()]
        dx = Analysis()
        for d in dex_list:
            dx.add(d)
        dx.create_xref()
    except Exception as e:
        log.exception("fallo al leer classes.dex")
        raise ApkError("analysis_failed", ERRORS["analysis_failed"]) from e
    class_names = [dalvik_to_java(str(c.name)) for c in dx.get_classes() if not c.is_external()]
    if not class_names:
        raise ApkError("analysis_failed", ERRORS["analysis_failed"])
    trackers = detect_trackers(class_names)

    prog(4, STEPS[3])
    strings = [(str(s.get_value()), "classes.dex") for s in dx.get_strings()]
    strings += resource_strings(apk)
    secrets = find_secrets(strings)

    prog(5, STEPS[4])
    cg_cfg = kb.config()["callgraph"]
    g, used = build_callgraph(dx, dex_list)
    ss = kb.sources_sinks()
    data_labels = {s["perm"]: s["data_label"] for s in ss["sources"]}
    leaks = find_leaks(g, max_depth=cg_cfg["max_bfs_depth"], caller_levels=cg_cfg["caller_levels"],
                       max_warshall_nodes=cg_cfg["max_warshall_nodes"], display=ss["leak_display"],
                       data_labels=data_labels)
    # Solo cuenta como fuga si la app tiene el permiso para leer ese dato
    leaks = [lk for lk in leaks if lk["data"] in P]
    latent_code = {p for p in used if p not in P}
    latent_ax = {p for p in axplorer_permissions(dx, target) if p not in P}
    latent = [p for p in kb.perm_ids() if p in latent_code or p in latent_ax]

    prog(6, STEPS[5])
    return {
        "id": sha,
        "name": name,
        "package": info.package or apk.get_package(),
        "version": apk.get_androidversion_name() or "",
        "target_sdk": target,
        "min_sdk": info.min_sdk,
        "raw_permissions": raw_perms,
        "perms": P,
        "trackers": trackers,
        "secrets": secrets,
        "leaks": leaks,
        "config": config,
        "latent": latent,
        "stats": {"classes": len(class_names), "methods": len(g.names), "edges": sum(len(v) for v in g.adj.values()),
                  "seconds": round(time.time() - t0, 1)},
        "components": [c.name for c in info.components][:400],
        "app_category": (info.application or {}).get("appCategory"),
        "is_game": bool((info.application or {}).get("isGame")),
        "facts_version": FACTS_VERSION,
        "synthetic": False,
    }
