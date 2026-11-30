"""Qué datos lee el código de cada SDK dentro de la app (sdk_access). Todo el APK comparte los permisos de la app."""
from pathlib import Path

import pytest

from backend.analysis.report import add_sdk_nodes, assemble, code_evidence, sdk_access
from backend.analysis.trackers import sdk_data_access
from backend.store import Bases

ROOT = Path(__file__).resolve().parents[2]


def test_cada_clase_se_atribuye_a_su_sdk():
    used = {"LOC": {"com.appsflyer.internal.AFa1", "com.ejemplo.app.Mapa"},
            "ADID": {"com.appsflyer.internal.AFb2", "com.google.android.gms.ads.internal.request.zzl"}}
    trk = [{"name": "AppsFlyer", "type": "Atribución de anuncios"}, {"name": "Google AdMob", "type": "Publicidad"}]
    out = {s["name"]: s for s in sdk_data_access(used, trk)}
    assert {d["perm"] for d in out["AppsFlyer"]["data"]} == {"LOC", "ADID"}
    assert [d["perm"] for d in out["Google AdMob"]["data"]] == ["ADID"]
    assert "com.ejemplo.app.Mapa" not in str(out)          # el código propio de la app no es de un SDK


def _base(perms, target=34, access=None):
    return {"id": "x", "name": "X", "perms": perms, "target_sdk": target, "raw_permissions": ["android.permission.INTERNET"],
            "trackers": [{"name": "AppsFlyer", "type": "Atribución de anuncios"}], "secrets": [], "leaks": [], "config": [],
            "sdk_access": access or [{"name": "AppsFlyer", "type": "Atribución de anuncios", "first_party": False, "owner": None,
                                      "data": [{"perm": "LOC", "n_classes": 3, "examples": ["com.appsflyer.internal.AFa1"]},
                                               {"perm": "CONTACTS", "n_classes": 1, "examples": ["com.appsflyer.internal.AFc"]}]}]}


def test_solo_lee_lo_que_la_app_puede_obtener():
    """Sin el permiso de contactos, Android bloquea esa llamada también al SDK."""
    b = _base(["LOC"])
    d = {x["perm"]: x["available"] for x in sdk_access(b)[0]["data"]}
    assert d == {"LOC": True, "CONTACTS": False}
    r = assemble(b, Bases().demo, "redes")
    sdk = next(n for n in r["graph"]["nodes"] if n.get("kind") == "sdk")
    assert sdk["id"] == "sdk:AppsFlyer" and sdk["from"] == ["gps"] and [x["perm"] for x in sdk["reads"]] == ["LOC"]
    assert ["gps", "sdk:AppsFlyer"] in r["graph"]["edges"]


def test_los_nodos_de_sdk_no_cambian_el_puntaje():
    b = _base(["LOC"])
    sin = dict(b, sdk_access=[])
    assert assemble(b, Bases().demo, "redes")["score"]["value"] == assemble(sin, Bases().demo, "redes")["score"]["value"]


def test_la_evidencia_de_los_riesgos_nombra_lo_que_lee_el_sdk():
    ev = code_evidence(_base(["LOC"]))
    assert any("AppsFlyer lee: tu ubicación (3 clases)" in t for t in ev["trackers"])


def test_identificador_publicitario_sin_permiso_en_android_antiguo():
    """targetSdk < 33: AD_ID no hace falta, así que el SDK lo lee aunque la app no lo declare (InsecureBankv2)."""
    acc = [{"name": "Google AdMob", "type": "Publicidad", "first_party": False, "owner": None,
            "data": [{"perm": "ADID", "n_classes": 1, "examples": ["com.google.android.gms.ads.internal.request.zzl"]}]}]
    vieja = {"nodes": [], "edges": []}
    add_sdk_nodes(vieja, _base([], target=22, access=acc))
    assert {n["id"] for n in vieja["nodes"]} == {"adid", "sdk:Google AdMob"} and ["APP", "adid"] in vieja["edges"]
    nueva = {"nodes": [], "edges": []}
    add_sdk_nodes(nueva, _base([], target=34, access=acc))
    assert nueva["nodes"] == []


def test_sdk_de_la_misma_empresa_no_es_evidencia_de_terceros():
    acc = [{"name": "Meta Audience Network", "type": "Publicidad", "first_party": True, "owner": "Meta",
            "data": [{"perm": "LOC", "n_classes": 2, "examples": ["com.facebook.ads.X"]}]}]
    assert code_evidence(_base(["LOC"], access=acc))["trackers"] == ["Incluye AppsFlyer (atribución de anuncios)."]


INSECURE = ROOT / "apks" / "vulnerables" / "InsecureBankv2.apk"


@pytest.mark.skipif(not INSECURE.exists(), reason="sin apks/vulnerables/InsecureBankv2.apk")
def test_fuentes_empaquetadas_en_el_apk():
    """AdvertisingIdClient va DENTRO del APK (Play Services): antes solo se buscaban llamadas a clases externas."""
    from backend.analysis.loader import analyze_apk
    b = analyze_apk(INSECURE, INSECURE.name)
    lee = {s["name"]: [d["perm"] for d in s["data"]] for s in b["sdk_access"]}
    assert lee == {"Google AdMob": ["ADID"], "Google Analytics": ["ADID"], "Google Tag Manager": ["ADID"]}
