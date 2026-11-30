"""Mejoras que salieron de la comparación con MobSF y Exodus (COMPARACION.md). Cada prueba fija un caso real."""
import xml.etree.ElementTree as ET

from backend.analysis import knowledge as kb
from backend.analysis.config_checks import check_config, protection
from backend.analysis.manifest_tree import walk_manifest
from backend.analysis.score import breakdown
from backend.analysis.secrets_fsm import find_secrets
from backend.analysis.trackers import detect_trackers, owner_of

NS = 'xmlns:android="http://schemas.android.com/apk/res/android"'


def info(body: str, extra: str = ""):
    return walk_manifest(ET.fromstring(f'<manifest {NS} package="com.ejemplo.app">{extra}<application android:allowBackup="false">{body}</application></manifest>'))


# ---------------------------------------------------------------- Manifest
def test_etiquetas_con_espacio_de_nombres_cuentan_como_android():
    """InsecureBankv2 escribe <android:uses-permission>: Android las lee; androguard+lxml (y MobSF) las perdían."""
    m = ET.fromstring(f'<manifest {NS} package="x.y"><uses-permission android:name="android.permission.INTERNET"/>'
                      f'<android:uses-permission android:name="android.permission.READ_CALL_LOG"/></manifest>')
    assert walk_manifest(m).permissions == ["android.permission.INTERNET", "android.permission.READ_CALL_LOG"]


# ---------------------------------------------------------------- Rastreadores (firmas propias + Exodus)
def test_firmas_de_exodus_integradas_sin_anular_las_propias():
    names = {t["name"] for t in kb.trackers()}
    assert len(kb.trackers()) > 300 and {"Google Tag Manager", "Mapbox", "Facebook Flipper"} <= names
    found = {t["name"] for t in detect_trackers(["com.google.android.gms.tagmanager.Container",
                                                  "com.mapbox.mapboxsdk.module.telemetry.TelemetryImpl", "com.braze.Braze"])}
    assert found == {"Google Tag Manager", "Mapbox", "Braze"}


def test_errores_de_exodus_que_no_repetimos():
    # gms.ads.identifier no es AdMob (TikTok); el código interno de ByteDance no es Pangle; marketingdeeplinks no es analítica
    assert detect_trackers(["com.google.android.gms.ads.identifier.AdvertisingIdClient"]) == []
    assert detect_trackers(["com.bytedance.sdk.xbridge.storage.utils.StorageValue"]) == []
    assert detect_trackers(["com.facebook.marketingdeeplinks.facebookdeeplinks.MDPFacebookDeeplinkActivity"]) == []
    assert [t["name"] for t in detect_trackers(["com.bytedance.sdk.openadsdk.TTAdSdk"])] == ["Pangle"]


def test_sdk_de_la_misma_empresa():
    fb = detect_trackers(["com.facebook.ads.AdView"], package="com.facebook.katana")
    assert fb[0]["first_party"] and fb[0]["owner"] == "Meta"
    other = detect_trackers(["com.facebook.ads.AdView"], package="com.ejemplo.juego")
    assert not other[0].get("first_party")
    assert owner_of("com.whatsapp") == owner_of("com.facebook.katana") == "Meta"


def test_el_puntaje_no_cuenta_rastreadores_de_la_misma_empresa():
    base = {"trackers": [{"name": "Meta Audience Network", "type": "Publicidad", "first_party": True}], "config": [], "secrets": []}
    assert breakdown(base, 0, False, [], [])["privacy"]["value"] == 0


# ---------------------------------------------------------------- Permisos de protección
def test_que_permiso_protege_de_verdad():
    i = info("", '<permission android:name="com.ejemplo.app.FUERTE" android:protectionLevel="signature"/>'
                 '<permission android:name="com.ejemplo.app.DEBIL" android:protectionLevel="normal"/>')
    assert protection("com.ejemplo.app.FUERTE", i) == "fuerte"
    assert protection("com.ejemplo.app.DEBIL", i) == "debil"
    assert protection("com.ejemplo.app.NO_DEFINIDO", i) == "debil"          # otra app puede definirlo primero
    assert protection("android.permission.BIND_JOB_SERVICE", i) == "fuerte"   # signature en AOSP
    assert protection("android.permission.INTERNET", i) == "debil"            # normal: cualquier app lo tiene
    assert protection("com.google.android.c2dm.permission.SEND", i) == "fuerte"


def test_componente_con_permiso_no_definido_se_reporta():
    i = info('<receiver android:name=".R" android:exported="true" android:permission="com.ejemplo.app.NO_DEFINIDO"/>'
             '<service android:name=".S" android:exported="true" android:permission="android.permission.BIND_JOB_SERVICE"/>')
    cfg = {c["id"]: c for c in check_config(i, 34)}
    assert cfg["weak_permission"]["n"] == 1 and "exported" not in cfg


# ---------------------------------------------------------------- Deep links y pinning
def test_deep_links_se_muestran_como_informativos():
    """OVAA documenta oversecured://ovaa/… como vulnerabilidad; antes se ocultaban como 'esperables'."""
    i = info('<activity android:name=".Deep" android:exported="true"><intent-filter>'
             '<action android:name="android.intent.action.VIEW"/><category android:name="android.intent.category.BROWSABLE"/>'
             '<data android:scheme="oversecured" android:host="ovaa"/></intent-filter></activity>')
    cfg = {c["id"]: c for c in check_config(i, 34)}
    assert cfg["deeplinks"]["info_only"] and "oversecured" in cfg["deeplinks"]["evidence"]
    assert cfg["deeplinks"]["components"][0]["hosts"] == ["ovaa"]
    assert breakdown({"trackers": [], "secrets": [], "config": list(cfg.values())}, 0, False, [], [])["security"]["value"] == 0


def test_override_pins_de_certificados_del_sistema():
    i = info("")
    nsc = {"found": True, "base_cleartext": False, "cleartext_domains": [], "protected_domains": [], "system_override_pins": True}
    assert [c["id"] for c in check_config(i, 34, nsc)] == ["pins_override"]


# ---------------------------------------------------------------- Credenciales
def test_credenciales_en_formatos_inequivocos():
    out = {s["kind"]: s for s in find_secrets([(x, "strings.xml") for x in [
        "https://adm1n:passw0rd@dev.victim.com",          # OVAA, test_url (documentada por el autor)
        "-----BEGIN RSA PRIVATE KEY-----\nMIIEowIBAAKCAQEAx8Yh3kQ2pLmN7vR4tW9sZ1aB5cD6eF0gH", "https://tmessages2.firebaseio.com"]])}
    assert out["url_credentials"]["severity"] == "alta" and "passw0rd" not in out["url_credentials"]["masked"]
    assert out["private_key"]["masked"] == "-----BEGIN RSA PRIVATE KEY-----…"
    assert out["private_key"]["severity"] == "alta" and out["firebase_url"]["severity"] == "baja"


def test_plantillas_y_ejemplos_no_son_credenciales():
    ruido = ["https://user:password@example.com", "ftp://${USER}:${PASS}@host.com", "AKIAIOSFODNN7EXAMPLE",
             "mailto:juan@correo.pe", "https://user@host.com", "Show password", "Password:",
             "-----BEGIN PRIVATE KEY-----\r\n"]           # WhatsApp: solo el encabezado PEM, sin clave
    assert find_secrets([(x, "x") for x in ruido]) == []
