"""Fase 1 de la auditoría (AUDITORIA.md): cada prueba fija un error confirmado con datos reales
para que no vuelva. Los casos vienen de Simple Flashlight, TikTok 48.0.3 y WhatsApp 2.26.46.82."""
import xml.etree.ElementTree as ET

from backend.analysis.callgraph import simple_path
from backend.analysis.config_checks import check_config
from backend.analysis.loader import cleartext_possible, code_origin, latent_permissions
from backend.analysis.manifest_tree import walk_manifest
from backend.analysis.permissions import classify, effective, map_permissions
from backend.analysis.secrets_fsm import find_secrets
from backend.analysis.trackers import detect_trackers

NS = 'xmlns:android="http://schemas.android.com/apk/res/android"'


def manifest(body: str, app_attrs: str = "", target: int = 34) -> str:
    return f"""<manifest {NS} package="com.ejemplo.app"><uses-sdk android:minSdkVersion="23" android:targetSdkVersion="{target}"/>
    {body.split('<application')[0] if '<application' in body else body}
    <application {app_attrs}>{body.split('<application>')[1] if '<application>' in body else ''}</application></manifest>"""


# ---------------------------------------------------------------- E1: maxSdkVersion
def test_permiso_con_maxsdk_antiguo_no_cuenta():
    """Flashlight: <uses-permission CAMERA maxSdkVersion=23> → en Android actual NO tiene cámara."""
    info = walk_manifest(ET.fromstring(manifest(
        '<uses-permission android:name="android.permission.CAMERA" android:maxSdkVersion="23"/>'
        '<uses-permission android:name="android.permission.READ_EXTERNAL_STORAGE" android:maxSdkVersion="32"/>'
        '<uses-permission android:name="android.permission.READ_MEDIA_IMAGES"/>')))
    now, legacy = effective(info.permission_details, reference_api=34)
    assert map_permissions(now) == ["MEDIA"]
    assert {(x["id"], x["max_sdk"]) for x in legacy} == {("CAMERA", 23), ("MEDIA", 32)}


def test_never_for_location_y_queries():
    info = walk_manifest(ET.fromstring(manifest(
        '<uses-permission android:name="android.permission.BLUETOOTH_SCAN" android:usesPermissionFlags="neverForLocation"/>'
        '<queries><package android:name="com.a"/><package android:name="com.b"/></queries>')))
    assert info.permission_details[0]["never_for_location"] is True
    assert info.queries == 2


def test_nuevos_permisos_mapeados():
    assert map_permissions(["android.permission.ACCESS_COARSE_LOCATION", "com.google.android.gms.permission.AD_ID",
                            "android.permission.ACCESS_MEDIA_LOCATION"]) == ["LOC_COARSE", "ADID", "MEDIA_LOC"]


def test_clasificacion_por_nivel_de_proteccion():
    k = {x["short"]: x["kind"] for x in classify([
        "android.permission.CAMERA", "android.permission.INTERNET", "android.permission.SYSTEM_ALERT_WINDOW",
        "com.google.android.gms.permission.AD_ID", "com.huawei.appmarket.service.commondata.permission.GET_COMMON_DATA",
        "com.ejemplo.app.permission.PRIVADO"], "com.ejemplo.app")}
    assert k == {"CAMERA": "dangerous", "INTERNET": "normal", "SYSTEM_ALERT_WINDOW": "special", "AD_ID": "google",
                 "GET_COMMON_DATA": "other", "PRIVADO": "own"}


# ---------------------------------------------------------------- E2: latentes
def test_latente_de_libreria_conocida_se_descarta():
    """Flashlight: contactos 'latente' venía de Glide (com.bumptech.glide…)."""
    used = {"CONTACTS": {"com.bumptech.glide.load.data.o"}, "LOC": {"g.c0", "c8.f"}}
    out = latent_permissions(used, [], 34, "com.simplemobiletools.flashlight")
    assert [x["id"] for x in out] == ["LOC"] and out[0]["origin"] == "no_identificado"


def test_latente_segun_version_de_android():
    used = {"ACCOUNTS": {"com.ejemplo.app.Login"}, "PKGS": {"com.ejemplo.app.Scan"}}
    assert latent_permissions(used, [], 34, "com.ejemplo.app") == []          # API 26+ y 30+: ya no dependen del permiso
    assert {x["id"] for x in latent_permissions(used, [], 25, "com.ejemplo.app")} == {"ACCOUNTS", "PKGS"}


def test_origen_del_codigo():
    assert code_origin("com.whatsapp.registration.X", "com.whatsapp") == "propio"
    assert code_origin("X.SrV", "com.whatsapp") == "ofuscado"
    assert code_origin("androidx.appcompat.app.TwilightManager", "com.x") == "libreria"
    assert code_origin("com.ss.android.ugc.aweme.Feed", "com.zhiliaoapp.musically") == "otro"


# ---------------------------------------------------------------- E3: datos expuestos
def test_oids_versiones_y_dns_publicos_no_son_ips_de_servidor():
    reales = ["2.5.29.14", "1.3.6.1", "2.25.11.10", "2.26.46.82", "149.112.112.112", "8.8.8.8", "9.9.9.9"]
    assert find_secrets([(s, "classes.dex") for s in reales]) == []
    out = find_secrets([("35.244.141.111:443", "classes.dex")])
    assert out[0]["kind"] == "fixed_ip" and out[0]["severity"] == "baja"


