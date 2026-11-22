"""ÁRBOLES — configuración insegura a partir del mismo recorrido del Manifest (SPEC 5.7)."""
from __future__ import annotations

from .manifest_tree import ManifestInfo

TEXTS = {
    "debuggable": ("La app se puede depurar",
                   "Cualquiera con tu celular conectado a una computadora puede inspeccionar la app mientras funciona y ver sus datos."),
    "backup": ("Copias de seguridad sin restricción",
               "Los datos que guardas dentro de la app pueden copiarse a otro equipo con una copia de seguridad."),
    "cleartext": ("Acepta conexiones sin cifrar",
                  "La app permite enviar información por http:// sin protección."),
    "exported": ("Pantalla interna abierta a otras apps",
                 "Cualquier otra app de tu celular puede abrir una pantalla interna de esta app y saltarse pasos de seguridad."),
}


def check_config(info: ManifestInfo, target_sdk: int | None = None) -> list[dict]:
    target = target_sdk if target_sdk is not None else info.target_sdk
    app = info.application or {}
    out = []

    def add(cid, evidence):
        title, desc = TEXTS[cid]
        out.append({"id": cid, "title": title, "evidence": evidence, "desc": desc})

    if app.get("debuggable") is True:
        add("debuggable", 'android:debuggable="true"')

    allow = app.get("allowBackup")
    if allow is True:
        add("backup", 'android:allowBackup="true"')
    elif allow is None and target is not None and target < 31:
        add("backup", f"android:allowBackup ausente (targetSdk {target} < 31, el valor por defecto es true)")

    clear = app.get("usesCleartextTraffic")
    if clear is True:
        add("cleartext", 'android:usesCleartextTraffic="true"')
    elif clear is None and target is not None and target < 28 and not app.get("networkSecurityConfig"):
        add("cleartext", f"targetSdk {target} < 28 sin networkSecurityConfig (http:// permitido por defecto)")

    exported = []
    for c in info.components:
        if c.kind == "provider":
            # los content providers ya no se exportan por defecto desde API 17; solo cuenta el explícito
            explicit = c.exported is True
        else:
            explicit = c.exported is True or (c.exported is None and c.has_intent_filter)
        if not explicit or c.permission or app.get("permission"):
            continue
        if c.is_launcher:
            continue  # la pantalla de inicio debe ser pública
        exported.append(c)
    if exported:
        names = ", ".join(_short(c.name) for c in exported[:3]) + (f" y {len(exported) - 3} más" if len(exported) > 3 else "")
        add("exported", f'<{exported[0].kind} android:exported="true"> sin permiso: {names}')
    return out


def _short(name: str) -> str:
    return name.rsplit(".", 1)[-1] or name
