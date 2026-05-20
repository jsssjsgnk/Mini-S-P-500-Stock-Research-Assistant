"""Validate collected latest-10-K corpus and chunk files."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


def safe_ticker_filename(ticker: str) -> str:
    return ticker.upper().strip().replace(".", "-").replace("/", "-")


def load_tickers(path: Path) -> list[dict[str, Any]]:
    return json.loads(path.read_text(encoding="utf-8"))


def validate(tickers_path: Path, filings_dir: Path, chunks_dir: Path) -> dict[str, Any]:
    records = load_tickers(tickers_path)
    results: list[dict[str, Any]] = []
    failures: dict[str, str] = {}
    for record in records:
        ticker = str(record["ticker"]).upper()
        safe = safe_ticker_filename(ticker)
        metadata_path = filings_dir / safe / "metadata.json"
        if not metadata_path.exists():
            failures[ticker] = "metadata missing"
            results.append({"ticker": ticker, "status": "failed", "failure_reason": "metadata missing"})
            continue
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        if metadata.get("status") != "collected":
            failures[ticker] = metadata.get("failure_reason") or "not collected"
        chunk_path = chunks_dir / f"{safe}.jsonl"
        chunk_count = 0
        if chunk_path.exists():
            with chunk_path.open("r", encoding="utf-8") as file:
                for line in file:
                    line = line.strip()
                    if not line:
                        continue
                    chunk = json.loads(line)
                    required = [
                        "ticker",
                        "company",
                        "cik",
                        "form",
                        "filing_year",
                        "filing_date",
                        "section",
                        "chunk_id",
                        "text",
                        "source_type",
                        "source_url",
                    ]
                    missing = [key for key in required if key not in chunk]
                    if missing:
                        failures[ticker] = f"chunk missing fields: {missing}"
                    chunk_count += 1
        results.append({**metadata, "chunk_count": chunk_count, "chunk_path": str(chunk_path.as_posix()) if chunk_path.exists() else None})

    collected = [item for item in results if item.get("status") == "collected"]
    summary = {
        "total_tickers": len(records),
        "latest_10k_found": len(collected),
        "fiscal_year_2025_filings_found": sum(1 for item in collected if item.get("filing_year") == 2025),
        "earlier_year_filings": sum(1 for item in collected if item.get("filing_year") and item.get("filing_year") < 2025),
        "later_year_filings": sum(1 for item in collected if item.get("filing_year") and item.get("filing_year") > 2025),
        "non_2025_latest_available_filings": sum(1 for item in collected if item.get("filing_year") != 2025),
        "item_1_extracted": sum(1 for item in collected if item.get("sections", {}).get("item_1_business", {}).get("available")),
        "item_1a_extracted": sum(1 for item in collected if item.get("sections", {}).get("item_1a_risk_factors", {}).get("available")),
        "item_7_extracted": sum(1 for item in collected if item.get("sections", {}).get("item_7_mda", {}).get("available")),
        "tickers_with_raw_filing_only": sum(1 for item in collected if item.get("raw_filing_only")),
        "failures": len(failures),
        "failure_tickers": failures,
        "chunk_files": sum(1 for item in results if item.get("chunk_path")),
        "total_chunks": sum(int(item.get("chunk_count", 0)) for item in results),
        "source_note": "The corpus uses the latest available SEC 10-K filings. It may include 2025 fiscal-year filings where available, but not every company necessarily has a 2025 10-K available.",
        "tickers": results,
    }
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate local latest-10-K corpus.")
    parser.add_argument("--tickers", default="data/tickers_sp500.json")
    parser.add_argument("--filings-dir", default="data/filings_10k")
    parser.add_argument("--chunks-dir", default="data/rag_chunks")
    parser.add_argument("--summary", default="data/filings_10k_collection_summary.json")
    args = parser.parse_args()

    summary = validate(Path(args.tickers), Path(args.filings_dir), Path(args.chunks_dir))
    Path(args.summary).write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: summary[key] for key in summary if key != "tickers"}, ensure_ascii=False, indent=2))
    if summary["failures"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
