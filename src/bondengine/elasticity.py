"""Price elasticity of demand for a bond issue (isoelastic model, log-log OLS).

The problem statement is ambiguous about which elasticity is meant, so both are provided:
 * rate elasticity of price: see risk.risk_metrics()['yield_elasticity_of_price']
 * demand elasticity: Q = Q0 * (P/P0)^(-e), fit from order-book / auction (price, qty) pairs.
"""
from __future__ import annotations
import math


def fit_elasticity(prices, quantities) -> tuple[float, float]:
    """Returns (e, ln_Q0_at_P=1) with Q = A * P^(-e). e > 0 means demand falls as price rises."""
    if len(prices) != len(quantities) or len(prices) < 2:
        raise ValueError("need >=2 matching observations")
    if min(prices) <= 0 or min(quantities) <= 0:
        raise ValueError("prices and quantities must be positive")
    x = [math.log(p) for p in prices]
    y = [math.log(q) for q in quantities]
    mx, my = sum(x) / len(x), sum(y) / len(y)
    sxx = sum((a - mx) ** 2 for a in x)
    if sxx == 0:
        raise ValueError("prices must vary")
    slope = sum((a - mx) * (b - my) for a, b in zip(x, y)) / sxx
    return -slope, my - slope * mx


def demand_at(price: float, e: float, lnA: float) -> float:
    return math.exp(lnA - e * math.log(price))


def revenue_max_price(unit_cost: float, e: float) -> float:
    """Lerner / markup rule p* = c * e/(e-1); only defined for e > 1."""
    if e <= 1:
        raise ValueError("revenue-maximising price requires elastic demand (e > 1)")
    return unit_cost * e / (e - 1)
