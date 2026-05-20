# Agent Changelog

## 2026-05-20

- Updated main app wording to use S&P 500 constituents and ticker symbols rather than assuming a fixed company count.
- Added `safe_ticker_filename` for share-class tickers such as `BRK.B -> BRK-B` and `BF.B -> BF-B`.
- Updated ticker search and resolution to support larger dynamic ticker universes, now using `data/tickers_sp500.json` first and `data/tickers.json` as fallback.
- Updated RAG document loading to use safe ticker filenames and to handle missing localized files gracefully.
- Updated financial and price modules to use safe ticker filenames and localized missing-data messages.
- Updated the Agent workflow for out-of-scope, price, financial, risk, industry, and general-company intents.
- Reworked `/test-ui` into a search-based ticker selector and kept the normal output limited to Answer and Disclaimer.
- Rewrote README/report files and communication markdown files to document S&P 500 constituent-scale behavior.
- Completed local text dataset structure for 503 S&P 500 ticker rows without recollecting financial or price data.
- Created missing multilingual company profile files under `data/profiles/{en,zh,ja}/`.
- Created missing multilingual research note files under `data/research_notes/{en,zh,ja}/`.
- Preserved existing 5-company non-placeholder text and normalized profile source-note sections.
- Added manual-verification placeholders for tickers without verified local text, avoiding fabricated company facts.
- Added `scripts/create_text_placeholders.py` and `scripts/validate_text_data.py`.
- Text validation passed for 503 tickers: 1509 profile files, 1509 research note files, 30 non-placeholder educational summaries, and 2988 manual-verification placeholders.
- Added `scripts/enrich_text_from_sec.py` to replace placeholders with SEC latest 10-K based educational summaries in batches.
- Ran five enrichment batches covering the original demo tickers and ticker-list offsets 0-249.
- Replaced 238 English profile placeholders and 238 English research-note placeholders with SEC-supported summaries.
- Updated 238 Chinese profile translations, 238 Chinese research-note translations, 238 Japanese profile translations, and 238 Japanese research-note translations from the verified English summaries.
- Preserved 9 placeholders where SEC 10-K section extraction was too short for reliable summarization.
- Post-enrichment text validation passed: 1458 non-placeholder educational summary files, 1560 manual-verification placeholders, 0 missing files, and 0 prohibited phrase hits.

## 2026-05-21

- Updated the main app to read `data/tickers_sp500.json` first, with `data/tickers.json` retained as old-demo fallback.
- Confirmed the main app supports the completed 503-record local S&P 500 constituent dataset.
- Added compatibility reads for raw dot ticker financial/price filenames such as `BRK.B.json` and `BRK.B.csv`, while keeping safe filenames for text data.
- Added placeholder text detection so unverified local text is not used as factual RAG evidence.
- Updated deterministic answer generation with a future `generate_answer_with_llm` integration point and safe fallback when `USE_LLM=true` but no API key is configured.
- Updated tests for S&P 500-scale ticker loading, raw USD formatting, dot ticker reads, placeholder detection, and clean `/test-ui` behavior.
- Pytest passed with 56 tests.

- Continued SEC 10-K text enrichment from ticker-list offset 250 through 502 without recollecting financial data, price data, or ticker data.
- Ran enrichment batches 006-010 and validation after each batch.
- Added `scripts/aggregate_text_enrichment.py` to refresh cumulative enrichment statistics from batch logs.
- Cumulative enrichment now covers 486 tickers, with 486 English profiles and 486 English research notes replaced from placeholders.
- Updated 486 Chinese profile translations, 486 Chinese research-note translations, 486 Japanese profile translations, and 486 Japanese research-note translations from the verified English summaries.
- Current text validation passed: 2946 non-placeholder educational summary files, 72 manual-verification placeholders, 0 missing files, and 0 prohibited phrase hits.
- Remaining placeholder tickers due to too-short SEC 10-K section extraction: BK, BMY, CTSH, EPAM, EXC, FDX, GIS, GM, HSIC, MDT, PFE, USB.
- Improved SEC 10-K section extraction to scan multiple Item heading candidates and use Risk Factors fallback text when Item 1A is incorporated by reference.
- Processed only the 12 remaining placeholder tickers: BK, BMY, CTSH, EPAM, EXC, FDX, GIS, GM, HSIC, MDT, PFE, USB.
- Replaced the final 12 English profile placeholders and 12 English research-note placeholders, and updated their Chinese and Japanese translations.
- Final text validation passed: 3018 non-placeholder educational summary files, 0 manual-verification placeholders, 0 missing files, and 0 prohibited phrase hits.

