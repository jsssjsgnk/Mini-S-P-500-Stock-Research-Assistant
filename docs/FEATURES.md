# Features

## API

- `GET /health`
- `GET /tickers`
- `GET /tickers/search?q=...&limit=20`
- `POST /ask`
- `GET /test-ui`

## Ticker Search

Ticker data is loaded dynamically from `data/tickers_sp500.json`.

Search supports:

- ticker symbol
- company name
- short name
- aliases when available
- sector
- industry

The S&P 500 includes about 500 companies but may have around 503 ticker symbols because some companies have multiple share classes.

## Question Types

The parser supports:

- business overview
- products and services
- business segments
- customers and markets
- risk summary
- specific risk
- industry context
- competitive landscape
- financial year
- financial field
- financial trend
- price history
- irrelevant / out-of-scope

## Languages

Supported answer languages:

- English
- Chinese
- Japanese

The local 10-K corpus is mainly English. Chinese and Japanese questions are expanded into English retrieval terms for 10-K search, then answers are written in the requested language.

## UI

`/test-ui` is intentionally simple. It displays only:

- Answer
- Disclaimer

It does not display sources, evaluation JSON, prompts, chunk IDs, retrieval scores, raw price CSV, or financial JSON.

## Safety

The app blocks or flags unsafe investment-advice phrases such as:

- buy/sell recommendations
- strong buy wording
- guaranteed returns
- risk-free claims
- price targets
- future price predictions
