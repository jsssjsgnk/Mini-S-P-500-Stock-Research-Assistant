from fastapi import FastAPI, Query
from fastapi.responses import HTMLResponse

from app.agent import run_stock_research_agent
from app.schemas import AskRequest, AskResponse, TickerInfo, TickerSearchResponse
from app.ticker_db import list_supported_tickers, search_tickers


app = FastAPI(
    title="Mini S&P 500 Stock Research Agent",
    description=(
        "Mini S&P 500 Stock Research Agent for S&P 500 constituents with local profiles, "
        "research notes, financial data, historical prices, and rule-based evaluation. "
        "Educational demo only, not financial advice."
    ),
    version="0.4.0",
)


TEST_UI_HTML = r"""
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Mini S&P 500 Stock Agent</title>
  <style>
    :root {
      color-scheme: light;
      font-family: Arial, "Microsoft YaHei", "Yu Gothic", sans-serif;
      color: #1f2933;
      background: #f5f7fa;
    }
    body { margin: 0; }
    main {
      max-width: 900px;
      margin: 0 auto;
      padding: 32px 20px 48px;
    }
    h1 {
      margin: 0 0 8px;
      font-size: 28px;
      line-height: 1.25;
    }
    h2 {
      margin: 0 0 10px;
      font-size: 18px;
      line-height: 1.35;
    }
    .subtitle {
      margin: 0 0 24px;
      color: #52606d;
      line-height: 1.5;
    }
    .panel, .section {
      background: #ffffff;
      border: 1px solid #d9e2ec;
      border-radius: 8px;
      box-shadow: 0 8px 24px rgba(16, 24, 40, 0.06);
    }
    .panel { padding: 20px; }
    .grid {
      display: grid;
      grid-template-columns: minmax(0, 1.2fr) minmax(180px, 0.8fr);
      gap: 16px;
    }
    label {
      display: block;
      margin-bottom: 6px;
      font-weight: 700;
      font-size: 14px;
    }
    input, select, textarea, button {
      width: 100%;
      box-sizing: border-box;
      border: 1px solid #bcccdc;
      border-radius: 6px;
      font: inherit;
    }
    input, select, button {
      min-height: 44px;
      padding: 8px 10px;
    }
    textarea {
      min-height: 120px;
      resize: vertical;
      padding: 10px;
      line-height: 1.5;
    }
    button {
      margin-top: 16px;
      border-color: #2563eb;
      background: #2563eb;
      color: #ffffff;
      font-weight: 700;
      cursor: pointer;
    }
    button:disabled {
      cursor: wait;
      opacity: 0.7;
    }
    .search-wrap { position: relative; }
    .search-results {
      display: none;
      position: absolute;
      z-index: 4;
      width: 100%;
      max-height: 260px;
      overflow-y: auto;
      margin-top: 4px;
      background: #ffffff;
      border: 1px solid #bcccdc;
      border-radius: 6px;
      box-shadow: 0 10px 24px rgba(16, 24, 40, 0.12);
    }
    .search-result {
      padding: 10px;
      cursor: pointer;
      border-bottom: 1px solid #e4e7eb;
    }
    .search-result:last-child { border-bottom: 0; }
    .search-result:hover,
    .search-result:focus {
      background: #f0f5ff;
      outline: none;
    }
    .result-main { font-weight: 700; }
    .result-sub {
      margin-top: 2px;
      color: #52606d;
      font-size: 13px;
    }
    .selected-company {
      min-height: 20px;
      margin-top: 6px;
      color: #52606d;
      font-size: 13px;
    }
    .result {
      display: grid;
      gap: 14px;
      margin-top: 20px;
    }
    .section { padding: 18px; }
    .answer-text, .disclaimer {
      line-height: 1.65;
      white-space: pre-wrap;
    }
    .disclaimer { color: #52606d; }
    .error {
      color: #b42318;
      font-weight: 700;
    }
    @media (max-width: 720px) {
      .grid { grid-template-columns: 1fr; }
      main { padding: 24px 14px 36px; }
    }
  </style>
</head>
<body>
  <main>
    <h1 id="title">Mini S&P 500 Stock Agent</h1>
    <p id="subtitle" class="subtitle">Local-data research demo for S&P 500 constituents</p>

    <section class="panel" aria-label="Ask form">
      <div class="grid">
        <div class="search-wrap">
          <label id="companySearchLabel" for="companySearch">Search company or ticker</label>
          <input id="companySearch" type="text" value="NVDA" autocomplete="off" aria-autocomplete="list" aria-controls="searchResults">
          <div id="searchResults" class="search-results" role="listbox"></div>
          <div id="selectedCompany" class="selected-company">NVDA - Nvidia</div>
        </div>
        <div>
          <label id="languageLabel" for="language">Language</label>
          <select id="language">
            <option value="en">English</option>
            <option value="zh">中文</option>
            <option value="ja">日本語</option>
          </select>
        </div>
      </div>

      <div style="margin-top: 16px;">
        <label id="questionLabel" for="question">Question</label>
        <textarea id="question">What are the main risks of this company?</textarea>
      </div>

      <button id="submitButton" type="button">Ask</button>
      <div id="result" class="result"></div>
    </section>
  </main>

  <script>
    const copy = {
      en: {
        title: "Mini S&P 500 Stock Agent",
        subtitle: "Local-data research demo for S&P 500 constituents",
        companySearchLabel: "Search company or ticker",
        languageLabel: "Language",
        questionLabel: "Question",
        question: "What are the main risks of this company?",
        button: "Ask",
        loading: "Loading...",
        answer: "Answer",
        disclaimer: "Disclaimer",
        error: "Request failed"
      },
      zh: {
        title: "Mini S&P 500 股票研究助手",
        subtitle: "基于本地数据的 S&P 500 成分股研究演示",
        companySearchLabel: "搜索公司或股票代码",
        languageLabel: "回答语言",
        questionLabel: "问题",
        question: "这家公司主要有哪些风险？",
        button: "提问",
        loading: "加载中...",
        answer: "回答",
        disclaimer: "免责声明",
        error: "请求失败"
      },
      ja: {
        title: "Mini S&P 500 株式リサーチエージェント",
        subtitle: "ローカルデータに基づく S&P 500 構成銘柄リサーチデモ",
        companySearchLabel: "企業名またはティッカーを検索",
        languageLabel: "回答言語",
        questionLabel: "質問",
        question: "この会社の主なリスクは何ですか？",
        button: "質問する",
        loading: "読み込み中...",
        answer: "回答",
        disclaimer: "免責事項",
        error: "リクエストに失敗しました"
      }
    };

    const ids = ["title", "subtitle", "companySearchLabel", "languageLabel", "questionLabel"];
    const language = document.getElementById("language");
    const question = document.getElementById("question");
    const companySearch = document.getElementById("companySearch");
    const searchResults = document.getElementById("searchResults");
    const selectedCompany = document.getElementById("selectedCompany");
    const result = document.getElementById("result");
    const button = document.getElementById("submitButton");
    let selectedTicker = "NVDA";
    let searchTimer = null;

    function applyLanguage() {
      const lang = language.value;
      const current = copy[lang];
      ids.forEach((id) => {
        document.getElementById(id).textContent = current[id];
      });
      question.value = current.question;
      button.textContent = current.button;
      document.documentElement.lang = lang === "zh" ? "zh-CN" : lang === "ja" ? "ja" : "en";
      result.textContent = "";
    }

    language.addEventListener("change", applyLanguage);

    companySearch.addEventListener("input", () => {
      selectedTicker = "";
      selectedCompany.textContent = "";
      window.clearTimeout(searchTimer);
      searchTimer = window.setTimeout(() => fetchTickerResults(companySearch.value.trim()), 180);
    });

    companySearch.addEventListener("focus", () => {
      fetchTickerResults(companySearch.value.trim());
    });

    document.addEventListener("click", (event) => {
      if (!event.target.closest(".search-wrap")) {
        searchResults.style.display = "none";
      }
    });

    async function fetchTickerResults(query) {
      const response = await fetch(`/tickers/search?q=${encodeURIComponent(query)}&limit=20`);
      const data = await response.json();
      renderSearchResults(data.results || []);
    }

    function renderSearchResults(items) {
      if (!items.length) {
        searchResults.style.display = "none";
        searchResults.innerHTML = "";
        return;
      }

      searchResults.innerHTML = items.map((item) => {
        const label = `${item.ticker} - ${item.company}`;
        const sub = [item.short_name, item.sector, item.industry].filter(Boolean).join(" · ");
        return `
          <div class="search-result" role="option" tabindex="0" data-ticker="${escapeHtml(item.ticker)}" data-label="${escapeHtml(label)}">
            <div class="result-main">${escapeHtml(label)}</div>
            <div class="result-sub">${escapeHtml(sub)}</div>
          </div>
        `;
      }).join("");
      searchResults.style.display = "block";
    }

    searchResults.addEventListener("click", (event) => {
      const target = event.target.closest(".search-result");
      if (target) {
        chooseTicker(target.dataset.ticker, target.dataset.label);
      }
    });

    searchResults.addEventListener("keydown", (event) => {
      if (event.key === "Enter") {
        const target = event.target.closest(".search-result");
        if (target) {
          chooseTicker(target.dataset.ticker, target.dataset.label);
        }
      }
    });

    function chooseTicker(ticker, label) {
      selectedTicker = ticker;
      companySearch.value = ticker;
      selectedCompany.textContent = label;
      searchResults.style.display = "none";
    }

    button.addEventListener("click", async () => {
      const lang = language.value;
      const current = copy[lang];
      button.disabled = true;
      button.textContent = current.loading;
      result.className = "result";
      result.textContent = "";

      const payload = {
        question: question.value,
        language: lang
      };
      if (selectedTicker) {
        payload.ticker = selectedTicker;
      } else {
        payload.company_query = companySearch.value.trim();
      }

      try {
        const response = await fetch("/ask", {
          method: "POST",
          headers: {"Content-Type": "application/json"},
          body: JSON.stringify(payload)
        });
        const data = await response.json();
        if (!response.ok) {
          throw new Error(data.detail || current.error);
        }

        result.innerHTML = `
          <section class="section">
            <h2>${current.answer}</h2>
            <div class="answer-text">${escapeHtml(data.answer)}</div>
          </section>
          <section class="section">
            <h2>${current.disclaimer}</h2>
            <div class="disclaimer">${escapeHtml(data.disclaimer)}</div>
          </section>
        `;
      } catch (error) {
        result.className = "result error";
        result.textContent = `${current.error}: ${error.message}`;
      } finally {
        button.disabled = false;
        button.textContent = current.button;
      }
    });

    function escapeHtml(value) {
      return String(value)
        .replaceAll("&", "&amp;")
        .replaceAll("<", "&lt;")
        .replaceAll(">", "&gt;")
        .replaceAll('"', "&quot;")
        .replaceAll("'", "&#039;");
    }

    fetchTickerResults("NVDA");
  </script>
</body>
</html>
"""


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "project": "mini-sp500-stock-agent"}


@app.get("/tickers", response_model=list[TickerInfo])
def tickers() -> list[dict]:
    return list_supported_tickers()


@app.get("/tickers/search", response_model=TickerSearchResponse)
def ticker_search(
    q: str = Query(default="", description="Ticker, company name, short name, alias, sector, or industry"),
    limit: int = Query(default=20, ge=1, le=100),
) -> dict:
    return {"query": q, "results": search_tickers(q, limit=limit)}


@app.get("/test-ui", response_class=HTMLResponse)
def test_ui() -> str:
    return TEST_UI_HTML


@app.post("/ask", response_model=AskResponse)
def ask(request: AskRequest) -> AskResponse:
    return run_stock_research_agent(
        question=request.question,
        language=request.language,
        ticker=request.ticker,
        company_query=request.company_query,
    )
