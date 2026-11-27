from backend.analysis import knowledge as kb
from backend.analysis.inference import closure, deduction_chain, forward_chain
from backend.analysis.prediction import build_stats, p_given_cat, p_given_cat_and, predict


def test_broker_necesita_identidad_y_casa():
    # broker ⇐ iden ∧ casa
    assert "broker" not in closure(["ACCOUNTS"])          # solo identidad
    K = closure(["ACCOUNTS", "LOC_BG"])                    # identidad + historial → casa
    assert {"cue", "iden", "gpsh", "casa", "broker"} <= K


def test_regla_or_basta_una_premisa():
    assert "casa" in closure(["LOC_BG"])          # gpsh → casa
    assert "circ" in closure(["CONTACTS"])        # cont → circ


def test_wifi_cercano_requiere_ubicacion_precisa():
    """Android 10+: los resultados del escaneo Wi-Fi exigen ACCESS_FINE_LOCATION (auditoría B2)."""
    assert "wifi" not in closure(["WIFI"]) and "casa" not in closure(["WIFI"])
    assert {"wifi", "casa"} <= closure(["WIFI", "LOC"])


def test_ubicacion_de_fotos_requiere_media_location():
    assert "galgeo" not in closure(["MEDIA"]) and "casa" not in closure(["MEDIA"])
    assert {"galgeo", "casa"} <= closure(["MEDIA", "MEDIA_LOC"])


def test_psico_encadena_dos_niveles():
    K = closure(["PKGS"])   # apps → cre, sal, fin, amor → pub ; pub ∧ cre → psico
    assert {"apps", "cre", "pub", "psico", "precio"} <= K


def test_punto_fijo_termina_y_es_idempotente():
    todos = list(kb.perm_ids())
    K, _ = forward_chain(todos)
    assert set(K) == set(kb.nodes())          # con todos los permisos se deduce todo
    assert closure(K) == set(K)               # cierre(cierre(P)) = cierre(P)
    assert closure([]) == set()


def test_reglas_ciclicas_terminan():
    rules = [{"id": "a", "op": "or", "from": ["b"]}, {"id": "b", "op": "or", "from": ["a"]}]
    assert closure(["x"], rules) == {"x"}
    assert closure(["a"], rules) == {"a", "b"}


def test_cadena_de_deduccion():
    K, just = forward_chain(["ACCOUNTS", "LOC_BG"])
    assert deduction_chain("broker", just, set(K))[0] in ("ACCOUNTS", "LOC_BG")
    assert deduction_chain("casa", just, set(K)) == ["LOC_BG", "gpsh", "casa"]


# ---------------- probabilidad ----------------
U = ["A", "B", "C", "D"]


def mini_dataset():
    # 10 apps de la categoría "x"
    perms = [["A", "B"], ["A", "B"], ["A", "C"], ["A"], ["A", "B", "C"],
             ["B"], ["B", "C"], ["C"], [], ["A", "B"]]
    return [{"cat": "x", "perms": p} for p in perms]


def test_probabilidades_exactas():
    s = build_stats(mini_dataset(), U)["x"]
    assert s["n"] == 10
    assert p_given_cat(s, "A") == 6 / 10
    assert p_given_cat(s, "B") == 6 / 10
    assert p_given_cat(s, "D") == 0
    p, support = p_given_cat_and(s, "B", "A")    # apps con A: 6; con A y B: 4
    assert (p, support) == (4 / 6, 6)


def test_sin_soporte_minimo_no_hay_q2():
    s = build_stats(mini_dataset(), U)["x"]
    params = {"q1_min_prob": 0.2, "q2_min_prob": 0.25, "q2_min_support": 10}
    out = predict(["C"], s, params=params, universe=U)
    assert [x["perm"] for x in out] == ["A"]     # solo 6 apps con A < 10
    assert out[0]["prob"] == 0.6
    params["q2_min_support"] = 5
    out = predict(["C"], s, params=params, universe=U)
    assert [x["perm"] for x in out] == ["A", "B"]
    assert out[1]["prob"] == round(4 / 6, 4) and out[1]["given"] == "A"


def test_umbral_q1():
    s = build_stats([{"cat": "x", "perms": ["A"]}] + [{"cat": "x", "perms": []}] * 9, U)["x"]
    assert predict([], s, params={"q1_min_prob": 0.2, "q2_min_prob": 0.25, "q2_min_support": 10}, universe=U) == []


def test_latente_desempata_entre_candidatos_que_superan_el_umbral():
    s = build_stats(mini_dataset(), U)["x"]       # P(A)=0.6, P(C)=0.4
    out = predict([], s, latent=["C"], params={"q1_min_prob": 0.2, "q2_min_prob": 0.25, "q2_min_support": 1}, universe=U)
    assert out[0]["perm"] == "C" and out[0]["latent"] is True and out[0]["prob"] == 0.4


def test_latente_sin_respaldo_estadistico_no_se_predice():
    """Auditoría E2: TikTok mostraba 'SMS' como predicción con probabilidad 0 %."""
    s = build_stats(mini_dataset(), U)["x"]       # P(D)=0
    out = predict(["A", "B", "C"], s, latent=["D"], params={"q1_min_prob": 0.2, "q2_min_prob": 0.25, "q2_min_support": 1}, universe=U)
    assert out == []
    assert predict([], {"n": 0}, latent=["D"], universe=U) == []
