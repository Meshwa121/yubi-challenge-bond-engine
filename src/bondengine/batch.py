"""Vectorised engine. Cash-flow matrices are built once, then bucketed by cash-flow count
(next power of two) so short bonds never pay for long bonds' zero padding. Repricing,
yield solving and risk then run at array speed whenever market data ticks (the hot path)."""
from __future__ import annotations
from dataclasses import dataclass
from datetime import date
import numpy as np
from .bond import Bond
from .pricing import build_cashflows, YIELD_LO_FACTOR, YIELD_HI


@dataclass
class _Bucket:
    idx: np.ndarray      # positions in the original ordering
    A: np.ndarray        # (n, width) cash-flow amounts, zero padded
    E: np.ndarray        # (n, width) exponents i + w
    f: np.ndarray
    acc: np.ndarray


class BatchEngine:
    def __init__(self, buckets: list, n: int, isins=None):
        self.buckets, self.n, self.isins = buckets, n, isins

    @classmethod
    def from_bonds(cls, bonds: list[Bond], settle: date) -> "BatchEngine":
        cfs = [build_cashflows(b, settle) for b in bonds]
        lens = np.array([len(c.amounts) for c in cfs])
        width = 1 << np.ceil(np.log2(np.maximum(lens, 1))).astype(int)
        buckets = []
        for w in np.unique(width):
            idx = np.nonzero(width == w)[0]
            A, E = np.zeros((len(idx), w)), np.zeros((len(idx), w))
            for r, i in enumerate(idx):
                k = lens[i]
                A[r, :k], E[r, :k] = cfs[i].amounts, cfs[i].exponents
            buckets.append(_Bucket(idx, A, E, np.array([cfs[i].frequency for i in idx], float),
                                   np.array([cfs[i].accrued for i in idx])))
        return cls(buckets, len(bonds), [b.isin for b in bonds])

    def tile(self, reps: int) -> "BatchEngine":
        bs = [_Bucket(np.concatenate([b.idx + r * self.n for r in range(reps)]), np.tile(b.A, (reps, 1)),
                      np.tile(b.E, (reps, 1)), np.tile(b.f, reps), np.tile(b.acc, reps)) for b in self.buckets]
        return BatchEngine(bs, self.n * reps)

    # ---- kernels (per bucket) ----
    @staticmethod
    def _dirty(b: _Bucket, y):
        v = 1.0 / (1.0 + y / b.f)
        return (b.A * v[:, None] ** b.E).sum(axis=1)

    def dirty(self, y):
        out = np.empty(self.n)
        for b in self.buckets:
            out[b.idx] = self._dirty(b, y[b.idx])
        return out

    def clean(self, y):
        out = np.empty(self.n)
        for b in self.buckets:
            out[b.idx] = self._dirty(b, y[b.idx]) - b.acc
        return out

    @staticmethod
    def _solve(b: _Bucket, clean, tol, max_iter):
        """Safeguarded Newton: each row keeps a [lo, hi] bracket and falls back to bisection
        when a Newton step leaves it (or overflows to inf/nan). Only unconverged rows iterate."""
        target = clean + b.acc
        n = len(target)
        lo, hi, y = YIELD_LO_FACTOR * b.f, np.full(n, YIELD_HI), np.full(n, 0.05)
        act = np.arange(n)
        with np.errstate(over="ignore", invalid="ignore", divide="ignore"):
            for _ in range(max_iter):
                A, E, f, t = b.A[act], b.E[act], b.f[act], target[act]
                ya = y[act]
                v = 1.0 / (1.0 + ya / f)
                pw = v[:, None] ** E
                p = (A * pw).sum(axis=1) - t
                lo[act] = np.where(p > 0, ya, lo[act])
                hi[act] = np.where(p <= 0, ya, hi[act])
                done = np.abs(p) < tol * np.maximum(1.0, t)
                dp = -(A * E * pw * v[:, None]).sum(axis=1) / f
                yn = ya - p / dp
                l, h = lo[act], hi[act]
                y[act] = np.where(done, ya, np.where((yn > l) & (yn < h), yn, 0.5 * (l + h)))
                act = act[~done]
                if act.size == 0:
                    break
        return y

    def solve_yield(self, clean, tol=1e-13, max_iter=100):
        clean = np.asarray(clean, float)
        out = np.empty(self.n)
        for b in self.buckets:
            out[b.idx] = self._solve(b, clean[b.idx], tol, max_iter)
        return out

    def risk(self, y):
        keys = ("modified_duration", "macaulay_duration", "convexity", "dv01")
        out = {k: np.empty(self.n) for k in keys}
        for b in self.buckets:
            yy = y[b.idx]
            v = 1.0 / (1.0 + yy / b.f)
            pw = v[:, None] ** b.E
            P = (b.A * pw).sum(axis=1)
            d1 = -(b.A * b.E * pw * v[:, None]).sum(axis=1) / b.f
            d2 = (b.A * b.E * (b.E + 1) * pw * (v ** 2)[:, None]).sum(axis=1) / b.f ** 2
            mod = -d1 / P
            out["modified_duration"][b.idx] = mod
            out["macaulay_duration"][b.idx] = mod * (1 + yy / b.f)
            out["convexity"][b.idx] = d2 / P
            out["dv01"][b.idx] = -d1 * 1e-4
        return out
