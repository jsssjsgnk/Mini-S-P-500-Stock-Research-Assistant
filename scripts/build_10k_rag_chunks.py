"""Build JSONL RAG chunks from collected 10-K sections."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any


SECTION_ORDER = ["item_1_business", "item_1a_risk_factors", "item_7_mda"]


def chunk_text(text: str, max_chars: int = 2400, overlap: int = 250) -> list[str]:
    cleaned = re.sub(r"\s+", " ", text).strip()
    if not cleaned:
        return []
    chunks: list[str] = []
    start = 0
    while start < len(cleaned):
        end = min(len(cleaned), start + max_chars)
        if end < len(cleaned):
            split = max(cleaned.rfind(". ", start, end), cleaned.rfind("; ", start, end), cleaned.rfind(" ", start, end))
            if split > start + 800:
                end = split + 1
        chunks.append(cleaned[start:end].strip())
        if end >= len(cleaned):
            break
        start = max(0, end - overlap)
    return [chunk for chunk in chunks if chunk]


def build_chunks_for_ticker(ticker_dir: Path, out_dir: Path) -> dict[str, Any]:
    metadata_path = ticker_dir / "metadata.json"
    if not metadata_path.exists():
        return {"ticker": ticker_dir.name, "status": "missing_metadata", "chunks": 0}
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    ticker = metadata.get("ticker")
    safe_ticker = metadata.get("safe_ticker") or ticker_dir.name
    out_path = out_dir / f"{safe_ticker}.jsonl"
    out_dir.mkdir(parents=True, exist_ok=True)
    chunks_written = 0
    with out_path.open("w", encoding="utf-8", newline="\n") as output:
        for section_key in SECTION_ORDER:
            section = metadata.get("sections", {}).get(section_key, {})
            if not section.get("available") or not section.get("path"):
                continue
            section_path = Path(section["path"])
            if not section_path.exists():
                section_path = ticker_dir / "sections" / f"{section_key}.txt"
            if not section_path.exists():
                continue
            text = section_path.read_text(encoding="utf-8", errors="replace")
            for index, chunk in enumerate(chunk_text(text), start=1):
                row = {
                    "ticker": ticker,
                    "company": metadata.get("company"),
                    "cik": metadata.get("cik"),
                    "form": metadata.get("form"),
                    "filing_year": metadata.get("filing_year"),
                    "filing_date": metadata.get("filing_date"),
                    "section": section.get("label") or section_key,
                    "chunk_id": f"{safe_ticker}-{section_key}-{index}",
                    "text": chunk,
                    "source_type": metadata.get("source_type", "SEC EDGAR latest available Form 10-K"),
                    "source_url": metadata.get("source_url"),
                }
                output.write(json.dumps(row, ensure_ascii=False) + "\n")
                chunks_written += 1
    return {"ticker": ticker, "safe_ticker": safe_ticker, "status": "ok", "chunks": chunks_written, "path": str(out_path.as_posix())}


def main() -> None:
    parser = argparse.ArgumentParser(description="Build JSONL chunks from collected 10-K sections.")
    parser.add_argument("--filings-dir", default="data/filings_10k")
    parser.add_argument("--out", default="data/rag_chunks")
    parser.add_argument("--summary", default="data/rag_chunks_build_summary.json")
    args = parser.parse_args()

    filings_dir = Path(args.filings_dir)
    out_dir = Path(args.out)
    results = [build_chunks_for_ticker(path, out_dir) for path in sorted(filings_dir.iterdir()) if path.is_dir()]
    summary = {
        "ticker_dirs": len(results),
        "chunk_files": sum(1 for item in results if item.get("status") == "ok"),
        "total_chunks": sum(int(item.get("chunks", 0)) for item in results),
        "zero_chunk_files": [item.get("ticker") for item in results if item.get("status") == "ok" and int(item.get("chunks", 0)) == 0],
        "results": results,
    }
    Path(args.summary).write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: summary[key] for key in summary if key != "results"}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
