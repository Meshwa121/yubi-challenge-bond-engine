"""Pure-Python helpers behind the dashboard (no Streamlit/pandas dependency, fully testable)."""
from __future__ import annotations
from .pricing import CashflowSet, clean_price, dirty_price
from .risk import risk_metrics


def cashflow_rows(cf: CashflowSet) -> list[dict]:
    """One row per remaining payment: date, amount, discount exponent (periods from settlement)."""
    return [{"payment_date": d.isoformat(), "amount": a, "periods_from_settlement": e}
            for d, a, e in zip(cf.pay_dates, cf.amounts, cf.exponents)]


def price_yield_curve(cf: CashflowSet, y_lo: float, y_hi: float, n: int = 60) -> list[tuple[float, float]]:
    """(yield, clean price) samples on an evenly spaced yield grid."""
    if n < 2 or not y_lo < y_hi:
        raise ValueError("need n >= 2 and y_lo < y_hi")
    step = (y_hi - y_lo) / (n - 1)
    return [(y_lo + i * step, clean_price(cf, y_lo + i * step)) for i in range(n)]


def scenario_table(cf: CashflowSet, y: float, shifts_bp=(-200, -100, -50, 50, 100, 200)) -> list[dict]:
    """Actual repricing vs duration and duration+convexity approximations (dirty price change)."""
    r = risk_metrics(cf, y)
    p0 = r["dirty_price"]
    rows = []
    for bp in shifts_bp:
        dy = bp / 1e4
        actual = dirty_price(cf, y + dy) - p0
        dur = -r["modified_duration"] * p0 * dy
        dur_cvx = dur + 0.5 * r["convexity"] * p0 * dy * dy
        rows.append({"shift_bp": bp, "actual_change": actual, "duration_approx": dur,
                     "duration_convexity_approx": dur_cvx,
                     "error_duration_only": dur - actual, "error_with_convexity": dur_cvx - actual})
    return rows
