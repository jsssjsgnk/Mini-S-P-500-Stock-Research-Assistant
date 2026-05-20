# Main App 10-K RAG Migration Plan

## Goal
Refactor the main FastAPI app so text questions use local SEC 10-K RAG chunks when available, while financial questions use structured financial JSON and price questions use local historical CSV. The app must still run before `data/rag_chunks/` is fully delivered by the other Codex window.

## Phases
- [complete] Phase 1: Read handoff, contract, source policy, current app modules, and confirm current 10-K chunk availability.
- [complete] Phase 2: Add structured query parser, 10-K chunk loader, section-aware retriever, and evidence builder.
- [complete] Phase 3: Update financial year/field helpers and Agent routing.
- [complete] Phase 4: Update answer generation to format structured evidence and send evidence to optional LLM.
- [complete] Phase 5: Add regression tests for parser, 10-K retrieval, financial year handling, API, and answer diversity.
- [complete] Phase 6: Update README/report/changelog and run full pytest/manual server checks.
- [complete] Phase 7: Refresh local monthly price CSV coverage through at least 2025-10 where available, without changing financial data or 10-K RAG chunks.
- [complete] Phase 8: Reorganize project files, remove generated/transient files, and rebuild concise architecture/function documentation under `docs/`.

## Decisions
- `data/rag_chunks/{SAFE_TICKER}.jsonl` is the primary future text corpus.
- `data/rag_chunks/` is now present and is the primary text source; profiles/research_notes are fallback only.
- No external APIs are called at FastAPI runtime.
- LLM is optional and receives backend-selected structured evidence, not arbitrary raw files.

## Errors Encountered
| Error | Attempt | Resolution |
|---|---|---|
| `data/rag_chunks/` missing while another Codex prepares files | Inspected expected summaries and directory | Implement loader/retriever to return `[]` safely and keep old text fallback until chunks arrive. |
| Chinese/Japanese questions searched mostly English 10-K chunks poorly | Added language normalization and query expansion | Retrieval now expands Chinese/Japanese questions into English 10-K terms while preserving answer language. |
| Price query `2025-10股价` appeared unavailable for some local CSVs | Refreshed price CSVs and added dedicated validation | 502/503 tickers have 2025-10; `Q` starts at 2025-11 from source and is recorded as missing without fabricated data. |
