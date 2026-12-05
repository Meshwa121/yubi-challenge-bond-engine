"""Analytic duration / convexity / DV01 (price sensitivity to yield = 'price elasticity' to rates)."""
from __future__ import annotations
import math
from .pricing import CashflowSet, dirty_price


def risk_metrics(cf: CashflowSet, y: float) -> dict:
    f = cf.frequency
    v = 1.0 / (1.0 + y / f)
    P = dirty_price(cf, y)
    d1 = -math.fsum(a * e * v ** (e + 1) for a, e in zip(cf.amounts, cf.exponents)) / f   # dP/dy
    d2 = math.fsum(a * e * (e + 1) * v ** (e + 2) for a, e in zip(cf.amounts, cf.exponents)) / f ** 2
    mod = -d1 / P
    return {
        "dirty_price": P,
        "modified_duration": mod,
        "macaulay_duration": mod * (1 + y / f),
        "convexity": d2 / P,
        "dv01": -d1 * 1e-4,                 # price change per +1bp (per 100 face)
        "yield_elasticity_of_price": d1 * y / P,   # dlnP/dlny
    }
