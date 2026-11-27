"""Validación con una segunda implementación (AUDITORIA.md): para cada APK de apks/ (F-Droid y del
celular, ignorados por git), el lector independiente indep_apk.py (sin androguard) debe extraer lo
mismo que el proyecto: permisos con maxSdkVersion, SDK, componentes y clases de los DEX.

Si no hay APKs en apks/, las pruebas se omiten."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

from backend.analysis.loader import _quiet_androguard
from backend.analysis.manifest_tree import walk_manifest
from backend.analysis.trackers import dalvik_to_java

ROOT = Path(__file__).resolve().parents[2]
APKS = sorted(p for p in (ROOT / "apks").rglob("*.apk"))
READER = Path(__file__).with_name("indep_apk.py")


def independent(apk: Path) -> dict:
    return json.loads(subprocess.check_output([sys.executable, "-I", str(READER), str(apk)]))


@pytest.mark.parametrize("apk", APKS, ids=lambda p: p.name)
def test_manifest_igual_que_el_lector_independiente(apk):
    _quiet_androguard()
    from androguard.core.apk import APK
    ind = independent(apk)
    info = walk_manifest(APK(str(apk)).get_android_manifest_xml())
    assert info.permissions == list(dict.fromkeys(p["name"] for p in ind["permissions"]))
    ours_max = {d["name"]: d["max_sdk"] for d in info.permission_details}
    assert ours_max == {p["name"]: p["maxSdk"] for p in ind["permissions"]}
    assert (info.min_sdk, info.target_sdk) == (ind["sdk"]["min"], ind["sdk"]["target"])
    assert sorted(c.name for c in info.components) == sorted(c["name"] or "" for c in ind["components"])
    assert info.queries == len(ind["queries"])


@pytest.mark.parametrize("apk", [p for p in APKS if p.stat().st_size < 60_000_000], ids=lambda p: p.name)
def test_clases_iguales_que_el_lector_independiente(apk):
    """Solo APKs < 60 MB (cargar los DEX de TikTok con androguard tarda minutos)."""
    _quiet_androguard()
    from androguard.core.apk import APK
    from androguard.core.dex import DEX
    classes = []
    for raw in APK(str(apk)).get_all_dex():
        classes += [dalvik_to_java(str(c.get_name())) for c in DEX(raw).get_classes()]
    assert sorted(classes) == sorted(independent(apk)["classes"])
