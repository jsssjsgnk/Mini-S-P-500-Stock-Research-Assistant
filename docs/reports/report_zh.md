# Mini S&P 500 Research Agent 课程报告

## 1. 引言

本 FastAPI 课程演示系统已经接入完整的本地 S&P 500 成分股级数据集。数据集包含 503 条 ticker 记录。S&P 500 大约包含 500 家公司，但由于部分公司有多个股票类别，ticker symbol 可能约为 503 个，例如 GOOG/GOOGL、FOX/FOXA、NWS/NWSA 和 BRK.B。

系统运行时只读取本地文件，不提供投资建议、买卖建议、目标价或未来股价预测。

## 2. 开发的程序

程序使用 `data/tickers_sp500.json`、多语言公司资料、多语言研究笔记、本地财务 JSON 和本地历史月度股价 CSV。财务字段单位为 `raw_usd`，展示时格式化为百万、十亿或万亿美元。

UI 使用搜索式 ticker 选择，以适配 503 条记录。普通 `/test-ui` 只显示回答和免责声明，而 `/ask` API 仍保留 `sources` 与 `evaluation` 用于验证与确认。

答案生成默认采用确定性模板。`app/llm.py` 将确定性生成和未来 `generate_answer_with_llm` 接入口分离，方便以后接入真实 LLM。

## 3. 开发过程

项目按迭代方式开发：FastAPI 骨架、ticker 验证、本地 RAG、多语言答案、评估器、财务与价格模块、搜索式 UI、S&P 500 规模 ticker 加载、placeholder 检测，以及最终测试与文档。

## 4. 验证

| 测试用例 | 目的 |
| --- | --- |
| `/health` | 确认后端可用。 |
| `/tickers` | 确认返回 503 条本地 ticker 记录。 |
| `/tickers/search` | 确认支持 ticker、公司名、别名、sector、industry 搜索。 |
| `/ask` ticker 请求 | 确认指定 ticker 的工作流。 |
| `/ask` company_query 请求 | 确认搜索式 query 解析。 |
| 财务问题 | 确认本地 `raw_usd` 财务摘要。 |
| 股价问题 | 确认本地历史月度价格摘要。 |
| placeholder 文本 | 确认未验证文本不会被当作事实依据。 |
| 无关问题 | 确认范围外回答。 |
| `/test-ui` | 确认只显示回答和免责声明。 |

## 5. 确认

该系统适合作为课程级研究助手，因为它能从独立的本地数据源回答业务、风险、行业、财务趋势和历史股价问题。系统不在运行时访问外部 API，并能拒绝无关问题。

## 6. 生成式 AI 在 V&V 中的使用

生成式 AI 可帮助生成测试用例、发现边界情况和改进多语言文档。但 AI 可能遗漏需求或生成较浅的测试，因此仍需要人工审查。

## 7. 局限与未来工作

- 本地数据仍可能需要人工对照原始公开文件复核。
- 股价数据是历史月度数据，不是实时数据。
- 未使用向量数据库或真实 embedding。
- LLM 接入口已准备，但默认不启用。
- 系统仅用于教学，不适合投资决策。

## 8. 可选 LLM 生成层

原始设计使用本地数据、简单 RAG 检索、确定性答案生成和规则评估器。验证过程中发现，确定性生成虽然稳定可控，但在处理 SEC 风格文本时，中日文回答可能不够自然，甚至容易保留英文片段。

改进后的设计保留本地数据和检索流程，只在答案生成层增加可选 LLM。LLM 只接收压缩后的本地上下文，不访问外部股票、公司、SEC 或行情数据。系统仍保留确定性回退、规则评估和安全短语检查，避免投资建议、买卖建议、目标价和未来股价预测。

V&V 中增加了回退行为、prompt 构造、placeholder 过滤、禁止短语检测和 `/test-ui` 可读性测试。LLM 可以提升多语言自然度，但也可能幻觉，因此必须配合本地上下文限制和人工复核。

## 附录：开发环境

Python、FastAPI、Pydantic、pytest、Docker，以及本地 markdown、JSON、CSV 文件。

## 9. 10-K RAG 架构更新

旧版本主要依赖 profiles 和 research_notes 生成摘要，并用较粗的意图分类和固定模板生成答案。验证中发现，不同公司的业务回答可能过于相似，中文和日文回答也可能混入英文 SEC 片段。

改进后的主应用把 `data/rag_chunks/{SAFE_TICKER}.jsonl` 作为文本问题的主数据源。业务、产品、客户、风险、行业和竞争问题优先检索本地 10-K chunks；财务年份和字段问题使用 `data/financials/{SAFE_TICKER}.json`；历史股价问题使用 `data/prices/{SAFE_TICKER}.csv`。

系统新增结构化 query parser，输出 intent、sub_intent、target_year、financial_fields、text_focus、section_preferences 和数据需求标记。对于中文和日文问题，系统会扩展英文检索词，在主要为英文的本地 10-K corpus 中检索证据，然后按用户语言生成最终回答。LLM 只用于表达层，不负责选择 ticker、年份、字段或事实来源。
