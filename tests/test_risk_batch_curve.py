from datetime import date
import numpy as np
import pytest
from bondengine import Bond, DayCount, build_cashflows, clean_price, yield_from_clean_price, \
    risk_metrics, BatchEngine
from bondengine.curve import bootstrap_par_curve, price_from_curve, ZeroCurve
from bondengine.elasticity import fit_elasticity, demand_at, revenue_max_price


def bond(c=0.06, dc=DayCount.THIRTY_360_US, f=2, mat=date(2031, 1, 15)):
    return Bond("R", date(2021, 1, 15), mat, c, f, dc)


def test_duration_convexity_match_finite_differences():
    b = bond(0.065)
    cf = build_cashflows(b, date(2024, 4, 3))
    y, h = 0.07, 1e-5
    P = lambda yy: clean_price(cf, yy) + cf.accrued
    r = risk_metrics(cf, y)
    assert r["modified_duration"] == pytest.approx(-(P(y + h) - P(y - h)) / (2 * h) / P(y), rel=1e-7)
    assert r["convexity"] == pytest.approx((P(y + h) - 2 * P(y) + P(y - h)) / h ** 2 / P(y), rel=1e-4)
    assert r["dv01"] == pytest.approx((P(y - 1e-4) - P(y + 1e-4)) / 2, rel=1e-3)


def test_zero_coupon_macaulay_equals_maturity():
    b = Bond("Z", date(2021, 1, 15), date(2026, 1, 15), 0.0, 2)
    cf = build_cashflows(b, b.issue_date)
    assert risk_metrics(cf, 0.05)["macaulay_duration"] == pytest.approx(5.0, rel=1e-12)


def test_batch_matches_scalar_and_solver():
    rng = np.random.default_rng(7)
    bonds = []
    dcs = list(DayCount)
    for i in range(300):
        iss = date(2018 + int(rng.integers(0, 6)), int(rng.integers(1, 13)), int(rng.integers(1, 29)))
        mat = date(iss.year + int(rng.integers(2, 20)), iss.month, iss.day)
        bonds.append(Bond(f"B{i}", iss, mat, float(rng.uniform(0, 0.12)),
                          int(rng.choice([1, 2, 4, 12])), dcs[int(rng.integers(0, len(dcs)))]))
    settle = date(2026, 12, 7)
    bonds = [b for b in bonds if b.issue_date <= settle < b.maturity_date]
    eng = BatchEngine.from_bonds(bonds, settle)
    ys = rng.uniform(-0.01, 0.15, len(bonds))
    cleans = eng.clean(ys)
    for b, y, c in zip(bonds, ys, cleans):
        assert c == pytest.approx(clean_price(build_cashflows(b, settle), y), abs=1e-9)
    assert np.allclose(eng.solve_yield(cleans), ys, atol=1e-9)
    rk = eng.risk(ys)
    for i in (0, len(bonds) // 2, len(bonds) - 1):
        r = risk_metrics(build_cashflows(bonds[i], settle), ys[i])
        assert rk["modified_duration"][i] == pytest.approx(r["modified_duration"], rel=1e-9)
        assert rk["convexity"][i] == pytest.approx(r["convexity"], rel=1e-9)


def test_bootstrap_identity_and_monotone_dfs():
    tenors, par = [0.5, 1, 2, 5, 10], [0.04, 0.042, 0.045, 0.05, 0.052]
    c = bootstrap_par_curve(tenors, par, 2)
    dfs = [c.df(t) for t in c.t]
    assert all(dfs[i] > dfs[i + 1] for i in range(len(dfs) - 1))
    for n in (2, 4, 10, 20):
        t_n = n / 2
        coupon = np.interp(t_n, tenors, par) / 2
        assert coupon * sum(dfs[:n]) + dfs[n - 1] == pytest.approx(1.0, abs=1e-12)


def test_flat_curve_pricing():
    cv = ZeroCurve([1, 10], [0.05, 0.05])
    b = bond(0.05)
    cf = build_cashflows(b, date(2024, 1, 15))
    dirty, clean = price_from_curve(cf, cv, date(2024, 1, 15))
    manual = sum(a * np.exp(-0.05 * (d - date(2024, 1, 15)).days / 365) for a, d in zip(cf.amounts, cf.pay_dates))
    assert dirty == pytest.approx(manual, rel=1e-12) and clean == pytest.approx(dirty - cf.accrued)


def test_elasticity_recovery():
    prices = [90, 95, 100, 105, 110]
    qty = [demand_at(p, 2.5, 20.0) for p in prices]
    e, lnA = fit_elasticity(prices, qty)
    assert e == pytest.approx(2.5, rel=1e-12) and lnA == pytest.approx(20.0, rel=1e-9)
    assert revenue_max_price(50, 2.0) == 100
    with pytest.raises(ValueError):
        revenue_max_price(50, 0.8)
