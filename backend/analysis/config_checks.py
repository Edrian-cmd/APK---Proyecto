"""ÁRBOLES — configuración insegura a partir del mismo recorrido del Manifest (SPEC 5.7).

Revisado tras la auditoría (AUDITORIA.md, E5 y sospechas de texto plano y copias de seguridad):
- texto plano: si existe network_security_config, Android lo usa EN LUGAR de usesCleartextTraffic
  (developer.android.com/privacy-and-security/security-config), así que se interpreta ese XML;
- componentes exportados: se separan las exportaciones que Android exige o que son públicas por
  diseño (lanzador, widgets, eventos que solo envía el sistema, enlaces web, compartir) de las demás;
- copias de seguridad: el texto describe lo que Android hace hoy (nube cifrada y paso a un celular nuevo).
"""
from __future__ import annotations

from .manifest_tree import Component, ManifestInfo

TEXTS = {
    "debuggable": ("La app se puede depurar",
                   "Cualquiera con tu celular conectado a una computadora puede inspeccionar la app mientras funciona y ver sus datos."),
    "backup": ("Sus datos entran en las copias de seguridad",
               "Android puede copiar los datos internos de la app a tu copia de seguridad en la nube y a un celular nuevo. "
               "Con un respaldo por cable (adb) también podrían extraerse en apps para Android 11 o anterior."),
    "cleartext": ("Permite conexiones sin cifrar",
                  "La configuración de la app deja enviar información por http:// sin cifrado. Que lo permita no prueba que lo haga."),
    "user_certs": ("Confía en certificados instalados por el usuario",
                   "Si alguien logra instalar un certificado en tu celular (por ejemplo, un perfil de empresa o de una red pública), "
                   "podría leer el tráfico cifrado de esta app."),
    "weak_permission": ("Componentes protegidos con un permiso débil o que la app no define",
                        "Estos componentes exigen un permiso, pero cualquier app puede obtenerlo: o la app no lo define "
                        "(otra app instalada antes puede definirlo y concedérselo a sí misma) o lo define con nivel normal o "
                        "peligroso en lugar de 'signature'. En la práctica, quedan abiertos."),
    "deeplinks": ("Entradas públicas por enlace (deep links)",
                  "Cualquier enlace (en una web, un mensaje o un código QR) puede abrir directamente estas pantallas con "
                  "datos elegidos por quien lo crea. Son normales en apps grandes, pero son una superficie de ataque si la "
                  "pantalla no valida lo que recibe."),
    "pins_override": ("Fijación de certificados desactivable",
                      "La configuración de red marca los certificados del sistema con overridePins: cualquier autoridad "
                      "de certificación que confíe el celular puede saltarse la fijación (pinning) de la app."),
    "exported": ("Componentes abiertos a otras apps",
                 "Otras apps de tu celular pueden iniciar estos componentes sin pedir permiso. Es un riesgo solo si alguno hace "
                 "algo sensible sin comprobar quién lo llama: no prueba una vulnerabilidad."),
}

# Eventos que solo puede enviar el sistema ("protected broadcasts"): un receptor exportado para ellos
# no puede ser activado por otra app.
SYSTEM_ACTIONS = {
    "android.intent.action.BOOT_COMPLETED", "android.intent.action.LOCKED_BOOT_COMPLETED",
    "android.intent.action.QUICKBOOT_POWERON", "android.intent.action.MY_PACKAGE_REPLACED",
    "android.intent.action.PACKAGE_ADDED", "android.intent.action.PACKAGE_REMOVED", "android.intent.action.PACKAGE_REPLACED",
    "android.intent.action.TIMEZONE_CHANGED", "android.intent.action.TIME_SET", "android.intent.action.DATE_CHANGED",
    "android.intent.action.LOCALE_CHANGED", "android.intent.action.ACTION_POWER_CONNECTED",
    "android.intent.action.ACTION_POWER_DISCONNECTED", "android.intent.action.BATTERY_LOW", "android.intent.action.BATTERY_OKAY",
    "android.intent.action.USER_PRESENT", "android.intent.action.SCREEN_ON", "android.intent.action.SCREEN_OFF",
    "android.intent.action.AIRPLANE_MODE", "android.intent.action.PHONE_STATE", "android.intent.action.NEW_OUTGOING_CALL",
    "android.intent.action.MEDIA_MOUNTED", "android.intent.action.DEVICE_STORAGE_LOW", "android.net.conn.CONNECTIVITY_CHANGE",
    "android.provider.Telephony.SMS_RECEIVED", "android.app.action.SCHEDULE_EXACT_ALARM_PERMISSION_STATE_CHANGED",
    "android.intent.action.APPLICATION_LOCALE_CHANGED", "android.intent.action.MEDIA_BUTTON",
}
# Acciones con las que el componente es público por diseño (el sistema o el usuario lo abren desde fuera).
PUBLIC_BY_DESIGN = {
    "android.appwidget.action.APPWIDGET_CONFIGURE": "configuración de un widget",
    "android.intent.action.SEND": "compartir hacia la app",
    "android.intent.action.SEND_MULTIPLE": "compartir hacia la app",
    "android.intent.action.SENDTO": "compartir hacia la app",
    "android.service.chooser.ChooserTargetService": "compartir hacia la app",
    "android.intent.action.APPLICATION_PREFERENCES": "ajustes de la app",
    "android.intent.action.MANAGE_NETWORK_USAGE": "ajustes de la app",
    "android.service.quicksettings.action.QS_TILE_PREFERENCES": "ajustes rápidos",
    "android.intent.action.CREATE_SHORTCUT": "acceso directo",
    "com.android.vending.INSTALL_REFERRER": "aviso de instalación de Google Play",
}


