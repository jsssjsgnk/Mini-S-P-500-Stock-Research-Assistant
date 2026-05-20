"""Collect latest available SEC 10-K filing text for local RAG corpus.

This script does not recollect financial JSON or price CSV data. It uses SEC
EDGAR submissions metadata to find the latest Form 10-K, downloads the primary
filing document, caches the raw HTML and converted text, and extracts common
10-K sections where possible.
"""
from __future__ import annotations

import argparse
import html
import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import requests
from bs4 import BeautifulSoup


SEC_TICKER_CIK_URL = "https://www.sec.gov/files/company_tickers.json"
SEC_SUBMISSIONS_URL = "https://data.sec.gov/submissions/CIK{cik}.json"
SEC_ARCHIVE_URL = "https://www.sec.gov/Archives/edgar/data/{cik_int}/{accession}/{document}"

SECTION_DEFS = {
    "item_1_business": {
        "label": "Item 1. Business",
        "starts": [r"item\s+1[\.\-\s]+business", r"item\s+1\s+business"],
        "ends": [r"item\s+1a[\.\-\s]+risk\s+factors", r"item\s+1a\s+risk\s+factors"],
        "fallback_starts": [r"description\s+of\s+business", r"general\s+business\s+description"],
    },
    "item_1a_risk_factors": {
        "label": "Item 1A. Risk Factors",
        "starts": [r"item\s+1a[\.\-\s]+risk\s+factors", r"item\s+1a\s+risk\s+factors"],
        "ends": [r"item\s+1b[\.\-\s]+", r"item\s+1c[\.\-\s]+", r"item\s+2[\.\-\s]+properties", r"item\s+2\s+properties"],
        "fallback_starts": [r"the\s+following\s+risks", r"risk\s+factors", r"risks\s+and\s+uncertainties"],
    },
    "item_7_mda": {
        "label": "Item 7. Management's Discussion and Analysis",
        "starts": [
            r"item\s+7[\.\-\s]+management['’]?\s*s\s+discussion\s+and\s+analysis",
            r"item\s+7\s+management['’]?\s*s\s+discussion\s+and\s+analysis",
            r"management['’]?\s*s\s+discussion\s+and\s+analysis\s+of\s+financial\s+condition",
        ],
        "ends": [r"item\s+7a[\.\-\s]+", r"item\s+8[\.\-\s]+financial\s+statements", r"item\s+8\s+financial\s+statements"],
        "fallback_starts": [r"management['’]?\s*s\s+discussion\s+and\s+analysis"],
    },
}


def safe_ticker_filename(ticker: str) -> str:
    return ticker.upper().strip().replace(".", "-").replace("/", "-")


def sec_headers(user_agent: str) -> dict[str, str]:
    return {"User-Agent": user_agent, "Accept": "application/json,text/html,*/*"}


def load_tickers(path: Path) -> list[dict[str, Any]]:
    records = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(records, list):
        raise ValueError("ticker file must contain a JSON list")
    return records


def ticker_lookup_keys(ticker: str) -> list[str]:
    normalized = ticker.upper()
    keys = [normalized]
    if "." in normalized:
        keys.append(normalized.replace(".", "-"))
    if "/" in normalized:
        keys.append(normalized.replace("/", "-"))
        keys.append(normalized.replace("/", "."))
    return list(dict.fromkeys(keys))


def fetch_cik_map(session: requests.Session, user_agent: str) -> dict[str, str]:
    response = session.get(SEC_TICKER_CIK_URL, headers=sec_headers(user_agent), timeout=30)
    response.raise_for_status()
    mapping: dict[str, str] = {}
    for item in response.json().values():
        ticker = str(item.get("ticker", "")).upper()
        cik = str(item.get("cik_str", "")).zfill(10)
        if ticker and cik:
            mapping[ticker] = cik
    return mapping


def filing_year_from_report_date(report_date: str | None, filing_date: str | None) -> int | None:
    for value in (report_date, filing_date):
        if value and re.match(r"^\d{4}-\d{2}-\d{2}$", value):
            return int(value[:4])
    return None


def find_latest_10k(submissions: dict[str, Any], cik: str) -> dict[str, Any] | None:
    recent = submissions.get("filings", {}).get("recent", {})
    forms = recent.get("form", [])
    accessions = recent.get("accessionNumber", [])
    documents = recent.get("primaryDocument", [])
    filing_dates = recent.get("filingDate", [])
    report_dates = recent.get("reportDate", [])
    for form, accession, document, filing_date, report_date in zip(forms, accessions, documents, filing_dates, report_dates):
        if form == "10-K" and accession and document:
            accession_no_dash = str(accession).replace("-", "")
            source_url = SEC_ARCHIVE_URL.format(cik_int=int(cik), accession=accession_no_dash, document=document)
            return {
                "form": "10-K",
                "accession": str(accession),
                "primary_document": str(document),
                "filing_date": str(filing_date),
                "report_date": str(report_date),
                "filing_year": filing_year_from_report_date(str(report_date), str(filing_date)),
                "source_url": source_url,
            }
    return None


