"""RELACIONES Y CIERRES — Warshall, propiedades y clases de equivalencia.

Una relación R sobre {0..n-1} se representa por su matriz de adyacencia.
Para que Warshall sea rápido, cada fila se guarda como un entero de n bits:
el bit j de fila[i] vale 1 si (i, j) ∈ R.

Algoritmo de Warshall (cierre transitivo R*):
    para k = 0..n-1:
        para i = 0..n-1:
            si (i, k) ∈ R:                 # i llega a k
                fila[i] ← fila[i] ∨ fila[k]  # entonces i llega a todo lo que k alcanza
Es exactamente W_k[i][j] = W_{k-1}[i][j] ∨ (W_{k-1}[i][k] ∧ W_{k-1}[k][j]),
solo que la ∨ sobre j se hace de una vez con la operación OR de bits.
Complejidad O(n³) operaciones de bit (O(n²) operaciones de fila).
"""
from __future__ import annotations

from collections import deque
from typing import Hashable, Iterable, Sequence


def to_bitrows(n: int, pairs: Iterable[tuple[int, int]]) -> list[int]:
    rows = [0] * n
    for i, j in pairs:
        rows[i] |= 1 << j
    return rows


def warshall(rows: Sequence[int]) -> list[int]:
    """Cierre transitivo de la relación dada por filas de bits. No modifica la entrada."""
    w = list(rows)
    n = len(w)
    for k in range(n):
        bit_k = 1 << k
        row_k = w[k]
        for i in range(n):
            if w[i] & bit_k:
                w[i] |= row_k
        # w[k] pudo cambiar si k ∈ fila k; se relee en la siguiente vuelta
    return w


def warshall_matrix(m: list[list[bool]]) -> list[list[bool]]:
    """Versión con la matriz booleana explícita y los tres bucles (para el informe y las pruebas)."""
    n = len(m)
    w = [row[:] for row in m]
    for k in range(n):
        for i in range(n):
            for j in range(n):
                w[i][j] = w[i][j] or (w[i][k] and w[k][j])
    return w


def has(rows: Sequence[int], i: int, j: int) -> bool:
    return bool(rows[i] >> j & 1)


def pairs_of(rows: Sequence[int]) -> set[tuple[int, int]]:
    out = set()
    for i, r in enumerate(rows):
        j = 0
        while r:
            if r & 1:
                out.add((i, j))
            r >>= 1
            j += 1
    return out


# ---------------- propiedades ----------------

def is_reflexive(rows: Sequence[int]) -> bool:
    return all(has(rows, i, i) for i in range(len(rows)))


def is_symmetric(rows: Sequence[int]) -> bool:
    return all(has(rows, j, i) for i, j in pairs_of(rows))


def is_transitive(rows: Sequence[int]) -> bool:
    # R es transitiva si para todo (i,k) ∈ R, fila[k] ⊆ fila[i]
    for i, r in enumerate(rows):
        for k in range(len(rows)):
            if r >> k & 1 and (rows[k] & ~r):
                return False
    return True


def is_equivalence(rows: Sequence[int]) -> bool:
    return is_reflexive(rows) and is_symmetric(rows) and is_transitive(rows)


def equivalence_classes(rows: Sequence[int]) -> list[list[int]]:
    """Clases [i] = { j : (i, j) ∈ R } de una relación de equivalencia."""
    seen = 0
    classes = []
    for i in range(len(rows)):
        if seen >> i & 1:
            continue
        cls = [j for j in range(len(rows)) if rows[i] >> j & 1]
        for j in cls:
            seen |= 1 << j
        classes.append(cls)
    return classes


# ---------------- BFS (para comparar con Warshall) ----------------

def bfs_reachable(adj: dict[Hashable, Iterable[Hashable]], start: Hashable) -> set:
    """Vértices alcanzables desde start con al menos una arista (start incluido solo si hay ciclo)."""
    seen = set()
    q = deque(adj.get(start, ()))
    while q:
        v = q.popleft()
        if v in seen:
            continue
        seen.add(v)
        for w in adj.get(v, ()):
            if w not in seen:
                q.append(w)
    return seen


def connected_components(n: int, edges: Iterable[tuple[int, int]]) -> list[list[int]]:
    adj: dict[int, list[int]] = {i: [] for i in range(n)}
    for a, b in edges:
        adj[a].append(b)
        adj[b].append(a)
    seen = [False] * n
    comps = []
    for s in range(n):
        if seen[s]:
            continue
        comp, q = [], deque([s])
        seen[s] = True
        while q:
            v = q.popleft()
            comp.append(v)
            for w in adj[v]:
                if not seen[w]:
                    seen[w] = True
                    q.append(w)
        comps.append(sorted(comp))
    return comps
