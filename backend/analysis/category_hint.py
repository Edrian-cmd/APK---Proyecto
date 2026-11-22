"""Sugerencia de categoría de una app nueva.

Solo con permisos y rastreadores (k-vecinos por Jaccard) una app limpia se confunde: Briar
(mensajería) pide ubicación, cámara, Wi-Fi y Bluetooth, y se parece más a una linterna simulada que
a una app de mensajería. Por eso se combinan dos evidencias:

1. NOMBRES (teoría de conjuntos): se toman las palabras del nombre de paquete, del nombre de la app y
   de las pantallas/servicios propios declarados en el Manifest (ConversationActivity → conversation),
   y se intersecan con un conjunto de palabras clave por categoría:
        puntaje(cat) = 3·|W_nombre ∩ K(cat)| + |W_componentes ∩ K(cat)| (+3 si android:appCategory coincide)
   Si una categoría gana con puntaje ≥ 2 y sin empate, se sugiere esa.
2. Si los nombres no dicen nada, k-vecinos (k = 7) por Jaccard sobre permisos ∪ rastreadores.

Es solo una sugerencia: la categoría se puede elegir al subir y corregir después.
"""
from __future__ import annotations

import re

from . import knowledge as kb
from .similarity import features, suggest_category

KEYWORDS: dict[str, set[str]] = {
    "linternas": {"flashlight", "torch", "linterna", "lamp", "calculator", "calculadora", "clock", "alarm", "battery",
                  "cleaner", "compass", "qr", "barcode", "scanner", "converter", "notes", "notepad", "launcher",
                  "keyboard", "utility", "utilities", "brightness", "timer", "stopwatch", "recorder", "weather"},
    "juegos": {"game", "games", "juego", "juegos", "puzzle", "bubble", "candy", "arcade", "chess", "sudoku", "tetris",
               "solitaire", "unity3d", "cocos2dx", "libgdx", "gdx", "mindustry", "minesweeper", "racing", "blocks"},
    "redes": {"social", "mastodon", "tusky", "fediverse", "pleroma", "timeline", "toot", "feed", "followers", "tweet",
              "twitter", "reddit", "instagram", "facebook", "tiktok", "lemmy", "pixelfed", "newsfeed", "hashtag"},
    "mensajeria": {"chat", "messenger", "messaging", "message", "messages", "conversation", "conversations", "xmpp",
                   "matrix", "sms", "mms", "briar", "signal", "telegram", "whatsapp", "jabber", "element", "inbox",
                   "mensajeria", "mensajes"},
    "banca": {"bank", "banking", "banco", "wallet", "billetera", "transfer", "transferencia", "payment", "payments",
              "yape", "plin", "bcp", "interbank", "bbva", "scotiabank", "finance", "fintech"},
    "prestamos": {"loan", "loans", "prestamo", "prestamos", "credit", "credito", "lend", "lending", "cash", "dinero",
                  "plata", "presta"},
    "salud": {"health", "fit", "fitness", "workout", "steps", "pedometer", "running", "heart", "pulse", "period",
              "cycle", "sleep", "diet", "calorie", "calories", "opentracks", "sport", "sports", "exercise",
              "medical", "salud", "meditation", "yoga"},
    "mapas": {"map", "maps", "osm", "osmand", "navigation", "navigator", "route", "routes", "transit", "bus", "taxi",
              "ride", "metro", "organicmaps", "gps", "transporte", "mapas"},
    "fotos": {"camera", "photo", "photos", "gallery", "image", "images", "picture", "pictures", "editor", "filter",
              "filters", "collage", "selfie", "opencamera", "album", "crop", "fotos"},
    "citas": {"dating", "tinder", "bumble", "swipe", "citas", "hinge", "badoo", "matchmaking"},
    "compras": {"shop", "shopping", "store", "cart", "checkout", "market", "marketplace", "coupon", "coupons", "deals",
                "ecommerce", "delivery", "tienda", "compras", "mercado"},
}
# android:appCategory (enumeración del Manifest) → categoría del proyecto
APP_CATEGORY = {"0": "juegos", "game": "juegos", "3": "fotos", "image": "fotos", "4": "redes", "social": "redes",
                "6": "mapas", "maps": "mapas"}
GENERIC = {"com", "org", "net", "io", "de", "eu", "app", "apps", "android", "www", "activity", "service", "receiver",
           "provider", "main", "ui", "the", "pro", "free", "lite", "plus", "simplemobiletools"}


def words(text: str) -> set[str]:
    """'org.briarproject.ConversationActivity' → {org, briarproject, conversation, activity, …}."""
    out = set()
    for part in re.split(r"[^A-Za-z0-9]+", text or ""):
        if not part:
            continue
        out.add(part.lower())
        for w in re.findall(r"[A-Z]?[a-z]+|[A-Z]+(?![a-z])|\d+", part):
            out.add(w.lower())
    return {w for w in out if len(w) > 1 and w not in GENERIC}


def own_components(facts: dict) -> list[str]:
    """Solo las pantallas/servicios de la propia app (las de librerías, como Firebase, meten ruido)."""
    pkg = facts.get("package") or ""
    root = ".".join(pkg.split(".")[:2])
    return [c for c in facts.get("components", []) if c.startswith(".") or (root and c.startswith(root))]


def keyword_scores(facts: dict) -> dict[str, int]:
    W_name = words(facts.get("package", "")) | words(facts.get("name", ""))
    W_comp = set()
    for c in own_components(facts):
        W_comp |= words(c.rsplit(".", 1)[-1])
    scores = {}
    for cat, K in KEYWORDS.items():
        s = 3 * len(W_name & K) + len(W_comp & K)
        if APP_CATEGORY.get(str(facts.get("app_category", "")).lower()) == cat:
            s += 3
        if cat == "juegos" and facts.get("is_game"):
            s += 3
        if s:
            scores[cat] = s
    return scores


def suggest(facts: dict, apps: list[dict], k: int | None = None) -> tuple[str, str]:
    """Devuelve (categoría, motivo): 'nombres' o 'vecinos'."""
    scores = keyword_scores(facts)
    if scores:
        ranked = sorted(scores.items(), key=lambda kv: -kv[1])
        if ranked[0][1] >= 2 and (len(ranked) == 1 or ranked[0][1] > ranked[1][1]):
            return ranked[0][0], "nombres"
    F = features(facts["perms"], [t["name"] for t in facts["trackers"]])
    cat = suggest_category(F, apps, k or kb.config()["knn_category_k"], exclude_id=facts["id"])
    return cat or kb.categories()[0]["id"], "vecinos"
