# Problem 1 – High-Precision Bond Pricing Engine
**Candidate Name:** [YOUR FULL NAME]
**Institution & Roll Identifier:** [COLLEGE | ROLL NO]
**GitHub Repository Link:** [URL]
**Target Commit Hash:** [SHA]

## 1. Problem Definition
Price fixed-coupon bonds deterministically and at high throughput from market data (yield or clean price, optional zero curve) and term-sheet conventions: day-count, frequency, stubs, EOM, business-day adjustment. Outputs: cash flows, accrued, clean/dirty price, yield, duration/convexity/DV01, and price sensitivity ("elasticity").

## 2. Solution Approach with use case
1. User supplies a settlement date and term sheets with `yield` or `clean_price` (JSON/CLI or Python API).
2. Each term sheet is validated, then its schedule and cash flows are built once and cached.
3. The engine returns price, yield, accrued, risk and a 60-digit Decimal reference price; bad inputs are isolated per bond.
4. On market ticks, `BatchEngine` reprices whole books without rebuilding schedules.

**Trade-offs:** exact `Fraction` year-fractions (cost: slow cold build) give bit-exact float/Decimal parity; bucketed padded matrices beat per-bond loops and avoid ragged-array overhead; floating-point Newton with bisection fallback trades a little code for guaranteed convergence.

## 3. User Interface
CLI (`python -m bondengine.cli`) printing a table plus JSON with cash flows; Python library API.

## 4. System Architecture & Technical Approach
Street convention: `P_dirty = Σ CF_i (1+y/f)^-(i+w)`, `w = 1 − yf(start,settle)/yf(period)`; coupon_i = face·rate·yf(period_i); clean = dirty − accrued. Supported: 30/360 US, 30E/360, ACT/360, ACT/365F, ACT/ACT ISDA and ICMA (reference periods handle stubs). Schedules roll backward from maturity (no day drift), modified-following/following/preceding adjustment.
Price is strictly decreasing and convex in `y` on (−f, ∞), so the root is unique; the solver keeps a bracket, takes Newton steps, and bisects when a step leaves the bracket or overflows. Risk is analytic (first/second derivative of the PV sum). `curve.py` bootstraps discount factors from par yields; `elasticity.py` fits isoelastic demand (log-log OLS) and gives the markup rule. Batch engine groups bonds by cash-flow count (powers of two) to cut padding waste.

## 5. Invariants, Concurrency & Edge Conditions
- Par bond prices at exactly 100 on a coupon date at y = coupon (all frequencies).
- Zero-coupon closed form; price strictly decreasing in yield; price→yield→price round trip ≤1e-8 (Hypothesis, 150 random bonds × all day-counts).
- Float vs Decimal price parity < 1e-10; batch vs scalar parity; analytic duration/convexity vs finite differences.
- Accrued zero on coupon dates, ≤ one coupon otherwise; cash-flow totals; dates sorted.
- Edge cases tested: leap years, Feb-29/28 month-end rules, 30/360 US Feb rules, stubs, EOM, weekend/holiday adjustment, negative yields, 0% coupon, 300+ period monthly bonds (overflow regression), unsolvable prices, invalid term sheets, settlement outside [issue, maturity).
- Engine is pure and side-effect free; caches are keyed by immutable frozen dataclasses (thread-safe reads).

## 6. Empirical Benchmarks
Env: Python 3.12.3, NumPy 2.5.4, Linux x86_64, **1 core**, seed 42; random bonds (3–25y, 6 day-counts, freq 1/2/4/12, coupon 0–12%, yield 0–14%); 5,000 unique term sheets tiled to 1M for the vectorised path.

| Metric | Result |
|---|---|
| Scalar price-from-yield latency (p50 / p95 / p99) | 2.9 / 13.2 / 17.1 µs |
| Scalar yield-from-price (p50 / p95 / p99) | 30.8 / 204 / 287 µs |
| Vectorised price | 2.1 M bonds/s (1M book in 0.47 s) |
| Vectorised yield solve | 112 k bonds/s, max error 2e-12 |
| Vectorised risk | 487 k bonds/s |
| Speed-up vs naive Python loop (price) | 9.2× |
| Cold cash-flow build | 1.9 k bonds/s |

## 7. Trade-Off Analysis & Scalability Limits
At 10× scale the bottleneck is the **cold cash-flow build** (pure-Python Fractions and date maths, ~0.5 ms/bond), not pricing. Remediation: vectorise date arithmetic with integer day-numbers, build in float with an exact audit sample, shard builds across processes, persist cash-flow matrices keyed by term-sheet hash. Next bottleneck: memory (padded matrices ~ N × width × 16 B); fix with chunked streaming and float32 for non-reference pricing. Not covered: amortising/floating/callable bonds, ex-dividend periods, long first stubs.

## 8. AI Assistance Audit Log
Tools: [LIST, e.g. Claude (chat) for scaffolding and test generation]. Flaws found:
1. **Wrong test expectation:** AI asserted 30/360 US Feb-28→Mar-31 = 60 days; correct is 30 (start last-Feb → d1=30, then d2=31→30). Diagnosed by hand-applying the ISDA rules; fixed the test, not the code.
2. **Overflow bug:** solver evaluated `v**e` at the lower yield bound (y/f=−0.9) → `OverflowError` for 300-period monthly bonds, found by Hypothesis. Fix: overflow ⇒ +∞ and bisect; regression test added.
3. **Performance design flaw:** first batch engine padded all bonds to the longest schedule (2.7× speed-up, slow solver). Profiled, bucketed by width → 9× and 22× faster solve.
