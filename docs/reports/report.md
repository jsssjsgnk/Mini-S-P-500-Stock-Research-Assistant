# Mini S&P 500 Research Agent

## 1. Introduction

This FastAPI course demo now supports a completed local S&P 500 constituent-scale dataset. The dataset contains 503 ticker records. The S&P 500 includes about 500 companies but may have around 503 ticker symbols because some companies have multiple share classes, such as GOOG/GOOGL, FOX/FOXA, NWS/NWSA, and BRK.B.

The app reads local files only at runtime and does not provide investment advice, recommendations, price targets, or future stock price predictions.

## 2. Developed Program

The program uses `data/tickers_sp500.json`, local SEC 10-K RAG chunks, local financial JSON files, and local historical monthly price CSV files. Generated multilingual company profiles and research notes are now fallback text only. Financial values use `raw_usd` and are formatted into readable units such as millions, billions, or trillions.

The main pipeline is: normalize language, parse a structured query, route to 10-K retrieval or structured financial/price data, build structured evidence, optionally use an LLM for wording, run evaluation, and return the API response. The parser records intent, sub-intent, target year, financial fields, text focus, section preferences, and data needs.

The UI uses search-based ticker selection for 503 records. The normal `/test-ui` result view shows only Answer and Disclaimer, while the `/ask` API still returns `sources` and `evaluation` for Verification and Validation.

The answer generator is deterministic by default. The latest design adds optional LLM generation through providers such as Gemini, Groq, OpenRouter, DeepSeek, and OpenAI. The LLM receives only structured evidence built from selected local 10-K chunks, financial summaries, and price summaries. It does not choose the ticker, fiscal year, financial field, or data source. If the selected provider key is unavailable or the LLM call fails, the system falls back to deterministic generation.

## 3. Development Process

The project was developed iteratively: FastAPI skeleton, ticker validation, local RAG, multilingual answers, evaluator, financial and price modules, search-based UI, S&P 500-scale ticker loading, placeholder detection, optional LLM answer generation, and final 10-K RAG migration.

The older version relied on coarse categories and deterministic templates, which made answers repetitive and sometimes too generic. The improved version uses structured query parsing, section-aware 10-K retrieval, evidence building, structured financial/price querying, optional LLM generation, evaluator checks, and safety checks.

## 4. Verification

| Test case | Purpose |
| --- | --- |
| `/health` | Confirms backend availability. |
| `/tickers` | Confirms 503 local ticker records are returned. |
| `/tickers/search` | Confirms ticker, company, alias, sector, and industry search. |
| `/ask` with ticker | Confirms selected ticker workflow. |
| `/ask` with company query | Confirms search-style query resolution. |
| Financial question | Confirms local `raw_usd` financial summaries. |
| Year-specific financial question | Confirms a query such as 2021 revenue uses only the requested fiscal year. |
| Price question | Confirms historical local monthly price summaries. |
| 10-K section retrieval | Confirms business questions prioritize Item 1, risk questions prioritize Item 1A, and industry questions use Item 1/Item 7. |
| Cross-lingual retrieval | Confirms Chinese/Japanese questions expand into English retrieval terms for the English 10-K corpus. |
| Placeholder text | Confirms unverified text is not used as evidence. |
| LLM fallback | Confirms deterministic fallback when `USE_LLM=false`, when no API key is present, or when a provider fails. |
| LLM safety | Confirms prohibited advice phrases are detected and replaced with a safe message. |
| Irrelevant question | Confirms out-of-scope handling. |
| `/test-ui` | Confirms only Answer and Disclaimer are displayed. |

## 5. Validation

The system is useful as a course-level research assistant because it can answer business, products/services, customers/markets, risk, industry, competition, financial-year, financial-field, financial-trend, and historical price questions from separate local data sources. Text answers are grounded in local 10-K chunks, while financial/year questions use exact structured financial JSON and price questions use local historical CSV.

The local 10-K corpus is mainly English. Chinese and Japanese questions use cross-lingual query expansion for retrieval, and the final answer is generated in the requested language. Optional LLM generation improves naturalness while keeping the data boundary local: no SEC, yfinance, Yahoo Finance, or market-data API is called at FastAPI runtime.

## 6. Use of Generative AI in V&V

Generative AI can help draft test cases, identify edge cases, improve multilingual documentation, and produce more fluent summaries from retrieved local context. Human review remains necessary because an LLM may hallucinate, miss requirements, or generate unsafe advice, so the project keeps context restrictions, safety checks, API-level evaluation, and deterministic fallback.

## 7. Limitations and Future Work

- Local data may still require manual review against original public filings.
- Price data is historical monthly data, not real-time.
- No vector database or real embeddings are used.
- The LLM integration path is prepared but not enabled by default.
- The system is educational and not suitable for investment decisions.

## 8. Optional LLM Generation Layer

The original design used local data, simple RAG retrieval, deterministic answer generation, and a rule-based evaluator. During validation, deterministic generation proved reliable but sometimes produced unnatural multilingual summaries when the retrieved SEC-derived text was repetitive or legalistic.

The improved design keeps local data and retrieval, then adds an optional LLM layer only for answer wording. The LLM receives compact local context and does not call SEC, Yahoo Finance, yfinance, or market-data APIs at runtime. The evaluator, safety checks, and deterministic fallback remain in place to reduce hallucination and unsafe advice risk.

Verification now includes fallback behavior, prompt construction, placeholder filtering, safety phrase detection, and UI readability checks. This improves validation because Chinese and Japanese answers can be made more natural while preserving local-only data boundaries.

## Appendix: Development Environment

Python, FastAPI, Pydantic, pytest, Docker, local markdown, JSON, and CSV files.
