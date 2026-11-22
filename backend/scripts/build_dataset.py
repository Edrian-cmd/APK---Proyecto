"""Agrega una carpeta de APKs REALES a "Mi base", en lote (SPEC 7.3).

    python -m backend.scripts.build_dataset apks/ etiquetas.csv

Es lo mismo que subirlas una por una desde la interfaz, pero sin el navegador y con la categoría
puesta a mano. etiquetas.csv tiene dos columnas:  apk_file,category   (category = id de
categories.json, p. ej. linternas). Al terminar, Mi base recalcula sus frecuencias y su galaxia.

Se puede reanudar: cada APK analizado se guarda en la caché (data/cache/{sha}.json) y la próxima vez
no se vuelve a abrir. Los fallos se registran en data/failed.csv. El dataset de demostración no se toca.
"""
from __future__ import annotations

import argparse
import csv
import sys
import time
import traceback
from pathlib import Path

from backend.analysis import knowledge as kb
from backend.analysis.loader import analyze_apk, sha256_file
from backend.store import DERIVED, Bases


def main(folder: str, labels_csv: str):
    folder_p = Path(folder)
    bases = Bases()
    mine = bases.mine
    valid = {c["id"] for c in kb.categories()}
    rows = list(csv.DictReader(open(labels_csv, encoding="utf-8")))
    failed = []
    added = 0
    by_id = {a["id"]: {k: v for k, v in a.items() if k not in DERIVED} for a in mine.apps}
    for i, row in enumerate(rows, 1):
        fn, cat = row["apk_file"].strip(), row["category"].strip()
        if cat not in valid:
            failed.append((fn, f"categoría desconocida: {cat}"))
            continue
        path = folder_p / fn
        try:
            sha = sha256_file(path)
            cached = bases.cached(sha)
            if cached:
                facts = cached["base"]
                print(f"[{i}/{len(rows)}] {fn}: ya analizado")
            else:
                print(f"[{i}/{len(rows)}] {fn}: analizando...", flush=True)
                facts = analyze_apk(path, fn, sha=sha)
                bases.save_cache(sha, facts)
            rec = dict(facts)
            rec.update({"cat": cat, "cat_suggested": False,
                        "added": by_id.get(sha, {}).get("added") or time.strftime("%Y-%m-%d %H:%M")})
            by_id[sha] = rec
            added += 1
        except Exception as e:  # se registra y se sigue con el siguiente
            traceback.print_exc(file=sys.stderr)
            failed.append((fn, f"{type(e).__name__}: {e}"))

    with open(kb.DATA_DIR / "failed.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["apk_file", "error"])
        w.writerows(failed)
    if added:
        mine.apps = list(by_id.values())
        mine._recompute()   # frecuencias + galaxia de Mi base
    print(f"{added} apps en el lote -> Mi base tiene ahora {len(mine.apps)} apps. {len(failed)} fallos -> failed.csv")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("folder")
    ap.add_argument("labels_csv")
    a = ap.parse_args()
    main(a.folder, a.labels_csv)
