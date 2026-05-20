# Data Collection Progress

## 2026-05-20
- Started public-data collection task.
- Confirmed project root: `C:\Users\xzk\Desktop\股票分析agent\mini-sp500-stock-agent`.
- Confirmed no Git metadata in this project folder.
- Created local planning files.
- Inspected `data_collection_framework.zip`; it contains starter data collection files matching the requested framework names.
- Verified app runtime modules use local files and do not contain live SEC/Yahoo/yfinance calls.
- Added data collection scripts, source-policy docs, and validation script.
- Collected initial 5-ticker data, then user clarified the target is full S&P 500.
- Created `data/tickers_sp500.json` and `data/tickers_sp500_sources.md` with 503 public S&P 500 constituent securities.
- Ran SEC financial collection for 503 tickers; output is in `data/financials/`, log is `logs/collect_financials_sp500.log`.
- Ran yfinance monthly price collection for 503 tickers; output is in `data/prices/`, log is `logs/collect_prices_sp500.log`.
- Validation passed for 503 tickers; log is `logs/validate_sp500.log`.
- Wrote `data/collection_summary_sp500.json`, `DATA_HANDOFF_FOR_MAIN_CODEX.md`, and `MAIN_CODEX_PROMPT_SP500_DATA.md`.
- Read `DATA_CONTRACT.md`, `DATA_HANDOFF_FOR_MAIN_CODEX.md`, `PROJECT_CONTEXT.md`, `data/data_sources.md`, and `data/tickers_sp500.json` for the text-data continuation task.
- Added `scripts/create_text_placeholders.py` and `scripts/validate_text_data.py`.
- Created missing multilingual profile/research-note Markdown files for 503 tickers without recollecting financial or price data.
- Text validation passed; log is `logs/validate_text_data_sp500.log`.
- Added `scripts/enrich_text_from_sec.py` for batch SEC 10-K based text enrichment.
- Ran enrichment batches 001-005 and replaced placeholders for 238 tickers.
- Ran post-enrichment validation; log is `logs/validate_text_data_after_enrichment.log`.
- Wrote aggregate enrichment stats to `data/text_enrichment_summary.json`.

## 2026-05-21
- Continued text enrichment from offset 250 as requested; did not recollect financial data, price data, or ticker data.
- Added `scripts/aggregate_text_enrichment.py`.
- Ran enrichment batches 006-010:
  - batch 006 offset 250 limit 50: 50 successful, 0 failed.
  - batch 007 offset 300 limit 50: 47 successful, 1 failed, 2 skipped existing non-placeholder.
  - batch 008 offset 350 limit 50: 49 successful, 1 failed.
  - batch 009 offset 400 limit 50: 50 successful, 0 failed.
  - batch 010 offset 450 limit 53: 52 successful, 1 failed.
- Ran text validation after each batch; final log is `logs/validate_text_data_after_batch_010.log`.
- Final cumulative text enrichment: 486 successful enriched tickers, 12 extraction failures kept as placeholders, 5 original non-placeholder tickers skipped.
- Final validation summary: 2946 non-placeholder educational summary files, 72 manual-verification placeholders, 0 missing files, 0 prohibited phrase hits.
- Improved SEC section extraction and processed only the 12 remaining placeholder tickers.
- All 12 remaining tickers were successfully enriched; log is `logs/enrich_text_from_sec_batch_011_remaining.log`.
- Final validation log is `logs/validate_text_data_after_remaining.log`.
- Final text dataset summary: 3018 non-placeholder educational summary files, 0 manual-verification placeholders, 0 missing files, 0 prohibited phrase hits.

## 2026-05-21 Main App 10-K RAG Migration
- Started main app architecture migration from generated profile/research-note primary text to future local SEC 10-K RAG chunks.
- Read current handoff, data contract, source policy, project context, changelog, current app modules, and 10-K collection summaries.
- Confirmed `data/rag_chunks/` and `data/rag_chunks_collection_summary.json` are not present yet; another Codex window is preparing them.
- Decided to implement main app support now with safe empty reads and fallback to existing local profiles/research notes until chunk files arrive.

## 2026-05-21 Latest 10-K Corpus
- Added `scripts/collect_latest_10k_text.py`, `scripts/build_10k_rag_chunks.py`, and `scripts/validate_10k_corpus.py`.
- Ran full latest SEC 10-K collection for all 503 S&P 500 ticker rows using the SEC submissions API and SEC Archives filing documents.
- Did not recollect financial JSON, historical price CSV, or ticker data.
- Cached filing HTML/text and extracted Item 1, Item 1A, and Item 7 sections under `data/filings_10k/{SAFE_TICKER}/`.
- Built `data/rag_chunks/{SAFE_TICKER}.jsonl` for all 503 tickers.
- Validation passed with 503 latest 10-K filings found, 474 fiscal-year 2025 filings, 0 earlier-than-2025 latest-available filings, 29 later-than-2025 latest-available filings, 0 failures, and 78313 total chunks.
- Updated `DATA_HANDOFF_FOR_MAIN_CODEX.md`, `CHANGELOG_AGENT.md`, and `data/data_sources.md`.

## 2026-05-21 Main App 10-K RAG Completion
- Completed remaining main-app phases after the local 10-K RAG corpus became available.
- Added `app/language.py` for language normalization and inference.
- Added `app/query_terms.py` for Chinese/Japanese-to-English retrieval-term expansion over the English 10-K corpus.
- Updated retriever scoring to use original question tokens, expanded English terms, section preferences, text focus, specificity, recency, and deduplication.
- Updated LLM prompts and deterministic evidence formatting so Chinese/Japanese answers do not paste raw English chunks.
- Updated README/report/contract/changelog files to document 10-K primary text source, cross-lingual retrieval, and local-only runtime.
- Ran full pytest successfully: 79 passed.

## 2026-05-21 Price CSV Refresh
- Inspected current `data/prices/` coverage and confirmed all 503 ticker rows had CSV files.
- Updated `scripts/collect_prices.py` to write safe ticker filenames, preserve `date,open,high,low,close,adj_close,volume,source`, support explicit summary output, and record whether `2025-10` exists.
- Added `scripts/validate_prices.py` for local-only price CSV validation.
- Refreshed all 503 monthly price CSV files with yfinance/Yahoo Finance public historical data using `period=5y`, `interval=1mo`, and `auto_adjust=False`.
- Did not modify financial JSON, 10-K RAG chunks, or ticker data.
- Validation passed: 503 CSV files found, earliest date 2021-06-01, latest date 2026-05-01, 502 tickers with 2025-10 data, and only `Q` missing 2025-10 data.
- Confirmed `NVDA`, `AAPL`, `MSFT`, `AMZN`, and `GOOGL` have 2025-10 monthly records.
- Ran `python -m pytest tests\test_prices.py -q`: 12 passed.

## 2026-05-21 Project Cleanup
- Started project file cleanup and documentation reorganization.
- Identified runtime-critical directories: `app/`, `data/`, `tests/`, `requirements.txt`, and `Dockerfile`.
- Removed generated/transient files: `.pytest_cache/`, `.tmp_data_collection_framework/`, Python `__pycache__/` directories, and uvicorn log files.
- Stopped the background uvicorn process so stale log files could be removed cleanly.
- Rewrote root `README.md`, `README_zh.md`, and `README_ja.md` as concise entry documents.
- Added organized documentation under `docs/`: architecture, features, data layout, LLM setup, development, reports, and project-management archive.
- Moved course reports and historical planning/handoff markdown files into `docs/reports/` and `docs/project-management/`.
- Removed the generated `logs/` directory and updated `.gitignore` to keep logs/cache files out of the project tree.
