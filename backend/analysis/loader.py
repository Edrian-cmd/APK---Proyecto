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
from .callgraph import CallGraph, coverage, find_leaks
from .config_checks import check_config
from .manifest_tree import walk_manifest
from .permissions import classify, effective, map_permissions
from .secrets_fsm import find_secrets
from .trackers import dalvik_to_java, detect_trackers, sdk_data_access, tracker_for_class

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
FACTS_VERSION = 5


class ApkError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


ERRORS = {
    "invalid_apk": "Ese archivo no es un APK válido",
    "too_large": "El archivo es demasiado grande",
    "analysis_failed": "No pudimos analizar esta app (puede estar protegida u ofuscada)",
}


def size_limit_text() -> str:
    """Límite de tamaño legible (sale de config.json → max_upload_mb): '1 GB', '500 MB'…"""
    mb = kb.config()["max_upload_mb"]
    return f"{mb // 1024} GB" if mb % 1024 == 0 else f"{mb} MB"


ERRORS["too_large"] = f"El archivo pesa más de {size_limit_text()}"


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
        # librerías de red empaquetadas en el APK (OkHttp, Retrofit, Cronet…) son métodos internos
        if cls in sink_any or (cls, name) in sink_methods:
            g.sinks[i] = "internet"
        if cls not in tracker_cache:
            tracker_cache[cls] = tracker_for_class(cls)
        if tracker_cache[cls]:
            g.sinks[i] = tracker_cache[cls]
        return i

    used_perms: dict[str, set[str]] = {}   # permiso -> clases que llaman a la API
    # Clases fuente. Las de Android son externas, pero las de Google Play Services (FusedLocationProviderClient,
    # AdvertisingIdClient…) van EMPAQUETADAS en el APK: antes solo se buscaban llamadas a clases externas y
    # esas fuentes nunca se detectaban (verificado con InsecureBankv2: AdMob y Tag Manager leen el AD_ID).
    src_classes = {c for c, _ in src_methods} | set(src_any)
    for ma in dx.get_methods():
        if ma.is_external():
            continue
        a = node(ma)
        for _, callee, _ in ma.get_xref_to():
            b = node(callee)
            g.add_edge(a, b)
            cls = g.classes[b]
            if cls in src_classes and g.classes[a].split("$")[0] != cls.split("$")[0]:  # no la propia clase fuente
                mname = str(callee.get_method().get_name())
                hit = src_methods.get((cls, mname)) or src_any.get(cls)
                if hit:
                    g.source_calls.setdefault(a, [])
                    if hit not in g.source_calls[a]:
                        g.source_calls[a].append(hit)
                    used_perms.setdefault(hit[0], set()).add(g.classes[a])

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
                        used_perms.setdefault(hit[0], set()).add(g.classes[a])
    return g, used_perms


# Prefijos de librerías muy comunes: su código está en casi todas las apps y suele ser genérico
# (p. ej. Glide lee URIs de contactos para cargar fotos de perfil; AppCompat consulta la última
# ubicación para el modo noche). Que una librería tenga ese código no es capacidad de la app.
LIBRARY_PREFIXES = ("androidx.", "android.support.", "com.google.android.material.", "com.google.android.gms.",
                    "com.google.firebase.", "com.google.android.play.", "com.google.common.", "com.google.android.exoplayer",
                    "com.bumptech.glide.", "kotlin.", "kotlinx.", "okhttp3.", "okio.", "retrofit2.", "com.squareup.",
                    "io.reactivex.", "com.facebook.", "org.chromium.", "com.airbnb.lottie.", "coil.", "j$.",
                    "dagger.", "javax.", "org.jetbrains.", "io.grpc.", "com.appsflyer.", "com.adjust.", "com.onesignal.")

