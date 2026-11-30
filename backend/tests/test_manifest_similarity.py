import random
import xml.etree.ElementTree as ET

from backend.analysis.config_checks import check_config
from backend.analysis.manifest_tree import walk_manifest
from backend.analysis.relations import connected_components, is_equivalence, is_reflexive, is_symmetric
from backend.analysis.similarity import clusters, features, knn, similarity_relation, suggest_category

MANIFEST = """<manifest xmlns:android="http://schemas.android.com/apk/res/android" package="com.faro.linterna">
  <uses-sdk android:minSdkVersion="21" android:targetSdkVersion="27"/>
  <uses-permission android:name="android.permission.CAMERA"/>
  <uses-permission android:name="android.permission.ACCESS_FINE_LOCATION"/>
  <application android:debuggable="true" android:usesCleartextTraffic="true">
    <activity android:name=".Main">
      <intent-filter>
        <action android:name="android.intent.action.MAIN"/>
        <category android:name="android.intent.category.LAUNCHER"/>
      </intent-filter>
    </activity>
    <activity android:name=".Secret" android:exported="true"/>
    <activity android:name=".Safe" android:exported="true" android:permission="x.y"/>
    <service android:name=".Svc">
      <intent-filter><action android:name="x.y.Z"/></intent-filter>
    </service>
    <receiver android:name=".Hidden" android:exported="false"/>
  </application>
</manifest>"""


def test_preorden_visita_padre_antes_que_hijos():
    info = walk_manifest(ET.fromstring(MANIFEST))
    v = info.visited
    assert v[0] == "manifest"
    assert v.index("application") < v.index("activity") < v.index("intent-filter") < v.index("action")
    assert v.index("uses-sdk") < v.index("uses-permission") < v.index("application")


def test_manifest_extrae_permisos_y_componentes():
    info = walk_manifest(ET.fromstring(MANIFEST))
    assert info.package == "com.faro.linterna"
    assert info.permissions == ["android.permission.CAMERA", "android.permission.ACCESS_FINE_LOCATION"]
    assert info.target_sdk == 27
    main = info.components[0]
    assert main.is_launcher and main.has_intent_filter


def test_configuracion_insegura():
    info = walk_manifest(ET.fromstring(MANIFEST))
    cfg = {c["id"]: c for c in check_config(info)}
    assert set(cfg) == {"debuggable", "backup", "cleartext", "exported", "weak_permission"}
    # Secret (explícito) y Svc (intent-filter sin exported) cuentan; Main (launcher) y Hidden no
    assert "Secret" in cfg["exported"]["evidence"] and "Svc" in cfg["exported"]["evidence"]
    assert "Safe" not in cfg["exported"]["evidence"] and "Main" not in cfg["exported"]["evidence"]
    # Safe exige el permiso "x.y", que nadie define: otra app puede definirlo y concedérselo (COMPARACION.md)
    assert "Safe" in cfg["weak_permission"]["evidence"]


def test_configuracion_segura():
    m = """<manifest xmlns:android="http://schemas.android.com/apk/res/android" package="a">
    <application android:allowBackup="false"/></manifest>"""
    assert check_config(walk_manifest(ET.fromstring(m)), 33) == []


# ---------------- similitud y clústeres ----------------
def random_feats(n, seed):
    rnd = random.Random(seed)
    U = ["LOC", "CAMERA", "MIC", "SMS", "trk:A", "trk:B", "WIFI"]
    return [set(x for x in U if rnd.random() < 0.4) for _ in range(n)]


def test_cierre_de_S_theta_es_equivalencia_y_coincide_con_componentes():
    for seed in range(5):
        feats = random_feats(40, seed)
        theta = 0.6
        S = similarity_relation(feats, theta)
        assert is_reflexive(S) and is_symmetric(S)
        classes, closure = clusters(feats, theta)
        assert is_equivalence(closure)
        edges = [(i, j) for i in range(len(feats)) for j in range(len(feats)) if i != j and S[i] >> j & 1]
        comps = connected_components(len(feats), edges)
        assert sorted(map(sorted, classes)) == sorted(comps)


def test_S_theta_puede_no_ser_transitiva():
    # a~b y b~c pero no a~c
    a, b, c = {"1", "2", "3"}, {"2", "3", "4"}, {"3", "4", "5"}
    from backend.analysis.relations import is_transitive
    S = similarity_relation([a, b, c], 0.5)
    assert not is_transitive(S)


def test_knn_y_categoria_sugerida():
    apps = [{"id": f"l{i}", "cat": "linternas", "F": {"CAMERA"}} for i in range(5)] + \
           [{"id": f"s{i}", "cat": "redes", "F": {"CAMERA", "MIC", "LOC", "CONTACTS"}} for i in range(5)]
    F = features(["CAMERA"], [])
    assert [a["cat"] for a, _ in knn(F, apps, 3)] == ["linternas"] * 3
    assert suggest_category(F, apps, 7) == "linternas"
    assert suggest_category(features(["CAMERA", "MIC", "LOC"], []), apps, 7) == "redes"