def html_to_text(raw_html: str) -> str:
    soup = BeautifulSoup(raw_html, "html.parser")
    for tag in soup(["script", "style", "table"]):
        tag.decompose()
    text = soup.get_text(" ")
    text = html.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def fetch_or_read_text(session: requests.Session, url: str, user_agent: str, html_path: Path, text_path: Path, force: bool) -> tuple[str, bool]:
    if text_path.exists() and html_path.exists() and not force:
        return text_path.read_text(encoding="utf-8", errors="replace"), True
    response = session.get(url, headers=sec_headers(user_agent), timeout=60)
    response.raise_for_status()
    raw_html = response.text
    text = html_to_text(raw_html)
    html_path.write_text(raw_html, encoding="utf-8", errors="replace")
    text_path.write_text(text + "\n", encoding="utf-8")
    return text, False


def find_section_candidates(text: str, starts: list[str], ends: list[str], max_len: int = 180000) -> list[tuple[int, int, int]]:
    lowered = text.lower()
    candidates: list[tuple[int, int, int]] = []
    for start_pattern in starts:
        for match in re.finditer(start_pattern, lowered):
            start = match.start()
            search_area = lowered[start + 10 :]
            end_positions: list[int] = []
            for end_pattern in ends:
                end_match = re.search(end_pattern, search_area)
                if end_match:
                    end_positions.append(start + 10 + end_match.start())
            end = min((value for value in end_positions if value > start), default=min(len(text), start + max_len))
            if end > start:
                candidates.append((end - start, start, end))
    return sorted(candidates, reverse=True)


def fallback_section(text: str, starts: list[str], ends: list[str], max_len: int = 120000) -> str:
    lowered = text.lower()
    candidates: list[tuple[int, int, int]] = []
    for start_pattern in starts:
        for match in re.finditer(start_pattern, lowered):
            start = max(0, match.start() - 500)
            search_area = lowered[match.end() :]
            end_positions: list[int] = []
            for end_pattern in ends:
                end_match = re.search(end_pattern, search_area)
                if end_match:
                    end_positions.append(match.end() + end_match.start())
            end = min((value for value in end_positions if value > start), default=min(len(text), start + max_len))
            if end - start >= 1000:
                candidates.append((end - start, start, end))
    if not candidates:
        return ""
    _, start, end = max(candidates)
    return text[start:end].strip()


def extract_section(text: str, section_key: str) -> str:
    spec = SECTION_DEFS[section_key]
    candidates = find_section_candidates(text, spec["starts"], spec["ends"])
    if candidates:
        _, start, end = candidates[0]
        section = text[start:end].strip()
        if len(section) >= 1000:
            return section
    section = fallback_section(text, spec.get("fallback_starts", []), spec["ends"])
    return section if len(section) >= 1000 else ""


