"""Streamlit dashboard for the bond pricing engine.
Run:  PYTHONPATH=src streamlit run dashboard/app.py     (see README)"""
import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import pandas as pd          # noqa: E402
import streamlit as st       # noqa: E402

from bondengine import (Bond, DayCount, BDC, build_cashflows, clean_price,      # noqa: E402
                        yield_from_clean_price, risk_metrics, clean_price_decimal)
from bondengine.analysis import cashflow_rows, price_yield_curve, scenario_table  # noqa: E402
from bondengine.cli import price_one                                              # noqa: E402

st.set_page_config(page_title="Bond Pricing Engine", layout="wide")
st.title("High-Precision Bond Pricing Engine")
st.caption("Deterministic pricing with exact day-count arithmetic. Float result is checked against a 60-digit Decimal reference.")

# ---------------- sidebar: term sheet ----------------
sb = st.sidebar
sb.header("Term sheet")
isin = sb.text_input("ISIN / name", "DEMO-2036")
issue = sb.date_input("Issue date", date(2026, 6, 15), min_value=date(1990, 1, 1), max_value=date(2100, 1, 1))
maturity = sb.date_input("Maturity date", date(2036, 6, 15), min_value=date(1990, 1, 1), max_value=date(2100, 1, 1))
coupon = sb.number_input("Coupon rate (%)", 0.0, 100.0, 6.75, step=0.05, format="%.4f")
freq = sb.selectbox("Coupons per year", [1, 2, 3, 4, 6, 12], index=1)
dc = sb.selectbox("Day count", [d.value for d in DayCount], index=0)
bdc = sb.selectbox("Business-day convention", [b.value for b in BDC], index=0)
eom = sb.checkbox("End-of-month rule", False)
sb.header("Market input")
settle = sb.date_input("Settlement date", date(2026, 12, 7), min_value=date(1990, 1, 1), max_value=date(2100, 1, 1))
mode = sb.radio("Quote type", ["Yield (%)", "Clean price"], horizontal=True)
if mode == "Yield (%)":
    value = sb.number_input("Yield (%)", -5.0, 100.0, 6.90, step=0.05, format="%.4f")
else:
    value = sb.number_input("Clean price", 0.01, 1000.0, 98.96, step=0.05, format="%.4f")

tab_price, tab_cf, tab_risk, tab_batch = st.tabs(["Pricing", "Cash flows", "Price–yield & risk", "Batch (JSON)"])

try:
    bond = Bond(isin, issue, maturity, coupon / 100, int(freq), DayCount(dc), bdc=BDC(bdc), eom=eom)
    cf = build_cashflows(bond, settle)
    if mode == "Yield (%)":
        y = value / 100
        clean = clean_price(cf, y)
    else:
        clean = value
        y = yield_from_clean_price(cf, clean)
    r = risk_metrics(cf, y)
    ok = True
except Exception as e:          # invalid term sheet / price outside solvable range
    ok = False
    st.error(f"Cannot price this input: {e}")

if ok:
    with tab_price:
        c = st.columns(4)
        c[0].metric("Clean price", f"{clean:.6f}")
        c[1].metric("Dirty price", f"{clean + cf.accrued:.6f}")
        c[2].metric("Accrued interest", f"{cf.accrued:.6f}")
        c[3].metric("Yield (street)", f"{y * 100:.6f}%")
        c = st.columns(4)
        c[0].metric("Modified duration", f"{r['modified_duration']:.4f}")
        c[1].metric("Macaulay duration", f"{r['macaulay_duration']:.4f}")
        c[2].metric("Convexity", f"{r['convexity']:.4f}")
        c[3].metric("DV01 (per 100 face)", f"{r['dv01']:.5f}")
        ref = clean_price_decimal(cf, y)
        st.markdown(f"**Decimal reference clean price:** `{ref:.12f}`  \n"
                    f"**|float − reference|:** `{abs(float(ref) - clean):.2e}`")
        st.caption(f"Remaining payments: {len(cf.amounts)} · next payment {cf.pay_dates[0]} · maturity {cf.pay_dates[-1]}")

    with tab_cf:
        st.dataframe(pd.DataFrame(cashflow_rows(cf)), use_container_width=True, hide_index=True)
        st.caption("Amount includes redemption in the final row. Exponent = i + w (w = fraction of the current coupon period remaining).")

    with tab_risk:
        lo, hi = st.slider("Yield range for the chart (%)", -2.0, 30.0, (max(-2.0, y * 100 - 4), y * 100 + 4), 0.25)
        pts = price_yield_curve(cf, lo / 100, hi / 100, 80)
        df = pd.DataFrame({"yield %": [p[0] * 100 for p in pts], "clean price": [p[1] for p in pts]}).set_index("yield %")
        st.line_chart(df)
        st.markdown("**Scenario analysis (dirty price change):** actual repricing vs duration-only and duration+convexity approximations.")
        sc = pd.DataFrame(scenario_table(cf, y))
        st.dataframe(sc.style.format({c: "{:.4f}" for c in sc.columns if c != "shift_bp"}),
                     use_container_width=True, hide_index=True)

with tab_batch:
    st.write("Price many bonds at once with the same JSON format as the CLI (`yield` **or** `clean_price` per bond).")
    sample = ROOT / "data" / "sample_bonds.json"
    up = st.file_uploader("Upload term sheets (JSON)", type="json")
    use_sample = st.checkbox("Use data/sample_bonds.json", value=up is None)
    raw = None
    if up is not None:
        raw = up.getvalue().decode("utf-8")
    elif use_sample and sample.exists():
        raw = sample.read_text()
    if raw:
        try:
            doc = json.loads(raw)
            bsettle = date.fromisoformat(doc["settlement_date"])
            rows, errs = [], []
            for b in doc["bonds"]:
                try:
                    o = price_one(b, bsettle)
                    rows.append({k: o[k] for k in ("isin", "yield", "clean_price", "accrued_interest",
                                                   "modified_duration", "convexity", "dv01")})
                except Exception as e:
                    errs.append({"isin": b.get("isin"), "error": str(e)})
            st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
            if errs:
                st.warning("Some term sheets were rejected (the rest were priced):")
                st.dataframe(pd.DataFrame(errs), use_container_width=True, hide_index=True)
        except Exception as e:
            st.error(f"Could not read that file: {e}")
