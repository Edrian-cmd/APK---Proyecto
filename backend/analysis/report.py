"""Ensambla el AnalysisResult (SPEC 8.1) a partir de los hechos base y una categoría.

Aquí se juntan los módulos: conjuntos (excesivos), lógica (inferencias),
probabilidad (predicciones), similitud (vecinos y categoría sugerida) y puntaje.
"""
from __future__ import annotations

from . import knowledge as kb
from .inference import deduction_chain, forward_chain
from .permissions import LEVEL_TEXT, describe_excessive, excessive, typical
from .prediction import predict
from .score import breakdown, risk_level, severity
from .category_hint import suggest as suggest_category_for
from .similarity import features, knn, place_new_app


def enough_data(stats_cat: dict) -> bool:
    """¿Hay suficientes apps de la categoría en la base para hablar de "lo normal"?"""
    return stats_cat.get("n", 0) >= kb.config()["min_category_apps"]


def judged(perms: list[str], stats_cat: dict) -> list[str]:
    """Permisos sobre los que la base puede opinar: los que existen en sus datos. Un permiso que la
    base nunca registró (p. ej. ubicación aproximada en la demostración) no se juzga "excesivo"."""
    count = stats_cat.get("count", {})
    return [p for p in perms if p in count]


def scored_secrets(base: dict) -> int:
    """Para el puntaje solo cuentan los datos expuestos de gravedad media o alta (las claves de Google,
    públicas por diseño, y las IP de servidores no son un riesgo para el usuario)."""
    return sum(1 for x in base["secrets"] if severity(x) != "baja")


def stats_valid(stats_cat: dict, base: dict, store_synthetic: bool) -> tuple[bool, str | None]:
    """¿Se puede decir qué es "normal" para esta app? Hacen falta suficientes apps de su categoría y,
    si la app es real, una base real: frecuencias inventadas no sirven para juzgar una app real (S1)."""
    if not enough_data(stats_cat):
        return False, "pocas_apps"
    if store_synthetic and not base.get("synthetic"):
        return False, "base_simulada"
    return True, None


def deduced(base: dict) -> tuple[list[str], list[str]]:
    """(datos de capa 1, riesgos de capa 3) que se deducen HOY de los permisos y la evidencia del APK."""
    rules = active_rules(code_evidence(base), base.get("never_for_location", []))
    K, _ = forward_chain(base["perms"], rules)
    nodes = kb.nodes()
    return [i for i in K if nodes[i]["layer"] == 1], [i for i in K if nodes[i]["layer"] == 3]


def summary_counts(base: dict, stats_cat: dict, store_synthetic: bool = False) -> dict:
    valid, _ = stats_valid(stats_cat, base, store_synthetic)
    T = typical(stats_cat.get("freq", {})) if valid else []
    exc = excessive(judged(base["perms"], stats_cat), T) if valid else []
    data, risks = deduced(base)
    n = {"excessive": len(exc), "trackers": sum(1 for t in base["trackers"] if not t.get("first_party")), "secrets": scored_secrets(base),
         "leaks": len(base["leaks"]), "config": sum(1 for c in base["config"] if not c.get("info_only")), "risks": len(risks)}
    n["score"] = breakdown(base, len(exc), valid, risks, data)["value"]
    return n


# Modelo de cuatro niveles (AUDITORIA.md, Fase 2). La capa de cada nodo dice qué TIPO de afirmación es:
LEVELS = {0: "hecho",       # el permiso está declarado en el APK (verificable)
          1: "capacidad",   # la app puede obtener el dato si el usuario concede el permiso
          2: "inferencia",  # se podría deducir procesando datos acumulados ('requires' dice qué falta)
          3: "riesgo"}      # depende de lo que haga la empresa; el APK solo aporta evidencia ('needs')

AD_TYPES = {"Publicidad", "Atribución de anuncios"}


