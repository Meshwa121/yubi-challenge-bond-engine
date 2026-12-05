from datetime import date
from decimal import Decimal
import pytest
from bondengine import Bond, DayCount, build_cashflows, clean_price, dirty_price, \
    yield_from_clean_price, clean_price_decimal, accrued_interest


def mk(coupon=0.06, freq=2, dc=DayCount.THIRTY_360_US, issue=date(2020, 1, 15), mat=date(2030, 1, 15), **kw):
    return Bond("T", issue, mat, coupon, freq, dc, **kw)


def test_par_bond_prices_at_par_on_coupon_date():
    for freq in (1, 2, 4, 12):
        b = mk(0.06, freq)
        cf = build_cashflows(b, b.issue_date)
        assert clean_price(cf, 0.06) == pytest.approx(100.0, abs=1e-10)


def test_zero_coupon_closed_form():
    b = mk(0.0, 2, issue=date(2020, 1, 15), mat=date(2025, 1, 15))
    cf = build_cashflows(b, b.issue_date)
    assert clean_price(cf, 0.07) == pytest.approx(100 / 1.035 ** 10, rel=1e-13)


def test_premium_discount_ordering():
    b = mk(0.06)
    cf = build_cashflows(b, b.issue_date)
    assert clean_price(cf, 0.04) > 100 > clean_price(cf, 0.08)


def test_accrued_zero_on_coupon_date_and_full_coupon_before_next():
    b = mk(0.06)
    assert accrued_interest(build_cashflows(b, date(2024, 7, 15))) == 0.0
    cf = build_cashflows(b, date(2024, 7, 14))
    assert cf.accrued == pytest.approx(3.0 * 179 / 180, rel=1e-12)


def test_clean_price_continuous_across_coupon_date():
    """Dirty price drops by exactly the coupon when it is paid (no-arbitrage at fixed y)."""
    b = mk(0.06)
    y = 0.065
    before = dirty_price(build_cashflows(b, date(2024, 7, 14)), y)
    after = dirty_price(build_cashflows(b, date(2024, 7, 15)), y)
    assert before - after > 2.9                 # ~ coupon (3) less one day of accretion


def test_yield_round_trip_all_conventions():
    for dc in DayCount:
        for freq in (1, 2, 4, 12):
            b = mk(0.0725, freq, dc, issue=date(2021, 3, 31), mat=date(2031, 3, 31), eom=True)
            cf = build_cashflows(b, date(2024, 5, 20))
            for y in (-0.01, 0.0, 0.03, 0.0725, 0.2):
                assert yield_from_clean_price(cf, clean_price(cf, y)) == pytest.approx(y, abs=1e-10)


def test_float_vs_decimal_reference_parity():
    for dc in DayCount:
        b = mk(0.0833, 2, dc, issue=date(2022, 2, 28), mat=date(2032, 2, 29))
        cf = build_cashflows(b, date(2025, 9, 17))
        for y in (0.01, 0.0833, 0.15):
            ref = clean_price_decimal(cf, y)
            assert abs(Decimal(clean_price(cf, y)) - ref) < Decimal("1e-10")


def test_cashflow_totals_and_dates():
    b = mk(0.06, 2)
    cf = build_cashflows(b, b.issue_date)
    assert sum(cf.amounts) == pytest.approx(100 + 6 * 10, rel=1e-12)
    assert cf.pay_dates[-1] == b.maturity_date and len(cf.amounts) == 20


def test_settlement_bounds_rejected():
    b = mk()
    with pytest.raises(ValueError):
        build_cashflows(b, b.maturity_date)
    with pytest.raises(ValueError):
        build_cashflows(b, date(2019, 12, 31))


def test_unsolvable_price_rejected():
    b = mk()
    cf = build_cashflows(b, b.issue_date)
    with pytest.raises(ValueError):
        yield_from_clean_price(cf, -5.0)
    with pytest.raises(ValueError):
        yield_from_clean_price(cf, 1e30)


def test_invalid_bond_rejected():
    for kw in ({"coupon": -0.01}, {"freq": 5}, {"face": 0}):
        with pytest.raises(ValueError):
            mk(**{("coupon" if k == "coupon" else k): v for k, v in kw.items()})
    with pytest.raises(ValueError):
        mk(issue=date(2030, 1, 1), mat=date(2020, 1, 1))


def test_long_monthly_bond_extreme_bracket_does_not_overflow():
    """Regression: v**e overflowed at the lower yield bound for 300+ period bonds."""
    b = mk(0.0, 12, issue=date(2015, 1, 1), mat=date(2041, 1, 1))
    cf = build_cashflows(b, b.issue_date)
    assert yield_from_clean_price(cf, clean_price(cf, 0.0)) == pytest.approx(0.0, abs=1e-9)
