import random
import string

from backend.analysis.secrets_fsm import (AFD_GOOGLE_KEY, AFD_HTTP, RE_GOOGLE_KEY, RE_HTTP, find_secrets, mask,
                                          valid_public_ip)

KEY = string.ascii_letters + string.digits + "_-"


def key(n=35, rnd=random.Random(1)):
    return "AIza" + "".join(rnd.choice(KEY) for _ in range(n))


def test_afd_acepta_clave_valida():
    assert AFD_GOOGLE_KEY.accepts(key())


def test_afd_rechaza():
    assert not AFD_GOOGLE_KEY.accepts(key(34))            # 34 caracteres
    assert not AFD_GOOGLE_KEY.accepts(key(36))            # 36 caracteres (la expresión es exacta)
    k = key()
    assert not AFD_GOOGLE_KEY.accepts(k[:10] + "!" + k[11:])  # carácter inválido
    assert not AFD_GOOGLE_KEY.accepts("AIzb" + k[4:])     # prefijo AIzb
    assert not AFD_GOOGLE_KEY.accepts("")


def test_afd_igual_que_regex_en_1000_cadenas():
    rnd = random.Random(2026)
    alphabet = KEY + "!. "
    for _ in range(1000):
        kind = rnd.random()
        if kind < 0.4:
            s = "AIza" + "".join(rnd.choice(KEY) for _ in range(rnd.choice([33, 34, 35, 35, 35, 36])))
        elif kind < 0.7:
            s = "AIza" + "".join(rnd.choice(alphabet) for _ in range(35))
        else:
            s = "".join(rnd.choice("AIza" + alphabet) for _ in range(rnd.randint(0, 45)))
        assert AFD_GOOGLE_KEY.accepts(s) == bool(RE_GOOGLE_KEY.fullmatch(s)), s
        # búsqueda dentro de un texto: mismas coincidencias que re.finditer
        text = "x" + s + " y " + s
        assert [m for _, m in AFD_GOOGLE_KEY.scan(text, "A")] == RE_GOOGLE_KEY.findall(text)


def test_afd_http_igual_que_regex():
    rnd = random.Random(5)
    pieces = ["http://", "https://", "htp://", "a.com", "/x", " ", '"', "'", "q=1", "http:/"]
    for _ in range(1000):
        s = "".join(rnd.choice(pieces) for _ in range(rnd.randint(0, 6)))
        assert AFD_HTTP.accepts(s) == bool(RE_HTTP.fullmatch(s)), s
        assert [m for _, m in AFD_HTTP.scan(s, "h")] == RE_HTTP.findall(s), s


def test_enmascarado():
    k = "AIzaSyD" + "x" * 29 + "x9Q"
    assert mask(k) == "AIzaSyD…x9Q"


def test_ips():
    assert valid_public_ip("203.0.113.42:8080") is False   # TEST-NET: reservada para documentación
    assert valid_public_ip("54.23.211.9") is True
    assert valid_public_ip("192.168.1.10") is False
    assert valid_public_ip("10.0.0.1") is False
    assert valid_public_ip("1.2.3.4") is False              # parece versión
    assert valid_public_ip("300.1.1.1") is False


def test_find_secrets():
    k = key()
    found = find_secrets([
        (k, "classes.dex"),
        ("http://api.ejemplo-app.com/v1/user", "classes.dex"),
        ("http://schemas.android.com/apk/res/android", "classes.dex"),
        ("http://localhost:8080/x", "classes.dex"),
        ("sk_live_51Habcdefghijk", "classes.dex"),
        ("54.23.211.9", "classes.dex"),
        ("version 1.0.2.3", "classes.dex"),
    ])
    kinds = [f["kind"] for f in found]
    assert kinds == ["google_api_key", "cleartext_url", "payment_token", "fixed_ip"]
    assert all(k not in f["masked"] for f in found)   # nunca la clave completa