- Refactored `app/llm.py` to support deterministic generation by default plus optional OpenAI and Ollama-style LLM answer generation.
- Added compact local context construction for LLM prompts, excluding placeholder text, raw JSON, raw CSV rows, chunk IDs, retrieval scores, and full ticker universes.
- Added safe LLM fallback behavior when `USE_LLM=false`, when an API key is missing, or when provider calls fail.
- Added multilingual safety post-processing for prohibited investment-advice phrases.
- Added `.env.example` and documented optional LLM environment variables.
- Added tests for LLM fallback, mocked OpenAI generation, context filtering, prompt language requirements, safety replacement, and irrelevant-question no-LLM behavior.

- Added `scripts/collect_latest_10k_text.py`, `scripts/build_10k_rag_chunks.py`, and `scripts/validate_10k_corpus.py`.
- Collected and cached latest available SEC Form 10-K filings for all 503 S&P 500 ticker rows without recollecting financial JSON, price CSV, or ticker data.
- Saved raw filing HTML/text and extracted sections under `data/filings_10k/{SAFE_TICKER}/`.
- Built 503 local RAG chunk JSONL files under `data/rag_chunks/`, totaling 78313 chunks.
- Validated the 10-K corpus: 503 latest 10-K filings found, 474 fiscal-year 2025 filings, 0 earlier-than-2025 latest-available filings, 29 later-than-2025 latest-available filings, 0 failures.
- Recorded section extraction counts: Item 1 Business 442, Item 1A Risk Factors 503, Item 7 MD&A 492, raw-filing-only tickers 0.
- Updated `DATA_HANDOFF_FOR_MAIN_CODEX.md` and `data/data_sources.md` with 10-K corpus source policy, file format, and runtime-local-only guidance.

- Updated `scripts/collect_prices.py` to refresh monthly yfinance/Yahoo Finance public historical data through the latest available month, write preferred safe ticker filenames, preserve the existing CSV schema, and generate `data/prices_collection_summary.json`.
- Added `scripts/validate_prices.py` to validate local CSV coverage, 2025-10 availability, empty/header-only files, malformed files, duplicate dates, and non-monotonic dates.
- Refreshed all 503 local price CSV files without modifying financial JSON, 10-K RAG chunks, or ticker data.
- Price validation passed: 503 CSV files found, 502 tickers with 2025-10 data, 1 ticker missing 2025-10 data (`Q`), 0 header-only files, 0 malformed files, 0 duplicate-date tickers, and 0 non-monotonic-date tickers.
- Confirmed common tickers `NVDA`, `AAPL`, `MSFT`, `AMZN`, and `GOOGL` include 2025-10 monthly price records.

## 2026-05-21 Main App 10-K RAG Completion

- Finished main app migration so text questions use `data/rag_chunks/{SAFE_TICKER}.jsonl` as the primary corpus, with profiles/research notes retained only as fallback.
- Added shared language normalization with question-based inference for missing or invalid language input.
- Added cross-lingual retrieval-term expansion so Chinese and Japanese questions search the mainly English local 10-K corpus using English evidence terms.
- Updated section-aware 10-K retrieval to combine section preference, expanded query terms, text focus, specificity, recency, deduplication, and risk diversity.
- Kept financial-year and financial-field questions routed to local structured financial JSON, and price questions routed to local historical CSV.
- Updated optional LLM prompts to state that evidence may be English but the final answer must be in the requested language, without raw English chunk dumping.
- Added regression tests for language normalization, query expansion, Chinese-to-English 10-K retrieval, chunk deduplication, mocked Chinese/Japanese LLM answers, and answer diversity.
- Full pytest passed: 79 tests.

## 2026-05-21 Optional LLM Provider Expansion

