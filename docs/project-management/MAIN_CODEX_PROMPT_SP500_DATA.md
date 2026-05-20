# 给主程序 Codex 窗口的提示词

你现在接手 `mini-sp500-stock-agent` 主程序窗口。数据采集窗口已经整理了标普 500 成分股数据，请只使用本地文件，不要在 FastAPI 正常运行时调用外部 API。

请阅读：

- `DATA_HANDOFF_FOR_MAIN_CODEX.md`
- `data/collection_summary_sp500.json`
- `data/data_sources.md`
- `data/prices/README.md`

可用数据：

- `data/tickers_sp500.json`：503 个 S&P 500 证券代码。数量超过 500 是因为部分公司有多类股票。
- `data/financials/{TICKER}.json`：SEC EDGAR Company Facts API 采集的年度 10-K US-GAAP 简化财务数据。
- `data/prices/{TICKER}.csv`：yfinance/Yahoo Finance 公开历史数据采集的 5 年月度 OHLCV。

重要规则：

- 不要生成或补造官方财务数据。
- 不要生成或补造历史股价。
- 缺失财务字段保持 `null`。
- 价格下载失败时应保留 header-only CSV。
- `financials` 的 `unit` 是 `raw_usd`，不是 `millions`。
- 正常 app runtime 只能读取本地文件。
- 项目仅用于教育演示，不是投资建议。
- 研究笔记没有全量扩展到 503 个 ticker；如果主程序开放全量 ticker，需要对缺少 profile/research note 的公司做降级处理。

建议任务：

1. 根据 `DATA_HANDOFF_FOR_MAIN_CODEX.md` 检查主程序是否要切换到 `data/tickers_sp500.json`。
2. 确保财务数字格式化逻辑正确处理 `unit=raw_usd`。
3. 确保缺少 profile 或 research note 时不会报错。
4. 不要新增运行时 live API 调用。
5. 如需展示采集状态，读取 `data/collection_summary_sp500.json`。

