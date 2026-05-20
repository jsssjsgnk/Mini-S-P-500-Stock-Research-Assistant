# 标普 500 数据交接说明

本文件给主程序 Codex 窗口使用。当前窗口只负责数据采集和数据格式整理，不要求主程序运行时调用任何外部 API。

## 已整理的数据

- 成分股清单：`data/tickers_sp500.json`
- 成分股清单来源说明：`data/tickers_sp500_sources.md`
- 财务数据：`data/financials/{TICKER}.json`
- 价格数据：`data/prices/{TICKER}.csv`
- 价格数据说明：`data/prices/README.md`
- 价格覆盖校验汇总：`data/prices_collection_summary.json`
- 数据来源政策：`data/data_sources.md`
- 汇总统计：`data/collection_summary_sp500.json`
- SEC 采集日志：`logs/collect_financials_sp500.log`
- 价格采集日志：`logs/collect_prices_sp500.log`
- 校验日志：`logs/validate_sp500.log`
- 文本创建日志：`logs/create_text_placeholders_sp500.log`
- 文本校验日志：`logs/validate_text_data_sp500.log`
- 文本创建统计：`data/text_dataset_creation_summary.json`
- 文本校验统计：`data/text_data_validation_summary.json`
- 文本增强聚合统计：`data/text_enrichment_summary.json`
- 最新 SEC 10-K 原文语料：`data/filings_10k/{SAFE_TICKER}/`
- 10-K RAG chunk 文件：`data/rag_chunks/{SAFE_TICKER}.jsonl`
- 10-K 采集与校验汇总：`data/filings_10k_collection_summary.json`
- 10-K chunk 构建统计：`data/rag_chunks_build_summary.json`

## 当前采集结果

- `data/tickers_sp500.json` 共 503 个证券代码。公开 S&P 500 列表可能超过 500 行，因为部分公司有多类股票。
- 财务 JSON：503 个文件均已写入，503 个文件均包含年度数据。
- 财务年度记录：2477 条。
- 价格 CSV：503 个文件均已写入。
- 价格 CSV 行数：29932 条月度价格记录。
- Header-only 价格文件：0 个。
- 校验结果：通过，见 `logs/validate_sp500.log`。

## 文本数据补齐结果

本步骤没有重新采集财务 JSON，也没有重新采集历史价格 CSV。

已补齐的本地文本目录：

- `data/profiles/en/`
- `data/profiles/zh/`
- `data/profiles/ja/`
- `data/research_notes/en/`
- `data/research_notes/zh/`
- `data/research_notes/ja/`

文本文件统计：

- 处理 ticker 数：503
- profile 文件总数：1509
- research note 文件总数：1509
- English profile：503
- Chinese profile：503
- Japanese profile：503
- English research note：503
- Chinese research note：503
- Japanese research note：503
- 非占位教育摘要文件：3018
- 需人工验证的占位文件：0
- 缺失文本文件：0
- 禁用表达命中：0
- 文本校验结果：通过，见 `logs/validate_text_data_after_remaining.log`

文本增强批次结果：

- 已成功增强 ticker 数：498
- 英文 profile 替换数：498
- 英文 research note 替换数：498
- 中文 profile 更新数：498
- 中文 research note 更新数：498
- 日文 profile 更新数：498
- 日文 research note 更新数：498
- 原有非占位 ticker 跳过数：5
- SEC 10-K 分段提取失败并保留占位的 ticker 数：0
- 仍保留占位的 ticker：无
- 已运行批次日志：
  - `logs/enrich_text_from_sec_batch_001.log`
  - `logs/enrich_text_from_sec_batch_002.log`
  - `logs/enrich_text_from_sec_batch_003.log`
  - `logs/enrich_text_from_sec_batch_004.log`
  - `logs/enrich_text_from_sec_batch_005.log`
  - `logs/enrich_text_from_sec_batch_006.log`
  - `logs/enrich_text_from_sec_batch_007.log`
  - `logs/enrich_text_from_sec_batch_008.log`
  - `logs/enrich_text_from_sec_batch_009.log`
  - `logs/enrich_text_from_sec_batch_010.log`
  - `logs/enrich_text_from_sec_batch_011_remaining.log`

