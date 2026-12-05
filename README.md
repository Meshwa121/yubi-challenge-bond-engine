# Yubi Challenge — Problem 1: High-Precision Bond Pricing Engine

Deterministic, high-throughput pricing of fixed-coupon bonds from term sheets: day-count conventions,
business-day-adjusted cash-flow schedules (stubs, EOM), clean/dirty price, accrued interest, yield solving,
duration/convexity/DV01, curve bootstrap, and a vectorised batch engine. Details in [SUBMISSION.md](SUBMISSION.md).

## Run (one command, < 3 min)
```bash
make run          # docker build + run: tests -> price sample term sheets -> quick benchmark
make run-local    # same without Docker:  pip install -r requirements.txt  first
```
Other targets: `make test`, `make bench` (full 1M-bond benchmark, ~20 s).

## Use as a library
```python
from datetime import date
from bondengine import Bond, DayCount, build_cashflows, clean_price, yield_from_clean_price, risk_metrics
b  = Bond("X", date(2026,6,15), date(2036,6,15), 0.0675, 2, DayCount.THIRTY_360_US)
cf = build_cashflows(b, date(2026,12,7))
p  = clean_price(cf, 0.069)                 # price from yield
y  = yield_from_clean_price(cf, p)          # yield from price (safeguarded Newton)
print(p, y, risk_metrics(cf, y)["modified_duration"])
```
CLI input: `data/sample_bonds.json` (`"yield"` **or** `"clean_price"` per bond). A bad term sheet is reported
in `errors` and never aborts the batch.

## Execution flow
```
term sheet -> Bond (validated) -> generate_periods (backward from maturity, cached)
          -> build_cashflows (exact Fraction year-fractions, cached) -> CashflowSet
          -> dirty/clean/accrued | yield solver | risk            (scalar path, float64)
          -> clean_price_decimal                                  (60-digit reference oracle)
          -> BatchEngine (bucketed padded matrices) -> reprice / re-solve / re-risk at array speed
```
Layout: `src/bondengine/{daycount,calendar,schedule,bond,pricing,risk,curve,elasticity,batch,cli}.py`,
`tests/` (unit, edge-case, property-based invariants), `benchmarks/bench.py`.

## Conventions
Street yield: `dirty = Σ CF_i / (1+y/f)^(i+w)`, `w = 1 − yf(period_start, settle)/yf(period)`; clean = dirty − accrued.
Coupon per period = `face × rate × yf(period)` so stubs and ACT/360-type bonds are exact. Redemption bullet.
Settlement must satisfy `issue ≤ settle < maturity`. Pinned dependencies: `requirements.txt`; base image pinned in `Dockerfile`.

```
## Dashboard 
pip install -r requirements-dashboard.txt
PYTHONPATH=src streamlit run dashboard/app.py        # Windows cmd: set PYTHONPATH=src first, then: python -m streamlit run dashboard/app.py

```
