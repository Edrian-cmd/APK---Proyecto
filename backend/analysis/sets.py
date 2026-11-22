"""TEORÍA DE CONJUNTOS — operaciones implementadas a mano.

Se escriben con bucles explícitos (y no con los operadores &, |, - de Python)
para que cada operación corresponda a su definición formal:

    A ∪ B = { x : x ∈ A  o  x ∈ B }
    A ∩ B = { x : x ∈ A  y  x ∈ B }
    A \\ B = { x : x ∈ A  y  x ∉ B }
    J(A,B) = |A ∩ B| / |A ∪ B|      (Jaccard; por convención J(∅,∅) = 1)
"""
from __future__ import annotations

from typing import Iterable


def union(a: Iterable, b: Iterable) -> set:
    out = set()
    for x in a:
        out.add(x)
    for x in b:
        out.add(x)
    return out


def intersection(a: Iterable, b: Iterable) -> set:
    b = set(b)
    out = set()
    for x in a:
        if x in b:
            out.add(x)
    return out


def difference(a: Iterable, b: Iterable) -> set:
    b = set(b)
    out = set()
    for x in a:
        if x not in b:
            out.add(x)
    return out


def jaccard(a: Iterable, b: Iterable) -> float:
    a, b = set(a), set(b)
    inter = len(intersection(a, b))
    uni = len(a) + len(b) - inter  # |A ∪ B| = |A| + |B| − |A ∩ B|
    if uni == 0:
        return 1.0
    return inter / uni


def ordered(s: Iterable, order: Iterable) -> list:
    """Devuelve los elementos de s en el orden dado (para mostrar listas estables)."""
    s = set(s)
    seen = [x for x in order if x in s]
    rest = sorted(x for x in s if x not in set(seen))
    return seen + rest
