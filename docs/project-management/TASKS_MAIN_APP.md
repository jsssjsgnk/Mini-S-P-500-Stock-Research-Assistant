# Main App Tasks

## Current Scope

- Keep the FastAPI app local-file-only at normal runtime.
- Support dynamic S&P 500 constituent ticker records from `data/tickers.json`.
- Do not assume a fixed company count. The dataset may contain around 503 ticker symbols because some companies have multiple share classes.
- Treat multiple share classes as separate records, for example GOOG/GOOGL, FOX/FOXA, NWS/NWSA, BRK.B.
- Use `safe_ticker_filename` for all profile, research note, financial, and price file reads.
- Provide `/tickers`, `/tickers/search`, `/ask`, `/docs`, and `/test-ui`.
- Keep `/test-ui` simple: Answer and Disclaimer only in the normal result view.
- Preserve API-level `sources` and `evaluation` for Verification and Validation.
- Support optional LLM answer generation from compact local context while keeping deterministic fallback as the default.
- Never expose API keys, prompts, raw model responses, sources, or evaluation details in `/test-ui`.

## Completed Main-App Work

- Added robust ticker search and resolution.
- Added safe filename conversion for dot and slash tickers.
- Updated RAG, financials, and prices modules to handle missing files gracefully.
- Updated Agent workflow for out-of-scope, price, financial, risk, industry, and general-company questions.
- Updated documentation wording from fixed 500-company assumptions to S&P 500 constituent ticker records.
- Added optional OpenAI/Ollama-style LLM answer generation with local-context prompts, safety post-processing, and deterministic fallback.

## Completed 10-K RAG Migration

- Text questions now use `data/rag_chunks/{SAFE_TICKER}.jsonl` first.
- Financial questions use `data/financials/{SAFE_TICKER}.json`.
- Historical price questions use `data/prices/{SAFE_TICKER}.csv`.
- Query parsing now returns structured intent, sub-intent, target year, financial fields, text focus, section preferences, language, and data needs.
- Chinese/Japanese questions use cross-lingual retrieval-term expansion over English 10-K chunks.
- Optional LLM generation receives structured local evidence only; deterministic fallback remains the no-key default.
- `/test-ui` remains simple and displays only Answer and Disclaimer.
