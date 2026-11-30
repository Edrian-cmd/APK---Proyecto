"""ÁRBOLES — recorrido en preorden recursivo del AndroidManifest.xml.

El Manifest es un árbol: manifest → application → activity/service/receiver/provider
→ intent-filter → action/category …  androguard lo entrega ya decodificado como un
árbol lxml; aquí se recorre con una función recursiva propia (no se usan XPath ni
iter() de lxml):

    preorden(v):
        visitar(v)
        para cada hijo h de v (de izquierda a derecha):
            preorden(h)

Funciona con cualquier objeto con .tag, .attrib e iteración sobre sus hijos
(lxml o xml.etree), así se puede probar sin un APK.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

ANDROID_NS = "{http://schemas.android.com/apk/res/android}"
COMPONENTS = ("activity", "activity-alias", "service", "receiver", "provider")


def a(node, name: str):
    """Atributo android:name (con o sin espacio de nombres)."""
    v = node.attrib.get(ANDROID_NS + name)
    if v is None:
        v = node.attrib.get("android:" + name, node.attrib.get(name))
    return v


def as_bool(v) -> bool | None:
    if v is None:
        return None
    return str(v).strip().lower() in ("true", "1", "0xffffffff", "-1")


def local_name(node) -> str:
    """Nombre del elemento SIN espacio de nombres, como lo lee Android (XmlPullParser.getName()).

    Un APK puede escribir <android:uses-permission …>: Android lo trata igual que <uses-permission>.
    Comparar la etiqueta completa ('{…/android}uses-permission') hacía perder esos permisos
    (InsecureBankv2: READ_PHONE_STATE, READ_EXTERNAL_STORAGE y READ_CALL_LOG; MobSF también los pierde)."""
    tag = node.tag if isinstance(node.tag, str) else ""  # los comentarios XML no tienen tag de texto
    return tag.rsplit("}", 1)[-1]


def preorder(node, visit: Callable, parent=None, depth: int = 0) -> None:
    """Recorrido en preorden recursivo: primero el nodo, luego cada subárbol."""
    tag = local_name(node)
    visit(node, tag, parent, depth)
    for child in node:
        preorder(child, visit, node, depth + 1)


@dataclass
class Component:
    kind: str
    name: str
    exported: bool | None
    permission: str | None
    has_intent_filter: bool = False
    has_main: bool = False
    has_launcher: bool = False
    actions: list[str] = field(default_factory=list)      # <action> de sus intent-filter
    categories: list[str] = field(default_factory=list)   # <category> de sus intent-filter
    schemes: list[str] = field(default_factory=list)      # <data android:scheme> (deep links)
    hosts: list[str] = field(default_factory=list)        # <data android:host>
    read_permission: str | None = None                    # proveedores: android:readPermission
    write_permission: str | None = None                   # proveedores: android:writePermission

    @property
    def is_launcher(self) -> bool:
        """Actividad MAIN/LAUNCHER: la pantalla de inicio, que debe ser pública."""
        return self.has_main and self.has_launcher


@dataclass
class ManifestInfo:
    package: str | None = None
    permissions: list[str] = field(default_factory=list)       # nombres crudos, en orden de aparición
    # detalle de cada <uses-permission>: {name, max_sdk, never_for_location}
    permission_details: list[dict] = field(default_factory=list)
    queries: int = 0                                           # paquetes declarados en <queries>
    defined_permissions: dict = field(default_factory=dict)    # <permission> que define la app: nombre -> protectionLevel
    application: dict = field(default_factory=dict)            # debuggable, allowBackup, usesCleartextTraffic, networkSecurityConfig
    components: list[Component] = field(default_factory=list)
    min_sdk: int | None = None
    target_sdk: int | None = None
    visited: list[str] = field(default_factory=list)           # orden de visita (sirve para la prueba del preorden)


def walk_manifest(root) -> ManifestInfo:
    info = ManifestInfo()
    current: list[Component] = []  # pila implícita: el componente cuyo subárbol se está recorriendo

    def visit(node, tag, parent, depth):
        info.visited.append(tag)
        if tag == "manifest":
            info.package = node.attrib.get("package")
        elif tag in ("uses-permission", "uses-permission-sdk-23"):
            name = a(node, "name")
            if name and name not in info.permissions:
                info.permissions.append(name)
                flags = str(a(node, "usesPermissionFlags") or "")
                info.permission_details.append({
                    "name": name,
                    # maxSdkVersion: el permiso solo se pide hasta esa versión de Android
                    "max_sdk": _int(a(node, "maxSdkVersion")),
                    # usesPermissionFlags="neverForLocation" (0x10000): la app declara que no deduce la ubicación
                    "never_for_location": "neverForLocation" in flags or (_int(flags) or 0) & 0x10000 != 0,
                })
        elif tag == "permission":
            name = a(node, "name")
            if name:
                info.defined_permissions[name] = a(node, "protectionLevel")
        elif tag == "package" and parent is not None and local_name(parent) == "queries":
            info.queries += 1
        elif tag == "uses-sdk":
            info.min_sdk = _int(a(node, "minSdkVersion"))
            info.target_sdk = _int(a(node, "targetSdkVersion"))
        elif tag == "application":
            info.application = {
                "debuggable": as_bool(a(node, "debuggable")),
                "appCategory": a(node, "appCategory"),
                "isGame": as_bool(a(node, "isGame")),
                "allowBackup": as_bool(a(node, "allowBackup")),
                "usesCleartextTraffic": as_bool(a(node, "usesCleartextTraffic")),
                "networkSecurityConfig": a(node, "networkSecurityConfig"),
                "dataExtractionRules": a(node, "dataExtractionRules"),
                "fullBackupContent": a(node, "fullBackupContent"),
                "permission": a(node, "permission"),
            }
        elif tag in COMPONENTS:
            c = Component(kind=tag, name=a(node, "name") or "", exported=as_bool(a(node, "exported")),
                          permission=a(node, "permission"), read_permission=a(node, "readPermission"),
                          write_permission=a(node, "writePermission"))
            info.components.append(c)
            del current[:]
            current.append(c)
        elif tag == "intent-filter" and current and parent is not None and local_name(parent) in COMPONENTS:
            current[-1].has_intent_filter = True
        elif tag in ("action", "category") and current:
            v = a(node, "name") or ""
            (current[-1].actions if tag == "action" else current[-1].categories).append(v)
            if v == "android.intent.action.MAIN":
                current[-1].has_main = True
            elif v == "android.intent.category.LAUNCHER":
                current[-1].has_launcher = True
        elif tag == "data" and current:
            for attr, dest in (("scheme", current[-1].schemes), ("host", current[-1].hosts)):
                v = a(node, attr)
                if v and v not in dest:
                    dest.append(v)

    preorder(root, visit)
    return info


def _int(v):
    try:
        return int(str(v), 0)
    except (TypeError, ValueError):
        return None
