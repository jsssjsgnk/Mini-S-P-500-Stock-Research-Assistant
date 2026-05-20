# Historical Price Data

These CSV files contain local monthly historical price data collected separately for the course demo.

## Source

- Source access method: `yfinance`.
- Underlying public data source: Yahoo Finance public historical data when available.
- `yfinance` is not an official Yahoo product.
- The source column in each CSV is: `yfinance/Yahoo Finance public historical data`.

## Limitations

- Data is not real-time.
- Data is for educational demo use only.
- Data is not suitable for trading or investment decisions.
- The FastAPI app does not call yfinance, Yahoo Finance, or any other live price API during normal runtime.
- If a download fails, the CSV file should contain headers only. Missing prices must not be invented.

## Schema

```text
date,open,high,low,close,adj_close,volume,source
```
