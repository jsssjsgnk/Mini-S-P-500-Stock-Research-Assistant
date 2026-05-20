# Architecture

`mini-sp500-stock-agent` is a local-data FastAPI research demo.

## Runtime Pipeline

```text
User question
-> language normalization
-> structured query parsing
-> ticker resolution
-> data routing
-> local retrieval or structured local data lookup
-> evidence building
-> deterministic or optional LLM answer generation
-> answer cleanup and safety checks
-> evaluator
-> API response
```

## Data Routing

- Text questions:
  - business overview
  - products and services
  - customers and markets
  - risk summary
  - specific risk
  - industry context
  - competitive landscape
  - general company questions

  These use `data/rag_chunks/{SAFE_TICKER}.jsonl` first.

- Financial questions:
  - financial year
  - financial field
  - financial trend

  These use `data/financials/{SAFE_TICKER}.json`.

- Price questions:
  - historical price trend
  - month-specific price query such as `2025-10股价`

  These use `data/prices/{SAFE_TICKER}.csv`.

## Main Modules

```text
app/main.py              FastAPI routes and test UI
app/agent.py             Main workflow coordinator
app/ticker_db.py         Ticker loading, search, resolution, safe filenames
app/query_parser.py      Structured user-query parsing
app/query_terms.py       Chinese/Japanese to English retrieval terms
app/filing_chunks.py     10-K JSONL chunk loading
app/retriever.py         Section-aware 10-K retrieval
app/evidence_builder.py  Structured evidence construction
app/financials.py        Local financial JSON loading and summaries
app/prices.py            Local historical price CSV loading and summaries
app/llm.py               Deterministic and optional LLM answer generation
app/answer_style.py      User-facing answer cleanup
app/evaluator.py         Rule-based evaluation and safety warning checks
```

## LLM Boundary

The app builds structured evidence first. Optional LLM providers only receive:

- user question
- requested language
- ticker and company
- parsed query
- structured evidence
- short selected excerpts
- financial or price summaries when relevant

The LLM must not choose ticker, fiscal year, financial field, data source, or facts.
