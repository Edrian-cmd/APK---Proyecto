"""Genera un dataset SINTÉTICO de ~800 apps con la misma lógica del prototipo (SPEC 15.1, punto 6).

Sirve para que la app funcione completa mientras el equipo junta los APKs reales.
Todas las apps llevan "synthetic": true y la interfaz muestra "Comparación con datos de demostración".

    python -m backend.scripts.build_demo_dataset
    python -m backend.scripts.build_galaxy
"""
from __future__ import annotations

import json
import random
import re
import unicodedata

from backend.analysis import knowledge as kb
from backend.analysis.prediction import build_stats

SEED = 20261121

# categoría: (probabilidades de permisos, probabilidades de los 7 rastreadores, nombres base)  — del prototipo
CATS = {
    "linternas": ({"CAMERA": .95, "LOC": .3, "PKGS": .35, "WIFI": .5, "CONTACTS": .15, "ACCOUNTS": .15, "MIC": .08}, [.6, .4, .2, .3, 0, 0, .1], ["Linterna", "Brillo", "Lumen", "Faro"]),
    "juegos": ({"LOC": .25, "PKGS": .3, "WIFI": .6, "ACCOUNTS": .4, "MIC": .1, "BT": .1, "MEDIA": .2}, [.7, .4, .3, .6, .2, .7, .3], ["Candy", "Bloques", "Burbuja", "Granja"]),
    "redes": ({"CAMERA": .9, "MIC": .85, "MEDIA": .9, "CONTACTS": .8, "LOC": .7, "LOC_BG": .2, "ACCOUNTS": .6, "WIFI": .6, "BT": .3, "CAL": .2}, [.2, .3, .5, .8, .4, 0, .4], ["Snap", "Vibe", "Loop", "Clip"]),
    "mensajeria": ({"CONTACTS": .95, "CAMERA": .85, "MIC": .9, "MEDIA": .85, "SMS": .4, "CALLLOG": .3, "LOC": .4, "ACCOUNTS": .5}, [.1, .2, .2, .7, .2, 0, .3], ["Chat", "Habla", "Eco", "Ping"]),
    "banca": ({"CAMERA": .8, "LOC": .6, "SMS": .5, "CONTACTS": .3, "PKGS": .5, "WIFI": .5, "ACCOUNTS": .3}, [0, .1, .4, .8, .3, 0, .2], ["Banco", "Billetera", "Pago", "Caja"]),
    "prestamos": ({"CONTACTS": .9, "SMS": .8, "CALLLOG": .7, "LOC": .8, "PKGS": .85, "CAMERA": .7, "MEDIA": .6, "ACCOUNTS": .6, "CAL": .3}, [.3, .6, .8, .7, .6, 0, .4], ["Presta", "Crédito", "Plata", "Fácil"]),
    "salud": ({"SENS": .9, "LOC": .8, "LOC_BG": .5, "BT": .6, "CAL": .2, "ACCOUNTS": .4, "CAMERA": .3}, [.2, .5, .4, .8, .3, 0, .3], ["Pasos", "Pulso", "Fit", "Ciclo"]),
    "mapas": ({"LOC": .98, "LOC_BG": .6, "WIFI": .6, "BT": .3, "CONTACTS": .2, "MIC": .3, "CAL": .2}, [.2, .3, .5, .7, .4, 0, .3], ["Ruta", "Taxi", "Mapa", "Bus"]),
    "fotos": ({"CAMERA": .9, "MEDIA": .98, "LOC": .3, "MIC": .2, "PKGS": .15}, [.5, .4, .2, .5, .1, 0, .2], ["Filtro", "Foto", "Collage", "Selfie"]),
    "citas": ({"LOC": .9, "CAMERA": .85, "MEDIA": .85, "CONTACTS": .3, "MIC": .4, "ACCOUNTS": .6}, [.3, .5, .6, .8, .5, 0, .5], ["Match", "Cita", "Flecha", "Chispa"]),
    "compras": ({"LOC": .6, "CAMERA": .6, "MEDIA": .3, "CONTACTS": .15, "WIFI": .5, "ACCOUNTS": .5, "CAL": .1, "MIC": .1}, [.3, .6, .6, .8, .5, 0, .5], ["Tienda", "Oferta", "Carrito", "Cupón"]),
}
SUF = ["Pro", "Max", "Plus", "Lite", "HD", "Go", "X", "360", "Express"]

