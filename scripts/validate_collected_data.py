"""Validate locally collected demo data without calling live APIs."""
from __future__ import annotations

import argparse
import csv
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from dateutil.parser import parse as parse_date


FINANCIAL_NUMERIC_FIELDS = [
    "revenue",
    "gross_profit",
    "operating_income",
    "net_income",
    "total_assets",
    "total_liabilities",
    "operating_cash_flow",
    "capital_expenditure",
    "free_cash_flow",
    "r_and_d_expense",
]


def load_tickers(path: Path) -> list[str]:
    records = json.loads(path.read_text(encoding="utf-8"))
    return [str(record["ticker"]).upper() for record in records]


def is_number_or_null(value: Any) -> bool:
    return value is None or (isinstance(value, (int, float)) and not isinstance(value, bool))


def validate_financials(root: Path, tickers: list[str]) -> list[str]:
    errors: list[str] = []
    financials_dir = root / "data" / "financials"
    for ticker in tickers:
        path = financials_dir / f"{ticker}.json"
        if not path.exists():
            errors.append(f"missing financial JSON: {path}")
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            errors.append(f"invalid financial JSON {path}: {exc}")
            continue
        if not data.get("source_note"):
            errors.append(f"missing source_note in {path}")
        for row_index, row in enumerate(data.get("years", [])):
            if not isinstance(row.get("fiscal_year"), int):
                errors.append(f"{path} row {row_index}: fiscal_year is not an integer")
            for field in FINANCIAL_NUMERIC_FIELDS:
                value = row.get(field)
                if isinstance(value, str) and value.strip().lower() == "placeholder":
                    errors.append(f"{path} row {row_index}: {field} is placeholder")
                if not is_number_or_null(value):
                    errors.append(f"{path} row {row_index}: {field} is not a number or null")
    return errors


def validate_prices(root: Path, tickers: list[str]) -> list[str]:
    errors: list[str] = []
    prices_dir = root / "data" / "prices"
    for ticker in tickers:
        path = prices_dir / f"{ticker}.csv"
        if not path.exists():
            errors.append(f"missing price CSV: {path}")
            continue
        with path.open("r", encoding="utf-8", newline="") as file:
            reader = csv.DictReader(file)
            if not reader.fieldnames or "source" not in reader.fieldnames:
                errors.append(f"missing source column in {path}")
                continue
            for row_index, row in enumerate(reader, start=2):
                date_value = row.get("date")
                close_value = row.get("close")
                try:
                    parse_date(str(date_value))
                except Exception:
                    errors.append(f"{path} row {row_index}: date is not parseable")
                try:
                    float(str(close_value))
                except Exception:
                    errors.append(f"{path} row {row_index}: close is not parseable")
    return errors


def validate_research_notes(root: Path) -> list[str]:
    errors: list[str] = []
    research_dir = root / "data" / "research_notes"
    if not research_dir.exists():
        return errors
    markers = ("Source Note", "来源说明", "出典説明")
    for path in research_dir.rglob("*.md"):
        text = path.read_text(encoding="utf-8")
        if not any(marker in text for marker in markers):
            errors.append(f"research note missing source note marker: {path}")
    return errors


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate local collected data files.")
    parser.add_argument("--root", default=".")
    parser.add_argument("--tickers", default="data/tickers.json")
    args = parser.parse_args()

    root = Path(args.root)
    tickers = load_tickers(root / args.tickers)
    errors = []
    errors.extend(validate_financials(root, tickers))
    errors.extend(validate_prices(root, tickers))
    errors.extend(validate_research_notes(root))

    if errors:
        print("[FAIL] validation errors:")
        for error in errors:
            print(f"- {error}")
        raise SystemExit(1)

    print(f"[OK] validation passed for {len(tickers)} tickers at {datetime.now(timezone.utc).isoformat()}")


if __name__ == "__main__":
    main()
