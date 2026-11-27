"""Fase 2 de la auditoría (AUDITORIA.md, B1–B4): propiedades que debe cumplir TODA la base de reglas,
no solo los casos de ejemplo. Si alguien agrega una regla que vuelve a saltar de un permiso a un riesgo,
estas pruebas fallan."""
from backend.analysis import knowledge as kb
from backend.analysis.inference import forward_chain
from backend.analysis.prediction import build_stats, predict
from backend.analysis.report import active_rules, build_graph, code_evidence

NONE = {"net": [], "trackers": [], "ads": []}
ALL = {"net": ["x"], "trackers": ["x"], "ads": ["x"]}


def layer_of(i):
    return kb.nodes()[i]["layer"]


def reach(perms, evidence, nfl=()):
    K, _ = forward_chain(perms, active_rules(evidence, list(nfl)))
    return set(K)


def test_cada_regla_tiene_premisas_existentes_y_fuente():
    nodes = kb.nodes()
    for r in kb.rules():
        assert r["from"] and all(f in nodes for f in r["from"]), r["id"]
        assert r.get("source") and "verificar" not in r["source"].lower(), r["id"]
        # las flechas van hacia capas superiores; dentro de la capa 3 un riesgo puede componerse de otro (psico ⇐ pub ∧ cre)
        assert all(layer_of(f) < r["layer"] or (r["layer"] == 3 and layer_of(f) == 3) for f in r["from"]), r["id"]


def test_inferencias_dicen_que_mas_haria_falta_y_riesgos_que_evidencia_exigen():
    for r in kb.rules():
        if r["layer"] == 2:
            assert r.get("requires"), r["id"]
        if r["layer"] == 3:
            assert r.get("needs") and len(r["needs_text"]) == len(r["needs"]), r["id"]


def test_sin_evidencia_en_el_codigo_ningun_conjunto_de_permisos_llega_a_un_riesgo():
    K = reach(list(kb.perm_ids()), NONE)
    assert not [i for i in K if layer_of(i) == 3]


# Riesgos alcanzables con UN solo permiso (y toda la evidencia de código). Cada entrada está justificada
# por la literatura citada en rules.json; cualquier salto nuevo hace fallar la prueba y obliga a revisarlo.
SINGLE_PERMISSION_RISKS = {
    "LOC_BG": {"pub", "track", "psico"},   # historial de ubicación → casa, trabajo, creencias (Golle 2009; de Montjoye 2013)
    "CONTACTS": {"terc"},                   # la agenda ES información de otras personas
    "CALLLOG": {"terc"},                    # el registro de llamadas ES información de otras personas
    "SMS": {"pub"},                         # SMS del banco → situación financiera → perfil
    "PKGS": {"pub", "psico"},               # apps instaladas → rasgos personales (Seneviratne 2014)
    "ADID": {"pub"},                        # identificador publicitario → actividad entre apps (Binns 2018)
}


def test_riesgos_con_un_solo_permiso_son_solo_los_justificados():
    """B1: antes CÁMARA → fotos → rostro → 'exposición de terceros (Cambridge Analytica)', Bluetooth →
    'con quién convives', llamadas nocturnas → 'vida sentimental' → perfil publicitario, etc."""
    for p in kb.perm_ids():
        risks = {i for i in reach([p], ALL) if layer_of(i) == 3}
        assert risks == SINGLE_PERMISSION_RISKS.get(p, set()), (p, risks)


def test_camara_sola_no_lleva_a_ningun_riesgo():
    assert not {i for i in reach(["CAMERA"], ALL) if layer_of(i) == 3}


def test_con_quien_convives_necesita_bluetooth_y_ubicacion_en_segundo_plano():
    assert "conv" not in reach(["BT"], ALL) and "conv" not in reach(["BT", "WIFI"], ALL)
    assert "conv" in reach(["BT", "LOC_BG"], ALL)
    # TikTok declara BLUETOOTH_SCAN con neverForLocation: no se usa Bluetooth para inferir lugares
    assert "conv" not in reach(["BT", "LOC_BG"], ALL, nfl=["android.permission.BLUETOOTH_SCAN"])


def test_perfil_publicitario_exige_sdk_de_anuncios():
    assert "pub" not in reach(["PKGS"], {"net": ["x"], "trackers": [], "ads": []})
    assert "pub" in reach(["PKGS"], {"net": ["x"], "trackers": [], "ads": ["x"]})


def test_evidencia_del_codigo():
    base = {"raw_permissions": ["android.permission.INTERNET"], "perms": ["ADID"],
            "trackers": [{"name": "AppsFlyer", "type": "Atribución de anuncios"}, {"name": "Firebase Analytics", "type": "Analítica"}]}
    ev = code_evidence(base)
    assert ev["net"] and len(ev["trackers"]) == 2 and len(ev["ads"]) == 2
    assert code_evidence({"raw_permissions": ["android.permission.CAMERA"], "perms": [], "trackers": []}) == NONE


def test_cada_nodo_del_grafo_dice_su_nivel_y_su_justificacion():
    graph, _ = build_graph(["CONTACTS", "LOC_BG", "PKGS"], {"n": 0}, [], ALL)
    lv = {n["id"]: n for n in graph["nodes"]}
    assert lv["CONTACTS"]["level"] == "hecho" and lv["cont"]["level"] == "capacidad"
    assert lv["casa"]["level"] == "inferencia" and lv["casa"]["requires"]
    assert lv["terc"]["level"] == "riesgo" and lv["terc"]["evidence"] == ["x"]
    for n in graph["nodes"]:
        if n["layer"] > 0:
            assert n["chain"][0] in kb.perm_ids() and n["chain"][-1] == n["id"]   # cadena desde un permiso


def test_prediccion_encadenada_lleva_probabilidad_conjunta():
    apps = [{"cat": "x", "perms": p} for p in [["A", "B"]] * 6 + [["A"]] * 4 + [[]] * 10]
    out = predict([], build_stats(apps, ["A", "B"])["x"], params={"q1_min_prob": .2, "q2_min_prob": .25, "q2_min_support": 5},
                  universe=["A", "B"])
    assert out[0]["prob"] == 0.5 and out[1]["prob"] == 0.6 and out[1]["joint"] == 0.3


def test_venta_a_intermediarios_exige_un_rastreador():
    """WhatsApp: declarar AD_ID no prueba que se compartan datos con terceros."""
    ads_only = {"net": ["x"], "trackers": [], "ads": ["AD_ID"]}
    assert "broker" not in reach(["ACCOUNTS", "LOC_BG"], ads_only)
    assert "broker" in reach(["ACCOUNTS", "LOC_BG"], ALL)


def test_permiso_limitado_a_android_antiguo_no_se_predice():
    """Linterna: limitó CÁMARA a Android ≤ 6; no tiene sentido predecir que la pedirá."""
    stats = build_stats([{"cat": "x", "perms": ["CAMERA"]}] * 9 + [{"cat": "x", "perms": []}], list(kb.perm_ids()))["x"]
    _, preds = build_graph([], stats, [], ALL, [], ["CAMERA"])
    assert "CAMERA" not in [p["perm"] for p in preds]
    _, preds = build_graph([], stats, [], ALL, [], [])
    assert preds[0]["perm"] == "CAMERA"
