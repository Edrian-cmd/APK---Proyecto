"""Galaxia (SPEC 5.11): clústeres y posiciones x, y de un conjunto de apps.

1. Fichas F(a) = P(a) ∪ rastreadores(a).
2. Clústeres: clases de equivalencia del cierre transitivo (Warshall) de S_θ.
3. Posiciones: layout por fuerzas (Fruchterman-Reingold, networkx.spring_layout) en dos niveles:
   a) grafo de categorías, con peso = similitud media (Jaccard) entre sus apps: las categorías
      parecidas quedan cerca;
   b) dentro de cada categoría, grafo de los k vecinos más parecidos con peso = J: las apps
      parecidas quedan juntas. Cada grupo se coloca alrededor del punto de su categoría.
   Un solo FR sobre ~800 apps llena el cuadrado de manera uniforme (la repulsión global domina)
   y los grupos dejan de leerse; por eso se hace en dos niveles.
   networkx se usa SOLO para este layout visual.

Lo usan build_galaxy.py (dataset de demostración, offline) y "Mi base" (se recalcula cada vez
que se agrega, quita o recategoriza una app).
"""
from __future__ import annotations

import math
import random
import statistics

from . import knowledge as kb
from .sets import jaccard
from .similarity import clusters, features

# punto de partida de cada categoría (el mismo mapa mental del prototipo)
ANCHORS = {"linternas": (-.62, -.46), "juegos": (-.12, -.72), "redes": (.04, -.08), "mensajeria": (.33, -.36),
           "banca": (.66, .12), "prestamos": (.56, .54), "salud": (-.56, .36), "mapas": (-.22, .64),
           "fotos": (-.48, -.04), "citas": (.18, .4), "compras": (.6, -.66)}


def hierarchical_layout(apps: list[dict], feats: list[set], k: int = 10) -> dict[int, tuple[float, float]]:
    import networkx as nx

    cats = sorted({a["cat"] for a in apps})
    members = {c: [i for i, a in enumerate(apps) if a["cat"] == c] for c in cats}
    rnd = random.Random(42)

    # a) nivel de categorías
    C = nx.Graph()
    C.add_nodes_from(cats)
    for x in range(len(cats)):
        for y in range(x + 1, len(cats)):
            A, B = members[cats[x]], members[cats[y]]
            sample = [(rnd.choice(A), rnd.choice(B)) for _ in range(min(300, len(A) * len(B)))]
            w = sum(jaccard(feats[i], feats[j]) for i, j in sample) / len(sample)
            C.add_edge(cats[x], cats[y], weight=w ** 2 + 1e-4)
    init = {c: ANCHORS.get(c, (rnd.uniform(-.8, .8), rnd.uniform(-.8, .8))) for c in cats}
    if len(cats) > 1:
        cpos = nx.spring_layout(C, pos=init, weight="weight", iterations=30, seed=42, k=0.9)
        xs = [p[0] for p in cpos.values()]
        ys = [p[1] for p in cpos.values()]
        sx = (max(xs) - min(xs)) / 2 or 1
        sy = (max(ys) - min(ys)) / 2 or 1
        # separa los centros para que los grupos no se encimen; con pocas categorías quedan más juntas
        # (si no, dos categorías terminan en esquinas opuestas del lienzo)
        spread = .15 + .67 * min(1.0, (len(cats) - 1) / 10)   # 2 categorías: .22 · 11 categorías: .82
        cpos = {c: ((p[0] - (max(xs) + min(xs)) / 2) / sx * spread, (p[1] - (max(ys) + min(ys)) / 2) / sy * spread)
                for c, p in cpos.items()}
    else:
        cpos = {c: (0.0, 0.0) for c in cats}

    # b) dentro de cada categoría
    pos = {}
    for c in cats:
        idx = members[c]
        if len(idx) == 1:
            pos[idx[0]] = cpos[c]
            continue
        G = nx.Graph()
        G.add_nodes_from(idx)
        for i in idx:
            sims = sorted(((jaccard(feats[i], feats[j]), j) for j in idx if j != i), reverse=True)[:k]
            for s, j in sims:
                if s > 0 and (not G.has_edge(i, j) or G[i][j]["weight"] < s):
                    G.add_edge(i, j, weight=s)
        local = nx.spring_layout(G, weight="weight", iterations=100, seed=42, k=1.2 / math.sqrt(len(idx)))
        lx = [p[0] for p in local.values()]
        ly = [p[1] for p in local.values()]
        mx, my = statistics.mean(lx), statistics.mean(ly)
        rad = max(max(abs(v - mx) for v in lx), max(abs(v - my) for v in ly)) or 1
        R = min(0.075 + 0.0004 * len(idx), 0.04 + 0.012 * len(idx))  # grupos pequeños, más compactos
        for i in idx:
            pos[i] = (cpos[c][0] + (local[i][0] - mx) / rad * R, cpos[c][1] + (local[i][1] - my) / rad * R)
    return pos


def compute_galaxy(apps: list[dict], theta: float | None = None, k: int = 10) -> dict:
    theta = kb.config()["theta"] if theta is None else theta
    if not apps:
        return {"theta": theta, "n_clusters": 0, "points": [], "labels": []}
    feats = [features(a["perms"], [t["name"] for t in a["trackers"]]) for a in apps]

    classes, _ = clusters(feats, theta)
    cluster_of = {}
    for ci, cls in enumerate(sorted(classes, key=len, reverse=True)):
        for i in cls:
            cluster_of[i] = ci

    pos = hierarchical_layout(apps, feats, k)
    xs = [p[0] for p in pos.values()]
    ys = [p[1] for p in pos.values()]
    cx, cy = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2
    half = max(max(xs) - min(xs), max(ys) - min(ys)) / 2
    # con pocas apps no se estira el dibujo a todo el lienzo: se mantiene la escala natural
    half = max(half, 0.9)
    points = []
    for i, a in enumerate(apps):
        x, y = (pos[i][0] - cx) / half, (pos[i][1] - cy) / half
        points.append({"id": a["id"], "x": round(x, 4), "y": round(y, 4), "cat": a["cat"], "cluster": cluster_of[i]})

    # etiqueta de cada categoría: sobre el punto más alto del núcleo del grupo
    labels = []
    for c in kb.categories():
        pts = [p for p in points if p["cat"] == c["id"]]
        if not pts:
            continue
        mx = statistics.median(p["x"] for p in pts)
        my = statistics.median(p["y"] for p in pts)
        pts.sort(key=lambda p: (p["x"] - mx) ** 2 + (p["y"] - my) ** 2)
        core = pts[: max(3, int(len(pts) * .8))]
        labels.append({"cat": c["id"], "x": round(statistics.mean(p["x"] for p in core), 4),
                       "y": round(min(p["y"] for p in core), 4)})
    return {"theta": theta, "n_clusters": len(classes), "points": points, "labels": labels}
