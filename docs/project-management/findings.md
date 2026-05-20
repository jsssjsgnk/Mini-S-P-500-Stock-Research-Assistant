# Data Collection Findings

## Repository Context
- Existing app modules under `app/` read local files from `data/`; `rg` found no runtime SEC, Yahoo, yfinance, HTTP, requests, urllib, or aiohttp calls.
- Existing `data/financials/*.json` files include `data_sources`; the new SEC collector should keep this optional compatibility field while also adding the requested required metadata fields.
- Existing tests expect local price rows and at least five financial years for NVDA.
- `data_collection_framework.zip` contains starter `requirements-data.txt`, `data/data_sources.md`, `scripts/collect_financials_sec.py`, and `scripts/collect_prices.py`.

## Source Notes
- SEC EDGAR Company Facts API is the official source for financial statement facts.
- yfinance accesses Yahoo Finance public historical market data and is for educational/research demo use only.

## Collection Results
- `data/tickers_sp500.json` contains 503 S&P 500 securities collected from a public constituents table. Count can exceed 500 because some companies have multiple share classes.
- SEC financial collection wrote 503 JSON files in `data/financials/`; all 503 contain annual rows.
- Total financial year rows: 2477.
- Price collection wrote 503 CSV files in `data/prices/`; all 503 have rows.
- Total monthly price rows: 29932.
- Validation passed for all 503 tickers using `scripts/validate_collected_data.py --tickers data/tickers_sp500.json`.
- Detailed summary written to `data/collection_summary_sp500.json`.
- Text dataset completion created 1509 profile files and 1509 research note files for 503 tickers.
- Text validation found 30 non-placeholder educational summaries and 2988 manual-verification placeholders.
- Placeholders were used intentionally where reliable public source text had not been collected, to avoid fabricating company facts.
- SEC 10-K text enrichment replaced placeholders for 238 tickers across English profiles and research notes, with Chinese/Japanese translations updated from English.
- After enrichment, validation found 1458 non-placeholder educational summary files and 1560 manual-verification placeholders.
- 9 tickers remained placeholders because automated SEC 10-K section extraction returned text too short for reliable summarization.
- Continued enrichment through offsets 250-502, bringing cumulative successful enriched tickers to 486.
- Final text validation found 2946 non-placeholder educational summary files and 72 manual-verification placeholders.
- Remaining placeholder tickers are BK, BMY, CTSH, EPAM, EXC, FDX, GIS, GM, HSIC, MDT, PFE, and USB due to too-short SEC 10-K section extraction.
- No missing text files, prohibited phrase hits, or too-short non-placeholder files were found in final validation.
- Improved parsing resolved the remaining 12 tickers by selecting longer SEC Item heading candidates and using Risk Factors fallback text where Item 1A was incorporated by reference.
- Final validation found 3018 non-placeholder educational summary files and 0 manual-verification placeholders.

## Main App 10-K RAG Migration Findings
- `data/filings_10k_collection_summary.json` now covers all 503 S&P 500 ticker rows.
- `data/rag_chunks/{SAFE_TICKER}.jsonl` is now present for all 503 tickers, with 78313 total chunks.
- Existing `SourceChunk` schema only has `chunk_id`, `text`, and `score`; it needs optional metadata fields for section, filing year, filing date, source type, and source URL.
- Existing Agent routes text questions through broad intents and deterministic templates; new architecture should parse structured query details before retrieval and answer generation.

## Latest 10-K Corpus Findings
- The 10-K corpus uses the latest available SEC 10-K filings. It may include 2025 fiscal-year filings where available, but not every company necessarily has a 2025 10-K available.
- Latest 10-K filings were found for 503 of 503 ticker rows.
- 474 filings are fiscal-year 2025 filings, 0 are earlier-than-2025 latest-available filings, and 29 are later-than-2025 latest-available filings.
- Section extraction succeeded for 442 Item 1 Business sections, 503 Item 1A Risk Factors sections, and 492 Item 7 MD&A sections.
- No ticker is raw-filing-only and no collection failures were reported.
- When a section cannot be extracted, the local corpus keeps the raw filing text and marks that section unavailable rather than fabricating content.

## Main App 10-K RAG Completion Findings
- The completed corpus provides `data/rag_chunks/{SAFE_TICKER}.jsonl` for all 503 ticker rows and is now safe to treat as the primary text source.
- The corpus is mainly English, so Chinese/Japanese questions require retrieval-term expansion before keyword retrieval.
- Structured parsing is necessary for year-specific financial questions; otherwise the app can accidentally answer a trend question when the user asked for one fiscal year or one field.
- Optional LLM generation should receive structured evidence rather than raw random chunks, because the backend must choose the ticker, data source, year, field, and 10-K section first.
- Deterministic fallback remains useful for tests and no-key runtime, but localized Chinese/Japanese output should summarize extracted terms instead of concatenating English SEC text.

## Price CSV Refresh Findings
- The local price CSV schema remains `date,open,high,low,close,adj_close,volume,source`; no app schema migration was needed.
- `scripts/collect_prices.py` now writes preferred safe ticker filenames such as `BRK-B.csv` and `BF-B.csv`; the app still supports raw ticker compatibility filenames.
- After refresh, local CSV coverage spans 2021-06-01 through 2026-05-01 where the source provides data.
- 502 of 503 ticker rows include a `2025-10` monthly record.
- `Q` is the only ticker missing `2025-10`; its local source data begins at 2025-11-01, so no 2025-10 value was fabricated.
- Common tickers `NVDA`, `AAPL`, `MSFT`, `AMZN`, and `GOOGL` all include `2025-10-01` monthly records.
- Main app price month lookup already uses `date.startswith(target_month)`, so monthly rows dated `2025-10-01` satisfy queries like `2025-10股价` when parsed as a month query.
