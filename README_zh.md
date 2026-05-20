# mini-sp500-stock-agent 中文说明

这是一个基于 FastAPI 的教学演示项目，用本地 S&P 500 成分股数据实现一个简化的股票研究 Agent。

项目运行时只读取 `data/` 下的本地文件，不在 FastAPI 正常运行过程中调用 SEC、Yahoo Finance、yfinance、实时行情 API 或网页爬虫。

本项目仅用于课程演示，不提供投资建议、买卖建议、持有建议、目标价、交易信号或未来股价预测。

## 快速启动

```bash
pip install -r requirements.txt
uvicorn app.main:app --reload
```

打开：

- API 文档：`http://127.0.0.1:8000/docs`
- 测试界面：`http://127.0.0.1:8000/test-ui`

测试界面只显示：

- 回答
- 免责声明

API 的 `/ask` 响应仍然保留 `sources` 和 `evaluation`，用于验证与确认。

## 主要功能

- 支持约 503 条 S&P 500 ticker 记录。
- 支持 ticker、公司名、简称、行业、板块搜索。
- 业务、产品、客户、风险、行业、竞争格局问题优先使用本地 10-K RAG chunks。
- 财务年度、财务字段、财务趋势问题使用本地 financial JSON。
- 历史股价和指定月份股价问题使用本地 price CSV。
- 支持英文、中文、日语。
- 默认使用 deterministic 本地回答生成。
- 可选接入 LLM，但 LLM 只根据后端构建好的结构化证据改写答案。

## 文档

详细文档已整理到 [docs/INDEX.md](docs/INDEX.md)。

常用文档：

- [架构](docs/ARCHITECTURE.md)
- [功能](docs/FEATURES.md)
- [数据结构](docs/DATA_LAYOUT.md)
- [LLM 配置](docs/LLM_SETUP.md)
- [开发维护](docs/DEVELOPMENT.md)

## LLM 开关

默认关闭：

```env
USE_LLM=false
```

如果要使用 BigModel GLM-4.7-Flash：

```env
USE_LLM=true
LLM_PROVIDER=bigmodel
BIGMODEL_API_KEY=你的_key
LLM_MODEL=glm-4.7-flash
LLM_API_BASE=https://open.bigmodel.cn/api/paas/v4
```

修改 `.env` 后需要重启服务。
