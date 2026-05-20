# Data Source Policy

This project uses separately collected local data files for an educational mini stock-research demo. The normal FastAPI app runtime must use only local files and must not call SEC EDGAR, yfinance, Yahoo Finance, or any other external data API.

## S&P 500 Constituent Tickers

- The S&P 500 includes about 500 companies but may have around 503 ticker symbols because some companies have multiple share classes.
- Multiple share classes must be separate ticker records, for example GOOG/GOOGL, FOX/FOXA, NWS/NWSA, and BRK.B.
- Use `safe_ticker_filename` for files: `BRK.B -> BRK-B`, `BF.B -> BF-B`.

## Financial Statement Data

- Preferred sources: SEC EDGAR official public APIs, company annual reports, Form 10-K filings, and company investor relations pages.
- Missing, unavailable, or ambiguous values must be stored as `null`.
- Do not guess, interpolate, backfill, or fabricate official financial statement data.
- Each JSON file should include `source_note` and `data_sources`.
- Tag selection may be simplified for an educational demo and should be reviewed against original filings before formal analysis.

## Historical Price Data

- Preferred collection sources: public historical price sources such as yfinance/Yahoo Finance public data or Stooq.
- Price data is collected only by a separate script for educational demo use.
- The FastAPI app must not call live price APIs during normal runtime.
- If download fails or a ticker is unavailable, leave the CSV with headers only.
- Do not invent, interpolate, or fabricate historical prices.

## Research Notes

- Research notes must be original educational summaries.
- Use only public materials such as annual reports, Form 10-K business sections, Form 10-K risk factors, company investor relations pages, and official company websites.
- Do not copy paid analyst reports.
- Do not copy long copyrighted passages from any public source.
- Include a Source Note / 来源说明 / 出典説明 section.
- Do not include price targets, analyst ratings, buy/sell/hold recommendations, or proprietary analyst opinions.

## Company Profiles and Local Text Placeholders

- Company profiles should be concise educational summaries based on verifiable public company materials such as SEC filings, annual reports, investor relations pages, and official websites.
- English files should be prepared first from verified public sources; Chinese and Japanese files should translate or summarize the verified English content without adding new facts.
- When reliable source material has not been collected for a ticker, use a manual-verification placeholder instead of generating company facts.
- Manual-verification placeholders are allowed to keep the local file structure complete, but they must clearly state that verified local text is not available yet.
- Placeholder files are not factual company research and should be replaced with verified public-source summaries before formal use.

## Latest SEC 10-K Corpus

- The local 10-K corpus is collected directly from SEC EDGAR submissions and archive filing documents.
- The corpus uses the latest available SEC 10-K filings. It may include 2025 fiscal-year filings where available, but not every company necessarily has a 2025 10-K available.
- Collection scripts must use a proper SEC User-Agent, respect SEC rate limits, and cache downloaded submissions and filing documents.
- If fiscal year 2025 Form 10-K is not available for a company, the latest available Form 10-K is used and `filing_year` plus `filing_date` are recorded.
- Raw filing text is saved locally under `data/filings_10k/{SAFE_TICKER}/`.
- RAG chunks are saved locally under `data/rag_chunks/{SAFE_TICKER}.jsonl`.
- Each chunk should record ticker, company, CIK, form, filing year, filing date, section, chunk id, text, source type, and source URL.
- If Item 1, Item 1A, or Item 7 extraction fails, the raw filing text should still be cached and the unavailable section should not be fabricated.
- The normal FastAPI app runtime must read the local corpus only and must not call SEC EDGAR or any external API.

## Important Limitations

- Educational demo only.
- Not investment advice.
- Not trading advice.
- Not real-time data.
- Not suitable for trading or investment decisions.
- No official data should be generated or fabricated. Missing data should remain `null` or empty.