重要说明：

- 本轮已用 SEC 最新可用 10-K 自动增强全部剩余占位文本。
- 当前没有 manual-verification placeholder，但主程序仍应保留缺失/占位文本的降级能力，方便未来 ticker 变更。
- 文本文件仅用于教育演示，不构成投资建议。

## 最新 SEC 10-K 语料库结果

本步骤没有重新采集财务 JSON、历史价格 CSV 或 ticker 清单。语料库直接使用 SEC EDGAR latest available Form 10-K filings，并在本地缓存原始 filing 文本与可提取章节。

输出目录：

- `data/filings_10k/{SAFE_TICKER}/metadata.json`
- `data/filings_10k/{SAFE_TICKER}/filing.html`
- `data/filings_10k/{SAFE_TICKER}/filing.txt`
- `data/filings_10k/{SAFE_TICKER}/sections/item_1_business.txt`
- `data/filings_10k/{SAFE_TICKER}/sections/item_1a_risk_factors.txt`
- `data/filings_10k/{SAFE_TICKER}/sections/item_7_mda.txt`
- `data/rag_chunks/{SAFE_TICKER}.jsonl`

10-K 语料库统计：

- 处理 ticker 数：503
- 找到最新可用 10-K：503
- fiscal year 2025 filing：474
- earlier-than-2025 latest available filing：0
- later-than-2025 latest available filing：29
- non-2025 latest available filing：29
- Item 1. Business 提取成功：442
- Item 1A. Risk Factors 提取成功：503
- Item 7. MD&A 提取成功：492
- raw filing only ticker：0
- 失败 ticker：0
- RAG chunk 文件：503
- RAG chunk 总数：78313
- 校验结果：通过，见 `data/filings_10k_collection_summary.json`

重要口径：

The corpus uses the latest available SEC 10-K filings. It may include 2025 fiscal-year filings where available, but not every company necessarily has a 2025 10-K available.

每个 RAG chunk 包含：

```json
{
  "ticker": "AAPL",
  "company": "Apple Inc.",
  "cik": "0000320193",
  "form": "10-K",
  "filing_year": 2025,
  "filing_date": "2025-10-31",
  "section": "Item 1. Business",
  "chunk_id": "AAPL-item_1_business-0001",
  "text": "...",
  "source_type": "SEC EDGAR latest available Form 10-K",
  "source_url": "https://www.sec.gov/Archives/..."
}
```

主程序接入建议：

- 后续 business/risk/industry RAG 应优先读取 `data/rag_chunks/{SAFE_TICKER}.jsonl`。
- 如果某个章节未提取成功，主程序可以降级到该 ticker 的其他章节 chunk 或 `data/filings_10k/{SAFE_TICKER}/filing.txt`。
- 不要在 FastAPI 正常运行时调用 SEC、EDGAR、requests 或任何外部 API。
- `filing_year` 是 latest available Form 10-K 的报告年度或 filing date 年份，不代表所有公司都有 2025 财年 10-K。

## 数据来源

财务数据来自 SEC EDGAR Company Facts API：

```text
https://data.sec.gov/api/xbrl/companyfacts/CIK##########.json
```

价格数据通过 `yfinance` 获取 Yahoo Finance 公开历史数据。`yfinance` 不是 Yahoo 官方产品，本项目仅用于教育演示。

成分股列表来自公开 S&P 500 constituents 表，具体来源记录在 `data/tickers_sp500_sources.md`。

## 财务 JSON 格式

文件路径：

```text
data/financials/{TICKER}.json
```

示例结构：

```json
{
  "ticker": "AAPL",
  "company": "Apple Inc.",
  "cik": "0000320193",
  "currency": "USD",
  "unit": "raw_usd",
  "source_type": "SEC EDGAR Company Facts API",
  "source_url": "https://data.sec.gov/api/xbrl/companyfacts/CIK0000320193.json",
  "collected_at": "2026-05-20T...",
  "source_note": "Collected from SEC EDGAR Company Facts API. Missing or ambiguous fields are null; no values were fabricated.",
  "fields_note": "Values are simplified annual 10-K US-GAAP facts when available...",
  "years": [
    {
      "fiscal_year": 2025,
      "revenue": 416161000000,
      "gross_profit": 195201000000,
      "operating_income": 133050000000,
      "net_income": 112010000000,
      "total_assets": 359241000000,
      "total_liabilities": 285508000000,
      "operating_cash_flow": 111482000000,
      "capital_expenditure": 12715000000,
      "free_cash_flow": 98767000000,
      "r_and_d_expense": 34550000000
    }
  ]
}
```

