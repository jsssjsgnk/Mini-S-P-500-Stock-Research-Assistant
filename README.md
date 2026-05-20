# mini-sp500-stock-agent

FastAPI-based educational S&P 500 research agent using local data only.

The app supports S&P 500 constituent-scale local data, including about 503 ticker records because some companies have multiple share classes. It does not call SEC EDGAR, Yahoo Finance, yfinance, market-data APIs, or web scraping during normal FastAPI runtime.

This project is for coursework and demonstration only. It does not provide investment advice, buy/sell/hold recommendations, price targets, trading signals, or future stock price predictions.

## Quick Start

```bash
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Open:

- API docs: `http://127.0.0.1:8000/docs`
- Test UI: `http://127.0.0.1:8000/test-ui`

The `/test-ui` page intentionally shows only:

- Answer
- Disclaimer

Sources and evaluation remain available in the `/ask` API response for verification and validation.

## Main Capabilities

- Search tickers by ticker, company name, short name, alias, sector, or industry.
- Answer business, product, customer, risk, industry, and competition questions from local 10-K RAG chunks.
- Answer financial-year, financial-field, and financial-trend questions from local financial JSON.
- Answer historical price and month-specific price questions from local price CSV.
- Support English, Chinese, and Japanese questions and answers.
- Use deterministic answer generation by default.
- Optionally use an external LLM only to rewrite backend-built structured evidence.

## Important Paths

```text
app/                 FastAPI app, agent, retriever, parser, evaluator
data/                Local ticker, 10-K, financial, and price data
tests/               Pytest test suite
scripts/             Offline data collection and validation utilities
docs/                Architecture, feature, data, and setup documents
```

See [docs/INDEX.md](docs/INDEX.md) for the organized project documentation.

## Local-Only Runtime Rule

At runtime, the FastAPI app reads only local files under `data/`. External APIs are only used by offline scripts in `scripts/`, not by the normal web app.

## Optional LLM

LLM usage is disabled by default in `.env`:

```env
USE_LLM=false
```

To use BigModel GLM-4.7-Flash, fill your key in `.env` and restart the app:

```env
USE_LLM=true
LLM_PROVIDER=bigmodel
BIGMODEL_API_KEY=your_key_here
LLM_MODEL=glm-4.7-flash
LLM_API_BASE=https://open.bigmodel.cn/api/paas/v4
```

The LLM receives only structured evidence selected by the backend. It does not choose tickers, fiscal years, financial fields, source files, or facts.

## Tests

```bash
pytest
```

## Docker

```bash
docker build -t mini-sp500-stock-agent .
docker run -p 8000:8000 mini-sp500-stock-agent
```
