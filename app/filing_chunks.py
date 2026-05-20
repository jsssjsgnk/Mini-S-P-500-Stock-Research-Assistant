import json
from pathlib import Path

from app.ticker_db import safe_ticker_filename


DATA_DIR = Path(__file__).resolve().parent.parent / "data"
RAG_CHUNKS_DIR = DATA_DIR / "rag_chunks"


def normalize_section_name(section: str) -> str:
    clean = " ".join((section or "").replace("&amp;", "&").split())
    lowered = clean.lower()
    if "1a" in lowered and "risk" in lowered:
        return "Item 1A. Risk Factors"
    if ("item 1" in lowered or lowered == "business") and "risk" not in lowered:
        return "Item 1. Business"
    if "7" in lowered and ("management" in lowered or "md&a" in lowered or "discussion" in lowered):
        return "Item 7. MD&A"
    if "risk" in lowered:
        return "Item 1A. Risk Factors"
    if "business" in lowered:
        return "Item 1. Business"
    if "md&a" in lowered or "management" in lowered:
        return "Item 7. MD&A"
    return clean or "Unknown Section"


def is_valid_chunk(chunk: dict) -> bool:
    if not isinstance(chunk, dict):
        return False
    text = str(chunk.get("text") or "").strip()
    return bool(text and len(text) >= 40)


def _normalize_chunk(raw_chunk: dict, ticker: str, index: int) -> dict:
    safe_ticker = safe_ticker_filename(ticker)
    normalized = dict(raw_chunk)
    normalized["ticker"] = str(raw_chunk.get("ticker") or ticker).upper()
    normalized["company"] = str(raw_chunk.get("company") or "")
    normalized["form"] = str(raw_chunk.get("form") or "10-K")
    normalized["section"] = normalize_section_name(str(raw_chunk.get("section") or ""))
    normalized["chunk_id"] = str(raw_chunk.get("chunk_id") or f"{safe_ticker}_10k_{index:04d}")
    normalized["text"] = str(raw_chunk.get("text") or "").strip()
    normalized["source_type"] = str(raw_chunk.get("source_type") or "SEC EDGAR 10-K")
    normalized["source_url"] = str(raw_chunk.get("source_url") or "")
    normalized["filing_date"] = str(raw_chunk.get("filing_date") or "")
    try:
        normalized["filing_year"] = int(raw_chunk.get("filing_year")) if raw_chunk.get("filing_year") is not None else None
    except (TypeError, ValueError):
        normalized["filing_year"] = None
    return normalized


def load_10k_chunks(ticker: str) -> list[dict]:
    safe_ticker = safe_ticker_filename(ticker)
    path = RAG_CHUNKS_DIR / f"{safe_ticker}.jsonl"
    if not path.exists():
        return []

    chunks = []
    try:
        with path.open("r", encoding="utf-8") as file:
            for index, line in enumerate(file, start=1):
                line = line.strip()
                if not line:
                    continue
                try:
                    raw_chunk = json.loads(line)
                except json.JSONDecodeError:
                    continue
                normalized = _normalize_chunk(raw_chunk, ticker, index)
                if is_valid_chunk(normalized):
                    chunks.append(normalized)
    except OSError:
        return []
    return chunks


def available_10k_sections(ticker: str) -> list[str]:
    sections = []
    seen = set()
    for chunk in load_10k_chunks(ticker):
        section = normalize_section_name(chunk.get("section", ""))
        key = section.lower()
        if key not in seen:
            seen.add(key)
            sections.append(section)
    return sections