def code_evidence(base: dict) -> dict[str, list[str]]:
    """Evidencia del APK que exigen los riesgos (capa 3): {clave: [textos de evidencia]} (vacía = no hay)."""
    raw = base.get("raw_permissions", [])
    trk = base.get("trackers", [])
    ev: dict[str, list[str]] = {"net": [], "trackers": [], "ads": []}
    if "android.permission.INTERNET" in raw:
        ev["net"].append("Declara el permiso INTERNET.")
    elif not raw:
        ev["net"].append("App de demostración: se supone acceso a internet.")
    for t in trk:
        if t.get("first_party"):
            # SDK de la misma empresa (Meta en Facebook): no es compartir con terceros, pero sí indica publicidad
            if t["type"] in AD_TYPES:
                ev["ads"].append(f"Incluye {t['name']} ({t['type'].lower()}, de la misma empresa: {t.get('owner')}).")
            continue
        ev["trackers"].append(f"Incluye {t['name']} ({t['type'].lower()}).")
        if t["type"] in AD_TYPES:
            ev["ads"].append(f"Incluye {t['name']} ({t['type'].lower()}).")
    if "ADID" in base.get("perms", []):
        ev["ads"].append("Declara el permiso del identificador publicitario (AD_ID).")
    labels = data_labels()
    for s in sdk_access(base):
        if s["first_party"]:
            continue
        readable = [d for d in s["data"] if d["available"]]
        if readable:
            ev["trackers"].append(f"El código de {s['name']} lee: " + ", ".join(
                f"{labels.get(d['perm'], d['perm']).lower()} ({d['n_classes']} {'clase' if d['n_classes'] == 1 else 'clases'})" for d in readable) + ".")
            if any(d["perm"] == "ADID" for d in readable):
                ev["ads"].append(f"El código de {s['name']} lee el identificador publicitario.")
    return ev


def data_labels() -> dict[str, str]:
    """Permiso → dato que protege, en palabras ("Tu ubicación")."""
    return {x["perm"]: x["data_label"] for x in kb.sources_sinks()["sources"]}


def data_available(perm: str, base: dict) -> bool:
    """¿El código de la app (y de sus SDKs) puede leer ese dato? Si la app tiene el permiso; el identificador
    publicitario, además, se entrega sin permiso a las apps con targetSdk < 33."""
    if perm in base.get("perms", []):
        return True
    return perm == "ADID" and (base.get("target_sdk") or 0) < 33


def sdk_access(base: dict) -> list[dict]:
    """sdk_access de los hechos base, con 'available' en cada dato (Android lo deja leer o lo bloquea)."""
    labels = data_labels()
    return [{**s, "data": [{**d, "available": data_available(d["perm"], base), "label": labels.get(d["perm"], d["perm"])}
                           for d in s["data"]]}
            for s in base.get("sdk_access", [])]


def add_sdk_nodes(graph: dict, base: dict) -> None:
    """Agrega al grafo un nodo por cada SDK de otra empresa (o de la misma) cuyo código lee datos que la app
    PUEDE obtener. Va en la capa de riesgos, unido a los datos que lee: es evidencia concreta del APK (la
    llamada existe en el código de ese SDK), no una regla general. No suma al puntaje (los rastreadores ya
    cuentan en él)."""
    kb_nodes = kb.nodes()
    present = {n["id"] for n in graph["nodes"] if n["status"] != "predicted" and n["layer"] == 1}
    for s in sdk_access(base):
        targets, ev = [], []
        for d in s["data"]:
            if not d["available"]:
                continue
            ds = [nid for nid in present if d["perm"] in kb_nodes[nid]["from"]]
            if not ds and d["perm"] == "ADID" and "adid" in kb_nodes:
                # targetSdk < 33: el identificador se entrega sin permiso, así que el dato existe aunque no lo declare
                graph["nodes"].append({"id": "adid", "layer": 1, "label": kb_nodes["adid"]["label"], "level": LEVELS[1],
                                       "status": "deducible", "because": [], "chain": ["adid"],
                                       "note": "La app no declara el permiso AD_ID, pero no lo necesita: apunta a Android 12 "
                                               "o anterior (targetSdk < 33), y ahí el identificador se entrega sin pedirlo."})
                graph["edges"].append(["APP", "adid"])
                present.add("adid")
                ds = ["adid"]
            if not ds:
                continue
            targets += [x for x in ds if x not in targets]
            ev.append({"perm": d["perm"], "label": data_labels().get(d["perm"], d["perm"]), "data": ds,
                       "n_classes": d["n_classes"], "examples": d["examples"]})
        if not targets:
            continue
        nid = "sdk:" + s["name"]
        graph["nodes"].append({"id": nid, "layer": 3, "label": s["name"], "level": "sdk", "status": "deducible",
                               "kind": "sdk", "from": targets, "op": "or", "type": s["type"],
                               "first_party": s["first_party"], "owner": s["owner"], "reads": ev})
        graph["edges"] += [[t, nid] for t in targets]


