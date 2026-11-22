"""Puntaje de riesgo (SPEC 5.8). La fórmula no se muestra al usuario.

    puntaje = min(100, 15·|excesivos| + 8·|rastreadores| + 10·|datos expuestos| + 10·|fugas| + 8·|config. insegura|)
"""
from __future__ import annotations

from . import knowledge as kb


def risk_score(n_exc: int, n_trk: int, n_sec: int, n_leaks: int, n_cfg: int, weights: dict | None = None) -> int:
    w = weights or kb.config()["score_weights"]
    total = (w["excessive"] * n_exc + w["trackers"] * n_trk + w["secrets"] * n_sec
             + w["leaks"] * n_leaks + w["config"] * n_cfg)
    return min(100, total)


def risk_level(value: int) -> dict:
    for lv in kb.config()["score_levels"]:
        if value >= lv["min"]:
            return {"value": value, "level": lv["level"], "label": lv["label"], "color": lv["color"]}
    raise ValueError(value)
