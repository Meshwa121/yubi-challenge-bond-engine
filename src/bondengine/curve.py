"""Market-data layer: zero curve, par-yield bootstrap, curve-based pricing."""
from __future__ import annotations
import bisect
import math
from datetime import date
from .pricing import CashflowSet


class ZeroCurve:
    """Continuously-compounded zero rates, linear interpolation, flat extrapolation."""
    def __init__(self, tenors, zeros):
        if len(tenors) != len(zeros) or not tenors or list(tenors) != sorted(tenors):
            raise ValueError("tenors must be sorted and match zeros")
        self.t, self.z = list(tenors), list(zeros)

    def zero(self, t: float) -> float:
        if t <= self.t[0]:
            return self.z[0]
        if t >= self.t[-1]:
            return self.z[-1]
        i = bisect.bisect_right(self.t, t)
        w = (t - self.t[i - 1]) / (self.t[i] - self.t[i - 1])
        return self.z[i - 1] * (1 - w) + self.z[i] * w

    def df(self, t: float) -> float:
        return math.exp(-self.zero(t) * t)


def bootstrap_par_curve(par_tenors, par_rates, freq: int = 2) -> ZeroCurve:
    """Bootstrap discount factors from par yields on a regular 1/freq grid.
    Identity enforced: (c/f) * sum_{i<=n} DF_i + DF_n = 1 for every grid tenor n."""
    if list(par_tenors) != sorted(par_tenors) or par_tenors[0] <= 0:
        raise ValueError("par tenors must be sorted and positive")
    n_max = round(par_tenors[-1] * freq)
    grid = [(k + 1) / freq for k in range(n_max)]

    def par(t):
        if t <= par_tenors[0]:
            return par_rates[0]
        if t >= par_tenors[-1]:
            return par_rates[-1]
        i = bisect.bisect_right(par_tenors, t)
        w = (t - par_tenors[i - 1]) / (par_tenors[i] - par_tenors[i - 1])
        return par_rates[i - 1] * (1 - w) + par_rates[i] * w

    dfs, annuity = [], 0.0
    for t in grid:
        c = par(t) / freq
        d = (1.0 - c * annuity) / (1.0 + c)
        if d <= 0:
            raise ValueError("bootstrap produced non-positive discount factor")
        dfs.append(d)
        annuity += d
    return ZeroCurve(grid, [-math.log(d) / t for d, t in zip(dfs, grid)])


def price_from_curve(cf: CashflowSet, curve: ZeroCurve, settle: date) -> tuple[float, float]:
    """Returns (dirty, clean) discounting each payment date at ACT/365 from settlement."""
    dirty = math.fsum(a * curve.df((d - settle).days / 365.0)
                      for a, d in zip(cf.amounts, cf.pay_dates))
    return dirty, dirty - cf.accrued
