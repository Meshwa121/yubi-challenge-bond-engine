"""Pricing: cash-flow construction, price<->yield (street convention), Decimal reference.

Street convention: dirty = sum_i CF_i / (1 + y/f)^(i + w), where w is the fraction of the
current coupon period remaining at settlement, w = 1 - yf(period_start, settle)/yf(period).
"""
from __future__ import annotations
import math
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, localcontext
from fractions import Fraction
from functools import lru_cache
from .bond import Bond
from .daycount import year_fraction
from .schedule import generate_periods


@dataclass(frozen=True)
class CashflowSet:
    amounts: tuple          # float, redemption folded into last
    exponents: tuple        # float, i + w
    pay_dates: tuple
    accrued: float
    frequency: int
    amounts_exact: tuple    # Fractions (for Decimal reference)
    exponents_exact: tuple
    accrued_exact: Fraction


@lru_cache(maxsize=200_000)
def build_cashflows(bond: Bond, settle: date) -> CashflowSet:
    if not bond.issue_date <= settle < bond.maturity_date:
        raise ValueError("settlement must satisfy issue <= settle < maturity")
    periods = generate_periods(bond.issue_date, bond.maturity_date, bond.frequency,
                               bond.eom, bond.calendar, bond.bdc)
    j = next(i for i, p in enumerate(periods) if p.accrual_start <= settle < p.accrual_end)
    dc, f = bond.day_count, bond.frequency
    rate, face = Fraction(bond.coupon_rate), Fraction(bond.face)

    def yf(p, a, b):
        return year_fraction(dc, a, b, p.ref_start, p.ref_end, f)

    p0 = periods[j]
    full0 = yf(p0, p0.accrual_start, p0.accrual_end)
    elapsed = yf(p0, p0.accrual_start, settle)
    w = 1 - elapsed / full0
    accrued = face * rate * elapsed
    amts, exps, pays = [], [], []
    for k, p in enumerate(periods[j:]):
        amts.append(face * rate * yf(p, p.accrual_start, p.accrual_end))
        exps.append(k + w)
        pays.append(p.payment_date)
    amts[-1] += Fraction(bond.redemption)
    return CashflowSet(tuple(float(a) for a in amts), tuple(float(e) for e in exps),
                       tuple(pays), float(accrued), f, tuple(amts), tuple(exps), accrued)


def dirty_price(cf: CashflowSet, y: float) -> float:
    """Float PV. Overflow at extreme negative yields is mapped to +inf (price is unbounded there)."""
    v = 1.0 / (1.0 + y / cf.frequency)
    try:
        return math.fsum(a * v ** e for a, e in zip(cf.amounts, cf.exponents))
    except OverflowError:
        return math.inf


def accrued_interest(cf: CashflowSet) -> float:
    return cf.accrued


def clean_price(cf: CashflowSet, y: float) -> float:
    return dirty_price(cf, y) - cf.accrued


def clean_price_decimal(cf: CashflowSet, y, prec: int = 60) -> Decimal:
    """High-precision reference implementation (used as the parity oracle in tests)."""
    with localcontext() as ctx:
        ctx.prec = prec
        dy = Decimal(str(y)) if not isinstance(y, Decimal) else y
        base = 1 + dy / cf.frequency
        total = Decimal(0)
        for a, e in zip(cf.amounts_exact, cf.exponents_exact):
            dec = lambda fr: Decimal(fr.numerator) / Decimal(fr.denominator)
            total += dec(a) / (base ** dec(e))
        return total - Decimal(cf.accrued_exact.numerator) / Decimal(cf.accrued_exact.denominator)


YIELD_LO_FACTOR, YIELD_HI = -0.9, 10.0   # y/f must stay > -1 ; bracket for solver


def yield_from_clean_price(cf: CashflowSet, clean: float, tol: float = 1e-14,
                           max_iter: int = 200) -> float:
    """Safeguarded Newton (bisection fallback) on a guaranteed bracket; P(y) is strictly
    decreasing and convex in y on (-f, inf), so the root is unique."""
    target = clean + cf.accrued
    if target <= 0:
        raise ValueError("dirty price must be positive")
    f = cf.frequency
    lo, hi = YIELD_LO_FACTOR * f, YIELD_HI
    if dirty_price(cf, lo) < target or dirty_price(cf, hi) > target:
        raise ValueError("price outside solvable yield range")
    y = 0.05
    for _ in range(max_iter):
        v = 1.0 / (1.0 + y / f)
        p = dirty_price(cf, y) - target
        if p > 0:
            lo = y
        else:
            hi = y
        if abs(p) < tol * max(1.0, target) or hi - lo < 1e-15:
            return y
        try:
            dp = -math.fsum(a * e * v ** (e + 1) for a, e in zip(cf.amounts, cf.exponents)) / f
            yn = y - p / dp if dp != 0 else lo - 1
        except (OverflowError, ZeroDivisionError):
            yn = lo - 1                      # force bisection step
        if p == math.inf:
            yn = lo - 1
        y = yn if lo < yn < hi else 0.5 * (lo + hi)
    return y
