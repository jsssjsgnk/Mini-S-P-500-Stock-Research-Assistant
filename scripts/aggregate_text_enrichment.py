"""Aggregate text-enrichment batch logs into summary JSON files."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


COUNT_KEYS = [
    "english_profiles_replaced",
    "english_research_notes_replaced",
    "chinese_profiles_updated",
    "chinese_research_notes_updated",
    "japanese_profiles_updated",
    "japanese_research_notes_updated",
]


def read_text_any_encoding(path: Path) -> str:
    data = path.read_bytes()
    for encoding in ("utf-8-sig", "utf-16", "utf-16-le", "utf-16-be"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


def load_log_json(path: Path) -> dict[str, Any] | None:
    text = read_text_any_encoding(path)
    start = text.find("{")
    end = text.rfind("}")
    if start < 0 or end <= start:
        return None
    return json.loads(text[start : end + 1])


def aggregate(logs_dir: Path) -> dict[str, Any]:
    result: dict[str, Any] = {
        "batches": [],
        "successful_tickers": [],
        "failed_tickers": {},
        "skipped_non_placeholder_tickers": [],
    }
    for key in COUNT_KEYS:
        result[key] = 0

    for path in sorted(logs_dir.glob("enrich_text_from_sec_batch_*.log")):
        data = load_log_json(path)
        if not data:
            continue
        successful = data.get("successful_tickers", [])
        failed = data.get("failed_tickers", {})
        skipped = data.get("skipped_non_placeholder_tickers", [])
        result["batches"].append(
            {
                "log": str(path),
                "offset": data.get("offset"),
                "limit": data.get("limit"),
                "successful_count": len(successful),
                "failed_count": len(failed),
                "skipped_count": len(skipped),
            }
        )
        for key in COUNT_KEYS:
            result[key] += int(data.get(key, 0))
        result["successful_tickers"].extend(successful)
        result["failed_tickers"].update(failed)
        result["skipped_non_placeholder_tickers"].extend(skipped)

    result["successful_ticker_count"] = len(set(result["successful_tickers"]))
    successful_set = set(result["successful_tickers"])
    result["failed_tickers"] = {
        ticker: reason
        for ticker, reason in result["failed_tickers"].items()
        if ticker not in successful_set
    }
    result["failed_ticker_count"] = len(result["failed_tickers"])
    result["skipped_non_placeholder_ticker_count"] = len(set(result["skipped_non_placeholder_tickers"]))
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="Aggregate text-enrichment logs.")
    parser.add_argument("--root", default=".")
    parser.add_argument("--logs-dir", default="logs")
    parser.add_argument("--summary", default="data/text_enrichment_summary.json")
    parser.add_argument("--creation-summary", default="data/text_dataset_creation_summary.json")
    args = parser.parse_args()

    root = Path(args.root)
    result = aggregate(root / args.logs_dir)
    summary_path = root / args.summary
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    creation_path = root / args.creation_summary
    if creation_path.exists():
        creation = json.loads(creation_path.read_text(encoding="utf-8"))
    else:
        creation = {}
    creation["enrichment_aggregate"] = result
    creation_path.parent.mkdir(parents=True, exist_ok=True)
    creation_path.write_text(json.dumps(creation, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(
        json.dumps(
            {
                "batches": len(result["batches"]),
                "successful_ticker_count": result["successful_ticker_count"],
                "failed_ticker_count": result["failed_ticker_count"],
                "english_profiles_replaced": result["english_profiles_replaced"],
                "english_research_notes_replaced": result["english_research_notes_replaced"],
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