def test_urls_que_no_son_conexiones():
    no = ["http://cv.iptc.org/newscodes/digitalsourcetype/trainedAlgorithmicMedia", "http://test.com",
          "http://tiny.jio.com/.*$", "http://hatch://", "http://ns.adobe.com/xap/1.0/",
          "User-Agent: Mozilla/5.0 (compatible; WAChat/1.2; +http://www.whatsapp.com/contact)",
          "http://www.", "http://www.xmlsecurity.org/NS/#configuration",
          "http://www.nue.et-inf.uni-siegen.de/~geuer-pollmann/#xpathFilter"]
    assert find_secrets([(s, "classes.dex") for s in no]) == []
    assert find_secrets([("http://api.ejemplo.pe/login", "classes.dex")])[0]["kind"] == "cleartext_url"


def test_urls_bloqueadas_por_la_configuracion_de_red_se_cuentan_aparte():
    nsc = {"base_cleartext": True, "protected_domains": ["wa.me", "whatsapp.com"], "cleartext_domains": []}
    tot = {}
    out = find_secrets([("http://wa.me/fpm", "x"), ("http://api.whatsapp.com/send", "x"), ("http://otro.pe/a", "x")],
                       tot, url_ok=lambda u: cleartext_possible(u, nsc))
    assert [x["masked"] for x in out] == ["http://otro.pe/a"] and tot["cleartext_url_blocked"] == 2


def test_totales_aunque_se_muestren_solo_tres():
    tot = {}
    out = find_secrets([(f"http://api{i}.ejemplo.pe/x", "x") for i in range(7)], tot)
    assert len(out) == 3 and tot["cleartext_url"] == 7


# ---------------------------------------------------------------- E5 y configuración de red
def test_exportaciones_esperables_no_cuentan_como_riesgo():
    body = """<application>
      <activity-alias android:name=".Rojo" android:exported="true"><intent-filter>
        <action android:name="android.intent.action.MAIN"/><category android:name="android.intent.category.LAUNCHER"/></intent-filter></activity-alias>
      <activity android:name=".WidgetConfig" android:exported="true"><intent-filter>
        <action android:name="android.appwidget.action.APPWIDGET_CONFIGURE"/></intent-filter></activity>
      <receiver android:name=".Widget" android:exported="true"><intent-filter>
        <action android:name="android.appwidget.action.APPWIDGET_UPDATE"/></intent-filter></receiver>
      <activity android:name=".RedirectUriReceiverActivity" android:exported="true"><intent-filter>
        <action android:name="android.intent.action.VIEW"/><category android:name="android.intent.category.BROWSABLE"/>
        <data android:scheme="com.ejemplo"/></intent-filter></activity>
      <service android:name=".Abierto" android:exported="true"><intent-filter><action android:name="com.ejemplo.HACER"/></intent-filter></service>
    """
    cfg = {c["id"]: c for c in check_config(walk_manifest(ET.fromstring(manifest(body, 'android:allowBackup="false"'))), 34)}
    assert cfg["exported"]["counts"] == {"servicios": 1}
    assert "Abierto" in cfg["exported"]["evidence"] and "WidgetConfig" not in cfg["exported"]["evidence"]
    assert sum(cfg["exported"]["expected"].values()) == 4


def test_network_security_config_manda_sobre_el_manifest():
    info = walk_manifest(ET.fromstring(manifest("", 'android:allowBackup="false"')))
    # WhatsApp: sin usesCleartextTraffic, pero su network_security_config permite http:// y certificados del usuario
    nsc = {"found": True, "base_cleartext": True, "protected_domains": ["whatsapp.com"], "cleartext_domains": [],
           "user_certs": True, "user_certs_override_pins": True}
    ids = {c["id"] for c in check_config(info, 36, nsc)}
    assert ids == {"cleartext", "user_certs"}
    # solo algunos dominios con http:// permitido
    nsc = {"found": True, "base_cleartext": False, "cleartext_domains": ["zero-rating.ejemplo.com"], "protected_domains": []}
    c = check_config(info, 36, nsc)
    assert c[0]["id"] == "cleartext" and c[0].get("scope") == "domains"
    # todo cifrado
    assert check_config(info, 36, {"found": True, "base_cleartext": False, "cleartext_domains": [], "protected_domains": []}) == []


# ---------------------------------------------------------------- rastreadores y caminos
def test_admob_no_se_detecta_por_el_identificador_publicitario():
    """TikTok: el único paquete gms.ads era gms.ads.identifier (lo usa AppsFlyer)."""
    found = detect_trackers(["com.google.android.gms.ads.identifier.AdvertisingIdClient", "com.appsflyer.AppsFlyerLib"])
    assert [t["name"] for t in found] == ["AppsFlyer"]
    assert detect_trackers(["com.google.android.gms.ads.AdView"])[0]["n_classes"] == 1


def test_camino_sin_metodos_repetidos():
    """WhatsApp: …A5q → onCreate → A5q… se repetía al unir la cadena de llamadores con el BFS."""
    assert simple_path([1, 2, 3], [3, 4, 2, 5, 9]) == [1, 2, 5, 9]
    assert simple_path([1, 2], [2, 7, 8]) == [1, 2, 7, 8]
