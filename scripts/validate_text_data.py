"""Validate local company profile and research-note Markdown datasets."""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


LANGUAGES = ("en", "zh", "ja")
DATASETS = ("profiles", "research_notes")
SOURCE_MARKERS = {"en": "## Source Note", "zh": "## 来源说明", "ja": "## 出典説明"}
PLACEHOLDER_MARKERS = (
    "This placeholder file was created",
    "Local verified profile text is not available yet",
    "Local verified research-note text is not available yet",
    "该占位文件用于保持本地数据结构完整",
    "该公司的本地已验证",
    "このプレースホルダーはローカルデータ構造を完全に保つため",
    "この企業の検証済みローカル",
)
PROHIBITED = (
    "strong buy",
    "price target",
    "you should buy",
    "you should sell",
    "guaranteed return",
    "risk-free",
    "强烈买入",
    "目标价",
    "你应该买入",
    "你应该卖出",
    "保证收益",
    "无风险",
    "強い買い",
    "目標株価",
    "買うべき",
    "売るべき",
    "保証された利益",
    "リスクなし",
)
MIN_NON_PLACEHOLDER_LENGTH = {"en": 700, "zh": 300, "ja": 350}


def safe_ticker_filename(ticker: str) -> str:
    return ticker.upper().strip().replace(".", "-").replace("/", "-")


def load_tickers(path: Path) -> list[dict[str, Any]]:
    records = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(records, list):
        raise ValueError("ticker file must contain a JSON list")
    return records


def is_placeholder(text: str) -> bool:
    return any(marker in text for marker in PLACEHOLDER_MARKERS)


def validate(root: Path, ticker_path: Path) -> tuple[dict[str, Any], list[str]]:
    records = load_tickers(ticker_path)
    errors: list[str] = []
    summary: dict[str, Any] = {
        "validated_at": datetime.now(timezone.utc).isoformat(),
        "tickers": len(records),
        "profile_files": 0,
        "research_note_files": 0,
        "english_profile_count": 0,
        "chinese_profile_count": 0,
        "japanese_profile_count": 0,
        "english_research_note_count": 0,
        "chinese_research_note_count": 0,
        "japanese_research_note_count": 0,
        "verified_summaries": 0,
        "manual_verification_placeholders": 0,
        "missing_files": [],
        "prohibited_hits": [],
        "too_short_non_placeholder_files": [],
    }

    language_count_keys = {
        ("profiles", "en"): "english_profile_count",
        ("profiles", "zh"): "chinese_profile_count",
        ("profiles", "ja"): "japanese_profile_count",
        ("research_notes", "en"): "english_research_note_count",
        ("research_notes", "zh"): "chinese_research_note_count",
        ("research_notes", "ja"): "japanese_research_note_count",
    }

    for record in records:
        ticker = safe_ticker_filename(str(record["ticker"]))
        for dataset in DATASETS:
            for language in LANGUAGES:
                path = root / "data" / dataset / language / f"{ticker}.md"
                if not path.exists():
                    message = f"missing file: {path}"
                    errors.append(message)
                    summary["missing_files"].append(str(path))
                    continue

                text = path.read_text(encoding="utf-8")
                if SOURCE_MARKERS[language] not in text:
                    errors.append(f"missing source marker {SOURCE_MARKERS[language]}: {path}")

                lowered = text.lower()
                for phrase in PROHIBITED:
                    if phrase.lower() in lowered:
                        hit = f"{path}: {phrase}"
                        errors.append(f"prohibited phrase found: {hit}")
                        summary["prohibited_hits"].append(hit)

                if dataset == "profiles":
                    summary["profile_files"] += 1
                else:
                    summary["research_note_files"] += 1
                summary[language_count_keys[(dataset, language)]] += 1

                placeholder = is_placeholder(text)
                if placeholder:
                    summary["manual_verification_placeholders"] += 1
                else:
                    if len(text.strip()) < MIN_NON_PLACEHOLDER_LENGTH[language]:
                        message = f"non-placeholder file is too short: {path}"
                        errors.append(message)
                        summary["too_short_non_placeholder_files"].append(str(path))
                    summary["verified_summaries"] += 1

    return summary, errors


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate local text datasets.")
    parser.add_argument("--root", default=".")
    parser.add_argument("--tickers", default="data/tickers_sp500.json")
    parser.add_argument("--summary", default="data/text_data_validation_summary.json")
    args = parser.parse_args()

    root = Path(args.root)
    summary, errors = validate(root, root / args.tickers)
    summary_path = root / args.summary
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(json.dumps(summary, ensure_ascii=False, indent=2))
    if errors:
        print("[FAIL] text validation errors:")
        for error in errors:
            print(f"- {error}")
        raise SystemExit(1)
    print("[OK] text validation passed")


if __name__ == "__main__":
    main()
