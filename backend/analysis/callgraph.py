"""TEORÍA DE GRAFOS + RELACIONES — posibles fugas de datos (SPEC 5.6).

Grafo de llamadas dirigido G = (V, E): V = métodos, (A, B) ∈ E si A llama a B.

    Fuentes   = APIs que leen un dato sensible (ubicación, contactos, SMS…)
    Sumideros = APIs de red y cualquier método de un rastreador

1) Reducción a nivel de clase + Warshall (cierre transitivo de "llama a"):
   se construye el grafo de clases alcanzable desde las clases que leen datos y,
   si es pequeño (≤ max_warshall_nodes), se calcula su cierre con Warshall.
   Sirve de filtro: si la clase de inicio no alcanza ninguna clase sumidero en el
   cierre, no puede haber camino a nivel de método y no se hace el BFS.
2) BFS a nivel de método desde el método que lee el dato (y sus llamadores
   directos, hasta `caller_levels` niveles) hasta el primer sumidero. Se guarda el
   camino con un diccionario de padres.

Es una posibilidad, no una prueba: la reflexión y el código nativo no aparecen.
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field

from .relations import has, to_bitrows, warshall


@dataclass
class CallGraph:
    names: list[str] = field(default_factory=list)          # nombre legible de cada método (id = índice)
    classes: list[str] = field(default_factory=list)        # clase (formato Java) de cada método
    adj: dict[int, set[int]] = field(default_factory=dict)  # A -> {B : A llama a B}
    source_calls: dict[int, list[tuple[str, str]]] = field(default_factory=dict)  # método -> [(permiso, API leída)]
    sinks: dict[int, str] = field(default_factory=dict)     # método sumidero -> "internet" o nombre del rastreador

    def add_method(self, name: str, cls: str) -> int:
        self.names.append(name)
        self.classes.append(cls)
        return len(self.names) - 1

    def add_edge(self, a: int, b: int) -> None:
        self.adj.setdefault(a, set()).add(b)

    def reverse(self) -> dict[int, set[int]]:
        r: dict[int, set[int]] = {}
        for a, bs in self.adj.items():
            for b in bs:
                r.setdefault(b, set()).add(a)
        return r


def bfs_path(adj: dict[int, set[int]], start: int, targets: dict[int, str], max_depth: int = 12) -> list[int] | None:
    """Camino más corto (en número de llamadas) desde start hasta algún vértice de targets."""
    if start in targets:
        return [start]
    parent = {start: None}
    depth = {start: 0}
    q = deque([start])
    while q:
        v = q.popleft()
        if depth[v] >= max_depth:
            continue
        for w in sorted(adj.get(v, ())):
            if w in parent:
                continue
            parent[w] = v
            depth[w] = depth[v] + 1
            if w in targets:
                path = [w]
                while parent[path[-1]] is not None:
                    path.append(parent[path[-1]])
                return path[::-1]
            q.append(w)
    return None


def class_graph(g: CallGraph) -> tuple[list[str], dict[str, int], set[tuple[int, int]]]:
    """Grafo reducido: un vértice por clase; (C, D) si algún método de C llama a uno de D."""
    idx: dict[str, int] = {}
    order: list[str] = []
    for c in g.classes:
        if c not in idx:
            idx[c] = len(order)
            order.append(c)
    edges = set()
    for a, bs in g.adj.items():
        ca = idx[g.classes[a]]
        for b in bs:
            cb = idx[g.classes[b]]
            edges.add((ca, cb))
    return order, idx, edges


def class_closure_filter(g: CallGraph, start_methods: set[int], max_nodes: int) -> set[str] | None:
    """Clases de inicio que, según el cierre transitivo (Warshall), alcanzan alguna clase sumidero.

    Devuelve None si el subgrafo es demasiado grande para Warshall (entonces no se filtra).
    """
    order, idx, edges = class_graph(g)
    cadj: dict[int, set[int]] = {}
    for a, b in edges:
        cadj.setdefault(a, set()).add(b)
    starts = {idx[g.classes[m]] for m in start_methods}
    # subgrafo alcanzable desde las clases de inicio (BFS)
    sub, q = set(starts), deque(starts)
    while q:
        v = q.popleft()
        for w in cadj.get(v, ()):
            if w not in sub:
                sub.add(w)
                q.append(w)
    if len(sub) > max_nodes:
        return None
    local = {c: i for i, c in enumerate(sorted(sub))}
    rows = to_bitrows(len(local), ((local[a], local[b]) for a, b in edges if a in local and b in local))
    closure = warshall(rows)
    sink_classes = {local[idx[g.classes[s]]] for s in g.sinks if idx[g.classes[s]] in local}
    ok = set()
    for c in starts:
        i = local[c]
        if i in sink_classes or any(has(closure, i, s) for s in sink_classes):
            ok.add(order[c])
    return ok


def simple_path(chain: list[int], path: list[int]) -> list[int]:
    """Une la cadena hacia los llamadores (fuente → … → inicio) con el camino BFS (inicio → … → sumidero)
    sin repetir vértices: si el BFS vuelve a pasar por un método de la cadena, se toma el atajo.
    (Corrige caminos como A5q → onCreate → A5q que aparecían en WhatsApp, AUDITORIA.md E4.)"""
    full = list(chain) + list(path[1:])
    changed = True
    while changed:
        changed = False
        seen: dict[int, int] = {}
        for i, v in enumerate(full):
            if v in seen:
                full = full[:seen[v]] + full[i:]
                changed = True
                break
            seen[v] = i
    return full


def coverage(g: CallGraph) -> dict:
    """Cuánto pudo ver el análisis: llamadas a fuentes de datos y a sumideros reconocidos."""
    net = sum(1 for v in g.sinks.values() if v == "internet")
    return {"source_methods": len(g.source_calls), "network_sinks": net,
            "tracker_sinks": len(g.sinks) - net, "methods": len(g.names)}


def find_leaks(g: CallGraph, max_depth: int = 12, caller_levels: int = 2, max_warshall_nodes: int = 600,
               display: dict[str, str] | None = None, data_labels: dict[str, str] | None = None) -> list[dict]:
    rev = g.reverse()
    # métodos de inicio: los que leen el dato y sus llamadores (hasta caller_levels niveles)
    starts: dict[int, tuple[int, list[int]]] = {}  # método inicio -> (método que lee, cadena hacia arriba)
    for s in g.source_calls:
        starts.setdefault(s, (s, [s]))
        frontier = [(s, [s])]
        for _ in range(caller_levels):
            nxt = []
            for v, chain in frontier:
                for c in sorted(rev.get(v, ())):
                    if c not in starts:
                        starts[c] = (s, chain + [c])
                        nxt.append((c, chain + [c]))
            frontier = nxt
    allowed = class_closure_filter(g, set(starts), max_warshall_nodes)

    leaks: dict[tuple[str, str], dict] = {}
    # primero el propio método que lee el dato, luego sus llamadores (caminos más directos primero)
    for start, (src, chain) in sorted(starts.items(), key=lambda kv: (len(kv[1][1]), kv[0])):
        if allowed is not None and g.classes[start] not in allowed:
            continue
        path = bfs_path(g.adj, start, g.sinks, max_depth)
        if not path:
            continue
        sink_label = g.sinks[path[-1]]
        for perm, api in g.source_calls[src]:
            key = (perm, sink_label)
            if key in leaks:
                continue
            full = simple_path(chain, path)
            names = [api] + [g.names[m] for m in full]
            leaks[key] = {
                "data": perm,
                "data_label": (data_labels or {}).get(perm, perm),
                "sink": sink_label,
                "source_api": (display or {}).get(perm, api),
                "path": names,
            }
    return list(leaks.values())
