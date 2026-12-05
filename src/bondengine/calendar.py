"""Business-day calendars, adjustment conventions and month arithmetic."""
from __future__ import annotations
from dataclasses import dataclass, field
from datetime import date, timedelta
from enum import Enum
import calendar as _cal


class BDC(str, Enum):
    UNADJUSTED = "UNADJUSTED"
    FOLLOWING = "FOLLOWING"
    MODIFIED_FOLLOWING = "MODIFIED_FOLLOWING"
    PRECEDING = "PRECEDING"


@dataclass(frozen=True)
class Calendar:
    holidays: frozenset = field(default_factory=frozenset)

    def is_business_day(self, d: date) -> bool:
        return d.weekday() < 5 and d not in self.holidays

    def adjust(self, d: date, bdc: BDC) -> date:
        if bdc is BDC.UNADJUSTED or self.is_business_day(d):
            return d
        if bdc is BDC.PRECEDING:
            return self._step(d, -1)
        f = self._step(d, 1)
        if bdc is BDC.MODIFIED_FOLLOWING and f.month != d.month:
            return self._step(d, -1)
        return f

    def _step(self, d: date, s: int) -> date:
        while not self.is_business_day(d):
            d += timedelta(days=s)
        return d


def add_months(d: date, n: int, eom: bool = False) -> date:
    m = d.year * 12 + (d.month - 1) + n
    y, mo = divmod(m, 12)
    mo += 1
    last = _cal.monthrange(y, mo)[1]
    was_last = d.day == _cal.monthrange(d.year, d.month)[1]
    return date(y, mo, last if (eom and was_last) else min(d.day, last))
