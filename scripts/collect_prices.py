"""Collect monthly historical OHLCV CSV files with yfinance.

This script is intentionally separate from app runtime. If data is unavailable,
it writes header-only CSV files and does not fabricate prices.
"""
from __future__ import annotations

import argparse
import csv
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


HEADER = ["date", "open", "high", "low", "close", "adj_close", "volume", "source"]
SOURCE = "yfinance/Yahoo Finance public historical data"


def safe_ticker_filename(ticker: str) -> str:
    return ticker.upper().strip().replace(".", "-").replace("/", "-")


def yfinance_symbol(ticker: str) -> str:
    return ticker.upper().replace(".", "-").replace("/", "-")


def load_tickers(path: Path) -> list[dict[str, Any]]:
    records = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(records, list):
        raise ValueError("tickers file must contain a JSON list")
    return records


def write_header_only(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as file:
        csv.writer(file).writerow(HEADER)


def scalar(value: Any) -> Any:
    if hasattr(value, "item"):
        try:
            return value.item()
        except Exception:
            return value
    return value


def clean_number(value: Any) -> Any:
    value = scalar(value)
    if value is None:
        return ""
    try:
        if value != value:
            return ""
    except Exception:
        return ""
    return value


def write_price_rows(path: Path, dataframe: Any) -> int:
    if hasattr(dataframe.columns, "nlevels") and dataframe.columns.nlevels > 1:
        dataframe.columns = [col[0] if isinstance(col, tuple) else col for col in dataframe.columns]

    path.parent.mkdir(parents=True, exist_ok=True)
    rows_written = 0
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(HEADER)
        for index, row in dataframe.iterrows():
            date_value = index.date().isoformat() if hasattr(index, "date") else str(index)[:10]
            writer.writerow(
                [
                    date_value,
                    clean_number(row.get("Open")),
                    clean_number(row.get("High")),
                    clean_number(row.get("Low")),
                    clean_number(row.get("Close")),
                    clean_number(row.get("Adj Close")),
                    clean_number(row.get("Volume")),
                    SOURCE,
                ]
            )
            rows_written += 1
    return rows_written


def inspect_csv(path: Path, required_month: str) -> dict[str, Any]:
    dates: list[str] = []
    rows = 0
    malformed = False
    duplicate_dates: list[str] = []
    seen: set[str] = set()
    try:
        with path.open("r", newline="", encoding="utf-8") as file:
            reader = csv.DictReader(file)
            if reader.fieldnames is None:
                malformed = True
            else:
                missing_columns = [column for column in HEADER if column not in reader.fieldnames]
                malformed = bool(missing_columns)
            for row in reader:
                rows += 1
                date_value = (row.get("date") or "").strip()
                if not date_value:
                    malformed = True
                    continue
                dates.append(date_value)
                if date_value in seen:
                    duplicate_dates.append(date_value)
                seen.add(date_value)
    except OSError:
        malformed = True

    sorted_dates = sorted(dates)
    return {
        "rows": rows,
        "first_available_date": sorted_dates[0] if sorted_dates else None,
        "last_available_date": sorted_dates[-1] if sorted_dates else None,
        "has_required_month": any(date.startswith(required_month) for date in dates),
        "malformed": malformed,
        "duplicate_dates": sorted(set(duplicate_dates)),
        "non_monotonic_dates": dates != sorted_dates,
    }


def write_summary(summary_path: Path, results: list[dict[str, Any]], required_month: str) -> None:
    found = [item for item in results if item["csv_exists"]]
    first_dates = [item["first_available_date"] for item in found if item["first_available_date"]]
    last_dates = [item["last_available_date"] for item in found if item["last_available_date"]]
    summary = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source": SOURCE,
        "schema": HEADER,
        "required_month": required_month,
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
        "results": results,
        "source_note": (
            "Monthly historical prices were collected with yfinance/Yahoo Finance public historical data "
            "for educational demo use. Missing prices are not fabricated."
        ),
    }
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def write_prices_readme(out_dir: Path) -> None:
    (out_dir / "README.md").write_text(
        "# Historical Price Data\n\n"
        "These CSV files contain local monthly historical price data collected separately for the course demo.\n\n"
        "## Source\n\n"
        "- Source access method: `yfinance`.\n"
        "- Underlying public data source: Yahoo Finance public historical data when available.\n"
        "- `yfinance` is not an official Yahoo product.\n"
        f"- The source column in each CSV is: `{SOURCE}`.\n\n"
        "## Limitations\n\n"
        "- Data is not real-time.\n"
        "- Data is for educational demo use only.\n"
        "- Data is not suitable for trading or investment decisions.\n"
        "- The FastAPI app does not call yfinance, Yahoo Finance, or any other live price API during normal runtime.\n"
        "- If a download fails, the CSV file should contain headers only. Missing prices must not be invented.\n\n"
        "## Schema\n\n"
        "```text\n"
        "date,open,high,low,close,adj_close,volume,source\n"
        "```\n",
        encoding="utf-8",
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Collect monthly historical prices with yfinance.")
    parser.add_argument("--tickers", default="data/tickers.json")
    parser.add_argument("--out", default="data/prices")
    parser.add_argument("--period", default="5y")
    parser.add_argument("--start", default=None, help="Optional YYYY-MM-DD start date. Overrides --period when set.")
    parser.add_argument("--end", default=None, help="Optional YYYY-MM-DD exclusive end date passed to yfinance.")
    parser.add_argument("--interval", default="1mo")
    parser.add_argument("--summary", default="data/prices_collection_summary.json")
    parser.add_argument("--require-month", default="2025-10")
    args = parser.parse_args()

    tickers = load_tickers(Path(args.tickers))
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    write_prices_readme(out_dir)
    results: list[dict[str, Any]] = []

    try:
        import yfinance as yf
    except Exception as exc:
        print(f"[WARN] yfinance is unavailable: {exc}")
        for record in tickers:
            ticker = str(record["ticker"]).upper()
            out_path = out_dir / f"{safe_ticker_filename(ticker)}.csv"
            write_header_only(out_path)
            info = inspect_csv(out_path, args.require_month)
            results.append({"ticker": ticker, "safe_ticker": safe_ticker_filename(ticker), "csv_path": str(out_path), "csv_exists": True, "status": "header_only", **info})
            print(f"[WARN] {ticker}: wrote header-only CSV")
        write_summary(Path(args.summary), results, args.require_month)
        return

    for record in tickers:
        ticker = str(record["ticker"]).upper()
        safe_ticker = safe_ticker_filename(ticker)
        out_path = out_dir / f"{safe_ticker}.csv"
        try:
            yf_symbol = yfinance_symbol(ticker)
            download_kwargs = {
                "interval": args.interval,
                "auto_adjust": False,
                "progress": False,
                "threads": False,
            }
            if args.start:
                download_kwargs["start"] = args.start
                if args.end:
                    download_kwargs["end"] = args.end
            else:
                download_kwargs["period"] = args.period
                if args.end:
                    download_kwargs["end"] = args.end
            dataframe = yf.download(yf_symbol, **download_kwargs)
            if dataframe is None or dataframe.empty:
                write_header_only(out_path)
                info = inspect_csv(out_path, args.require_month)
                results.append({"ticker": ticker, "safe_ticker": safe_ticker, "yf_symbol": yf_symbol, "csv_path": str(out_path), "csv_exists": True, "status": "header_only", **info})
                print(f"[WARN] {ticker}: no price data; wrote header-only CSV")
                continue

            rows = write_price_rows(out_path, dataframe)
            info = inspect_csv(out_path, args.require_month)
            results.append({"ticker": ticker, "safe_ticker": safe_ticker, "yf_symbol": yf_symbol, "csv_path": str(out_path), "csv_exists": True, "status": "ok", **info})
            print(f"[OK] {ticker}: wrote {out_path}; rows={rows}; yf_symbol={yf_symbol}; source={SOURCE}")
        except Exception as exc:
            write_header_only(out_path)
            info = inspect_csv(out_path, args.require_month)
            results.append({"ticker": ticker, "safe_ticker": safe_ticker, "csv_path": str(out_path), "csv_exists": True, "status": "header_only", "error": str(exc), **info})
            print(f"[WARN] {ticker}: download failed ({exc}); wrote header-only CSV")

    write_summary(Path(args.summary), results, args.require_month)


if __name__ == "__main__":
    main()
