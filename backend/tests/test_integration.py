"""Pruebas de regresión con APKs reales (SPEC 12, integración).

Coloca APKs de F-Droid en  apks/fdroid/  (la carpeta apks/ no se sube al repositorio).
La primera vez, guarda los resultados esperados con:

    set REGRESSION_UPDATE=1   (PowerShell: $env:REGRESSION_UPDATE=1)
    pytest backend/tests/test_integration.py

Desde entonces, cada ejecución compara permisos, rastreadores, configuración y tipos de
datos expuestos contra lo guardado en backend/tests/regression/*.json.
Si no hay APKs, las pruebas se omiten.
"""
import json
import os
from pathlib import Path

import pytest

from backend.analysis.loader import analyze_apk

ROOT = Path(__file__).resolve().parents[2]
APKS = sorted((ROOT / "apks" / "fdroid").glob("*.apk"))
EXPECTED = Path(__file__).parent / "regression"


def summary(base):
    return {
        "package": base["package"],
        "perms": base["perms"],
        "trackers": sorted(t["name"] for t in base["trackers"]),
        "config": sorted(c["id"] for c in base["config"]),
        "secret_kinds": sorted({s["kind"] for s in base["secrets"]}),
        "leaks": sorted(f"{lk['data']}->{lk['sink']}" for lk in base["leaks"]),
        "latent": base["latent"],
    }


@pytest.mark.skipif(not APKS, reason="no hay APKs en apks/fdroid/")
@pytest.mark.parametrize("apk", APKS, ids=[p.name for p in APKS])
def test_regresion_apk_real(apk):
    base = analyze_apk(apk, apk.name)
    s = summary(base)
    assert base["id"] and base["stats"]["methods"] > 0
    out = EXPECTED / (apk.stem + ".json")
    if os.environ.get("REGRESSION_UPDATE") or not out.exists():
        EXPECTED.mkdir(exist_ok=True)
        out.write_text(json.dumps(s, ensure_ascii=False, indent=1), encoding="utf-8")
        pytest.skip(f"resultado esperado guardado en {out.name}")
    assert s == json.loads(out.read_text(encoding="utf-8"))
