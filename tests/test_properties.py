"""Property-based invariants over random term sheets (Hypothesis)."""
from datetime import date, timedelta
from hypothesis import given, settings, strategies as st
import pytest
from bondengine import Bond, DayCount, build_cashflows, clean_price, dirty_price, yield_from_clean_price

bonds = st.builds(
    lambda d0, yrs, c, f, dc, eom: Bond("H", d0, date(d0.year + yrs, d0.month, min(d0.day, 28)), c, f, dc, eom=eom),
    st.dates(date(2015, 1, 1), date(2024, 12, 28)), st.integers(1, 30),
    st.floats(0.0, 0.2), st.sampled_from([1, 2, 4, 12]), st.sampled_from(list(DayCount)), st.booleans())


@settings(max_examples=150, deadline=None)
@given(bonds, st.integers(0, 10_000), st.floats(-0.02, 0.25))
def test_roundtrip_monotonic_and_bounds(b, off, y):
    span = (b.maturity_date - b.issue_date).days
    settle = b.issue_date + timedelta(days=off % span)
    cf = build_cashflows(b, settle)
    p = clean_price(cf, y)
    assert yield_from_clean_price(cf, p) == pytest.approx(y, abs=1e-8)
    assert dirty_price(cf, y + 1e-4) < dirty_price(cf, y)                 # strictly decreasing in y
    assert 0 <= cf.accrued <= b.face * b.coupon_rate * 1.01 / b.frequency * 1.2 + 1e-9
    assert all(e > 0 for e in cf.exponents) and cf.exponents[0] <= 1.0   # w in (0,1]
    assert cf.pay_dates == tuple(sorted(cf.pay_dates))