- Added optional provider support for `gemini`, `groq`, `openrouter`, `deepseek`, and `openai`.
- Kept deterministic answer generation as the default and as the fallback for missing provider keys or API failures.
- Implemented Gemini via its REST API and Groq/OpenRouter/DeepSeek through OpenAI-compatible chat completions using standard-library HTTP.
- Preserved the local-evidence-first architecture: external LLMs receive only backend-built local evidence and only generate final wording.
- Updated `.env.example`, README, and tests for provider selection and fallback behavior.

## 2026-05-21 Answer Quality Cleanup

- Added user-facing answer cleanup to remove source-preface phrases, internal retrieval terms, chunk references, and evidence-object wording from final answers.
- Hardened risk retrieval so risk-summary and specific-risk requests use only `Item 1A. Risk Factors` / `Risk Factors` chunks and reject audit, accounting, financial-statement, exhibit, and signature noise.
- Added semantic risk-point extraction so deterministic answers use company-specific risk topics instead of raw chunk openings.
- Improved price parsing for date/month queries such as `2025-10股价`, with month-specific answers and missing-month messages that show the available local date range.
- Updated optional LLM prompts to use evidence silently and answer the user's exact question without mentioning local chunks or retrieved text.
- Added regression tests for natural risk answers, risk-source filtering, accounting-noise rejection, month price parsing, and clean UI-facing answer text.
- Full pytest passed: 86 tests.

## 2026-05-21 Price Month Query Handling

- Tightened month-style price query parsing so `2025-10股价`, `2025年10月股价`, and `stock price in 2025-10` resolve to `price_query_type="month"` and `target_month="2025-10"` rather than exact-date queries.
- Updated month price answering to use only local CSV rows whose date starts with the requested month.
- For one-row monthly CSV data, the answer reports that monthly record; for multi-row daily data, the answer summarizes first close, last close, monthly high, monthly low, and close-to-close monthly change.
- Missing month answers now show the available local date range and do not fall back to a full historical trend unless the user asks for a trend.
- Full pytest passed: 89 tests.

## 2026-05-21 Financial Intent Parsing Fix

- Moved financial keyword detection ahead of irrelevant/out-of-scope detection so Chinese queries containing `财务` are treated as in-scope financial questions.
- Added broad Chinese financial phrases such as `财务类问题`, `财务相关问题`, `财务分析`, `财务表现`, `财务状况`, and `财务数据`.
- Expanded Chinese financial field detection for `销售额`, `毛利润`, `现金流`, `自由现金流`, and `研发费用`.
- Defaulted broad financial questions without a specific year or field to `financial_trend` with `sub_intent="financial_overview"`.
- Added parser regression tests for Chinese financial overview, field, year, and irrelevant weather queries.
- Full pytest passed: 90 tests.

## 2026-05-21 BigModel GLM Provider

- Added optional `bigmodel` LLM provider support for GLM-4.7-Flash using `urllib.request` POST JSON only.
- Added `BIGMODEL_API_KEY` and `LLM_API_BASE` environment configuration, with `glm-4.7-flash` as the default BigModel model.
- Implemented BigModel chat completions against `/chat/completions`, including `thinking={"type": "enabled"}` and one retry without `thinking` if the first request returns an HTTP error.
- Preserved deterministic fallback for missing keys, HTTP errors, timeouts, invalid JSON, or missing response text.
- Kept local-evidence-first behavior: BigModel receives backend-built evidence only and never chooses ticker, fiscal year, fields, source, or facts.
- Added tests for missing-key fallback, mocked success, thinking retry, HTTP-error fallback, answer cleanup, API key non-exposure, and clean `/test-ui` output.
- Full pytest passed: 97 tests.

## 2026-05-21 LLM Evidence Prompt Refinement

- Passed the backend parsed query into the LLM context so providers receive the user's question, requested language, company/ticker, parsed intent details, and structured evidence.
- Kept the LLM context limited to structured evidence and selected short evidence points/excerpts, excluding full filings, full CSV data, full financial JSON, raw debug objects, and all chunks.
- Preserved prompt rules requiring Chinese/Japanese answers to summarize English evidence naturally without pasting long English text.
- Continued final answer cleanup so user-facing responses do not mention `local 10-K`, chunks, retrieved evidence, or structured evidence.
- Added tests confirming BigModel prompts include parsed query and structured evidence while excluding raw CSV/JSON payloads.
- Full pytest passed: 99 tests.
