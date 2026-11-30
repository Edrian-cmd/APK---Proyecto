"""Puntaje de riesgo (SPEC 5.8), rediseñado en la Fase 3 de la auditoría (AUDITORIA.md, C1).

Antes: min(100, 15·excesivos + 8·rastreadores + 10·datos + 10·fugas + 8·config). Con apps reales se
saturaba (TikTok y WhatsApp = 100) y no distinguía entre ellas. Ahora hay DOS dimensiones, cada una con
partidas de tope propio, y el total las combina:

    privacidad = Σ partidas (rastreadores, riesgos con evidencia, datos sensibles accesibles, excesivos)
    seguridad  = Σ partidas (texto plano, certificados del usuario, depuración, componentes expuestos,
                             copias de seguridad, datos expuestos de gravedad media o alta)
    total      = round(0.6 · privacidad + 0.4 · seguridad)

Cada partida tiene un tope: una sola categoría de hallazgos no puede llevar el puntaje a 100. Los pesos
están en config.json ("score") y el desglose se muestra al usuario. Los "caminos de datos" no suman:
son alcanzabilidad en el grafo, no prueban un envío.
"""
from __future__ import annotations

from . import knowledge as kb

AD_TYPES = {"Publicidad", "Atribución de anuncios"}


def severity(secret: dict) -> str:
    """Gravedad de un dato expuesto; los análisis anteriores a la Fase 1 no la traen y se toma la del tipo."""
    if secret.get("severity"):
        return secret["severity"]
    meta = {x["kind"]: x for x in kb.secret_patterns()["patterns"]}
    return meta.get(secret.get("kind"), {}).get("severity", "media")


def _item(label: str, points: float, cap: float, detail: str) -> dict:
    return {"label": label, "points": int(round(min(points, cap))), "max": int(cap), "detail": detail}


def breakdown(base: dict, n_excessive: int, excessive_valid: bool, risks: list[str], data_nodes: list[str],
              weights: dict | None = None) -> dict:
    w = weights or kb.config()["score"]
    trk = [t for t in base.get("trackers", []) if not t.get("first_party")]   # solo de otras empresas
    n_ads = sum(1 for t in trk if t.get("type") in AD_TYPES)
    sens = [d for d in data_nodes if d in set(w["sensitive_data"])]
    priv = [
        _item("Rastreadores", w["tracker_ad"] * n_ads + w["tracker"] * (len(trk) - n_ads), w["cap_trackers"],
              f"{len(trk)} de otras empresas, {n_ads} de publicidad o atribución"),
        _item("Riesgos con evidencia", w["risk"] * len(risks), w["cap_risks"], f"{len(risks)}"),
        _item("Datos sensibles a su alcance", w["sensitive"] * len(sens), w["cap_sensitive"], f"{len(sens)}"),
        _item("Permisos fuera de lo común en su categoría", w["excessive"] * n_excessive if excessive_valid else 0,
              w["cap_excessive"], f"{n_excessive}" if excessive_valid else "no se evalúa (sin base real suficiente)"),
    ]
    cfg = {c["id"]: c for c in base.get("config", [])}
    sec_items = []
    if "debuggable" in cfg:
        sec_items.append(_item("Se puede depurar", w["debuggable"], w["debuggable"], "android:debuggable"))
    if "cleartext" in cfg:
        part = cfg["cleartext"].get("scope") == "domains"
        sec_items.append(_item("Permite conexiones sin cifrar", w["cleartext_domains" if part else "cleartext"],
                               w["cleartext"], "solo algunos dominios" if part else "en general"))
    if "user_certs" in cfg:
        sec_items.append(_item("Confía en certificados del usuario", w["user_certs"], w["user_certs"], "network_security_config"))
    if "exported" in cfg:
        counts = cfg["exported"].get("counts")
        if counts is None:   # análisis anterior a la Fase 1 o datos de demostración: sin desglose
            hi, lo = 1, 0
        else:
            hi = counts.get("servicios", 0) + counts.get("proveedores de datos", 0)
            lo = counts.get("pantallas", 0) + counts.get("receptores", 0)
        sec_items.append(_item("Componentes abiertos a otras apps", w["exported_high"] * hi + w["exported_low"] * lo,
                               w["cap_exported"], f"{hi} servicios o proveedores, {lo} pantallas o receptores"))
    if "weak_permission" in cfg:
        n = cfg["weak_permission"].get("n", 1)
        sec_items.append(_item("Componentes con un permiso débil o no definido", w["weak_permission"] * n,
                               w["cap_weak_permission"], f"{n}"))
    if "pins_override" in cfg:
        sec_items.append(_item("Fijación de certificados desactivable", w["pins_override"], w["pins_override"], "overridePins"))
    if "backup" in cfg:
        sec_items.append(_item("Datos en copias de seguridad", w["backup"], w["backup"], "allowBackup"))
    sev = [severity(x) for x in base.get("secrets", [])]
    pts = w["secret_high"] * sev.count("alta") + w["secret_medium"] * sev.count("media")
    if pts:
        sec_items.append(_item("Datos expuestos (gravedad media o alta)", pts, w["cap_secrets"],
                               f"{sev.count('alta')} altos, {sev.count('media')} medios"))
    p = min(100, sum(i["points"] for i in priv))
    s = min(100, sum(i["points"] for i in sec_items))
    total = int(round(w["privacy_weight"] * p + (1 - w["privacy_weight"]) * s))
    return {"value": total,
            "privacy": {"value": p, "items": [i for i in priv if i["points"] or "no se evalúa" in i["detail"]]},
            "security": {"value": s, "items": sec_items}}


def risk_level(value: int) -> dict:
    for lv in kb.config()["score_levels"]:
        if value >= lv["min"]:
            return {"value": value, "level": lv["level"], "label": lv["label"], "color": lv["color"]}
    raise ValueError(value)
