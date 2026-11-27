"""Apps del celular por adb. adb se simula: las pruebas no necesitan un celular conectado."""
import shutil
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend import device
from backend.main import app, bases

client = TestClient(app)
ROOT = Path(__file__).resolve().parents[2]
REAL_APKS = sorted((ROOT / "apks" / "fdroid").glob("*.apk"))

DEVICES = """List of devices attached
R58M123ABC             device usb:1-1 product:a52qnsxx model:SM_A525M device:a52q transport_id:3
192.168.1.20:5555      unauthorized transport_id:4
"""
PACKAGES = "package:com.zhiliaoapp.musically\npackage:com.whatsapp\npackage:com.simplemobiletools.flashlight\n"
PATHS = ("package:/data/app/~~Ab==/com.zhiliaoapp.musically-Xy==/base.apk\n"
         "package:/data/app/~~Ab==/com.zhiliaoapp.musically-Xy==/split_config.arm64_v8a.apk\n"
         "package:/data/app/~~Ab==/com.zhiliaoapp.musically-Xy==/split_config.es.apk\n")


class FakeAdb:
    """Responde como adb y anota cada comando."""

    def __init__(self, pull_from=None):
        self.calls, self.pull_from = [], pull_from

    def __call__(self, args, timeout=20):
        self.calls.append(args)
        if args[:2] == ["devices", "-l"]:
            return DEVICES
        if args[2:6] == ["shell", "pm", "list", "packages"]:
            return PACKAGES
        if args[2:5] == ["shell", "pm", "path"]:
            pkg = args[5]
            if pkg == "com.zhiliaoapp.musically":
                return PATHS
            return f"package:/data/app/{pkg}-1/base.apk\n"
        if args[2] == "pull":
            if self.pull_from:
                shutil.copy(self.pull_from, args[4])
            else:
                Path(args[4]).write_bytes(b"esto no es un apk")
            return "1 file pulled"
        raise AssertionError(args)


@pytest.fixture
def adb(monkeypatch):
    fake = FakeAdb()
    monkeypatch.setattr(device, "_run", fake)
    monkeypatch.setattr(device, "find_adb", lambda: "adb")
    return fake


def test_lee_la_lista_de_celulares():
    devs = device.parse_devices(DEVICES)
    assert devs[0] == {"serial": "R58M123ABC", "state": "device", "model": "SM A525M"}
    assert devs[1]["state"] == "unauthorized"


def test_estado_elige_el_celular_autorizado(adb):
    st = client.get("/api/device/status").json()
    assert st["adb"] and st["ready"]["serial"] == "R58M123ABC" and len(st["devices"]) == 2


def test_sin_adb(monkeypatch):
    monkeypatch.setattr(device, "find_adb", lambda: None)
    assert client.get("/api/device/status").json() == {"adb": False, "devices": [], "ready": None}


def test_lista_de_apps_con_nombres(adb):
    apps = client.get("/api/device/apps?serial=R58M123ABC").json()
    assert {a["package"]: a["label"] for a in apps}["com.zhiliaoapp.musically"] == "TikTok"
    assert all(not a["analyzed"] for a in apps)


def test_de_las_apk_partidas_se_toma_base_apk(adb):
    assert device.base_apk_path("R58M123ABC", "com.zhiliaoapp.musically").endswith("/base.apk")


@pytest.mark.parametrize("pkg", ["com.x; rm -rf /", "com.x && reboot", "$(id)", "x", "com.x/../y"])
def test_rechaza_paquetes_con_comandos(adb, pkg):
    with pytest.raises(device.DeviceError) as e:
        device.base_apk_path("R58M123ABC", pkg)
    assert e.value.code == "bad_package"
    assert not any("shell" in c for c in adb.calls)    # nunca llegó al celular


def test_rechaza_serial_raro(adb):
    r = client.get("/api/device/apps", params={"serial": "abc; reboot"})
    assert r.status_code == 400 and r.json()["error"]["code"] == "bad_serial"


def test_nombre_aproximado():
    assert device.guess_label("com.ejemplo.linterna_pro") == "Linterna pro"
    assert device.guess_label("com.miempresa.app.mobile") == "Miempresa"
    assert device.guess_label("com.whatsapp") == "WhatsApp"


def test_apk_invalido_desde_el_celular_no_deja_archivos(adb, tmp_path, monkeypatch):
    monkeypatch.setattr("tempfile.tempdir", str(tmp_path))
    r = client.post("/api/device/analyze", json={"serial": "R58M123ABC", "package": "com.whatsapp", "job_id": "dev1"})
    assert r.status_code == 400 and r.json()["error"]["code"] == "invalid_apk"
    assert list(tmp_path.iterdir()) == []            # el APK copiado se borró


@pytest.mark.skipif(not REAL_APKS, reason="sin APKs reales en apks/fdroid/")
def test_analiza_una_app_del_celular_y_la_guarda_en_mis_apps(monkeypatch):
    fake = FakeAdb(pull_from=REAL_APKS[0])
    monkeypatch.setattr(device, "_run", fake)
    monkeypatch.setattr(device, "find_adb", lambda: "adb")
    r = client.post("/api/device/analyze", json={"serial": "R58M123ABC", "package": "com.simplemobiletools.flashlight",
                                                 "job_id": "dev2", "base": "demo"})
    assert r.status_code == 200, r.text
    R = r.json()
    assert R["in_mine"] and R["package"] == "com.simplemobiletools.flashlight"
    apps = client.get("/api/device/apps?serial=R58M123ABC").json()
    mine = next(a for a in apps if a["package"] == "com.simplemobiletools.flashlight")
    assert mine["analyzed"] and mine["id"] == R["id"] and apps[0] is not None and apps[0]["analyzed"]
    bases.mine.remove(R["id"])
