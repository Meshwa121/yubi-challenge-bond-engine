import json
from bondengine.cli import main


def test_cli_end_to_end_and_error_isolation(tmp_path):
    inp = tmp_path / "in.json"
    inp.write_text(json.dumps({"settlement_date": "2026-12-07", "bonds": [
        {"isin": "OK", "issue_date": "2025-01-01", "maturity_date": "2030-01-01", "coupon_rate": 0.05, "yield": 0.05},
        {"isin": "BAD", "issue_date": "2025-01-01", "maturity_date": "2020-01-01", "coupon_rate": 0.05, "yield": 0.05},
        {"isin": "BOTH", "issue_date": "2025-01-01", "maturity_date": "2030-01-01", "coupon_rate": 0.05, "yield": 0.05, "clean_price": 99}]}))
    out = tmp_path / "o.json"
    assert main(["--input", str(inp), "--output", str(out)]) == 1      # errors reported, batch survives
    d = json.loads(out.read_text())
    assert [r["isin"] for r in d["results"]] == ["OK"] and len(d["errors"]) == 2


def test_sample_data_prices_without_errors(tmp_path):
    assert main(["--input", "data/sample_bonds.json", "--output", str(tmp_path / "r.json")]) == 0
