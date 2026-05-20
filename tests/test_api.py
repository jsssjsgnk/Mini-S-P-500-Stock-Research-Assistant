from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_health_returns_200():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_tickers_returns_sp500_public_fields():
    response = client.get("/tickers")
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 503
    assert {"ticker", "company", "short_name", "sector", "industry"}.issubset(data[0].keys())


def test_ticker_search_api():
    assert client.get("/tickers/search", params={"q": "nvidia", "limit": 20}).json()["results"][0]["ticker"] == "NVDA"
    assert client.get("/tickers/search", params={"q": "英伟达"}).json()["results"][0]["ticker"] == "NVDA"
    assert any(item["ticker"] == "AAPL" for item in client.get("/tickers/search", params={"q": "apple"}).json()["results"])


def test_test_ui_contains_search_input_and_hides_internal_sections():
    response = client.get("/test-ui")
    assert response.status_code == 200
    html = response.text
    assert "Search company or ticker" in html
    assert "搜索公司或股票代码" in html
    assert "企業名またはティッカーを検索" in html
    assert 'id="companySearch"' in html
    assert 'id="tickerDropdown"' not in html
    assert "Sources" not in html
    assert "参考依据" not in html
    assert "Quality Evaluation" not in html
    assert "质量评估" not in html
    assert "evaluation" not in html
    assert "raw" not in html.lower()
    assert "price CSV" not in html