def active_rules(evidence: dict[str, list[str]], never_for_location: list[str]) -> list[dict]:
    """Reglas aplicables a ESTA app: un riesgo sin la evidencia que exige no se deduce, y si la app
    declara BLUETOOTH_SCAN con neverForLocation no se usan los dispositivos Bluetooth para inferir lugares."""
    bt_nfl = "android.permission.BLUETOOTH_SCAN" in never_for_location
    out = []
    for r in kb.rules():
        needs = r.get("needs")
        if needs and not any(evidence.get(k) for k in needs):
            continue
        if bt_nfl and r["layer"] >= 2 and "bt" in r["from"]:
            continue
        out.append(r)
    return out


def build_graph(P: list[str], stats_cat: dict, latent: list[str], evidence: dict | None = None,
                never_for_location: list[str] | None = None, legacy: list[str] | None = None) -> tuple[dict, list[dict]]:
    nodes_kb = kb.nodes()
    evidence = evidence if evidence is not None else {"net": ["?"], "trackers": [], "ads": []}
    rules = active_rules(evidence, never_for_location or [])
    K0, just0 = forward_chain(P, rules)
    conf = set(K0)
    # un permiso que la app limitó a Android antiguo (maxSdkVersion) lo dejó a propósito: no se predice
    universe = [q for q in kb.perm_ids() if q not in set(legacy or [])]
    preds = predict(P, stats_cat, latent, universe=universe)
    q1 = next((x for x in preds if x["step"] == 1), None)
    q2 = next((x for x in preds if x["step"] == 2), None)
    K1, just1 = forward_chain(list(P) + ([q1["perm"]] if q1 else []), rules)
    K2, just2 = forward_chain(list(P) + [x["perm"] for x in preds], rules)
    S1, S2 = set(K1), set(K2)

    out_nodes = []
    for nid, n in nodes_kb.items():
        if nid not in S2:
            continue
        node = {"id": nid, "layer": n["layer"], "label": n["label"], "level": LEVELS[n["layer"]]}
        if n.get("requires"):
            node["requires"] = n["requires"]
        if n.get("needs"):
            node["evidence"] = [t for k in n["needs"] for t in evidence.get(k, [])]
        if nid in conf:
            node["status"] = "confirmed" if n["layer"] == 0 else "deducible"
            if n["layer"] > 0:
                node["because"] = just0.get(nid, [])
                node["chain"] = deduction_chain(nid, just0, prefer=conf)
        else:
            step = 1 if nid in S1 else 2
            node["status"] = "predicted"
            node["step"] = step
            j = just1 if step == 1 else just2
            if n["layer"] == 0:
                pr = q1 if q1 and q1["perm"] == nid else q2
                node["prob"] = pr["prob"]
                if pr.get("given"):
                    node["given"] = pr["given"]
                node["latent"] = bool(pr.get("latent"))
            else:
                node["because"] = j.get(nid, [])
                node["chain"] = deduction_chain(nid, j, prefer=conf)
        out_nodes.append(node)

    edges = []
    present = {n["id"] for n in out_nodes}
    for n in out_nodes:
        if n["layer"] == 0:
            if n.get("given"):
                edges.append([n["given"], n["id"]])
            else:
                edges.append(["APP", n["id"]])
        else:
            for f in nodes_kb[n["id"]]["from"]:
                if f in present:
                    edges.append([f, n["id"]])

    predictions = []
    for x in preds:
        if x["step"] == 1:
            unl = [i for i in K1 if i not in conf and nodes_kb[i]["layer"] > 0]
        else:
            unl = [i for i in K2 if i not in S1 and nodes_kb[i]["layer"] > 0]
        predictions.append({**x, "label": nodes_kb[x["perm"]]["label"], "unlocks": unl})
    return {"nodes": out_nodes, "edges": edges}, predictions


