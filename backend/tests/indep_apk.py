"""Lector INDEPENDIENTE (sin androguard) del AndroidManifest.xml binario (formato AXML) y de la tabla de
clases de los DEX. Sirve para validar la extracción del proyecto con una segunda implementación
(AUDITORIA.md): si androguard o nuestro recorrido del Manifest se equivocan, las pruebas lo detectan.

Uso: python -I backend/tests/indep_apk.py ruta.apk  -> JSON por stdout."""
import json, struct, sys, zipfile

ANDROID_NS = "http://schemas.android.com/apk/res/android"
# ids de recurso de atributos android:* que nos interesan (frameworks/base/core/res/res/values/public.xml)
ATTR_IDS = {0x01010003: "name", 0x01010010: "exported", 0x0101020c: "minSdkVersion", 0x01010270: "targetSdkVersion",
            0x01010271: "maxSdkVersion", 0x0101000f: "debuggable", 0x01010280: "allowBackup",
            0x010104ec: "usesCleartextTraffic", 0x01010527: "networkSecurityConfig", 0x01010006: "permission",
            0x01010202: "targetActivity", 0x0101064e: "usesPermissionFlags"}


def strpool(buf, off):
    _t, hs, size = struct.unpack_from("<HHI", buf, off)
    count, _styles, flags, sstart, _ = struct.unpack_from("<IIIII", buf, off + 8)
    utf8 = bool(flags & 0x100)
    offs = struct.unpack_from(f"<{count}I", buf, off + hs)
    out = []
    for o in offs:
        p = off + sstart + o
        if utf8:
            n = buf[p]; p += 2 if n & 0x80 else 1
            n = buf[p]
            if n & 0x80:
                n = ((n & 0x7F) << 8) | buf[p + 1]; p += 2
            else:
                p += 1
            out.append(buf[p:p + n].decode("utf-8", "replace"))
        else:
            n = struct.unpack_from("<H", buf, p)[0]; p += 2
            if n & 0x8000:
                n = ((n & 0x7FFF) << 16) | struct.unpack_from("<H", buf, p)[0]; p += 2
            out.append(buf[p:p + 2 * n].decode("utf-16-le", "replace"))
    return out, off + size


def parse_axml(buf):
    pos = 8
    strings, resmap, elems, stack = [], [], [], []
    while pos < len(buf):
        t, hs, size = struct.unpack_from("<HHI", buf, pos)
        if t == 0x0001:
            strings, _ = strpool(buf, pos)
        elif t == 0x0180:
            resmap = list(struct.unpack_from(f"<{(size - hs) // 4}I", buf, pos + hs))
        elif t == 0x0102:
            _ln, _cm = struct.unpack_from("<II", buf, pos + 8)
            ns, name = struct.unpack_from("<iI", buf, pos + 16)
            astart, asize, acount = struct.unpack_from("<HHH", buf, pos + 24)
            attrs = {}
            for i in range(acount):
                a = pos + 16 + astart + i * asize
                ans, aname, araw = struct.unpack_from("<iIi", buf, a)
                _sz, _r, dtype, data = struct.unpack_from("<HBBI", buf, a + 12)
                key = ATTR_IDS.get(resmap[aname]) if aname < len(resmap) else None
                key = key or (strings[aname] if aname < len(strings) else str(aname))
                if dtype == 0x03 or araw >= 0:
                    val = strings[araw] if araw >= 0 else strings[data]
                elif dtype == 0x12:
                    val = data != 0
                elif dtype in (0x10, 0x11):
                    val = data
                elif dtype == 0x01:
                    val = f"@0x{data:08x}"
                else:
                    val = data
                attrs[key] = val
            el = {"tag": strings[name], "attrs": attrs, "parent": stack[-1] if stack else None, "idx": len(elems)}
            elems.append(el); stack.append(el["idx"])
        elif t == 0x0103:
            stack.pop()
        pos += size
    return elems


def uleb(b, p):
    r = s = 0
    while True:
        x = b[p]; p += 1; r |= (x & 0x7F) << s; s += 7
        if x < 0x80:
            return r, p


def dex_classes(b):
    sids, soff, tids, toff = struct.unpack_from("<IIII", b, 0x38)
    cdn, cdo = struct.unpack_from("<II", b, 0x60)
    def string(i):
        o = struct.unpack_from("<I", b, soff + 4 * i)[0]
        _n, p = uleb(b, o); e = b.index(0, p)
        return b[p:e].decode("utf-8", "replace")
    out = []
    for i in range(cdn):
        cidx = struct.unpack_from("<I", b, cdo + 32 * i)[0]
        didx = struct.unpack_from("<I", b, toff + 4 * cidx)[0]
        out.append(string(didx))
    return out, sids


def main(path):
    z = zipfile.ZipFile(path)
    els = parse_axml(z.read("AndroidManifest.xml"))
    perms, comps, app, sdk, queries = [], [], {}, {}, []
    for e in els:
        a = e["attrs"]; tag = e["tag"]
        if tag in ("uses-permission", "uses-permission-sdk-23"):
            perms.append({"name": a.get("name"), "maxSdk": a.get("maxSdkVersion"), "flags": a.get("usesPermissionFlags")})
        elif tag == "uses-sdk":
            sdk = {"min": a.get("minSdkVersion"), "target": a.get("targetSdkVersion")}
        elif tag == "application":
            app = {k: a.get(k) for k in ("debuggable", "allowBackup", "usesCleartextTraffic", "networkSecurityConfig", "permission")}
        elif tag in ("activity", "activity-alias", "service", "receiver", "provider"):
            kids = [x for x in els if x["parent"] == e["idx"] and x["tag"] == "intent-filter"]
            comps.append({"kind": tag, "name": a.get("name"), "exported": a.get("exported"), "permission": a.get("permission"),
                          "intent_filter": bool(kids)})
        elif tag == "package" and els[e["parent"]]["tag"] == "queries":
            queries.append(a.get("name"))
    classes, nstr = [], 0
    for n in sorted(z.namelist()):
        if n.startswith("classes") and n.endswith(".dex"):
            c, s = dex_classes(z.read(n)); classes += c; nstr += s
    print(json.dumps({"permissions": perms, "sdk": sdk, "application": app, "components": comps, "queries": queries,
                      "classes": [c[1:-1].replace("/", ".") for c in classes], "dex_strings": nstr}))


if __name__ == "__main__":
    main(sys.argv[1])
