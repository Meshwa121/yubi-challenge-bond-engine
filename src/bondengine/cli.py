"""CLI: python -m bondengine.cli --input data/sample_bonds.json --output out/results.json

Input JSON: {"settlement_date": "YYYY-MM-DD", "bonds": [{term sheet..., "yield": 0.07 | "clean_price": 98.5}]}
"""
from __future__ import annotations
import argparse
import json
import os
from datetime import date
from .bond import Bond
from .pricing import build_cashflows, clean_price, yield_from_clean_price, clean_price_decimal
from .risk import risk_metrics


def price_one(raw: dict, settle: date) -> dict:
    bond = Bond.from_dict(raw)
    cf = build_cashflows(bond, settle)
    if "yield" in raw and "clean_price" in raw:
        raise ValueError(f"{bond.isin}: give either 'yield' or 'clean_price', not both")
    if "yield" in raw:
        y = float(raw["yield"])
        clean = clean_price(cf, y)
    elif "clean_price" in raw:
        clean = float(raw["clean_price"])
        y = yield_from_clean_price(cf, clean)
    else:
        raise ValueError(f"{bond.isin}: need 'yield' or 'clean_price'")
    r = risk_metrics(cf, y)
    return {
        "isin": bond.isin, "yield": y, "clean_price": clean,
        "dirty_price": clean + cf.accrued, "accrued_interest": cf.accrued,
        "reference_clean_decimal": str(clean_price_decimal(cf, y).quantize(__import__("decimal").Decimal("1e-12"))),
        "modified_duration": r["modified_duration"], "macaulay_duration": r["macaulay_duration"],
        "convexity": r["convexity"], "dv01": r["dv01"],
        "cashflows": [{"date": d.isoformat(), "amount": a} for d, a in zip(cf.pay_dates, cf.amounts)],
    }


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--output", default="out/results.json")
    a = ap.parse_args(argv)
    doc = json.load(open(a.input))
    settle = date.fromisoformat(doc["settlement_date"])
    out, errors = [], []
    for raw in doc["bonds"]:
        try:
            out.append(price_one(raw, settle))
        except Exception as e:                       # one bad term sheet never kills the batch
            errors.append({"isin": raw.get("isin"), "error": str(e)})
    os.makedirs(os.path.dirname(a.output) or ".", exist_ok=True)
    json.dump({"settlement_date": doc["settlement_date"], "results": out, "errors": errors},
              open(a.output, "w"), indent=2)
    print(f"{'ISIN':<14}{'Yield%':>9}{'Clean':>11}{'Accrued':>10}{'ModDur':>9}{'DV01':>9}")
    for r in out:
        print(f"{r['isin']:<14}{r['yield']*100:>9.4f}{r['clean_price']:>11.5f}"
              f"{r['accrued_interest']:>10.5f}{r['modified_duration']:>9.4f}{r['dv01']:>9.5f}")
    for e in errors:
        print("ERROR", e)
    print(f"priced={len(out)} errors={len(errors)} -> {a.output}")
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
