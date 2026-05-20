"""Validate local monthly historical price CSV coverage.

This validator does not call live APIs. It checks local CSV structure, date
coverage, duplicate dates, monotonic ordering, and whether a required month is
available for each ticker.
"""
from __future__ import annotations

import argparse
import csv
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from dateutil.parser import parse as parse_date


EXPECTED_COLUMNS = ["date", "open", "high", "low", "close", "adj_close", "volume"]
OPTIONAL_COLUMNS = ["source"]
SOURCE = "yfinance/Yahoo Finance public historical data"


def safe_ticker_filename(ticker: str) -> str:
    return ticker.upper().strip().replace(".", "-").replace("/", "-")


def load_tickers(path: Path) -> list[dict[str, Any]]:
    records = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(records, list):
        raise ValueError("tickers file must contain a JSON list")
    return records


def month_key(date_value: str) -> str | None:
    try:
        parsed = parse_date(date_value)
    except Exception:
        return None
    return f"{parsed.year:04d}-{parsed.month:02d}"


def expected_months(start_month: str, end_month: str) -> list[str]:
    start_year, start_mon = [int(part) for part in start_month.split("-")]
    end_year, end_mon = [int(part) for part in end_month.split("-")]
    months: list[str] = []
    year, mon = start_year, start_mon
    while (year, mon) <= (end_year, end_mon):
        months.append(f"{year:04d}-{mon:02d}")
        mon += 1
        if mon == 13:
            year += 1
            mon = 1
    return months


def validate_csv(path: Path, required_month: str) -> dict[str, Any]:
    result: dict[str, Any] = {
        "csv_exists": path.exists(),
        "csv_path": str(path),
        "rows": 0,
        "first_available_date": None,
        "last_available_date": None,
        "has_required_month": False,
        "gaps_after_required_month": [],
        "malformed": False,
        "malformed_reasons": [],
        "duplicate_dates": [],
        "non_monotonic_dates": False,
    }
    if not path.exists():
        return result

    dates: list[str] = []
    parsed_dates: list[str] = []
    seen: set[str] = set()
    duplicates: set[str] = set()

    try:
        with path.open("r", newline="", encoding="utf-8") as file:
            reader = csv.DictReader(file)
            fieldnames = reader.fieldnames or []
            missing_columns = [column for column in EXPECTED_COLUMNS if column not in fieldnames]
            if missing_columns:
                result["malformed"] = True
                result["malformed_reasons"].append(f"missing columns: {', '.join(missing_columns)}")

            for row_index, row in enumerate(reader, start=2):
                result["rows"] += 1
                date_value = (row.get("date") or "").strip()
                close_value = (row.get("close") or "").strip()
                if not date_value:
                    result["malformed"] = True
                    result["malformed_reasons"].append(f"row {row_index}: missing date")
                    continue
                try:
                    parsed = parse_date(date_value)
                    normalized_date = parsed.date().isoformat()
                except Exception:
                    result["malformed"] = True
                    result["malformed_reasons"].append(f"row {row_index}: unparseable date {date_value!r}")
                    continue
                if close_value:
                    try:
                        float(close_value)
                    except ValueError:
                        result["malformed"] = True
                        result["malformed_reasons"].append(f"row {row_index}: unparseable close {close_value!r}")
                dates.append(date_value)
                parsed_dates.append(normalized_date)
                if date_value in seen:
                    duplicates.add(date_value)
                seen.add(date_value)
    except OSError as exc:
        result["malformed"] = True
        result["malformed_reasons"].append(str(exc))

    if parsed_dates:
        sorted_dates = sorted(parsed_dates)
        result["first_available_date"] = sorted_dates[0]
        result["last_available_date"] = sorted_dates[-1]
        result["has_required_month"] = any(date.startswith(required_month) for date in parsed_dates)
        result["duplicate_dates"] = sorted(duplicates)
        result["non_monotonic_dates"] = parsed_dates != sorted_dates

        last_month = month_key(sorted_dates[-1])
        if last_month and last_month >= required_month:
            available_months = {date[:7] for date in parsed_dates}
            result["gaps_after_required_month"] = [
                month for month in expected_months(required_month, last_month) if month not in available_months
            ]

    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate local historical price CSV files.")
    parser.add_argument("--tickers", default="data/tickers_sp500.json")
    parser.add_argument("--prices-dir", default="data/prices")
    parser.add_argument("--required-month", default="2025-10")
    parser.add_argument("--summary", default="data/prices_collection_summary.json")
    args = parser.parse_args()

    tickers = load_tickers(Path(args.tickers))
    prices_dir = Path(args.prices_dir)
    results: list[dict[str, Any]] = []

    for record in tickers:
        ticker = str(record["ticker"]).upper()
        safe_ticker = safe_ticker_filename(ticker)
        safe_path = prices_dir / f"{safe_ticker}.csv"
        raw_path = prices_dir / f"{ticker}.csv"
        path = safe_path if safe_path.exists() else raw_path
        result = validate_csv(path, args.required_month)
        result.update({"ticker": ticker, "safe_ticker": safe_ticker})
        results.append(result)

    found = [item for item in results if item["csv_exists"]]
    first_dates = [item["first_available_date"] for item in found if item["first_available_date"]]
    last_dates = [item["last_available_date"] for item in found if item["last_available_date"]]
    summary = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source": SOURCE,
        "schema": EXPECTED_COLUMNS + OPTIONAL_COLUMNS,
        "required_month": args.required_month,
        "total_tickers": len(results),
        "csv_files_found": len(found),
        "missing_csv_files": [item["ticker"] for item in results if not item["csv_exists"]],
        "earliest_date": min(first_dates) if first_dates else None,
        "latest_date": max(last_dates) if last_dates else None,
        "tickers_with_required_month_data": [item["ticker"] for item in results if item["has_required_month"]],
        "tickers_missing_required_month_data": [item["ticker"] for item in results if not item["has_required_month"]],
        "empty_or_header_only_csv_files": [item["ticker"] for item in results if item["csv_exists"] and item["rows"] == 0],
        "malformed_csv_files": [item["ticker"] for item in results if item["malformed"]],
        "tickers_with_duplicate_dates": [item["ticker"] for item in results if item["duplicate_dates"]],
        "tickers_with_non_monotonic_dates": [item["ticker"] for item in results if item["non_monotonic_dates"]],
        "tickers_with_gaps_after_required_month": [
            item["ticker"] for item in results if item["gaps_after_required_month"]
        ],
        "results": results,
        "source_note": (
            "Validation is based on local CSV files only. Missing prices are reported and not fabricated."
        ),
    }

    summary_path = Path(args.summary)
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: value for key, value in summary.items() if key != "results"}, ensure_ascii=False, indent=2))

    if summary["missing_csv_files"] or summary["malformed_csv_files"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
