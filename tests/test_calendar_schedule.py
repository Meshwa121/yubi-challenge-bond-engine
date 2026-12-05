from datetime import date
import pytest
from bondengine.calendar import BDC, Calendar, add_months
from bondengine.schedule import generate_periods


def test_add_months_eom_and_clamp():
    assert add_months(date(2021, 1, 31), 1) == date(2021, 2, 28)
    assert add_months(date(2020, 1, 31), 1) == date(2020, 2, 29)
    assert add_months(date(2021, 2, 28), 6, eom=True) == date(2021, 8, 31)
    assert add_months(date(2021, 2, 28), 6, eom=False) == date(2021, 8, 28)
    assert add_months(date(2021, 3, 15), -15) == date(2019, 12, 15)


def test_business_day_adjustment():
    sat = date(2024, 8, 31)                      # Saturday, month end
    cal = Calendar()
    assert cal.adjust(sat, BDC.FOLLOWING) == date(2024, 9, 2)
    assert cal.adjust(sat, BDC.MODIFIED_FOLLOWING) == date(2024, 8, 30)
    assert cal.adjust(sat, BDC.PRECEDING) == date(2024, 8, 30)
    assert cal.adjust(sat, BDC.UNADJUSTED) == sat
    hol = Calendar(frozenset({date(2024, 8, 30)}))
    assert hol.adjust(sat, BDC.PRECEDING) == date(2024, 8, 29)


def test_regular_schedule_contiguous():
    p = generate_periods(date(2020, 1, 15), date(2030, 1, 15), 2)
    assert len(p) == 20
    assert all(p[i].accrual_end == p[i + 1].accrual_start for i in range(len(p) - 1))
    assert p[0].ref_start == p[0].accrual_start


def test_short_first_stub():
    p = generate_periods(date(2020, 3, 10), date(2022, 1, 15), 2)
    assert p[0].accrual_start == date(2020, 3, 10) and p[0].accrual_end == date(2020, 7, 15)
    assert p[0].ref_start == date(2020, 1, 15)           # notional regular period
    assert [x.accrual_end for x in p][-1] == date(2022, 1, 15)


def test_no_day_drift_from_month_end_maturity():
    p = generate_periods(date(2020, 1, 1), date(2023, 8, 31), 2, eom=True)
    assert [x.accrual_end for x in p][:3] == [date(2020, 2, 29), date(2020, 8, 31), date(2021, 2, 28)]


def test_invalid_inputs():
    with pytest.raises(ValueError):
        generate_periods(date(2020, 1, 1), date(2019, 1, 1), 2)
    with pytest.raises(ValueError):
        generate_periods(date(2020, 1, 1), date(2021, 1, 1), 5)
