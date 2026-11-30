"""MÁQUINAS DE ESTADO FINITO — datos expuestos en el código (SPEC 5.5).

Se implementan a mano dos AFD (autómatas finitos deterministas) como tablas de
transiciones:

1) AFD_GOOGLE_KEY reconoce exactamente  AIza[0-9A-Za-z_-]{35}
   Estados: q0 -A→ q1 -I→ q2 -z→ q3 -a→ q4, luego q4..q38 avanzan con cualquier
   carácter de la clave, y q39 es el único estado de aceptación. Cualquier otro
   símbolo lleva al estado trampa (⊥).

2) AFD_HTTP reconoce  http://[^\\s"']+
   q0 -h→ q1 -t→ q2 -t→ q3 -p→ q4 -:→ q5 -/→ q6 -/→ q7 -c→ q8 (acepta) y q8 -c→ q8,
   donde c es cualquier carácter que no sea espacio ni comillas.

Los demás patrones (token de pagos, IP) usan el módulo re.
Las pruebas comprueban que los AFD aceptan y rechazan lo mismo que la expresión regular.
"""
from __future__ import annotations

import ipaddress
import re
from dataclasses import dataclass
from typing import Callable, Iterable

from . import knowledge as kb

TRAP = -1


@dataclass
class DFA:
    """M = (Q, Σ, δ, q0, F). Σ se agrupa en clases de símbolos con `classify`."""
    states: int
    start: int
    accept: frozenset
    delta: dict          # (estado, clase) -> estado
    classify: Callable[[str], str]

    def step(self, q: int, ch: str) -> int:
        if q == TRAP:
            return TRAP
        return self.delta.get((q, self.classify(ch)), TRAP)

    def accepts(self, s: str) -> bool:
        q = self.start
        for ch in s:
            q = self.step(q, ch)
            if q == TRAP:
                return False
        return q in self.accept

    def longest_match(self, text: str, i: int) -> int:
        """Longitud del prefijo más largo de text[i:] aceptado (0 si ninguno)."""
        q, best, j = self.start, 0, i
        while j < len(text):
            q = self.step(q, text[j])
            if q == TRAP:
                break
            j += 1
            if q in self.accept:
                best = j - i
        return best

    def scan(self, text: str, first_chars: str) -> list[tuple[int, str]]:
        """Busca coincidencias no solapadas de izquierda a derecha (como re.finditer)."""
        out, i, n = [], 0, len(text)
        while i < n:
            if text[i] in first_chars:
                m = self.longest_match(text, i)
                if m:
                    out.append((i, text[i:i + m]))
                    i += m
                    continue
            i += 1
        return out


# ---------- AFD 1: clave de API de Google ----------
KEY_CHARS = set("0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz_-")


def _classify_key(ch: str) -> str:
    if ch in "AIza":
        return ch          # símbolos del prefijo (también son caracteres de clave)
    if ch in KEY_CHARS:
        return "k"
    return "otro"


def build_google_key_dfa() -> DFA:
    delta = {(0, "A"): 1, (1, "I"): 2, (2, "z"): 3, (3, "a"): 4}
    for q in range(4, 39):           # q4 … q38: llevan 0 … 34 caracteres de clave
        for c in ("A", "I", "z", "a", "k"):
            delta[(q, c)] = q + 1
    return DFA(states=40, start=0, accept=frozenset({39}), delta=delta, classify=_classify_key)


# ---------- AFD 2: URL sin cifrar ----------
def _classify_http(ch: str) -> str:
    if ch in "htp:/":
        return ch
    if ch.isspace() or ch in "\"'":
        return "fin"
    return "c"


def build_http_dfa() -> DFA:
    delta = {(0, "h"): 1, (1, "t"): 2, (2, "t"): 3, (3, "p"): 4, (4, ":"): 5, (5, "/"): 6, (6, "/"): 7}
    for c in ("h", "t", "p", ":", "/", "c"):
        delta[(7, c)] = 8
        delta[(8, c)] = 8
    return DFA(states=9, start=0, accept=frozenset({8}), delta=delta, classify=_classify_http)


AFD_GOOGLE_KEY = build_google_key_dfa()
AFD_HTTP = build_http_dfa()