字段说明：

- `unit` 为 `raw_usd`，表示原始美元数值，不是百万美元。
- `years` 是最近年度 10-K US-GAAP facts 的简化提取结果。
- 缺失或不明确字段为 `null`。
- 不要在主程序中猜测、插值或补造缺失值。
- `free_cash_flow` 只在 `operating_cash_flow` 和 `capital_expenditure` 都存在时计算，否则为 `null`。

财务字段累计缺失数量：

```json
{
  "revenue": 163,
  "gross_profit": 1560,
  "operating_income": 566,
  "net_income": 12,
  "total_assets": 2,
  "total_liabilities": 707,
  "operating_cash_flow": 65,
  "capital_expenditure": 354,
  "free_cash_flow": 419,
  "r_and_d_expense": 1414
}
```

## 价格 CSV 格式

文件路径：

```text
data/prices/{TICKER}.csv
```

表头：

```text
date,open,high,low,close,adj_close,volume,source
```

说明：

- 数据频率：月度。
- 采集区间：`period=5y`。
- `auto_adjust=False`。
- `source` 固定为 `yfinance/Yahoo Finance public historical data`。
- 如果未来某个 ticker 下载失败，CSV 应保留表头，不要补造价格。

## 价格数据刷新结果

本步骤只刷新了 `data/prices/` 价格 CSV 和相关价格汇总/验证文件，没有修改财务 JSON、10-K RAG chunks 或 ticker 清单。

刷新命令：

```bash
python scripts/collect_prices.py --tickers data/tickers_sp500.json --out data/prices --period 5y --interval 1mo --summary data/prices_collection_summary.json --require-month 2025-10
python scripts/validate_prices.py --tickers data/tickers_sp500.json --prices-dir data/prices --required-month 2025-10 --summary data/prices_collection_summary.json
```

当前价格覆盖统计：

- ticker 总数：503
- 找到 CSV 文件：503
- 缺失 CSV 文件：0
- 最早日期：2021-06-01
- 最新日期：2026-05-01
- 包含 2025-10 月度记录的 ticker：502
- 缺少 2025-10 月度记录的 ticker：`Q`
- header-only CSV：0
- malformed CSV：0
- duplicate dates：0
- non-monotonic dates：0
- 2025-10 之后存在月份缺口的 ticker：`Q`

常见 ticker 验证：

- `NVDA`、`AAPL`、`MSFT`、`AMZN`、`GOOGL` 均包含 `2025-10` 月度价格记录。

日期规则：

- 月度记录日期来自 yfinance/Yahoo Finance 的月度索引，当前为每月首日格式，例如 `2025-10-01`。
- 主程序处理 `"2025-10股价"` 这类查询时，应按 `date.startswith("2025-10")` 查找月份记录，而不是要求精确到 `2025-10-31`。
- 正常 FastAPI runtime 仍然只能读取本地 CSV，不应调用 yfinance、Yahoo Finance 或任何外部 API。

## 成分股清单格式

文件路径：

```text
data/tickers_sp500.json
```

每条记录：

```json
{
  "ticker": "AAPL",
  "company": "Apple Inc.",
  "short_name": "Apple Inc.",
  "aliases": ["aapl", "apple inc."],
  "sector": "Information Technology",
  "industry": "Technology Hardware, Storage & Peripherals"
}
```

## 主程序接入建议

