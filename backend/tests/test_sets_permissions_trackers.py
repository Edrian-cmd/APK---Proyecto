from backend.analysis.permissions import excessive, map_permissions, typical
from backend.analysis.sets import difference, intersection, jaccard, union
from backend.analysis.trackers import detect_trackers, package_prefixes


def test_jaccard_ejemplo_a_mano():
    # J({a,b},{b,c}) = |{b}| / |{a,b,c}| = 1/3
    assert jaccard({"a", "b"}, {"b", "c"}) == 1 / 3


def test_jaccard_casos_borde():
    assert jaccard(set(), set()) == 1.0
    assert jaccard({"a"}, set()) == 0.0
    assert jaccard({"a", "b"}, {"a", "b"}) == 1.0


def test_operaciones_basicas():
    A, B = {1, 2, 3}, {3, 4}
    assert union(A, B) == {1, 2, 3, 4}
    assert intersection(A, B) == {3}
    assert difference(A, B) == {1, 2}
    assert difference(B, A) == {4}


def test_diferencia_con_vacios():
    assert difference(set(), {"LOC"}) == set()
    assert difference({"LOC"}, set()) == {"LOC"}
    assert excessive([], ["CAMERA"]) == []
    assert excessive(["LOC", "CAMERA"], []) == ["LOC", "CAMERA"]


def test_tipicos_y_excesivos():
    freq = {"CAMERA": 0.95, "WIFI": 0.5, "LOC": 0.3, "MIC": 0.04}
    T = typical(freq, 0.5)
    assert T == ["CAMERA", "WIFI"]            # 0.5 cuenta (≥)
    assert excessive(["LOC", "CAMERA", "MIC"], T) == ["LOC", "MIC"]


def test_mapeo_de_permisos_android():
    raw = ["android.permission.INTERNET", "android.permission.ACCESS_FINE_LOCATION",
           "android.permission.READ_EXTERNAL_STORAGE", "android.permission.READ_MEDIA_IMAGES"]
    assert map_permissions(raw) == ["LOC", "MEDIA"]   # INTERNET es normal; dos nombres → un solo MEDIA


def test_prefijos_de_paquete():
    assert package_prefixes(["com.a.B"]) == {"com", "com.a", "com.a.B"}


def test_rastreadores_por_interseccion():
    C = ["com.faro.Main", "com.google.android.gms.ads.AdView", "com.appsflyer.AppsFlyerLib",
         "com.google.firebase.analyticsfoo.X"]  # 'analyticsfoo' no es el paquete 'analytics'
    names = {t["name"] for t in detect_trackers(C)}
    assert names == {"Google AdMob", "AppsFlyer"}
    assert detect_trackers(["com.faro.Main"]) == []
