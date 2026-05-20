"""Collect simplified annual financial facts from SEC EDGAR Company Facts API.

This script is intentionally separate from app runtime. It writes local JSON files
and never fabricates missing financial statement values.
"""
from __future__ import annotations

import argparse
import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

import requests


SEC_TICKER_CIK_URL = "https://www.sec.gov/files/company_tickers.json"
SEC_FACTS_URL = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json"

OUTPUT_FIELDS = [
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

TAG_CANDIDATES: dict[str, list[str]] = {
    "revenue": [
        "RevenueFromContractWithCustomerExcludingAssessedTax",
        "Revenues",
        "SalesRevenueNet",
    ],
    "gross_profit": ["GrossProfit"],
    "operating_income": ["OperatingIncomeLoss"],
    "net_income": ["NetIncomeLoss", "ProfitLoss"],
    "total_assets": ["Assets"],
    "total_liabilities": ["Liabilities"],
    "operating_cash_flow": ["NetCashProvidedByUsedInOperatingActivities"],
    "capital_expenditure": [
        "PaymentsToAcquirePropertyPlantAndEquipment",
        "PaymentsToAcquireProductiveAssets",
    ],
    "r_and_d_expense": [
        "ResearchAndDevelopmentExpense",
        "ResearchAndDevelopmentExpenseExcludingAcquiredInProcessCost",
    ],
}


def load_tickers(path: Path) -> list[dict[str, Any]]:
    records = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(records, list):
        raise ValueError("tickers file must contain a JSON list")
    return records


def sec_headers(user_agent: str) -> dict[str, str]:
    return {
        "User-Agent": user_agent,
        "Accept-Encoding": "gzip, deflate",
        "Accept": "application/json",
    }


def fetch_ticker_cik_map(session: requests.Session, user_agent: str) -> dict[str, str]:
    response = session.get(SEC_TICKER_CIK_URL, headers=sec_headers(user_agent), timeout=30)
    response.raise_for_status()
    data = response.json()
    mapping: dict[str, str] = {}
    for item in data.values():
        ticker = str(item.get("ticker", "")).upper()
        cik = str(item.get("cik_str", "")).zfill(10)
        if ticker and cik:
            mapping[ticker] = cik
    return mapping


def ticker_lookup_keys(ticker: str) -> list[str]:
    normalized = ticker.upper()
    keys = [normalized]
    if "." in normalized:
        keys.append(normalized.replace(".", "-"))
    if "/" in normalized:
        keys.append(normalized.replace("/", "-"))
        keys.append(normalized.replace("/", "."))
    return list(dict.fromkeys(keys))


def fetch_company_facts(session: requests.Session, cik: str, user_agent: str) -> dict[str, Any]:
    response = session.get(
        SEC_FACTS_URL.format(cik=cik),
        headers=sec_headers(user_agent),
        timeout=30,
    )
    response.raise_for_status()
    return response.json()


def _parse_filed(value: Any) -> str:
    return str(value or "")


def annual_usd_fact_values(company_facts: dict[str, Any], tag: str) -> list[dict[str, Any]]:
    tag_data = company_facts.get("facts", {}).get("us-gaap", {}).get(tag, {})
    usd_values = tag_data.get("units", {}).get("USD", [])
    if not isinstance(usd_values, list):
        return []

    values: list[dict[str, Any]] = []
    for item in usd_values:
        if item.get("form") != "10-K":
            continue
        if item.get("fp") != "FY":
            continue
        if "fy" not in item or "val" not in item:
            continue
        if not isinstance(item.get("val"), (int, float)) or isinstance(item.get("val"), bool):
            continue
        values.append(item)
    return values


def values_by_fiscal_year(company_facts: dict[str, Any], tags: Iterable[str]) -> dict[int, int | float]:
    merged: dict[int, int | float] = {}
    for tag in tags:
        annual_values = annual_usd_fact_values(company_facts, tag)
        if not annual_values:
            continue

        by_year: dict[int, dict[str, Any]] = {}
        for item in annual_values:
            try:
                fiscal_year = int(item["fy"])
            except (TypeError, ValueError):
                continue
            previous = by_year.get(fiscal_year)
            if previous is None or _parse_filed(item.get("filed")) >= _parse_filed(previous.get("filed")):
                by_year[fiscal_year] = item

        if by_year:
            for year, item in by_year.items():
                if year not in merged:
                    merged[year] = item["val"]
    return merged


def null_year_row(fiscal_year: int) -> dict[str, Any]:
    row: dict[str, Any] = {"fiscal_year": fiscal_year}
    for field in OUTPUT_FIELDS:
        row[field] = None
    return row


def build_output(
    ticker_record: dict[str, Any],
    cik: str | None,
    company_facts: dict[str, Any] | None,
    year_count: int,
) -> dict[str, Any]:
    ticker = str(ticker_record["ticker"]).upper()
    company = str(ticker_record.get("company") or ticker_record.get("short_name") or ticker)
    collected_at = datetime.now(timezone.utc).isoformat()
    source_url = SEC_FACTS_URL.format(cik=cik) if cik else None

    base: dict[str, Any] = {
        "ticker": ticker,
        "company": company,
        "cik": cik,
        "currency": "USD",
        "unit": "raw_usd",
        "source_type": "SEC EDGAR Company Facts API",
        "source_url": source_url,
        "collected_at": collected_at,
        "source_note": "Collected from SEC EDGAR Company Facts API. Missing or ambiguous fields are null; no values were fabricated.",
        "fields_note": "Values are simplified annual 10-K US-GAAP facts when available. Tag selection may require human review for final accuracy. Free cash flow is computed only when operating cash flow and capital expenditure facts are both available.",
        "data_sources": [
            {
                "type": "sec_companyfacts",
                "name": "SEC EDGAR Company Facts API",
                "url": source_url,
                "note": "Official public SEC XBRL data. Missing or ambiguous fields remain null.",
            }
        ],
        "years": [],
    }

    if not cik or not company_facts:
        return base

    field_values = {
        field: values_by_fiscal_year(company_facts, tags)
        for field, tags in TAG_CANDIDATES.items()
    }
    fiscal_years = sorted({year for values in field_values.values() for year in values})
    recent_years = fiscal_years[-year_count:] if year_count > 0 else fiscal_years

    rows: list[dict[str, Any]] = []
    for fiscal_year in recent_years:
        row = null_year_row(fiscal_year)
        for field in TAG_CANDIDATES:
            row[field] = field_values[field].get(fiscal_year)

        operating_cash_flow = row.get("operating_cash_flow")
        capital_expenditure = row.get("capital_expenditure")
        if isinstance(operating_cash_flow, (int, float)) and isinstance(capital_expenditure, (int, float)):
            row["free_cash_flow"] = operating_cash_flow - abs(capital_expenditure)

        rows.append(row)

    base["years"] = rows
    base["data_sources"][0]["years"] = recent_years
    return base


def write_json(path: Path, data: dict[str, Any]) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Collect annual SEC Company Facts data.")
    parser.add_argument("--tickers", default="data/tickers.json")
    parser.add_argument("--out", default="data/financials")
    parser.add_argument("--user-agent", required=True, help="SEC requires a descriptive User-Agent with contact email.")
    parser.add_argument("--years", type=int, default=5)
    parser.add_argument("--sleep", type=float, default=0.2)
    args = parser.parse_args()

    tickers = load_tickers(Path(args.tickers))
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    session = requests.Session()
    ticker_cik_map = fetch_ticker_cik_map(session, args.user_agent)

    for record in tickers:
        ticker = str(record["ticker"]).upper()
        cik = next((ticker_cik_map.get(key) for key in ticker_lookup_keys(ticker) if ticker_cik_map.get(key)), None)
        facts = None
        if cik:
            try:
                facts = fetch_company_facts(session, cik, args.user_agent)
            except requests.RequestException as exc:
                print(f"[WARN] SEC Company Facts request failed for {ticker}: {exc}")
        else:
            print(f"[WARN] SEC CIK not found for {ticker}")

        output = build_output(record, cik, facts, args.years)
        write_json(out_dir / f"{ticker}.json", output)
        missing_counts = {
            field: sum(1 for row in output["years"] if row.get(field) is None)
            for field in OUTPUT_FIELDS
        }
        print(f"[OK] {ticker}: wrote {out_dir / f'{ticker}.json'}; years={len(output['years'])}; missing={missing_counts}")
        time.sleep(args.sleep)


if __name__ == "__main__":
    main()
