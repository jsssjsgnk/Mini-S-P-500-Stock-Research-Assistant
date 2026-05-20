# Data Contract

This file is the shared contract between the main FastAPI app and the separate data collection workflow.

## Ticker Universe

Primary path: `data/tickers_sp500.json`

Fallback path for the old small demo: `data/tickers.json`

The completed local dataset contains 503 S&P 500 constituent ticker records. The S&P 500 includes about 500 companies but may have around 503 ticker symbols because some companies have multiple share classes.

Example record:

```json
{
  "ticker": "NVDA",
  "company": "Nvidia",
  "short_name": "Nvidia",
  "aliases": ["nvda", "nvidia"],
  "sector": "Information Technology",
  "industry": "Semiconductors"
}
```

Required fields: `ticker`, `company`.

Optional fields: `short_name`, `aliases`, `sector`, `industry`, `cik`.

Multiple share classes must be represented as separate ticker records, for example GOOG and GOOGL, FOX and FOXA, NWS and NWSA, BRK.B.

## Safe Ticker Filename

Use `safe_ticker_filename(ticker)` for local text file reads and as the preferred filename for financial/price reads:

- uppercase ticker
- strip spaces
- replace `.` with `-`
- replace `/` with `-`

Examples:

- `BRK.B -> BRK-B`
- `BF.B -> BF-B`
- `brk.b -> BRK-B`

The current financial and price files may still use raw ticker filenames such as `BRK.B.json` and `BRK.B.csv`; the main app supports both safe and raw names for compatibility.

## Company Profiles

Path: `data/profiles/{language}/{SAFE_TICKER}.md`

Languages: `en`, `zh`, `ja`.

Fallback rule:

1. selected language
2. English
3. localized missing-data answer

Placeholder text must not be used as factual RAG evidence.

## SEC 10-K RAG Chunks

Primary text corpus path: `data/rag_chunks/{SAFE_TICKER}.jsonl`

Supporting raw/extracted filing cache: `data/filings_10k/{SAFE_TICKER}/`

Each JSONL row may include:

```json
{
  "ticker": "NVDA",
  "company": "NVIDIA Corporation",
  "cik": "0001045810",
  "form": "10-K",
  "filing_year": 2025,
  "filing_date": "2025-03-01",
  "section": "Item 1. Business",
  "chunk_id": "NVDA_2025_item1_001",
  "text": "...",
  "source_type": "SEC EDGAR 10-K",
  "source_url": "https://www.sec.gov/Archives/..."
}
```

Business, products/services, customers/markets, risk, industry, competitive landscape, and general company questions must use this corpus first. `profiles/` and `research_notes/` are fallback only.

The 10-K corpus is mostly English. The main app uses language-aware query expansion for Chinese and Japanese questions, retrieves English local chunks, and generates the final answer in the normalized user language.

## Research Notes

Path: `data/research_notes/{language}/{SAFE_TICKER}.md`

Languages: `en`, `zh`, `ja`.

Research notes must be original educational summaries based on public information. Do not copy paid analyst reports or long passages from public sources.

## Financial Statement Data

Path: `data/financials/{SAFE_TICKER}.json`

Compatibility path: `data/financials/{RAW_TICKER}.json`

Schema:

```json
{
  "ticker": "NVDA",
  "company": "Nvidia",
  "currency": "USD",
  "unit": "raw_usd",
  "source_note": "Collected from SEC EDGAR Company Facts API. Missing or ambiguous fields are null; no values were fabricated.",
  "data_sources": [
    {
      "type": "sec_companyfacts",
      "name": "SEC EDGAR Company Facts API",
      "years": [2022, 2023, 2024, 2025, 2026]
    }
  ],
  "years": [
    {
      "fiscal_year": 2025,
      "revenue": null,
      "gross_profit": null,
      "operating_income": null,
      "net_income": null,
      "total_assets": null,
      "total_liabilities": null,
      "operating_cash_flow": null,
      "capital_expenditure": null,
      "free_cash_flow": null,
      "r_and_d_expense": null
    }
  ]
}
```

Financial values use `raw_usd`, not millions. Missing, unavailable, or ambiguous values must be `null`. Do not invent, interpolate, or backfill financial statement values.

## Historical Price Data

Path: `data/prices/{SAFE_TICKER}.csv`

Compatibility path: `data/prices/{RAW_TICKER}.csv`

Schema:

```text
date,open,high,low,close,adj_close,volume,source
```

Historical price data is monthly local demo data. It is not real-time and is not suitable for trading decisions. Missing price files or header-only files must not crash the app.

## Missing-Data Behavior

- Missing or placeholder profile/research text: answer says verified local company text data is unavailable.
- Missing financials: answer says local financial statement data is unavailable.
- Missing prices: answer says local historical price data is unavailable.
- Missing ticker: API returns a localized not-found error.
