"""Comparación con herramientas conocidas (MobSF y Exodus Privacy) sobre los MISMOS APKs.

    python -m backend.scripts.comparar_herramientas analizar   # nuestro análisis de cada APK de apks/
    python -m backend.scripts.comparar_herramientas mobsf      # MobSF (servidor local en Docker)
    python -m backend.scripts.comparar_herramientas exodus     # Exodus (imagen Docker exodus-standalone)
    python -m backend.scripts.comparar_herramientas tabla      # docs/tecnico/comparacion/resultados.json y .csv

Los informes crudos de cada herramienta van a docs/tecnico/comparacion/crudo/ (ignorado por git: son grandes y de apps
comerciales). La tabla final y COMPARACION.md sí se versionan. El método está en COMPARACION.md.

Variables: MOBSF_URL (por defecto http://127.0.0.1:8010) y MOBSF_API_KEY (la que imprime el contenedor).
"""
from __future__ import annotations

import csv
import json
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path
from urllib.parse import urlencode

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "docs" / "tecnico" / "comparacion"
RAW = OUT / "crudo"
APKS = sorted(p for p in (ROOT / "apks").rglob("*.apk"))


def sha256(path: Path) -> str:
    from backend.analysis.loader import sha256_file
    return sha256_file(path)


def raw_path(tool: str, apk: Path) -> Path:
    return RAW / tool / (apk.stem + ".json")


def selected() -> list[Path]:
    """Si se pasan nombres después del comando, solo esos APKs."""
    names = set(sys.argv[2:])
    return [a for a in APKS if not names or a.name in names or a.stem in names]


# ------------------------------------------------------------------ nuestro análisis
def run_ours():
    from backend.analysis.loader import FACTS_VERSION, analyze_apk
    from backend.store import Bases
    bases = Bases()
    for apk in selected():
        dest = raw_path("nuestro", apk)
        sha = sha256(apk)
        cached = bases.cached(sha)
        if cached and cached["base"].get("facts_version", 1) >= FACTS_VERSION:
            facts = cached["base"]
        else:
            t = time.time()
            print(f"nuestro: {apk.name}…", flush=True)
            facts = analyze_apk(apk, apk.name, sha=sha)
            bases.save_cache(sha, facts)
            print(f"  {round(time.time() - t)} s", flush=True)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(json.dumps(facts, ensure_ascii=False), encoding="utf-8")


# ------------------------------------------------------------------ MobSF (API REST)
def _mobsf(path: str, data: dict | None = None, upload: Path | None = None) -> dict:
    url = os.environ.get("MOBSF_URL", "http://127.0.0.1:8010") + path
    key = os.environ["MOBSF_API_KEY"]
    if upload:
        boundary = f"----qsta{int(time.time() * 1000)}"
        body = (f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{upload.name}"\r\n'
                "Content-Type: application/octet-stream\r\n\r\n").encode() + upload.read_bytes() + f"\r\n--{boundary}--\r\n".encode()
        req = urllib.request.Request(url, data=body, headers={"Authorization": key,
                                                              "Content-Type": f"multipart/form-data; boundary={boundary}"})
    else:
        req = urllib.request.Request(url, data=urlencode(data or {}).encode(), headers={"Authorization": key})
    with urllib.request.urlopen(req, timeout=7200) as r:
        return json.loads(r.read().decode("utf-8"))


def run_mobsf():
    for apk in selected():
        dest = raw_path("mobsf", apk)
        if dest.exists():
            continue
        print(f"MobSF: {apk.name}…", flush=True)
        t = time.time()
        up = _mobsf("/api/v1/upload", upload=apk)
        _mobsf("/api/v1/scan", {"hash": up["hash"]})
        report = _mobsf("/api/v1/report_json", {"hash": up["hash"]})
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(json.dumps(report, ensure_ascii=False), encoding="utf-8")
        print(f"  {round(time.time() - t)} s", flush=True)


# ------------------------------------------------------------------ Exodus (Docker)
def docker_exe() -> str:
    """docker del PATH o, si Docker Desktop se instaló solo para el usuario, el de su carpeta."""
    import shutil
    found = shutil.which("docker")
    if found:
        return found
    local = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "DockerDesktop" / "resources" / "bin" / "docker.exe"
    return str(local) if local.exists() else "docker"


def run_exodus():
    for apk in selected():
        dest = raw_path("exodus", apk)
        if dest.exists():
            continue
        print(f"Exodus: {apk.name}…", flush=True)
        r = subprocess.run([docker_exe(), "run", "--rm", "--network", "host", "-v", f"{apk.parent}:/app", "exodusprivacy/exodus-standalone",
                            "-j", f"/app/{apk.name}"], capture_output=True, text=True, encoding="utf-8", errors="replace")
        start = r.stdout.find("{")
        if start < 0:
            print("  falló:", (r.stderr or r.stdout)[-400:])
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(r.stdout[start:], encoding="utf-8")


# ------------------------------------------------------------------ tabla
def load(tool: str, apk: Path) -> dict | None:
    p = raw_path(tool, apk)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def summarize(apk: Path) -> dict:
    ours, mob, exo = load("nuestro", apk), load("mobsf", apk), load("exodus", apk)
    row: dict = {"apk": apk.name, "sha256": sha256(apk)[:12]}
    if ours:
        row["nuestro"] = {
            "permisos": sorted(ours["raw_permissions"]),
            "rastreadores": sorted(t["name"] for t in ours["trackers"]),
            "config": sorted(c["id"] for c in ours["config"]),
            "exportados": (next((c.get("counts") for c in ours["config"] if c["id"] == "exported"), None) or {}),
            "secretos": [(s["kind"], s.get("severity")) for s in ours["secrets"]],
        }
    if mob:
        row["mobsf"] = {
            "permisos": sorted(mob.get("permissions", {})),
            "rastreadores": sorted(t.get("name", "") for t in (mob.get("trackers") or {}).get("trackers", [])),
            "manifest": sorted({(f.get("rule") or f.get("title") or "")[:80]
                                for f in (mob.get("manifest_analysis") or {}).get("manifest_findings", [])}),
            "red": sorted({(f.get("scope") and "|".join(f["scope"]) or "") + " " + (f.get("description") or "")[:60]
                           for f in (mob.get("network_security") or {}).get("network_findings", [])}),
            "secretos": len(mob.get("secrets") or []),   # solo el número: las cadenas pueden ser claves reales
            "puntaje": (mob.get("appsec") or {}).get("security_score"),
        }
    if exo:
        row["exodus"] = {
            "rastreadores": sorted(t.get("name", "") for t in exo.get("trackers", [])),
            "permisos": sorted((exo.get("application") or {}).get("permissions", [])),
        }
    return row


def table():
    rows = [summarize(a) for a in APKS]
    OUT.mkdir(exist_ok=True)
    (OUT / "resultados.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    with open(OUT / "resultados.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["apk", "herramienta", "campo", "valor"])
        for r in rows:
            for tool in ("nuestro", "mobsf", "exodus"):
                for k, v in (r.get(tool) or {}).items():
                    w.writerow([r["apk"], tool, k, json.dumps(v, ensure_ascii=False)])
    print(f"{len(rows)} APKs → docs/tecnico/comparacion/resultados.json y resultados.csv")


if __name__ == "__main__":
    {"analizar": run_ours, "mobsf": run_mobsf, "exodus": run_exodus, "tabla": table}[sys.argv[1]]()