RE_GOOGLE_KEY = re.compile(r"AIza[0-9A-Za-z_\-]{35}")
RE_HTTP = re.compile(r"http://[^\s\"']+")
RE_PAYMENT = re.compile(r"sk_live_[0-9A-Za-z]{10,}")
RE_IP = re.compile(r"\b(\d{1,3}\.){3}\d{1,3}(:\d+)?\b")
# Formatos inequívocos de credenciales (comparación con MobSF: buscar por NOMBRE de recurso, como
# "password", encuentra sobre todo textos de la interfaz: "Show password", "Password:")
RE_URL_CRED = re.compile(r"\b[a-z][a-z0-9+.\-]*://([^/\s:@\"']+):([^/\s@\"']+)@([^/\s\"']+)", re.I)
RE_AWS = re.compile(r"\b(AKIA|ASIA)[0-9A-Z]{16}\b")
# Solo con el CUERPO de la clave (≥ 40 caracteres base64): el encabezado suelto es una constante para
# dar formato PEM (WhatsApp tiene "-----BEGIN PRIVATE KEY-----\r\n" seguido de otro encabezado, sin clave).
RE_PRIVKEY = re.compile(r"-----BEGIN (RSA |EC |DSA |OPENSSH |ENCRYPTED )?PRIVATE KEY-----\s*[A-Za-z0-9+/]{40}")
RE_FIREBASE = re.compile(r"https://[a-z0-9-]+\.(firebaseio\.com|firebasedatabase\.app)", re.I)
# usuario:clave que son solo ejemplos o plantillas, no credenciales
PLACEHOLDER = re.compile(r"^(user(name)?|pass(word)?|login|name|x{3,}|\*+|%s|\$\{?\w*\}?|\{\w*\}|<\w*>|test|demo|example)$", re.I)

WELL_KNOWN_PUBLIC = {"8.8.8.8", "8.8.4.4", "1.1.1.1", "1.0.0.1", "9.9.9.9", "208.67.222.222", "208.67.220.220"}


def mask(value: str) -> str:
    """Primeros 7 caracteres + … + últimos 3. Nunca se muestra la clave completa."""
    if len(value) <= 12:
        return value[:4] + "…"
    return value[:7] + "…" + value[-3:]


def valid_public_ip(text: str) -> bool:
    host = text.split(":")[0]
    octs = host.split(".")
    if len(octs) != 4 or any(int(o) > 255 for o in octs) or any(len(o) > 1 and o[0] == "0" for o in octs):
        return False
    # Primer octeto < 10: en APKs reales son números de versión (2.25.11.10) u OIDs de certificados
    # X.509 (2.5.29.14, 1.3.6.1), no servidores (verificado con WhatsApp, AUDITORIA.md E3).
    if int(octs[0]) < 10:
        return False
    if host in WELL_KNOWN_PUBLIC or host in set(kb.secret_patterns().get("public_ips", [])):
        return False
    ip = ipaddress.ip_address(host)
    return not (ip.is_private or ip.is_loopback or ip.is_reserved or ip.is_multicast
                or ip.is_link_local or ip.is_unspecified or host.endswith(".255") or host.startswith("0."))


def _http_allowed(url: str, exclude: list[str]) -> bool:
    rest = url[len("http://"):]
    if "://" in rest:                       # http://hatch:// , http://meta-ai:// : esquemas propios, no web
        return False
    if "#" in rest:                         # http://www.xmlsecurity.org/NS/#configuration : identificador de vocabulario
        return False
    host_ = rest.split("/")[0].split(":")[0]
    if host_.endswith(".") or ".." in host_ or host_.startswith("."):   # http://www. : fragmento, no dirección
        return False
    if any(c in rest for c in r"*$^|()[]\\"):  # http://tiny.jio.com/.*$ : es una expresión regular, no una URL
        return False
    host = rest.split("/")[0].split(":")[0].lower()
    if not host or "." not in host and host != "localhost":
        return False
    if host in ("localhost",) or "%" in host or "{" in host or "$" in host:
        return False
    for e in exclude:
        if host == e or host.endswith("." + e) or rest.lower().startswith(e):
            return False
    return True


