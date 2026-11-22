"""Calcula clústeres y posiciones de la galaxia (SPEC 5.11) → galaxy.json.

El algoritmo está en backend/analysis/galaxy_layout.py. "Mi base" se recalcula sola cada vez que
cambia; este script sirve para el dataset de demostración (o para recalcular Mi base a mano).

    python -m backend.scripts.build_galaxy                 # dataset de demostración
    python -m backend.scripts.build_galaxy --base mine     # Mi base
    python -m backend.scripts.build_galaxy --theta 0.7
"""
from __future__ import annotations

import argparse
import json

from backend.analysis import knowledge as kb
from backend.analysis.galaxy_layout import compute_galaxy
from backend.store import mine_dir


def main(theta: float | None = None, base: str = "demo"):
    folder = kb.DATA_DIR if base == "demo" else mine_dir()
    with open(folder / "apps.json", encoding="utf-8") as f:
        apps = json.load(f)["apps"]
    gal = compute_galaxy(apps, theta)
    big = max((sum(1 for p in gal["points"] if p["cluster"] == c) for c in range(gal["n_clusters"])), default=0)
    print(f"theta={gal['theta']}: {gal['n_clusters']} clases de equivalencia (la mayor tiene {big} apps)")
    with open(folder / "galaxy.json", "w", encoding="utf-8") as f:
        json.dump(gal, f, ensure_ascii=False)
    print(f"{len(apps)} puntos -> {folder / 'galaxy.json'}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--theta", type=float, default=None)
    ap.add_argument("--base", choices=["demo", "mine"], default="demo")
    a = ap.parse_args()
    main(a.theta, a.base)
