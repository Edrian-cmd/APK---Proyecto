"""Convierte las firmas de rastreadores de Exodus Privacy a nuestro formato (prefijos de paquete).

    python -m backend.scripts.importar_firmas_exodus            # descarga https://reports.exodus-privacy.eu.org/api/trackers
    python -m backend.scripts.importar_firmas_exodus archivo.json

Genera backend/data/trackers_exodus.json. Licencia de los datos: Open Database License (ODbL) 1.0, con
atribución a Exodus Privacy; el archivo generado es una base derivada y conserva esa licencia.

Exodus usa expresiones regulares sin anclar sobre los nombres de clase. Eso produjo falsos positivos en la
comparación (COMPARACION.md): "com.facebook.marketing." (el punto es comodín) coincidió con
"com.facebook.marketingdeeplinks…", y "com.bytedance" marcó como Pangle todo el código de TikTok. Aquí:
- cada alternativa se convierte en un PREFIJO DE PAQUETE (se descartan las que tienen otros metacaracteres);
- se descartan los prefijos demasiado amplios (la raíz de una empresa: com.google, com.bytedance, …);
- se aplican correcciones revisadas a mano (OVERRIDES).
"""
from __future__ import annotations

import json
import re
import sys
import urllib.request
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "data" / "trackers_exodus.json"
URL = "https://reports.exodus-privacy.eu.org/api/trackers"

PKG = re.compile(r"^[A-Za-z_][\w$]*(\.[\w$]+)+$")
# Raíces de empresas: como firma marcarían cualquier código de esa empresa (incluida la app misma)
TOO_BROAD = {"com.google", "com.google.android", "com.google.android.gms", "com.google.firebase", "com.bytedance",
             "com.facebook", "com.amazon", "com.microsoft", "com.huawei", "com.samsung", "com.tencent", "com.alibaba",
             "com.baidu", "com.yandex", "com.android", "android", "androidx", "com.twitter", "com.meta", "io.sentry.android"}
# Correcciones verificadas en COMPARACION.md
OVERRIDES = {
    "Pangle": ["com.bytedance.sdk.openadsdk", "com.pgl", "com.pangle.global"],
    "Braze (formerly Appboy)": ["com.appboy", "com.braze"],
}
CATEGORY_ES = {"Advertisement": "Publicidad", "Analytics": "Analítica", "Crash reporting": "Reporte de errores",
               "Identification": "Identificación", "Location": "Ubicación", "Profiling": "Perfilado"}
DESC_ES = {
    "Publicidad": "Muestra anuncios y comparte datos de tu equipo con redes publicitarias.",
    "Analítica": "Registra cómo usas la app (pantallas, eventos, tiempo de uso) y lo envía a otra empresa.",
    "Reporte de errores": "Envía a otra empresa información técnica cuando la app falla.",
    "Identificación": "Identifica a la persona o al equipo entre distintas apps o servicios.",
    "Ubicación": "Recoge datos de ubicación para otra empresa.",
    "Perfilado": "Construye un perfil de tus intereses o comportamiento.",
}


def to_prefixes(signature: str) -> tuple[list[str], list[str]]:
    ok, skipped = [], []
    for alt in signature.split("|"):
        p = alt.strip().replace("\\.", ".").replace("\\$", "$").rstrip(".")
        if p.startswith("^"):
            p = p[1:]
        if not p or not PKG.match(p) or p in TOO_BROAD:
            skipped.append(alt)
        else:
            ok.append(p)
    return sorted(set(ok)), skipped


def main():
    src = sys.argv[1] if len(sys.argv) > 1 else None
    if src:
        data = json.loads(Path(src).read_text(encoding="utf-8"))
    else:
        with urllib.request.urlopen(URL, timeout=60) as r:
            data = json.loads(r.read().decode("utf-8"))
    out, report = [], {"descartadas": [], "sin_firma": []}
    for t in data["trackers"].values():
        name = t["name"]
        prefixes, skipped = to_prefixes(t.get("code_signature") or "")
        if name in OVERRIDES:
            prefixes, skipped = OVERRIDES[name], []
        if skipped:
            report["descartadas"].append({"tracker": name, "alternativas": skipped})
        if not prefixes:
            report["sin_firma"].append(name)
            continue
        cats = [CATEGORY_ES.get(c, c) for c in (t.get("categories") or [])]
        typ = cats[0] if cats else "Otro"
        out.append({"name": name, "type": typ, "categories": cats, "prefixes": prefixes,
                    "desc": DESC_ES.get(typ, "Librería de otra empresa que Exodus Privacy clasifica como rastreador."),
                    "exodus_id": t.get("id"), "website": t.get("website", "")})
    out.sort(key=lambda x: x["name"].lower())
    doc = {"_licencia": "Datos derivados de Exodus Privacy (https://reports.exodus-privacy.eu.org/api/trackers), "
                        "publicados bajo la Open Database License (ODbL) 1.0; contenidos bajo la Database Contents License "
                        "(DbCL) 1.0. Este archivo es una base derivada y se distribuye bajo ODbL 1.0.",
           "_metodo": "Generado por backend/scripts/importar_firmas_exodus.py: expresiones regulares convertidas a "
                      "prefijos de paquete, sin raíces de empresas, con correcciones revisadas (OVERRIDES).",
           "total_exodus": len(data["trackers"]), "importadas": len(out), "trackers": out, "informe": report}
    OUT.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(out)} de {len(data['trackers'])} firmas → {OUT.name}; "
          f"{len(report['descartadas'])} con alternativas descartadas, {len(report['sin_firma'])} sin firma utilizable")


if __name__ == "__main__":
    main()
