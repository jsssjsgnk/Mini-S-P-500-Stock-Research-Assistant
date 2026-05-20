# Development

## Install

```bash
pip install -r requirements.txt
```

## Run

```bash
uvicorn app.main:app --reload
```

## Test

```bash
pytest
```

## Runtime Rule

Normal FastAPI runtime must not call external data APIs. It should only read from local files in `data/`.

Offline data scripts live in `scripts/` and are separate from app runtime.

## Cleanup Policy

Generated files that can be removed safely:

```text
__pycache__/
.pytest_cache/
uvicorn.out.log
uvicorn.err.log
```

Do not delete:

```text
data/rag_chunks/
data/filings_10k/
data/financials/
data/prices/
data/tickers_sp500.json
```

These are part of the local dataset.
