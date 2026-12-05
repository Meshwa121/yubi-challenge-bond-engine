from datetime import date
from fractions import Fraction
import pytest
from bondengine.daycount import DayCount as DC, year_fraction as yf, days_30_360_us, days_30e_360


def test_30_360_us_month_end_rules():
    assert days_30_360_us(date(2020, 1, 31), date(2020, 3, 31)) == 60
    assert days_30_360_us(date(2020, 1, 30), date(2020, 3, 31)) == 60      # d2=31,d1>=30 -> 30
    assert days_30_360_us(date(2020, 1, 29), date(2020, 3, 31)) == 62      # d1<30 keeps d2=31
    assert days_30_360_us(date(2021, 2, 28), date(2021, 3, 31)) == 30      # last-Feb start -> d1=30, then d2=31->30
    assert days_30_360_us(date(2021, 2, 28), date(2022, 2, 28)) == 360     # both last-Feb


def test_30e_360():
    assert days_30e_360(date(2020, 1, 31), date(2020, 3, 31)) == 60
    assert days_30e_360(date(2020, 1, 29), date(2020, 3, 31)) == 61        # differs from US


def test_act_conventions():
    a, b = date(2020, 1, 1), date(2021, 1, 1)           # 366 days (leap)
    assert yf(DC.ACT_360, a, b) == Fraction(366, 360)
    assert yf(DC.ACT_365F, a, b) == Fraction(366, 365)
    assert yf(DC.ACT_ACT_ISDA, a, b) == 1


def test_act_act_isda_isda_reference_example():
    # ISDA definitions example: 2003-11-01 -> 2004-05-01 = 61/365 + 121/366
    assert yf(DC.ACT_ACT_ISDA, date(2003, 11, 1), date(2004, 5, 1)) == Fraction(61, 365) + Fraction(121, 366)


def test_act_act_icma():
    s, e = date(2003, 11, 1), date(2004, 5, 1)
    assert yf(DC.ACT_ACT_ICMA, s, e, s, e, 2) == Fraction(1, 2)
    # short stub: half the actual days of the reference period
    ref_s, ref_e = date(2003, 11, 1), date(2004, 5, 1)
    mid = date(2004, 2, 1)
    assert yf(DC.ACT_ACT_ICMA, ref_s, mid, ref_s, ref_e, 2) == Fraction((mid - ref_s).days, 2 * (ref_e - ref_s).days)
    with pytest.raises(ValueError):
        yf(DC.ACT_ACT_ICMA, s, e)


def test_reversed_dates_rejected():
    with pytest.raises(ValueError):
        yf(DC.ACT_360, date(2021, 1, 1), date(2020, 1, 1))


def test_additivity_act_isda():
    a, m, b = date(2019, 7, 3), date(2020, 2, 29), date(2022, 11, 30)
    assert yf(DC.ACT_ACT_ISDA, a, m) + yf(DC.ACT_ACT_ISDA, m, b) == yf(DC.ACT_ACT_ISDA, a, b)
