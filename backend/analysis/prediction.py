"""PROBABILIDAD DISCRETA — próximas actualizaciones (SPEC 5.10).

Con frecuencias del dataset (stats.json):

    P(q | cat)        = |apps de cat que piden q| / |apps de cat|
    P(r | cat, q₁)    = |apps de cat con q₁ y r| / |apps de cat con q₁|
                      = P(q₁ ∩ r | cat) / P(q₁ | cat)        (definición de probabilidad condicional)

    q₁ = argmax_{q ∉ P} P(q | cat)                 si P ≥ 0.20
    q₂ = argmax_{r ∉ P ∪ {q₁}} P(r | cat, q₁)      si P ≥ 0.25 y hay ≥ 10 apps con q₁ (soporte mínimo)

Permisos latentes (código presente para una API cuyo permiso no se declara): solo DESEMPATAN entre
los candidatos que ya superan el umbral estadístico. Un latente con probabilidad baja o nula NO se
predice: que exista código no indica que la app vaya a pedir el permiso (auditoría, E2).
"""
from __future__ import annotations

from typing import Iterable

from . import knowledge as kb


def p_given_cat(stats_cat: dict, q: str) -> float:
    n = stats_cat.get("n", 0)
    return stats_cat.get("count", {}).get(q, 0) / n if n else 0.0


def p_given_cat_and(stats_cat: dict, r: str, q1: str) -> tuple[float, int]:
    """Devuelve (P(r | cat, q₁), soporte = |apps con q₁|)."""
    support = stats_cat.get("count", {}).get(q1, 0)
    if not support:
        return 0.0, 0
    both = stats_cat.get("pair", {}).get(q1, {}).get(r, 0)
    return both / support, support


def predict(P: Iterable[str], stats_cat: dict, latent: Iterable[str] = (), params: dict | None = None,
            universe: Iterable[str] | None = None) -> list[dict]:
    prm = params or kb.config()["prediction"]
    P = set(P)
    universe = list(universe) if universe is not None else list(kb.perm_ids())
    free = [q for q in universe if q not in P]

    q1 = None
    latent = set(latent)
    cands = [(p_given_cat(stats_cat, q), q) for q in free]
    cands = [(p, q) for p, q in cands if p > 0 and p >= prm["q1_min_prob"]]
    if cands:
        # argmax de P(q | cat); entre los candidatos, los que además tienen código presente van primero
        p, q = max(cands, key=lambda t: (t[1] in latent, t[0], -universe.index(t[1])))
        q1 = {"perm": q, "step": 1, "prob": round(p, 4), "latent": q in latent}
    if not q1:
        return []

    out = [q1]
    best, best_p, support = None, -1.0, 0
    for r in free:
        if r == q1["perm"]:
            continue
        p, support = p_given_cat_and(stats_cat, r, q1["perm"])
        if p > best_p:
            best, best_p = r, p
    if best is not None and support >= prm["q2_min_support"] and best_p >= prm["q2_min_prob"]:
        # P(q₁ ∧ q₂ | cat) = P(q₁ | cat) · P(q₂ | cat, q₁): la actualización 2 depende de que ocurra la 1
        out.append({"perm": best, "step": 2, "prob": round(best_p, 4), "given": q1["perm"], "support": support,
                    "joint": round(q1["prob"] * best_p, 4)})
    return out


def build_stats(apps: list[dict], perm_universe: Iterable[str] | None = None) -> dict:
    """stats[cat] = {n, count[q], pair[q][r], freq[q]} a partir de apps [{cat, perms}]."""
    universe = list(perm_universe) if perm_universe is not None else list(kb.perm_ids())
    stats: dict[str, dict] = {}
    for a in apps:
        s = stats.setdefault(a["cat"], {"n": 0, "count": {q: 0 for q in universe}, "pair": {q: {} for q in universe}})
        s["n"] += 1
        ps = [p for p in a["perms"] if p in s["count"]]
        for q in ps:
            s["count"][q] += 1
            for r in ps:
                if r != q:
                    s["pair"][q][r] = s["pair"][q].get(r, 0) + 1
    for s in stats.values():
        s["freq"] = {q: (c / s["n"] if s["n"] else 0.0) for q, c in s["count"].items()}
    return stats
