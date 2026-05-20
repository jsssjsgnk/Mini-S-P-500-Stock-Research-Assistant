# Data Collection Tasks

This file is for the separate data collection workflow. The main FastAPI app does not collect external data during normal runtime.

## Data Collection Scope

- Prepare `data/tickers.json` with S&P 500 constituent ticker records.
- The S&P 500 includes about 500 companies but may have around 503 ticker symbols because some companies have multiple share classes.
- Include multiple share classes as separate ticker records, for example GOOG/GOOGL, FOX/FOXA, NWS/NWSA, BRK.B.
- Collect or prepare multilingual profiles under `data/profiles/{en,zh,ja}/`.
- Collect or prepare multilingual research notes under `data/research_notes/{en,zh,ja}/`.
- Collect verified financial statement data under `data/financials/`.
- Collect historical local price CSVs under `data/prices/`.
- Follow `DATA_CONTRACT.md` for paths, schemas, safe ticker filenames, and missing-data behavior.

## Data Integrity Rules

- Do not fabricate official financial statement values.
- Do not fabricate official historical stock prices.
- Missing or ambiguous financial values should remain `null`.
- Failed price downloads should produce no invented rows.
- Research notes must be original educational summaries and must not copy paid analyst reports.
