"""Apps del celular conectado por adb (depuración USB o inalámbrica).

Automatiza lo que antes se hacía a mano en la consola:

    adb devices -l                       → ¿hay un celular conectado y autorizado?
    adb shell pm list packages -3        → apps instaladas por el usuario
    adb shell pm path <paquete>          → rutas de sus APKs (base.apk + split_config.*.apk)
    adb pull <ruta de base.apk> <local>  → copia el base.apk a la PC

Solo sirve el base.apk: tiene el AndroidManifest.xml y el código (classes*.dex). Los split_config.*
traen librerías nativas, idiomas e imágenes, que el análisis no usa.

adb se busca en: la variable de entorno QSTA_ADB, el PATH, tools/platform-tools/ dentro del
proyecto, C:\\platform-tools, el SDK de Android Studio y las carpetas Descargas/Escritorio del usuario.

Seguridad: los comandos se arman como lista (sin shell en la PC) y el paquete y el número de serie
se validan con expresiones regulares antes de usarlos, porque `adb shell` los pasa al shell del celular.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

PKG_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]*(\.[A-Za-z0-9_]+)+$")
SERIAL_RE = re.compile(r"^[A-Za-z0-9._:\-]{1,120}$")
REMOTE_RE = re.compile(r"^/[A-Za-z0-9._~=+\-/]+\.apk$")

# Nombres visibles de apps comunes. Android no da el nombre de la app por adb sin abrir el APK,
# así que para el resto se arma un nombre a partir del paquete (y el análisis luego da el real).
KNOWN = {
    "com.zhiliaoapp.musically": "TikTok", "com.ss.android.ugc.trill": "TikTok",
    "com.zhiliaoapp.musically.go": "TikTok Lite", "com.whatsapp": "WhatsApp", "com.whatsapp.w4b": "WhatsApp Business",
    "com.instagram.android": "Instagram", "com.facebook.katana": "Facebook", "com.facebook.orca": "Messenger",
    "com.facebook.lite": "Facebook Lite", "org.telegram.messenger": "Telegram", "com.snapchat.android": "Snapchat",
    "com.twitter.android": "X (Twitter)", "com.pinterest": "Pinterest", "com.reddit.frontpage": "Reddit",
    "com.linkedin.android": "LinkedIn", "com.discord": "Discord", "org.thoughtcrime.securesms": "Signal",
    "com.spotify.music": "Spotify", "com.netflix.mediaclient": "Netflix", "com.duolingo": "Duolingo",
    "com.ubercab": "Uber", "com.didiglobal.passenger": "DiDi", "com.mercadolibre": "Mercado Libre",
    "com.amazon.mShop.android.shopping": "Amazon", "com.alibaba.aliexpresshd": "AliExpress",
    "com.einnovation.temu": "Temu", "com.zzkko": "SHEIN", "com.tinder": "Tinder", "com.bumble.app": "Bumble",
    "us.zoom.videomeetings": "Zoom", "com.microsoft.teams": "Teams", "com.roblox.client": "Roblox",
    "com.dts.freefireth": "Free Fire", "com.dts.freefiremax": "Free Fire MAX", "com.mojang.minecraftpe": "Minecraft",
    "com.supercell.clashroyale": "Clash Royale", "com.supercell.clashofclans": "Clash of Clans",
    "com.bcp.innovacxion.yapeapp": "Yape", "com.keylesspalace.tusky": "Tusky",
    "org.briarproject.briar.android": "Briar", "com.simplemobiletools.flashlight": "Simple Flashlight",
}
_SKIP = {"com", "org", "net", "io", "app", "apps", "android", "mobile", "client", "free", "pro", "lite", "prod",
         "release", "main", "ui", "co", "pe", "es", "mx", "br", "ar", "cl", "us", "uk", "de", "fr", "gms"}


class DeviceError(Exception):
    def __init__(self, code: str, message: str, status: int = 400):
        super().__init__(message)
        self.code, self.message, self.status = code, message, status


def guess_label(package: str) -> str:
    """Nombre aproximado a partir del paquete: com.ejemplo.linterna_pro → Linterna."""
    if package in KNOWN:
        return KNOWN[package]
    parts = [p for p in package.split(".") if p.lower() not in _SKIP and not p.isdigit()]
    best = parts[-1] if parts else package.split(".")[-1]
    if len(parts) >= 2 and len(best) <= 3:          # com.ejemplo.app.x → Ejemplo
        best = parts[-2]
    best = re.sub(r"[_\-]+", " ", best).strip()
    best = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", best)  # camelCase → palabras
    return best[:1].upper() + best[1:] if best else package


# ------------------------------------------------------------------ adb
def find_adb() -> str | None:
    env = os.environ.get("QSTA_ADB")
    if env and Path(env).is_file():
        return env
    found = shutil.which("adb")
    if found:
        return found
    exe = "adb.exe" if sys.platform == "win32" else "adb"
    home = Path.home()
    candidates = [ROOT / "tools" / "platform-tools", Path("C:/platform-tools"), home / "platform-tools",
                  home / "Downloads" / "platform-tools", home / "Descargas" / "platform-tools",
                  home / "Desktop" / "platform-tools", home / "OneDrive" / "Desktop" / "platform-tools"]
    if os.environ.get("LOCALAPPDATA"):
        candidates.append(Path(os.environ["LOCALAPPDATA"]) / "Android" / "Sdk" / "platform-tools")
    candidates.append(home / "Library" / "Android" / "sdk" / "platform-tools")
    candidates.append(home / "Android" / "Sdk" / "platform-tools")
    for d in candidates:
        for p in (d / exe, d / "platform-tools" / exe):   # también si se descomprimió en una subcarpeta
            if p.is_file():
                return str(p)
    return None


def _run(args: list[str], timeout: float = 20) -> str:
    """Ejecuta adb y devuelve su salida. Punto único para simularlo en las pruebas."""
    adb = find_adb()
    if not adb:
        raise DeviceError("no_adb", "No se encontró adb en esta PC.", 503)
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        r = subprocess.run([adb, *args], capture_output=True, text=True, timeout=timeout,
                           encoding="utf-8", errors="replace", creationflags=flags)
    except subprocess.TimeoutExpired:
        raise DeviceError("adb_timeout", "El celular tardó demasiado en responder.", 504)
    except OSError as e:
        raise DeviceError("no_adb", f"No se pudo ejecutar adb: {e}", 503)
    out = (r.stdout or "") + (r.stderr or "")
    if r.returncode != 0:
        low = out.lower()
        if "unauthorized" in low:
            raise DeviceError("unauthorized", "El celular no autorizó la depuración USB.", 409)
        if "no devices" in low or "not found" in low or "offline" in low:
            raise DeviceError("no_device", "No hay ningún celular conectado.", 409)
        raise DeviceError("adb_failed", out.strip()[:300] or "adb falló.", 502)
    return r.stdout or ""


def parse_devices(out: str) -> list[dict]:
    """Salida de `adb devices -l` → [{serial, state, model}]."""
    devs = []
    for line in out.splitlines():
        line = line.strip()
        if not line or line.startswith("List of devices") or line.startswith("*"):
            continue
        parts = line.split()
        if len(parts) < 2:
            continue
        serial, state = parts[0], parts[1]
        if state == "no":                       # "no permissions" (Linux sin reglas udev)
            state = "no_permissions"
        info = dict(p.split(":", 1) for p in parts[2:] if ":" in p)
        model = info.get("model", "").replace("_", " ") or serial
        devs.append({"serial": serial, "state": state, "model": model})
    return devs


def status() -> dict:
    adb = find_adb()
    if not adb:
        return {"adb": False, "devices": [], "ready": None}
    devs = parse_devices(_run(["devices", "-l"]))
    ready = next((d for d in devs if d["state"] == "device"), None)
    return {"adb": True, "devices": devs, "ready": ready}


def _check_serial(serial: str) -> str:
    if not SERIAL_RE.match(serial or ""):
        raise DeviceError("bad_serial", "Identificador de celular inválido.")
    return serial


def _check_package(package: str) -> str:
    if not PKG_RE.match(package or ""):
        raise DeviceError("bad_package", "Nombre de paquete inválido.")
    return package


def list_packages(serial: str) -> list[str]:
    out = _run(["-s", _check_serial(serial), "shell", "pm", "list", "packages", "-3"], timeout=30)
    pkgs = sorted({line.strip()[len("package:"):] for line in out.splitlines() if line.strip().startswith("package:")})
    return [p for p in pkgs if PKG_RE.match(p)]


def base_apk_path(serial: str, package: str) -> str:
    out = _run(["-s", _check_serial(serial), "shell", "pm", "path", _check_package(package)])
    paths = [line.strip()[len("package:"):] for line in out.splitlines() if line.strip().startswith("package:")]
    if not paths:
        raise DeviceError("not_installed", "Esa app no está instalada en el celular.", 404)
    base = [p for p in paths if p.endswith("/base.apk")] or (paths if len(paths) == 1 else [])
    if not base or not REMOTE_RE.match(base[0]):
        raise DeviceError("no_base_apk", "No se encontró el base.apk de esa app.", 404)
    return base[0]


def pull_base(serial: str, package: str, dest: str | Path) -> Path:
    """Copia el base.apk de la app al archivo local dest."""
    remote = base_apk_path(serial, package)
    _run(["-s", serial, "pull", remote, str(dest)], timeout=600)
    p = Path(dest)
    if not p.is_file() or p.stat().st_size == 0:
        raise DeviceError("pull_failed", "No se pudo copiar la app desde el celular.", 502)
    return p
