"""Term-sheet model with validation."""
from __future__ import annotations
from dataclasses import dataclass, field
from datetime import date
from .calendar import BDC, Calendar
from .daycount import DayCount


@dataclass(frozen=True)
class Bond:
    isin: str
    issue_date: date
    maturity_date: date
    coupon_rate: float                 # decimal, 0.07 = 7%
    frequency: int = 2
    day_count: DayCount = DayCount.THIRTY_360_US
    face: float = 100.0
    redemption: float = 100.0
    bdc: BDC = BDC.UNADJUSTED
    eom: bool = False
    calendar: Calendar = field(default_factory=Calendar)

    def __post_init__(self):
        if self.frequency not in (1, 2, 3, 4, 6, 12):
            raise ValueError("frequency must be one of 1,2,3,4,6,12")
        if not self.issue_date < self.maturity_date:
            raise ValueError("issue_date must precede maturity_date")
        if self.coupon_rate < 0 or self.face <= 0 or self.redemption <= 0:
            raise ValueError("coupon_rate>=0, face>0, redemption>0 required")

    @classmethod
    def from_dict(cls, d: dict) -> "Bond":
        hol = frozenset(date.fromisoformat(x) for x in d.get("holidays", []))
        return cls(
            isin=d["isin"],
            issue_date=date.fromisoformat(d["issue_date"]),
            maturity_date=date.fromisoformat(d["maturity_date"]),
            coupon_rate=float(d["coupon_rate"]),
            frequency=int(d.get("frequency", 2)),
            day_count=DayCount(d.get("day_count", "30/360US")),
            face=float(d.get("face", 100.0)),
            redemption=float(d.get("redemption", 100.0)),
            bdc=BDC(d.get("bdc", "UNADJUSTED")),
            eom=bool(d.get("eom", False)),
            calendar=Calendar(hol),
        )
