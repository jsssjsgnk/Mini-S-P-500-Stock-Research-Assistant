# Project Context

`mini-sp500-stock-agent` is an educational FastAPI stock research agent. It now supports the completed local S&P 500 constituent-scale dataset while remaining simple enough for a course assignment.

The S&P 500 includes about 500 companies but may have around 503 ticker symbols because some companies have multiple share classes. Examples include GOOG/GOOGL, FOX/FOXA, NWS/NWSA, and BRK.B.

## Runtime Rules

- The normal app runtime must read local files under `data/` only.
- Do not call live market APIs, SEC EDGAR, yfinance, Yahoo Finance, or scraping tools during normal app runtime.
- Do not fabricate financial data or historical prices.
- Do not provide investment advice, buy/sell/hold recommendations, trading signals, price targets, or future price predictions.
- Missing data must be handled gracefully with localized messages.
- Optional LLM answer generation may be enabled, but the LLM receives only compact context already loaded from local files. The app must still run without an API key and must fall back to deterministic generation.

## Main App Responsibility

The main app provides FastAPI endpoints, ticker search, intent detection, RAG-style retrieval, local financial and price summaries, deterministic or optional LLM answer generation, evaluation, and the simple `/test-ui`.

External data collection is handled by a separate workflow/window. The two workflows communicate through this file, `DATA_CONTRACT.md`, task files, changelog files, and the `data/` directory format.

## Completed Dataset

- Ticker universe: `data/tickers_sp500.json`
- Current ticker records: 503
- Text data: `data/profiles/{en,zh,ja}/` and `data/research_notes/{en,zh,ja}/`
- Primary 10-K text RAG corpus: `data/rag_chunks/{SAFE_TICKER}.jsonl`
- Financial data: `data/financials/`, using `unit=raw_usd`
- Price data: `data/prices/`, historical monthly CSV files

## Current Main-App Architecture

Text questions use local SEC 10-K chunks first. Profile and research-note markdown files are fallback only. Chinese and Japanese questions are expanded into English retrieval terms because the 10-K corpus is mainly English, while final answers remain in the normalized user language.

Financial questions use local structured financial JSON. Historical price questions use local CSV files. Optional LLM generation receives only backend-selected structured evidence and is never responsible for choosing the ticker, year, field, or data source.
