# Data Layout

The FastAPI runtime reads local files only.

## Directory Structure

```text
data/
  tickers_sp500.json
  tickers.json
  data_sources.md
  rag_chunks/{SAFE_TICKER}.jsonl
  filings_10k/{SAFE_TICKER}/
  financials/{SAFE_TICKER}.json
  prices/{SAFE_TICKER}.csv
  profiles/{en,zh,ja}/{SAFE_TICKER}.md
  research_notes/{en,zh,ja}/{SAFE_TICKER}.md
```

## Ticker Universe

Primary ticker file:

```text
data/tickers_sp500.json
```

Fallback demo ticker file:

```text
data/tickers.json
```

## Safe Ticker Filename

Use `safe_ticker_filename(ticker)` when reading local files:

```text
BRK.B -> BRK-B
BF.B  -> BF-B
BRK/B -> BRK-B
```

Financial and price loaders also support raw dot ticker filenames for compatibility when present.

## 10-K RAG Chunks

Primary text corpus:

```text
data/rag_chunks/{SAFE_TICKER}.jsonl
```

Each JSONL row may include:

```json
{
  "ticker": "NVDA",
  "company": "Nvidia",
  "form": "10-K",
  "filing_year": 2025,
  "filing_date": "2025-03-...",
  "section": "Item 1A. Risk Factors",
  "chunk_id": "NVDA_2025_item1a_001",
  "text": "...",
  "source_type": "SEC EDGAR 10-K",
  "source_url": "https://www.sec.gov/Archives/..."
}
```

## Financial JSON

Path:

```text
data/financials/{SAFE_TICKER}.json
```

Values use raw USD when available. Missing values must stay `null`; the app must not fabricate values.

## Price CSV

Path:

```text
data/prices/{SAFE_TICKER}.csv
```

Schema:

```csv
date,open,high,low,close,adj_close,volume,source
```

The app supports historical monthly data and can also summarize multiple daily rows if a CSV contains daily data for a requested month.

## Fallback Markdown

Generated multilingual profiles and research notes are fallback only:

```text
data/profiles/{language}/{SAFE_TICKER}.md
data/research_notes/{language}/{SAFE_TICKER}.md
```