def collect_for_ticker(
    session: requests.Session,
    record: dict[str, Any],
    cik_map: dict[str, str],
    user_agent: str,
    out_root: Path,
    force: bool,
) -> dict[str, Any]:
    ticker = str(record["ticker"]).upper()
    safe = safe_ticker_filename(ticker)
    company = str(record.get("company") or record.get("short_name") or ticker)
    ticker_dir = out_root / safe
    sections_dir = ticker_dir / "sections"
    sections_dir.mkdir(parents=True, exist_ok=True)

    cik = str(record.get("cik") or "").zfill(10) if record.get("cik") else None
    if not cik:
        cik = next((cik_map.get(key) for key in ticker_lookup_keys(ticker) if cik_map.get(key)), None)
    if not cik:
        return {"ticker": ticker, "company": company, "status": "failed", "failure_reason": "CIK not found"}

    submissions_path = ticker_dir / "submissions.json"
    if submissions_path.exists() and not force:
        submissions = json.loads(submissions_path.read_text(encoding="utf-8"))
    else:
        response = session.get(SEC_SUBMISSIONS_URL.format(cik=cik), headers=sec_headers(user_agent), timeout=30)
        response.raise_for_status()
        submissions = response.json()
        submissions_path.write_text(json.dumps(submissions, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    filing = find_latest_10k(submissions, cik)
    if not filing:
        metadata = {
            "ticker": ticker,
            "company": company,
            "cik": cik,
            "status": "failed",
            "failure_reason": "latest Form 10-K not found",
            "collected_at": datetime.now(timezone.utc).isoformat(),
        }
        (ticker_dir / "metadata.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return metadata

    html_path = ticker_dir / "filing.html"
    text_path = ticker_dir / "filing.txt"
    filing_text, cache_hit = fetch_or_read_text(session, filing["source_url"], user_agent, html_path, text_path, force)

    sections: dict[str, dict[str, Any]] = {}
    for section_key, spec in SECTION_DEFS.items():
        section_text = extract_section(filing_text, section_key)
        section_path = sections_dir / f"{section_key}.txt"
        if section_text:
            section_path.write_text(section_text + "\n", encoding="utf-8")
            sections[section_key] = {
                "label": spec["label"],
                "available": True,
                "path": str(section_path.as_posix()),
                "characters": len(section_text),
            }
        else:
            if section_path.exists() and force:
                section_path.unlink()
            sections[section_key] = {"label": spec["label"], "available": False, "path": None, "characters": 0}

    metadata = {
        "ticker": ticker,
        "safe_ticker": safe,
        "company": company,
        "cik": cik,
        "form": filing["form"],
        "filing_year": filing["filing_year"],
        "filing_date": filing["filing_date"],
        "report_date": filing["report_date"],
        "accession": filing["accession"],
        "primary_document": filing["primary_document"],
        "source_type": "SEC EDGAR latest available Form 10-K",
        "source_url": filing["source_url"],
        "status": "collected",
        "cache_hit": cache_hit,
        "raw_html_path": str(html_path.as_posix()),
        "text_path": str(text_path.as_posix()),
        "sections": sections,
        "raw_filing_only": not any(section["available"] for section in sections.values()),
        "collected_at": datetime.now(timezone.utc).isoformat(),
        "source_note": "Collected directly from SEC EDGAR. If fiscal year 2025 is unavailable, the latest available Form 10-K is used and filing_year/filing_date are recorded.",
    }
    (ticker_dir / "metadata.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return metadata


def build_summary(results: list[dict[str, Any]]) -> dict[str, Any]:
    collected = [item for item in results if item.get("status") == "collected"]
    failures = [item for item in results if item.get("status") != "collected"]
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "total_tickers": len(results),
        "latest_10k_found": len(collected),
        "fiscal_year_2025_filings_found": sum(1 for item in collected if item.get("filing_year") == 2025),
        "earlier_year_filings": sum(1 for item in collected if item.get("filing_year") and item.get("filing_year") < 2025),
        "later_year_filings": sum(1 for item in collected if item.get("filing_year") and item.get("filing_year") > 2025),
        "non_2025_latest_available_filings": sum(1 for item in collected if item.get("filing_year") != 2025),
        "item_1_extracted": sum(1 for item in collected if item.get("sections", {}).get("item_1_business", {}).get("available")),
        "item_1a_extracted": sum(1 for item in collected if item.get("sections", {}).get("item_1a_risk_factors", {}).get("available")),
        "item_7_extracted": sum(1 for item in collected if item.get("sections", {}).get("item_7_mda", {}).get("available")),
        "raw_filing_only": sum(1 for item in collected if item.get("raw_filing_only")),
        "failures": len(failures),
        "failure_tickers": {item.get("ticker"): item.get("failure_reason") for item in failures},
        "source_note": "The corpus uses the latest available SEC 10-K filings. It may include 2025 fiscal-year filings where available, but not every company necessarily has a 2025 10-K available.",
        "tickers": results,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Collect latest available SEC 10-K filing text.")
    parser.add_argument("--tickers", default="data/tickers_sp500.json")
    parser.add_argument("--out", default="data/filings_10k")
    parser.add_argument("--summary", default="data/filings_10k_collection_summary.json")
    parser.add_argument("--user-agent", required=True, help="SEC requires a descriptive User-Agent with contact email.")
    parser.add_argument("--sleep", type=float, default=0.2)
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--offset", type=int, default=0)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    records = load_tickers(Path(args.tickers))
    selected = records[args.offset : args.offset + args.limit] if args.limit else records[args.offset :]
    out_root = Path(args.out)
    out_root.mkdir(parents=True, exist_ok=True)

    session = requests.Session()
    cik_map = fetch_cik_map(session, args.user_agent)
    results: list[dict[str, Any]] = []
    for record in selected:
        try:
            result = collect_for_ticker(session, record, cik_map, args.user_agent, out_root, args.force)
        except Exception as exc:
            result = {
                "ticker": str(record.get("ticker", "")).upper(),
                "company": record.get("company"),
                "status": "failed",
                "failure_reason": str(exc),
                "collected_at": datetime.now(timezone.utc).isoformat(),
            }
        results.append(result)
        print(f"[{result.get('status')}] {result.get('ticker')} {result.get('filing_year')} {result.get('filing_date')} raw_only={result.get('raw_filing_only')}")
        time.sleep(args.sleep)

    summary = build_summary(results)
    Path(args.summary).write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: summary[key] for key in summary if key != "tickers"}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
