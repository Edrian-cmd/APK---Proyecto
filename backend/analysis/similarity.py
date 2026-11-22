"""CONJUNTOS + RELACIONES + GRAFOS — comparación y galaxia (SPEC 5.11).

    F(a)  = P(a) ∪ {rastreadores de a}                     ficha de la app
    J(a,b)= |F(a) ∩ F(b)| / |F(a) ∪ F(b)|                  Jaccard
    S_θ   = { (a,b) : J(a,b) ≥ θ }                         reflexiva y simétrica, NO transitiva
    S_θ*  = cierre transitivo de S_θ (Warshall)            relación de equivalencia
    clústeres = clases de equivalencia de S_θ*  (= componentes conexas de G_θ)
"""
from __future__ import annotations

import hashlib
import random
from collections import Counter
from typing import Iterable

from .relations import equivalence_classes, to_bitrows, warshall
from .sets import jaccard


def features(perms: Iterable[str], trackers: Iterable[str]) -> set[str]:
    out = set()
    for p in perms:
        out.add(p)
    for t in trackers:
        out.add("trk:" + t)
    return out


def knn(target: set[str], apps: list[dict], k: int, exclude_id: str | None = None) -> list[tuple[dict, float]]:
    """Las k apps con mayor J. Empates: por id, para que el resultado sea estable."""
    scored = []
    for a in apps:
        if a["id"] == exclude_id:
            continue
        scored.append((a, jaccard(target, a["F"])))
    scored.sort(key=lambda x: (-x[1], x[0]["id"]))
    return scored[:k]


def suggest_category(target: set[str], apps: list[dict], k: int = 7, exclude_id: str | None = None) -> str | None:
    """Voto mayoritario de los k vecinos más cercanos; empate → mayor suma de similitudes."""
    nb = knn(target, apps, k, exclude_id)
    if not nb:
        return None
    votes = Counter(a["cat"] for a, _ in nb)
    weight: dict[str, float] = {}
    for a, s in nb:
        weight[a["cat"]] = weight.get(a["cat"], 0.0) + s
    return max(votes, key=lambda c: (votes[c], weight[c]))


def similarity_relation(feats: list[set[str]], theta: float) -> list[int]:
    """S_θ como filas de bits."""
    n = len(feats)
    pairs = []
    for i in range(n):
        for j in range(n):
            if i == j or jaccard(feats[i], feats[j]) >= theta:
                pairs.append((i, j))
    return to_bitrows(n, pairs)


def clusters(feats: list[set[str]], theta: float) -> tuple[list[list[int]], list[int]]:
    """Clases de equivalencia del cierre transitivo de S_θ. Devuelve (clases, cierre)."""
    S = similarity_relation(feats, theta)
    closure = warshall(S)
    return equivalence_classes(closure), closure


def place_new_app(neighbors: list[dict], seed: str) -> tuple[float, float]:
    """Promedio de las posiciones de los vecinos + un pequeño desplazamiento aleatorio (estable por hash)."""
    pts = [(a["x"], a["y"]) for a in neighbors if "x" in a]
    if not pts:
        return 0.0, 0.0
    mx = sum(p[0] for p in pts) / len(pts)
    my = sum(p[1] for p in pts) / len(pts)
    rnd = random.Random(int(hashlib.sha256(seed.encode()).hexdigest()[:8], 16))
    return mx + rnd.uniform(-0.02, 0.02), my + rnd.uniform(-0.02, 0.02)