def find_secrets(strings: Iterable[tuple[str, str]], totals: dict | None = None,
                 url_ok: Callable[[str], bool] | None = None) -> list[dict]:
    """strings: pares (texto, ubicación). Devuelve hallazgos enmascarados y sin duplicados.

    Las URL e IP solo cuentan si la cadena ES exactamente una URL o una IP: dentro de un texto
    (mensajes de error, User-Agent, documentación) no son conexiones. `totals`, si se pasa, recibe
    cuántos hallazgos distintos hubo de cada tipo (se muestran como máximo `max_per_kind`).
    `url_ok(url)` decide si Android dejaría usar esa URL http:// (network_security_config)."""
    cfg = kb.secret_patterns()
    meta = {p["kind"]: p for p in cfg["patterns"]}
    exclude = cfg["http_exclude"]
    limit = cfg.get("max_per_kind", 3)
    found: dict[str, list[dict]] = {k: [] for k in meta}
    seen: set[str] = set()

    def add(kind, value, loc):
        if value in seen:
            return
        seen.add(value)
        if totals is not None:
            totals[kind] = totals.get(kind, 0) + 1
        if len(found[kind]) >= limit:
            return
        p = meta[kind]
        found[kind].append({"kind": kind, "title": p["title"], "masked": _masked(kind, value),
                            "desc": p["desc"], "location": loc, "severity": p.get("severity", "media")})

    for text, loc in strings:
        if not text or len(text) > 4000:
            continue
        if "AIza" in text:
            for _, v in AFD_GOOGLE_KEY.scan(text, "A"):
                add("google_api_key", v, loc)
        if text.startswith("http://") and not any(c.isspace() for c in text):
            for _, v in AFD_HTTP.scan(text, "h"):
                if v == text and _http_allowed(v, exclude):
                    if url_ok is None or url_ok(v):
                        add("cleartext_url", v, loc)
                    elif totals is not None and v not in seen:
                        seen.add(v)
                        totals["cleartext_url_blocked"] = totals.get("cleartext_url_blocked", 0) + 1
        if "sk_live_" in text:
            for m in RE_PAYMENT.finditer(text):
                add("payment_token", m.group(0), loc)
        if "@" in text and "://" in text:
            for m in RE_URL_CRED.finditer(text):
                user, pwd, host = m.group(1), m.group(2), m.group(3).lower()
                if PLACEHOLDER.match(user) and PLACEHOLDER.match(pwd) or "example" in host or "localhost" in host:
                    continue
                add("url_credentials", m.group(0), loc)
        if "AKIA" in text or "ASIA" in text:
            for m in RE_AWS.finditer(text):
                if not m.group(0).endswith("EXAMPLE"):       # AKIAIOSFODNN7EXAMPLE: la de la documentación de AWS
                    add("aws_access_key", m.group(0), loc)
        if "PRIVATE KEY-----" in text:
            for m in RE_PRIVKEY.finditer(text):
                add("private_key", m.group(0), loc)
        if "firebase" in text:
            for m in RE_FIREBASE.finditer(text):
                add("firebase_url", m.group(0), loc)
        if text.count(".") >= 3 and len(text) <= 64:
            for m in RE_IP.finditer(text):
                v = m.group(0)
                start = m.start()
                whole = (start == 0 and m.end() == len(text)) or text[max(0, start - 3):start] == "://"
                if whole and valid_public_ip(v):
                    add("fixed_ip", v, loc)

    out = []
    for k in meta:
        out.extend(found[k])
    return out


def _masked(kind: str, value: str) -> str:
    if kind in ("cleartext_url", "fixed_ip", "firebase_url"):
        return _mask_url(value)
    if kind == "url_credentials":            # se muestra el servidor, nunca la contraseña
        m = RE_URL_CRED.match(value)
        return f"{m.group(0).split('://')[0]}://{m.group(1)[:2]}…:•••@{m.group(3)}" if m else mask(value)
    if kind == "private_key":
        return value[:value.index("KEY-----") + 8] + "…"      # solo el encabezado, nunca la clave
    return mask(value)


def _mask_url(url: str) -> str:
    """Las URL http:// no son secretas: se muestran recortadas, sin parámetros."""
    base = url.split("?")[0]
    return base if len(base) <= 60 else base[:57] + "…"
