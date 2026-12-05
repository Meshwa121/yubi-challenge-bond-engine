"""Coupon schedule generation (backward from maturity; short first stub)."""
from __future__ import annotations
from dataclasses import dataclass
from datetime import date
from functools import lru_cache
from .calendar import BDC, Calendar, add_months


@dataclass(frozen=True)
class Period:
    accrual_start: date
    accrual_end: date
    ref_start: date      # notional regular period start (differs from accrual_start for a stub)
    ref_end: date        # == accrual_end
    payment_date: date   # business-day adjusted accrual_end


@lru_cache(maxsize=65536)
def generate_periods(issue: date, maturity: date, freq: int, eom: bool = False,
                     cal: Calendar = Calendar(), bdc: BDC = BDC.UNADJUSTED) -> tuple:
    if freq not in (1, 2, 3, 4, 6, 12):
        raise ValueError("frequency must divide 12")
    if not issue < maturity:
        raise ValueError("issue must be before maturity")
    step = 12 // freq
    ends, k = [maturity], 1
    while True:                       # anchor on maturity -> no day-of-month drift
        d = add_months(maturity, -step * k, eom)
        if d <= issue:
            break
        ends.append(d)
        k += 1
    ends.reverse()
    starts = [issue] + ends[:-1]
    refs = [d] + ends[:-1]            # d = notional coupon date on/before issue
    return tuple(Period(s, e, r, e, cal.adjust(e, bdc))
                 for s, e, r in zip(starts, ends, refs))
