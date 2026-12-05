"""Benchmarks. Usage: python benchmarks/bench.py [--quick]
Reports: scalar latency percentiles, vectorised throughput, speed-up vs naive loop, environment."""
import argparse, json, os, platform, statistics, sys, time
from datetime import date
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from bondengine import Bond, DayCount, BatchEngine, build_cashflows, clean_price, yield_from_clean_price, risk_metrics
from bondengine.pricing import build_cashflows as _bc

SETTLE, SEED = date(2026, 12, 7), 42


def make_bonds(n, rng):
    dcs, out = list(DayCount), []
    while len(out) < n:
        iss = date(2020 + int(rng.integers(0, 6)), int(rng.integers(1, 13)), int(rng.integers(1, 29)))
        mat = date(iss.year + int(rng.integers(3, 25)), iss.month, iss.day)
        if iss <= SETTLE < mat:
            out.append(Bond(f"B{len(out)}", iss, mat, float(rng.uniform(0.0, 0.12)),
                            int(rng.choice([1, 2, 4, 12])), dcs[int(rng.integers(0, len(dcs)))]))
    return out


def pct(xs, q):
    return float(np.percentile(xs, q))


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--quick", action="store_true")
    q = ap.parse_args().quick
    n_unique, n_total, n_scalar = (1_000, 100_000, 1_000) if q else (5_000, 1_000_000, 5_000)
    rng = np.random.default_rng(SEED)
    bonds = make_bonds(n_unique, rng)
    res = {"env": {"python": platform.python_version(), "numpy": np.__version__, "platform": platform.platform(),
                   "cpu": platform.processor() or "n/a", "cores": os.cpu_count(), "seed": SEED, "settle": str(SETTLE),
                   "bonds_unique": n_unique, "bonds_total_vectorised": n_total,
                   "note": "random term sheets: 3-25y, 6 day-counts, freq 1/2/4/12, coupon 0-12%, yield -0..14%"}}

    # 1) cash-flow construction (cold: schedules + exact Fractions) -- the expensive, once-per-bond step
    _bc.cache_clear()
    t = time.perf_counter(); [build_cashflows(b, SETTLE) for b in bonds[:n_scalar]]; dt = time.perf_counter() - t
    res["cashflow_build_cold"] = {"bonds_per_sec": n_scalar / dt, "mean_us": dt / n_scalar * 1e6}

    # 2) scalar hot-path latency (cash flows cached)
    cfs = [build_cashflows(b, SETTLE) for b in bonds[:n_scalar]]
    ys = rng.uniform(0.0, 0.14, len(cfs))
    lat_p, lat_y = [], []
    for cf, y in zip(cfs, ys):
        t = time.perf_counter_ns(); p = clean_price(cf, float(y)); lat_p.append((time.perf_counter_ns() - t) / 1e3)
        t = time.perf_counter_ns(); yield_from_clean_price(cf, p); lat_y.append((time.perf_counter_ns() - t) / 1e3)
    res["scalar_latency_us"] = {k: {"p50": pct(v, 50), "p95": pct(v, 95), "p99": pct(v, 99)}
                                for k, v in (("price_from_yield", lat_p), ("yield_from_price", lat_y))}
    t = time.perf_counter(); [risk_metrics(cf, float(y)) for cf, y in zip(cfs, ys)]; dt = time.perf_counter() - t
    res["scalar_risk_bonds_per_sec"] = len(cfs) / dt
    res["baseline_naive_loop_price_bonds_per_sec"] = 1e6 / statistics.mean(lat_p)

    # 3) vectorised hot path
    eng = BatchEngine.from_bonds(bonds, SETTLE).tile(n_total // n_unique)
    y = np.tile(rng.uniform(0.0, 0.14, n_unique), n_total // n_unique)
    def timeit(fn, reps=3):
        best = 1e9
        for _ in range(reps):
            t = time.perf_counter(); out = fn(); best = min(best, time.perf_counter() - t)
        return best, out
    t_p, clean = timeit(lambda: eng.clean(y))
    t_s, ysol = timeit(lambda: eng.solve_yield(clean), reps=1)
    t_r, _ = timeit(lambda: eng.risk(y))
    res["vectorised"] = {"price_bonds_per_sec": n_total / t_p, "yield_solve_bonds_per_sec": n_total / t_s,
                         "risk_bonds_per_sec": n_total / t_r, "max_abs_yield_error": float(np.max(np.abs(ysol - y))),
                         "speedup_price_vs_naive_loop": (n_total / t_p) / res["baseline_naive_loop_price_bonds_per_sec"]}
    res["vectorised"]["full_reprice_1M_seconds_est"] = 1e6 / res["vectorised"]["price_bonds_per_sec"]
    os.makedirs(os.path.dirname(__file__) or ".", exist_ok=True)
    out = os.path.join(os.path.dirname(__file__), "results_quick.json" if q else "results.json")
    json.dump(res, open(out, "w"), indent=2)
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
