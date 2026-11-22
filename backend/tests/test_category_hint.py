from backend.analysis.category_hint import keyword_scores, suggest, words
from backend.main import _add_to_mine, bases


def facts(pkg, name, perms=(), comps=(), **kw):
    return {"id": "h-" + pkg, "package": pkg, "name": name, "perms": list(perms), "trackers": [], "secrets": [],
            "leaks": [], "config": [], "latent": [], "raw_permissions": [], "components": list(comps), **kw}


def test_palabras():
    assert {"conversation", "activity"} - {"activity"} <= words("org.x.ConversationActivity")
    assert "briar" in words("org.briarproject.briar.android")
    assert "com" not in words("com.keylesspalace.tusky")


def test_briar_es_mensajeria_aunque_sus_permisos_parezcan_de_linterna():
    f = facts("org.briarproject.briar.android", "Briar", ["LOC", "CAMERA", "WIFI", "BT"])
    assert suggest(f, bases.demo.apps) == ("mensajeria", "nombres")


def test_tusky_es_red_social():
    assert suggest(facts("com.keylesspalace.tusky", "Tusky", ["MEDIA"]), bases.demo.apps)[0] == "redes"


def test_componentes_propios_cuentan_y_los_de_librerias_no():
    f = facts("com.ejemplo.xyz", "Xyz", comps=[".ConversationActivity", "com.ejemplo.xyz.ChatService",
                                                "com.google.android.gms.maps.MapActivity"])
    s = keyword_scores(f)
    assert s.get("mensajeria", 0) >= 2 and "mapas" not in s


def test_app_category_del_manifest():
    assert suggest(facts("com.ejemplo.abc", "Abc", app_category="4"), [])[0] == "redes"
    assert suggest(facts("com.ejemplo.abc", "Abc", is_game=True), [])[0] == "juegos"


def test_sin_pistas_se_usan_los_vecinos():
    cat, why = suggest(facts("com.ejemplo.qwe", "Qwe", ["CAMERA"]), bases.demo.apps)
    assert why == "vecinos" and cat in {c["id"] for c in __import__("backend.analysis.knowledge", fromlist=["x"]).categories()}


def test_la_categoria_elegida_al_subir_gana():
    f = facts("org.briarproject.briar.android", "Briar", ["LOC"])
    f["id"] = "hint-briar"
    _add_to_mine(f, "fotos")
    assert bases.mine.by_id["hint-briar"]["cat"] == "fotos" and not bases.mine.by_id["hint-briar"]["cat_suggested"]
    _add_to_mine(f, "mensajeria")                       # volver a subirla con otra categoría la corrige
    assert bases.mine.by_id["hint-briar"]["cat"] == "mensajeria"
    bases.mine.remove("hint-briar")
    _add_to_mine(f, None)                               # sin elegir: sugerida por nombres
    assert bases.mine.by_id["hint-briar"]["cat"] == "mensajeria" and bases.mine.by_id["hint-briar"]["cat_suggested"]
    bases.mine.remove("hint-briar")
