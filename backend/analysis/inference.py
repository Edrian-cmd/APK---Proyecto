"""LÓGICA PROPOSICIONAL — encadenamiento hacia adelante (SPEC 5.9).

Cada regla es una implicación   premisa₁ op premisa₂ op …  →  conclusión,
con op = ∨ (or) o ∧ (and). Partiendo de los hechos K = P (permisos confirmados)
se aplica modus ponens repetidamente hasta el punto fijo:

    K ← P
    repetir
        para cada regla r con consecuente ∉ K:
            si (op = ∨ y alguna premisa ∈ K) o (op = ∧ y todas las premisas ∈ K):
                K ← K ∪ {consecuente};  justificación[consecuente] ← premisas usadas
    hasta que K no cambie

Termina siempre: K solo crece y está acotado por el número de nodos.
El resultado es el cierre de P bajo las reglas.
"""
from __future__ import annotations

from typing import Iterable

from . import knowledge as kb


def forward_chain(facts: Iterable[str], rules: list[dict] | None = None) -> tuple[list[str], dict[str, list[str]]]:
    """Devuelve (K en orden de deducción, justificación)."""
    rules = kb.rules() if rules is None else rules
    K: list[str] = []
    inK: set[str] = set()
    for f in facts:
        if f not in inK:
            K.append(f)
            inK.add(f)
    just: dict[str, list[str]] = {}
    changed = True
    while changed:
        changed = False
        for r in rules:
            c = r["id"]
            if c in inK:
                continue
            present = [p for p in r["from"] if p in inK]
            fires = len(present) == len(r["from"]) if r["op"] == "and" else len(present) > 0
            if fires:
                K.append(c)
                inK.add(c)
                just[c] = present
                changed = True
    return K, just


def closure(facts: Iterable[str], rules: list[dict] | None = None) -> set[str]:
    return set(forward_chain(facts, rules)[0])


def deduction_chain(node: str, just: dict[str, list[str]], prefer: set[str] | None = None) -> list[str]:
    """Camino en el grafo de deducción desde un permiso hasta `node`.

    Se recorre la justificación hacia atrás; si hay varias premisas, se prefiere una
    de `prefer` (las confirmadas) antes que las predichas.
    """
    prefer = prefer or set()
    out = [node]
    cur = node
    guard = 0
    while cur in just and guard < 10:
        prem = just[cur]
        if not prem:
            break
        nxt = next((p for p in prem if p in prefer), prem[0])
        out.append(nxt)
        cur = nxt
        guard += 1
    return out[::-1]
