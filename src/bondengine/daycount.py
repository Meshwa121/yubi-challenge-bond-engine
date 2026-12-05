"""Day-count conventions. All year fractions are returned as exact Fractions so the
float fast path and the Decimal reference path share identical inputs."""
from __future__ import annotations
from datetime import date
from enum import Enum
from fractions import Fraction
import calendar as _cal


class DayCount(str, Enum):
    THIRTY_360_US = "30/360US"      # NASD / bond basis
    THIRTY_E_360 = "30E/360"        # Eurobond basis
    ACT_360 = "ACT/360"
    ACT_365F = "ACT/365F"
    ACT_ACT_ISDA = "ACT/ACT ISDA"
    ACT_ACT_ICMA = "ACT/ACT ICMA"   # needs reference period + frequency


def _last_dom(d: date) -> int:
    return _cal.monthrange(d.year, d.month)[1]


def _is_last_feb(d: date) -> bool:
    return d.month == 2 and d.day == _last_dom(d)


def days_30_360_us(a: date, b: date) -> int:
    d1, d2 = a.day, b.day
    if _is_last_feb(a) and _is_last_feb(b):
        d2 = 30
    if _is_last_feb(a):
        d1 = 30
    if d2 == 31 and d1 >= 30:
        d2 = 30
    if d1 == 31:
        d1 = 30
    return 360 * (b.year - a.year) + 30 * (b.month - a.month) + (d2 - d1)


def days_30e_360(a: date, b: date) -> int:
    d1, d2 = min(a.day, 30), min(b.day, 30)
    return 360 * (b.year - a.year) + 30 * (b.month - a.month) + (d2 - d1)


def _dim(y: int) -> int:
    return 366 if _cal.isleap(y) else 365


def year_fraction(dc: DayCount, start: date, end: date,
                  ref_start: date | None = None, ref_end: date | None = None,
                  freq: int | None = None) -> Fraction:
    if end < start:
        raise ValueError(f"end {end} before start {start}")
    if dc is DayCount.THIRTY_360_US:
        return Fraction(days_30_360_us(start, end), 360)
    if dc is DayCount.THIRTY_E_360:
        return Fraction(days_30e_360(start, end), 360)
    if dc is DayCount.ACT_360:
        return Fraction((end - start).days, 360)
    if dc is DayCount.ACT_365F:
        return Fraction((end - start).days, 365)
    if dc is DayCount.ACT_ACT_ISDA:
        if start.year == end.year:
            return Fraction((end - start).days, _dim(start.year))
        return (Fraction((date(start.year + 1, 1, 1) - start).days, _dim(start.year))
                + (end.year - start.year - 1)
                + Fraction((end - date(end.year, 1, 1)).days, _dim(end.year)))
    if dc is DayCount.ACT_ACT_ICMA:
        if ref_start is None or ref_end is None or not freq:
            raise ValueError("ACT/ACT ICMA needs ref_start, ref_end and freq")
        return Fraction((end - start).days, freq * (ref_end - ref_start).days)
    raise ValueError(dc)
