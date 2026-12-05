from datetime import date
import pytest
from bondengine import Bond, DayCount, build_cashflows, clean_price, risk_metrics
from bondengine.analysis import cashflow_rows, price_yield_curve, scenario_table


def _cf():
    b = Bond("A", date(2021, 1, 15), date(2031, 1, 15), 0.06, 2, DayCount.THIRTY_360_US)
    return build_cashflows(b, date(2024, 4, 3))


def test_cashflow_rows_match_cashflowset():
    cf = _cf()
    rows = cashflow_rows(cf)
    assert len(rows) == len(cf.amounts)
    assert rows[-1]["amount"] == cf.amounts[-1] and rows[0]["payment_date"] == cf.pay_dates[0].isoformat()


def test_price_yield_curve_monotone_and_endpoints():
    cf = _cf()
    pts = price_yield_curve(cf, 0.0, 0.2, 50)
    assert pts[0][0] == 0.0 and pts[-1][0] == pytest.approx(0.2)
    assert all(pts[i][1] > pts[i + 1][1] for i in range(len(pts) - 1))
    assert pts[10][1] == pytest.approx(clean_price(cf, pts[10][0]))
    with pytest.raises(ValueError):
        price_yield_curve(cf, 0.1, 0.1)


def test_scenarios_convexity_improves_approximation():
    cf = _cf()
    for row in scenario_table(cf, 0.065):
        assert abs(row["error_with_convexity"]) < abs(row["error_duration_only"])
    small = scenario_table(cf, 0.065, (1,))[0]
    assert small["actual_change"] == pytest.approx(small["duration_convexity_approx"], abs=1e-6)
    assert risk_metrics(cf, 0.065)["dirty_price"] > 0