def classify_export(c: Component) -> str | None:
    """Por qué un componente exportado es esperable, o None si no hay razón conocida."""
    if c.is_launcher:
        return "pantalla de inicio"
    acts = set(c.actions)
    if acts and all(a in SYSTEM_ACTIONS or a.startswith("android.appwidget.action.APPWIDGET_") and a != "android.appwidget.action.APPWIDGET_CONFIGURE"
                    for a in acts):
        return "evento que solo envía el sistema"
    for a in acts:
        if a in PUBLIC_BY_DESIGN:
            return PUBLIC_BY_DESIGN[a]
    if "android.intent.action.VIEW" in acts and "android.intent.category.BROWSABLE" in c.categories:
        return "enlace web o de otra app (deep link)"
    return None


def protection(perm: str | None, info: ManifestInfo) -> str | None:
    """'fuerte', 'debil' o None (sin permiso). Un permiso solo protege si otras apps NO pueden obtenerlo:
    nivel 'signature' (o de sistema). Comparación con MobSF (COMPARACION.md): antes cualquier permiso bastaba."""
    if not perm:
        return None
    if perm in info.defined_permissions:
        lv = str(info.defined_permissions[perm] or "normal").lower()
        try:
            base = int(lv, 0) & 0xF                       # protectionLevel numérico: 0 normal, 1 peligroso, 2 signature, 3 signatureOrSystem
            return "fuerte" if base in (2, 3) else "debil"
        except ValueError:
            return "fuerte" if "signature" in lv else "debil"
    from .permissions import _aosp_levels
    aosp = _aosp_levels().get(perm)
    if aosp is not None:
        return "fuerte" if "signature" in aosp or "privileged" in aosp else "debil"
    if perm.startswith(("com.google.android.", "com.android.", "android.")):
        return "fuerte"                                   # definidos por Google Play Services o el sistema
    return "debil"                                        # nadie lo define: otra app puede definirlo primero