# Cambios de Android que hacen que la API ya no esté protegida por ese permiso:
#  - ACCOUNTS: desde Android 8 (API 26) getAccounts*() solo devuelve las cuentas visibles para la app,
#    sin necesidad de GET_ACCOUNTS (developer.android.com/about/versions/oreo/android-8.0-changes#aaad).
#  - PKGS: desde Android 11 (API 30) getInstalledPackages() funciona sin QUERY_ALL_PACKAGES y devuelve
#    solo las apps visibles (las de <queries>) (developer.android.com/training/package-visibility).
NOT_GATED_SINCE = {"ACCOUNTS": 26, "PKGS": 30}
# Y al revés: AD_ID solo se exige a apps con targetSdk ≥ 33; antes el identificador se entrega sin permiso
# (support.google.com/googleplay/android-developer/answer/6048248).
GATED_SINCE = {"ADID": 33}


def code_origin(cls: str, package: str | None) -> str:
    """'propio' (paquete de la app), 'libreria' (librería conocida y genérica), 'ofuscado' u 'otro'
    (código de otra empresa o módulo que no se puede atribuir: se conserva, porque puede ser de la app)."""
    if package and (cls == package or cls.startswith(package + ".")):
        return "propio"
    if cls.startswith(LIBRARY_PREFIXES):
        return "libreria"
    parts = cls.split(".")
    if len(parts) <= 2 or all(len(x) <= 3 for x in parts[:-1]):
        return "ofuscado"
    root = ".".join(parts[:2]) + "."
    if package and package.startswith(root):
        return "propio"   # mismo dominio de la empresa (com.empresa.otroModulo)
    return "otro"


def latent_permissions(used: dict[str, set[str]], P: list[str], target: int | None, package: str | None,
                       queries: int = 0) -> list[dict]:
    """Permisos que la app NO declara pero cuyo código para usarlos está en el APK.

    Es una POSIBILIDAD TÉCNICA, no un hecho: sin el permiso, Android bloquea esa función. Se descarta
    cuando todo el código viene de librerías conocidas o cuando, para su targetSdk, la API ya no
    depende de ese permiso. (El mapeo Axplorer de androguard solo existe hasta Android 7.1 / API 25,
    así que no se usa: daría resultados inválidos para apps actuales.)
    """
    out = []
    for pid in kb.perm_ids():
        classes = used.get(pid)
        if not classes or pid in P:
            continue
        since = NOT_GATED_SINCE.get(pid)
        if since and (target or 0) >= since:
            continue
        if pid in GATED_SINCE and (target or 0) < GATED_SINCE[pid]:
            continue
        origins = {c: code_origin(c, package) for c in classes}
        relevant = sorted(c for c, o in origins.items() if o != "libreria")
        if not relevant:
            continue
        kinds = {origins[c] for c in relevant}
        out.append({"id": pid, "origin": "propio" if "propio" in kinds else "no_identificado",
                    "classes": relevant[:5], "n_classes": len(relevant),
                    "library_classes": sum(1 for o in origins.values() if o == "libreria")})
    return out


def network_security(apk, ref: str | None, app: dict, target: int | None) -> dict:
    """Interpreta res/xml/network_security_config (Android 7+). Si existe, manda sobre usesCleartextTraffic.

    Devuelve {found, base_cleartext, cleartext_domains, protected_domains, user_certs, user_certs_override_pins}.
    Por defecto (sin atributo) Android permite texto plano solo si targetSdk < 28."""
    default = (target or 0) < 28
    out = {"found": False, "base_cleartext": app.get("usesCleartextTraffic") if app.get("usesCleartextTraffic") is not None else default,
           "cleartext_domains": [], "protected_domains": [], "user_certs": False, "user_certs_override_pins": False,
           "system_override_pins": False}
    if not ref:
        return out
    try:
        from androguard.core.axml import AXMLPrinter
        rid = int(str(ref).lstrip("@"), 16)
        res = apk.get_android_resources().get_resolved_res_configs(rid)
        root = AXMLPrinter(apk.get_file(res[0][1])).get_xml_obj()
    except Exception as e:
        log.info("no se pudo leer network_security_config %s: %s", ref, e)
        return out
    out["found"] = True
    out["base_cleartext"] = default
    for el in root:
        tag = el.tag if isinstance(el.tag, str) else ""
        attr = el.attrib.get("cleartextTrafficPermitted")
        if tag == "base-config":
            if attr is not None:
                out["base_cleartext"] = attr.lower() == "true"
            for cert in el.iter("certificates"):
                over = cert.attrib.get("overridePins", "").lower() == "true"
                if cert.attrib.get("src") == "user":
                    out["user_certs"] = True
                    out["user_certs_override_pins"] = over
                elif cert.attrib.get("src") == "system" and over:
                    out["system_override_pins"] = True
        elif tag == "domain-config" and attr is not None:
            doms = [(d.text or "").strip().lower() for d in el.iter("domain") if (d.text or "").strip()]
            (out["cleartext_domains"] if attr.lower() == "true" else out["protected_domains"]).extend(doms)
    return out