def assemble(base: dict, store, category_id: str | None = None, suggested: bool = False,
             suggest_from=None, in_mine: bool = False) -> dict:
    """base: hechos estáticos del APK. store: base de comparación activa (demostración o Mi base).

    category_id: categoría guardada; si falta, se sugiere por k-vecinos en `suggest_from` (o en store).
    """
    cfg = kb.config()
    F = features(base["perms"], [t["name"] for t in base["trackers"]])
    if not category_id or not kb.category_by_id(category_id):
        category_id, _ = suggest_category_for(base, (suggest_from or store).apps)
        suggested = True
    cat = kb.category_by_id(category_id)
    stats_cat = store.stats.get(category_id, {"n": 0, "count": {}, "pair": {}, "freq": {}})
    freq = stats_cat.get("freq", {})
    enough = enough_data(stats_cat)

    # Con pocas apps de la categoría no se puede decir qué es "normal": sin excesivos ni
    # predicciones estadísticas (los permisos latentes sí se muestran: son evidencia del código).
    # Los excesivos se calculan para mostrarlos, pero solo cuentan en el puntaje si la base es válida
    T = typical(freq) if enough else []
    exc = excessive(judged(base["perms"], stats_cat), T) if enough else []
    valid, why_not = stats_valid(stats_cat, base, store.synthetic)
    graph, predictions = build_graph(base["perms"], stats_cat if enough else {"n": 0}, base.get("latent", []),
                                     code_evidence(base), base.get("never_for_location", []),
                                     [x["id"] for x in base.get("perms_legacy", []) if x.get("id")])

    today = [n for n in graph["nodes"] if n["status"] != "predicted"]
    score = breakdown(base, len(exc), valid, [n["id"] for n in today if n["layer"] == 3],
                      [n["id"] for n in today if n["layer"] == 1])
    add_sdk_nodes(graph, base)          # después del puntaje: los SDKs ya cuentan como rastreadores

    nb = knn(F, store.apps, cfg["neighbors_k"], exclude_id=base["id"])
    if base["id"] in store.by_id and "x" in store.by_id[base["id"]]:
        me = store.by_id[base["id"]]
        pos = {"x": me["x"], "y": me["y"], "in_dataset": True}
    else:
        # se ubica junto a las apps más parecidas DE SU CATEGORÍA (si hay), para que quede dentro de su grupo
        same = [a for a in store.apps if a["cat"] == category_id and "x" in a]
        anchor = [a for a, _ in knn(F, same, cfg["neighbors_k"], exclude_id=base["id"])] if same else [a for a, _ in nb]
        x, y = place_new_app(anchor, base["id"])
        pos = {"x": x, "y": y, "in_dataset": False}

    return {
        "id": base["id"],
        "name": base["name"],
        "package": base.get("package", ""),
        "version": base.get("version", ""),
        "category": {"id": cat["id"], "name": cat["name"], "color": cat["color"], "suggested": suggested},
        "score": {**risk_level(score["value"]), "privacy": score["privacy"], "security": score["security"]},
        # ¿los juicios estadísticos (excesivos, predicciones) se apoyan en una base válida para esta app?
        "stats_valid": valid,
        "stats_invalid_reason": why_not,
        "permissions": {
            "all": base["perms"],
            "raw": base.get("raw_permissions", []),
            "typical": T,
            "excessive": describe_excessive(exc, freq),
            "latent": base.get("latent", []),
            # evidencia de cada latente (clases del APK) — vacío en análisis anteriores a FACTS_VERSION 3
            "latent_detail": base.get("latent_detail", []),
            # permisos que solo se piden en Android antiguo (maxSdkVersion): no cuentan
            "legacy": base.get("perms_legacy", []),
            # todos los permisos declarados con su nivel de protección (AOSP)
            "info": [{**x, "kind_text": LEVEL_TEXT.get(x.get("kind"), x.get("kind"))} for x in base.get("permission_info", [])],
            "never_for_location": base.get("never_for_location", []),
        },
        "trackers": base["trackers"],
        # qué datos lee el código de cada SDK dentro de la app ('available' = Android lo deja leer)
        "sdk_access": sdk_access(base),
        "secrets": base["secrets"],
        "secrets_total": base.get("secrets_total", {}),
        "leaks": base["leaks"],
        "leaks_coverage": base.get("leaks_coverage"),
        "config": base["config"],
        "facts_version": base.get("facts_version", 1),
        "graph": graph,
        "predictions": predictions,
        "neighbors": [{"id": a["id"], "name": a["name"], "cat": a["cat"], "similarity": round(s, 4)} for a, s in nb],
        "position": pos,
        "category_size": stats_cat.get("n", 0),
        "insufficient": None if enough else {"n": stats_cat.get("n", 0), "min": cfg["min_category_apps"]},
        "base": store.info(),
        "in_mine": in_mine,
        "synthetic": bool(base.get("synthetic")),
        "dataset_synthetic": store.synthetic,
        "stats": base.get("stats", {}),
    }
