"""Fase 3 de la auditoría (AUDITORIA.md, S1 y C1): el puntaje no se satura ni mezcla datos simulados
con apps reales."""
from backend.analysis.report import stats_valid, summary_counts
from backend.analysis.score import breakdown, severity


def app(trackers=0, ads=0, cfg=(), secrets=(), perms=(), raw=("android.permission.INTERNET",), **kw):
    t = [{"name": f"Ads{i}", "type": "Publicidad"} for i in range(ads)] + \
        [{"name": f"Trk{i}", "type": "Analítica"} for i in range(trackers)]
    return {"id": "x", "perms": list(perms), "raw_permissions": list(raw), "trackers": t, "config": list(cfg),
            "secrets": list(secrets), "leaks": [], "latent": [], **kw}


def test_ninguna_categoria_sola_lleva_el_puntaje_a_100():
    """Antes: 7 rastreadores ya sumaban 56 y cualquier combinación llegaba a 100 (TikTok y WhatsApp)."""
    b = breakdown(app(ads=20), 0, True, [], [])
    assert b["privacy"]["items"][0]["points"] == 30 and b["value"] <= 30
    many = [{"id": "exported", "counts": {"servicios": 50, "pantallas": 200}}]
    assert breakdown(app(cfg=many), 0, True, [], [])["security"]["value"] == 25


def test_el_puntaje_distingue_apps_reales_distintas():
    linterna = app(cfg=[{"id": "backup"}, {"id": "exported", "counts": {"receptores": 1}}])
    tiktok = app(trackers=1, ads=1, perms=["LOC", "CONTACTS", "MIC", "ADID"],
                 cfg=[{"id": "backup"}, {"id": "cleartext"}, {"id": "exported", "counts": {"servicios": 6, "proveedores de datos": 5, "pantallas": 17, "receptores": 3}}])
    a = breakdown(linterna, 0, False, [], [])["value"]
    b = breakdown(tiktok, 0, False, ["pub", "terc"], ["gps", "cont", "aud", "adid"])["value"]
    assert a < 10 and 30 <= b < 60


def test_excesivos_contra_base_simulada_no_cuentan():
    stats = {"n": 50, "count": {"BT": 1}, "freq": {"BT": 0.02}}
    real = app(perms=["BT"])
    assert stats_valid(stats, real, store_synthetic=True) == (False, "base_simulada")
    assert stats_valid(stats, {**real, "synthetic": True}, store_synthetic=True) == (True, None)
    assert stats_valid({"n": 3}, real, store_synthetic=False) == (False, "pocas_apps")
    assert summary_counts(real, stats, store_synthetic=True)["excessive"] == 0
    assert summary_counts(real, stats, store_synthetic=False)["excessive"] == 1


def test_gravedad_de_analisis_antiguos_sin_campo():
    assert severity({"kind": "google_api_key"}) == "baja"
    assert severity({"kind": "payment_token"}) == "alta"
    assert severity({"kind": "cleartext_url"}) == "media"
    assert severity({"kind": "cleartext_url", "severity": "baja"}) == "baja"


def test_desglose_explica_cada_punto():
    b = breakdown(app(ads=1, cfg=[{"id": "user_certs"}], secrets=[{"kind": "payment_token"}]), 2, True, ["pub"], ["gps"])
    total_p = sum(i["points"] for i in b["privacy"]["items"])
    total_s = sum(i["points"] for i in b["security"]["items"])
    assert b["privacy"]["value"] == total_p and b["security"]["value"] == total_s
    assert b["value"] == round(0.6 * total_p + 0.4 * total_s)