- 如果主程序仍然只展示 5 家演示公司，继续使用 `data/tickers.json`。
- 如果主程序要扩展到完整 S&P 500，请改为读取 `data/tickers_sp500.json`，并确保缺少 profile/research note 时有友好的降级提示。
- 不要在 FastAPI 正常运行时调用 SEC、Yahoo Finance、yfinance 或外部 API。
- 财务展示逻辑要按 `unit=raw_usd` 格式化，不要再按百万美元解释。
- profile 和 research note 文件结构已为 503 个 ticker 全量补齐，当前 3018 个文本文件均为非占位教育摘要。
- 主程序应仍然优雅处理未来可能出现的缺失或占位文本。

## 已执行命令

```bash
python scripts/collect_financials_sec.py --tickers data/tickers_sp500.json --out data/financials --user-agent "mini-sp500-stock-agent educational-demo xzk@example.com" --sleep 0.2
python scripts/collect_prices.py --tickers data/tickers_sp500.json --out data/prices --period 5y
python scripts/collect_prices.py --tickers data/tickers_sp500.json --out data/prices --period 5y --interval 1mo --summary data/prices_collection_summary.json --require-month 2025-10
python scripts/validate_prices.py --tickers data/tickers_sp500.json --prices-dir data/prices --required-month 2025-10 --summary data/prices_collection_summary.json
python scripts/validate_collected_data.py --tickers data/tickers_sp500.json
python scripts/create_text_placeholders.py --tickers data/tickers_sp500.json
python scripts/validate_text_data.py --tickers data/tickers_sp500.json
python scripts/enrich_text_from_sec.py --tickers data/tickers_sp500.json --user-agent "mini-sp500-stock-agent educational-demo xzk@example.com" --limit 50 --include-demo
python scripts/enrich_text_from_sec.py --tickers data/tickers_sp500.json --user-agent "mini-sp500-stock-agent educational-demo xzk@example.com" --offset 50 --limit 50
python scripts/enrich_text_from_sec.py --tickers data/tickers_sp500.json --user-agent "mini-sp500-stock-agent educational-demo xzk@example.com" --offset 100 --limit 50
python scripts/enrich_text_from_sec.py --tickers data/tickers_sp500.json --user-agent "mini-sp500-stock-agent educational-demo xzk@example.com" --offset 150 --limit 50
python scripts/enrich_text_from_sec.py --tickers data/tickers_sp500.json --user-agent "mini-sp500-stock-agent educational-demo xzk@example.com" --offset 200 --limit 50
python scripts/enrich_text_from_sec.py --tickers data/tickers_sp500.json --user-agent "mini-sp500-stock-agent educational-demo xzk@example.com" --offset 250 --limit 50
python scripts/enrich_text_from_sec.py --tickers data/tickers_sp500.json --user-agent "mini-sp500-stock-agent educational-demo xzk@example.com" --offset 300 --limit 50
python scripts/enrich_text_from_sec.py --tickers data/tickers_sp500.json --user-agent "mini-sp500-stock-agent educational-demo xzk@example.com" --offset 350 --limit 50
python scripts/enrich_text_from_sec.py --tickers data/tickers_sp500.json --user-agent "mini-sp500-stock-agent educational-demo xzk@example.com" --offset 400 --limit 50
python scripts/enrich_text_from_sec.py --tickers data/tickers_sp500.json --user-agent "mini-sp500-stock-agent educational-demo xzk@example.com" --offset 450 --limit 53
python scripts/enrich_text_from_sec.py --tickers data/tickers_sp500.json --user-agent "mini-sp500-stock-agent educational-demo xzk@example.com" --only "BK,BMY,CTSH,EPAM,EXC,FDX,GIS,GM,HSIC,MDT,PFE,USB"
python scripts/aggregate_text_enrichment.py
python scripts/validate_text_data.py --tickers data/tickers_sp500.json
python scripts/collect_latest_10k_text.py --tickers data/tickers_sp500.json --out data/filings_10k --summary data/filings_10k_collection_summary.json --user-agent "mini-sp500-stock-agent educational-demo xzk@example.com" --sleep 0.2
python scripts/build_10k_rag_chunks.py --filings-dir data/filings_10k --out data/rag_chunks --summary data/rag_chunks_build_summary.json
python scripts/validate_10k_corpus.py --tickers data/tickers_sp500.json --filings-dir data/filings_10k --chunks-dir data/rag_chunks --summary data/filings_10k_collection_summary.json
```