SAMPLE_SECRETS = {
    "google_api_key": ("AIzaSyD…x9Q", "res/values/strings.xml"),
    "cleartext_url": ("http://api.ejemplo-app.com/v1/user", "classes.dex"),
    "payment_token": ("sk_live…51H", "classes.dex"),
    "fixed_ip": ("203.0.113.42:8080", "classes.dex"),
}
SAMPLE_CONFIG = {
    "debuggable": 'android:debuggable="true"',
    "backup": 'android:allowBackup="true"',
    "cleartext": 'android:usesCleartextTraffic="true"',
    "exported": '<activity android:exported="true"> sin permiso',
}


def slug(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "", s.lower())


def main():
    rnd = random.Random(SEED)
    perms_kb = kb.perm_by_id()
    trk_kb = kb.trackers()[:7]
    sec_meta = {p["kind"]: p for p in kb.secret_patterns()["patterns"]}
    from backend.analysis.config_checks import TEXTS
    ss = kb.sources_sinks()
    display = ss["leak_display"]
    labels = {s["perm"]: s["data_label"] for s in ss["sources"]}

    apps = []
    for cat, (pp, tp, words) in CATS.items():
        risky = cat in ("prestamos", "linternas")
        n = 55 + int(rnd.random() * 40)
        for j in range(n):
            perms = [p for p in kb.perm_ids() if rnd.random() < pp.get(p, .03)]
            trk = [i for i in range(7) if rnd.random() < tp[i]]
            sec = [k for k in SAMPLE_SECRETS if rnd.random() < (.3 if risky else .12)]
            cfg = [k for k in SAMPLE_CONFIG if rnd.random() < (.3 if risky else .12)]
            name = rnd.choice(words) + " " + rnd.choice(SUF) + (" " + str(2 + int(rnd.random() * 8)) if rnd.random() < .3 else "")
            pkg = f"com.demo.{slug(cat)}.{slug(name)}{j}"
            trackers = [{"name": trk_kb[i]["name"], "type": trk_kb[i]["type"], "desc": trk_kb[i]["desc"],
                         "matched_prefix": trk_kb[i]["prefixes"][0]} for i in trk]
            leaks = []
            if trackers:
                src = [p for p in perms if p in display]
                for i, p in enumerate(src):
                    t = trackers[i % len(trackers)]
                    leaks.append({"data": p, "data_label": labels.get(p, p), "sink": t["name"], "source_api": display[p],
                                  "path": [display[p].rstrip("()"), f"{pkg}.DataRepository.load", f"{pkg}.MainActivity.onCreate",
                                           f"{t['matched_prefix']}.internal.Sender.send"]})
            apps.append({
                "id": f"demo-{len(apps) + 1:04d}",
                "name": name,
                "package": pkg,
                "version": f"{1 + int(rnd.random() * 5)}.{int(rnd.random() * 10)}.{int(rnd.random() * 10)}",
                "cat": cat,
                "perms": perms,
                "raw_permissions": [perms_kb[p]["android"][0] for p in perms] + ["android.permission.INTERNET"],
                "trackers": trackers,
                "secrets": [{"kind": k, "title": sec_meta[k]["title"], "masked": SAMPLE_SECRETS[k][0],
                             "desc": sec_meta[k]["desc"], "location": SAMPLE_SECRETS[k][1]} for k in sec],
                "leaks": leaks,
                "config": [{"id": k, "title": TEXTS[k][0], "evidence": SAMPLE_CONFIG[k], "desc": TEXTS[k][1]} for k in cfg],
                "latent": [],
                "synthetic": True,
            })

    out = kb.DATA_DIR
    with open(out / "apps.json", "w", encoding="utf-8") as f:
        json.dump({"synthetic": True, "seed": SEED, "apps": apps}, f, ensure_ascii=False)
    stats = build_stats(apps)
    with open(out / "stats.json", "w", encoding="utf-8") as f:
        json.dump(stats, f, ensure_ascii=False)
    print(f"{len(apps)} apps sintéticas -> apps.json, stats.json")


if __name__ == "__main__":
    main()