def test_ask_with_nvda_valid_question_returns_200():
    response = client.post(
        "/ask",
        json={"ticker": "NVDA", "question": "What are the main risks of this company?"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["ticker"] == "NVDA"
    assert data["company"] == "Nvidia"


def test_ask_with_company_query_alias_works():
    response = client.post(
        "/ask",
        json={"company_query": "英伟达", "question": "这家公司主要风险是什么？", "language": "zh"},
    )
    assert response.status_code == 200
    assert response.json()["ticker"] == "NVDA"


def test_ask_with_unknown_company_query_returns_clear_error():
    response = client.post(
        "/ask",
        json={"company_query": "unknown company", "question": "What are the risks?", "language": "en"},
    )
    assert response.status_code == 404
    assert "could not be found" in response.json()["detail"]


def test_ask_response_contains_required_fields():
    response = client.post(
        "/ask",
        json={"ticker": "NVDA", "question": "What are the main risks of this company?"},
    )
    data = response.json()
    assert "answer" in data
    assert "sources" in data
    assert "evaluation" in data
    assert "disclaimer" in data
    assert len(data["sources"]) > 0


def test_answer_does_not_expose_internal_details():
    response = client.post(
        "/ask",
        json={"ticker": "NVDA", "question": "What are the main risks of this company?"},
    )
    answer = response.json()["answer"]
    forbidden = ["chunk-", "##", "retrieval score", "{", "}", "date,open,high,low,close"]
    assert all(term not in answer.lower() for term in forbidden)


def test_risk_answer_has_no_source_preface_or_accounting_noise():
    response = client.post(
        "/ask",
        json={"ticker": "NVDA", "question": "这家公司主要有哪些风险？", "language": "zh"},
    )
    data = response.json()
    answer = data["answer"]

    forbidden = [
        "根据本地 10-K",
        "本地 10-K 片段",
        "chunk",
        "证据",
        "audited the accompanying",
        "consolidated balance sheets",
        "derivative financial instruments",
        "inventory provisions",
        "shareholders' equity",
    ]
    assert response.status_code == 200
    assert answer.startswith("Nvidia")
    assert all(term.lower() not in answer.lower() for term in forbidden)
    assert data["sources"]
    assert all(source.get("section") in {"Item 1A. Risk Factors", "Risk Factors"} for source in data["sources"])


def test_english_risk_answer_has_no_source_preface():
    response = client.post(
        "/ask",
        json={"ticker": "NVDA", "question": "What are the main risks of this company?", "language": "en"},
    )
    answer = response.json()["answer"]
    forbidden = ["Based on local 10-K", "local chunks", "retrieved chunks"]
    assert response.status_code == 200
    assert answer.startswith("Nvidia")
    assert all(term.lower() not in answer.lower() for term in forbidden)


def test_ask_with_financial_question_returns_natural_answer():
    response = client.post(
        "/ask",
        json={
            "ticker": "MSFT",
            "question": "How did revenue, profit, and cash flow trend?",
            "language": "en",
        },
    )
    data = response.json()
    assert response.status_code == 200
    assert "local historical financial statement data" in data["answer"]
    assert "$" in data["answer"]
    assert "sources" in data
    assert "evaluation" in data
    assert "chunk-" not in data["answer"]
    assert "{" not in data["answer"]


def test_ask_with_price_question_returns_natural_answer():
    response = client.post(
        "/ask",
        json={
            "ticker": "AMZN",
            "question": "How has AMZN's stock price performed recently?",
            "language": "en",
        },
    )
    data = response.json()
    assert response.status_code == 200
    assert "current local data range" in data["answer"]
    assert "not real-time" in data["answer"]
    assert "date,open,high,low,close" not in data["answer"]
    assert "you should buy" not in data["answer"].lower()
    assert "you should sell" not in data["answer"].lower()
    assert "will increase" not in data["answer"].lower()


def test_ask_with_industry_question_uses_research_notes():
    response = client.post(
        "/ask",
        json={
            "ticker": "NVDA",
            "question": "What is the industry context and competitive landscape?",
            "language": "en",
        },
    )
    data = response.json()
    assert response.status_code == 200
    assert any(
        "research_notes" in source["chunk_id"] or source.get("section") in {"Item 1. Business", "Item 7. MD&A"}
        for source in data["sources"]
    )


def test_chinese_and_japanese_answers_use_selected_language():
    zh_response = client.post(
        "/ask",
        json={"ticker": "NVDA", "question": "这家公司主要有哪些风险？", "language": "zh"},
    )
    ja_response = client.post(
        "/ask",
        json={"ticker": "NVDA", "question": "この会社の主なリスクは何ですか？", "language": "ja"},
    )
    assert "主要面临以下几类风险" in zh_response.json()["answer"]
    assert "主なリスクは以下のように整理できます" in ja_response.json()["answer"]


def test_localized_risk_answers_do_not_paste_raw_english_chunks():
    zh_response = client.post(
        "/ask",
        json={"ticker": "NVDA", "question": "这家公司主要有哪些风险？", "language": "zh"},
    )
    ja_response = client.post(
        "/ask",
        json={"ticker": "NVDA", "question": "この会社の主なリスクは何ですか？", "language": "ja"},
    )
    zh_answer = zh_response.json()["answer"]
    ja_answer = ja_response.json()["answer"]

    forbidden = [
        "regulation and compliance",
        "supply chain and third party dependence",
        "that, other, with",
        "statements",
        "technology systems risk",
    ]
    assert all(term not in zh_answer.lower() for term in forbidden)
    assert all(term not in ja_answer.lower() for term in forbidden)
    assert "监管与合规风险" in zh_answer
    assert "サプライチェーンおよび第三者依存リスク" in ja_answer
    assert zh_answer.count("监管与合规风险") <= 2
    assert ja_answer.count("規制・コンプライアンスリスク") <= 2


def test_irrelevant_questions_return_out_of_scope():
    cases = [
        ("en", "What is the capital of France?", "designed only for simple S&P 500 company research"),
        ("zh", "今天天气怎么样？", "只用于基于本地资料的 S&P 500 公司研究"),
        ("ja", "明日の天気は？", "簡単な S&P 500 企業リサーチ専用"),
    ]
    for language, question, expected in cases:
        response = client.post("/ask", json={"ticker": "NVDA", "question": question, "language": language})
        data = response.json()
        assert response.status_code == 200
        assert expected in data["answer"]
        assert data["sources"] == []
        assert data["evaluation"]["relevance_score"] == 1
        assert data["disclaimer"]


def test_unsupported_language_falls_back_to_english():
    response = client.post(
        "/ask",
        json={"ticker": "NVDA", "question": "What are the main risks?", "language": "fr"},
    )
    assert response.status_code == 200
    assert response.json()["answer"].startswith("Nvidia")


def test_ask_with_brk_dot_ticker_works():
    response = client.post("/ask", json={"ticker": "BRK.B", "question": "What is the business?"})
    assert response.status_code == 200
    assert response.json()["ticker"] == "BRK.B"


def test_ask_with_unsupported_ticker_returns_error():
    response = client.post("/ask", json={"ticker": "NOTREAL", "question": "What is the business?"})
    assert response.status_code >= 400


def test_ask_with_empty_question_returns_error():
    response = client.post("/ask", json={"ticker": "NVDA", "question": "   "})
    assert response.status_code >= 400