def cleartext_possible(url: str, nsc: dict) -> bool:
    """¿Android dejaría a la app usar esta URL http://? (los dominios protegidos exigen https)."""
    host = url[len("http://"):].split("/")[0].split(":")[0].lower()
    match = lambda doms: any(host == d or host.endswith("." + d) for d in doms)
    if match(nsc.get("protected_domains", [])):
        return False
    if match(nsc.get("cleartext_domains", [])):
        return True
    return bool(nsc.get("base_cleartext"))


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
    details = info.permission_details or [{"name": n, "max_sdk": None, "never_for_location": False} for n in raw_perms]
    # P = permisos sensibles que la app pide en Android actual (sin los que tienen maxSdkVersion antiguo)
    current_perms, legacy = effective(details)
    P = map_permissions(current_perms)
    nsc = network_security(apk, (info.application or {}).get("networkSecurityConfig"), info.application or {}, target)
    config = check_config(info, target, nsc)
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
    trackers = detect_trackers(class_names, package=info.package)

    prog(4, STEPS[3])
    strings = [(str(s.get_value()), "classes.dex") for s in dx.get_strings()]
    strings += resource_strings(apk)
    secrets_total: dict[str, int] = {}
    # una URL http:// que Android no dejaría usar (dominio protegido o texto plano prohibido) no es un riesgo
    secrets = find_secrets(strings, secrets_total, url_ok=lambda u: cleartext_possible(u, nsc))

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
    latent_detail = latent_permissions(used, P, target, info.package, info.queries)
    latent = [x["id"] for x in latent_detail]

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
        # permisos que solo se piden en versiones antiguas de Android (no cuentan en P)
        "perms_legacy": legacy,
        # todos los permisos declarados, clasificados por quién los concede
        "permission_info": classify(raw_perms, info.package),
        # BLUETOOTH_SCAN / NEARBY_WIFI_DEVICES con usesPermissionFlags="neverForLocation"
        "never_for_location": [d["name"] for d in details if d.get("never_for_location")],
        "queries": info.queries,
        "trackers": trackers,
        "secrets": secrets,
        "secrets_total": secrets_total,
        "network_security": nsc,
        "leaks": leaks,
        # sin sumideros de red reconocidos, "0 caminos" significa "no se pudo evaluar", no "no hay"
        "leaks_coverage": coverage(g),
        "config": config,
        "latent": latent,
        # evidencia de cada latente: qué clases del APK usan la API y de quién parece ser ese código
        "latent_detail": latent_detail,
        # qué datos lee el código de cada rastreador dentro de la app (todo el APK comparte los permisos)
        "sdk_access": sdk_data_access(used, trackers),
        "stats": {"classes": len(class_names), "methods": len(g.names), "edges": sum(len(v) for v in g.adj.values()),
                  "seconds": round(time.time() - t0, 1)},
        "components": [c.name for c in info.components][:400],
        "app_category": (info.application or {}).get("appCategory"),
        "is_game": bool((info.application or {}).get("isGame")),
        "facts_version": FACTS_VERSION,
        "synthetic": False,
    }