def check_config(info: ManifestInfo, target_sdk: int | None = None, nsc: dict | None = None) -> list[dict]:
    """nsc: network_security_config ya interpretado ({found, base_cleartext, cleartext_domains,
    protected_domains, user_certs}) o None si la app no tiene uno."""
    target = target_sdk if target_sdk is not None else info.target_sdk
    app = info.application or {}
    out = []

    def add(cid, evidence, **extra):
        title, desc = TEXTS[cid]
        out.append({"id": cid, "title": title, "evidence": evidence, "desc": desc, **extra})

    if app.get("debuggable") is True:
        add("debuggable", 'android:debuggable="true"')

    allow = app.get("allowBackup")
    rules = app.get("dataExtractionRules") or app.get("fullBackupContent")
    note = " · la app define reglas para excluir algunos datos" if rules else ""
    if allow is True:
        add("backup", f'android:allowBackup="true"{note}')
    elif allow is None and target is not None and target < 31:
        add("backup", f"android:allowBackup ausente (targetSdk {target} < 31, el valor por defecto es true){note}")

    if nsc and nsc.get("found"):
        # Con network_security_config, usesCleartextTraffic se ignora (Android 7+).
        if nsc.get("base_cleartext"):
            prot = nsc.get("protected_domains", [])
            ev = "network_security_config: <base-config cleartextTrafficPermitted=\"true\">"
            if prot:
                ev += f" · exige cifrado solo para {len(prot)} dominios (p. ej. {', '.join(prot[:3])})"
            add("cleartext", ev)
        elif nsc.get("cleartext_domains"):
            doms = nsc["cleartext_domains"]
            add("cleartext", f"network_security_config: http:// permitido solo para {', '.join(doms[:5])}"
                + (f" y {len(doms) - 5} más" if len(doms) > 5 else ""), scope="domains")
        if nsc.get("system_override_pins"):
            add("pins_override", 'network_security_config: <base-config> con <certificates src="system" overridePins="true">')
        if nsc.get("user_certs"):
            add("user_certs", 'network_security_config: <base-config> con <certificates src="user">'
                + (' overridePins="true"' if nsc.get("user_certs_override_pins") else ""))
    else:
        clear = app.get("usesCleartextTraffic")
        if clear is True:
            add("cleartext", 'android:usesCleartextTraffic="true"')
        elif clear is None and target is not None and target < 28:
            add("cleartext", f"targetSdk {target} < 28 sin networkSecurityConfig (http:// permitido por defecto)")

    unexpected, expected, weak, links = [], {}, [], []
    for c in info.components:
        if c.kind == "provider":
            # los content providers ya no se exportan por defecto desde API 17; solo cuenta el explícito
            explicit = c.exported is True
        else:
            explicit = c.exported is True or (c.exported is None and c.has_intent_filter)
        if not explicit:
            continue
        perms = [c.permission or app.get("permission")]
        if c.kind == "provider" and not perms[0]:
            perms = [c.read_permission, c.write_permission] if (c.read_permission or c.write_permission) else [None]
        strength = [protection(x, info) for x in perms]
        if all(x == "fuerte" for x in strength):
            continue
        if any(x == "debil" for x in strength):
            weak.append((c, next(x for x in perms if x and protection(x, info) == "debil")))
            continue
        why = classify_export(c)
        if why:
            expected[why] = expected.get(why, 0) + 1
            if why.startswith("enlace"):
                links.append(c)
        else:
            unexpected.append(c)
    if links:
        schemes = sorted({sch for c in links for sch in c.schemes})
        custom = [x for x in schemes if x not in ("http", "https")]
        add("deeplinks", f"{len(links)} pantallas abren enlaces · esquemas: {', '.join(schemes[:8]) or '—'}"
            + (f" (propios: {', '.join(custom[:5])})" if custom else ""), info_only=True,
            components=[{"name": c.name, "schemes": c.schemes, "hosts": c.hosts[:5]} for c in links[:20]])
    if weak:
        add("weak_permission", f"{len(weak)} componentes: " + ", ".join(f"{_short(c.name)} ({p.rsplit('.', 1)[-1]})" for c, p in weak[:4])
            + (f" y {len(weak) - 4} más" if len(weak) > 4 else ""), n=len(weak),
            components=[{"kind": c.kind, "name": c.name, "permission": p} for c, p in weak[:20]])
    if unexpected:
        kinds = {"activity": "pantallas", "activity-alias": "pantallas", "service": "servicios",
                 "receiver": "receptores", "provider": "proveedores de datos"}
        count: dict[str, int] = {}
        for c in unexpected:
            count[kinds[c.kind]] = count.get(kinds[c.kind], 0) + 1
        # primero lo más delicado: proveedores y servicios, luego receptores y pantallas
        order = {"provider": 0, "service": 1, "receiver": 2, "activity": 3, "activity-alias": 3}
        sample = sorted(unexpected, key=lambda c: order[c.kind])
        names = ", ".join(_short(c.name) for c in sample[:4]) + (f" y {len(sample) - 4} más" if len(sample) > 4 else "")
        ev = "sin permiso: " + ", ".join(f"{n} {k}" for k, n in count.items()) + f" ({names})"
        if expected:
            ev += " · no se cuentan " + str(sum(expected.values())) + " exportaciones esperables (" \
                  + ", ".join(f"{k}: {n}" for k, n in expected.items()) + ")"
        add("exported", ev, counts=count, expected=expected,
            components=[{"kind": c.kind, "name": c.name, "actions": c.actions[:3]} for c in sample[:20]])
    return out


def _short(name: str) -> str:
    return name.rsplit(".", 1)[-1] or name
