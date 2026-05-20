import json
from difflib import SequenceMatcher

from fastapi.testclient import TestClient

import app.filing_chunks as filing_chunks
from app.language import normalize_language
from app.main import app
from app.query_parser import parse_user_query
from app.query_terms import build_retrieval_terms
from app.retriever import deduplicate_chunks, is_valid_risk_chunk
from app.retriever import retrieve_10k_chunks
from app.ticker_db import safe_ticker_filename


client = TestClient(app)


def _write_jsonl(directory, ticker, rows):
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{safe_ticker_filename(ticker)}.jsonl"
    with path.open("w", encoding="utf-8") as file:
        for row in rows:
            file.write(json.dumps(row, ensure_ascii=False) + "\n")
        file.write("{ malformed json\n")
    return path


def _chunk(ticker, company, section, chunk_id, text, year=2025):
    return {
        "ticker": ticker,
        "company": company,
        "form": "10-K",
        "filing_year": year,
        "filing_date": f"{year + 1}-02-01",
        "section": section,
        "chunk_id": chunk_id,
        "text": text,
        "source_type": "SEC EDGAR 10-K",
        "source_url": f"https://example.test/{ticker}/{chunk_id}",
    }


def test_normalize_language_uses_explicit_or_infers_from_question():
    assert normalize_language("zh", "business") == "zh"
    assert normalize_language(None, "业务") == "zh"
    assert normalize_language("", "事業について") == "ja"
    assert normalize_language("invalid", "What is the business?") == "en"


def test_query_parser_structured_intents():
    assert parse_user_query("业务", "zh").intent == "business_overview"
    assert parse_user_query("主要产品", "zh").intent == "products_services"
    assert parse_user_query("客户和市场", "zh").intent == "customers_markets"
    assert parse_user_query("竞争对手和行业地位", "zh").intent == "competitive_landscape"

    year_query = parse_user_query("2021年财务", "zh")
    assert year_query.intent == "financial_year"
    assert year_query.target_year == 2021
    assert year_query.needs_financial_data is True

    field_query = parse_user_query("2021年收入", "zh")
    assert field_query.intent == "financial_field"
    assert field_query.target_year == 2021
    assert field_query.financial_fields == ["revenue"]

    trend_query = parse_user_query("最近几年收入和净利润趋势", "zh")
    assert trend_query.intent == "financial_trend"
    assert set(trend_query.financial_fields) >= {"revenue", "net_income"}

    assert parse_user_query("历史股价走势", "zh").intent == "price_history"
    assert parse_user_query("供应链风险", "zh").intent == "specific_risk"
    assert parse_user_query("明天大阪天气", "zh").intent == "irrelevant"


def test_chinese_financial_queries_are_in_scope_before_irrelevant_detection():
    for question in ["财务", "财务类问题", "财务相关问题", "公司的财务怎么样", "看一下财务"]:
        parsed = parse_user_query(question, "zh")
        assert parsed.intent == "financial_trend"
        assert parsed.sub_intent == "financial_overview"
        assert parsed.needs_financial_data is True
        assert parsed.needs_text_context is False
        assert parsed.needs_price_data is False

    revenue_query = parse_user_query("收入", "zh")
    assert revenue_query.intent == "financial_field"
    assert revenue_query.financial_fields == ["revenue"]

    year_query = parse_user_query("2021年财务", "zh")
    assert year_query.intent == "financial_year"
    assert year_query.target_year == 2021

    year_revenue_query = parse_user_query("2021年收入", "zh")
    assert year_revenue_query.intent == "financial_field"
    assert year_revenue_query.target_year == 2021
    assert year_revenue_query.financial_fields == ["revenue"]

    assert parse_user_query("明天大阪天气", "zh").intent == "irrelevant"


def test_10k_loader_handles_missing_valid_and_malformed_lines(tmp_path, monkeypatch):
    monkeypatch.setattr(filing_chunks, "RAG_CHUNKS_DIR", tmp_path)
    assert filing_chunks.load_10k_chunks("NVDA") == []

    _write_jsonl(
        tmp_path,
        "NVDA",
        [
            _chunk("NVDA", "Nvidia", "Item 1. Business", "NVDA_2025_item1_001", "NVIDIA designs GPUs, CUDA software, and accelerated computing platforms for gaming, data center, visualization, and automotive markets."),
        ],
    )

    chunks = filing_chunks.load_10k_chunks("NVDA")
    assert len(chunks) == 1
    assert chunks[0]["section"] == "Item 1. Business"
    assert chunks[0]["filing_year"] == 2025
    assert chunks[0]["source_url"].startswith("https://example.test")
    assert filing_chunks.available_10k_sections("NVDA") == ["Item 1. Business"]


def test_retriever_prioritizes_sections_and_avoids_risk_for_business(tmp_path, monkeypatch):
    monkeypatch.setattr(filing_chunks, "RAG_CHUNKS_DIR", tmp_path)
    _write_jsonl(
        tmp_path,
        "NVDA",
        [
            _chunk("NVDA", "Nvidia", "Item 1A. Risk Factors", "risk1", "NVIDIA faces risks from supply constraints, export controls, customer concentration, and technology transitions."),
            _chunk("NVDA", "Nvidia", "Item 1. Business", "biz1", "NVIDIA designs graphics processors, CUDA software, networking products, and accelerated computing platforms for data center, gaming, professional visualization, and automotive markets."),
            _chunk("NVDA", "Nvidia", "Item 7. Management's Discussion and Analysis", "mda1", "Demand for accelerated computing is influenced by cloud service providers, AI infrastructure spending, and enterprise adoption."),
        ],
    )

    business_query = parse_user_query("业务", "zh")
    business_chunks = retrieve_10k_chunks("NVDA", "业务", business_query, top_k=2)
    assert business_chunks
    assert business_chunks[0]["section"] == "Item 1. Business"
    assert "Risk Factors" not in business_chunks[0]["section"]

    risk_query = parse_user_query("主要风险", "zh")
    risk_chunks = retrieve_10k_chunks("NVDA", "主要风险", risk_query, top_k=2)
    assert risk_chunks[0]["section"] == "Item 1A. Risk Factors"


def test_risk_retriever_filters_accounting_and_audit_noise(tmp_path, monkeypatch):
    monkeypatch.setattr(filing_chunks, "RAG_CHUNKS_DIR", tmp_path)
    _write_jsonl(
        tmp_path,
        "NVDA",
        [
            _chunk("NVDA", "Nvidia", "Item 1A. Risk Factors", "risk_good", "NVIDIA faces supply chain risks, export controls, data center demand volatility, cybersecurity incidents, and product transition risks."),
            _chunk("NVDA", "Nvidia", "Item 1A. Risk Factors", "risk_bad", "Report of Independent Registered Public Accounting Firm. We have audited the accompanying consolidated balance sheets and derivative financial instruments notes."),
            _chunk("NVDA", "Nvidia", "Item 8. Financial Statements", "fs_bad", "Consolidated balance sheets and shareholders' equity tables."),
        ],
    )

    parsed = parse_user_query("主要风险", "zh")
    chunks = retrieve_10k_chunks("NVDA", "主要风险", parsed, top_k=5)

    assert chunks
    assert all(is_valid_risk_chunk(chunk) for chunk in chunks)
    assert all(chunk["section"] in {"Item 1A. Risk Factors", "Risk Factors"} for chunk in chunks)
    combined = " ".join(chunk["text"].lower() for chunk in chunks)
    assert "audited the accompanying" not in combined
    assert "consolidated balance sheets" not in combined
    assert "derivative financial instruments" not in combined


def test_api_business_answers_differ_with_company_specific_10k_chunks(tmp_path, monkeypatch):
    monkeypatch.setattr(filing_chunks, "RAG_CHUNKS_DIR", tmp_path)
    fixtures = {
        "NVDA": ("Nvidia", "NVIDIA designs GPUs, CUDA software, networking products, and accelerated computing platforms for data center, gaming, professional visualization, and automotive markets."),
        "AAPL": ("Apple Inc.", "Apple designs iPhone, Mac, iPad, Apple Watch, AirPods, services, operating systems, and digital content platforms for consumers, developers, and enterprises."),
        "MSFT": ("Microsoft Corporation", "Microsoft provides Azure cloud services, Windows, Microsoft 365, LinkedIn, Dynamics, gaming content, devices, and enterprise productivity platforms."),
    }
    for ticker, (company, text) in fixtures.items():
        _write_jsonl(tmp_path, ticker, [_chunk(ticker, company, "Item 1. Business", f"{ticker}_biz", text)])

    answers = {}
    for ticker in fixtures:
        response = client.post("/ask", json={"ticker": ticker, "question": "业务", "language": "zh"})
        assert response.status_code == 200
        data = response.json()
        answers[ticker] = data["answer"]
        assert data["sources"][0]["section"] == "Item 1. Business"

    assert answers["NVDA"] != answers["AAPL"] != answers["MSFT"]
    assert SequenceMatcher(None, answers["NVDA"], answers["AAPL"]).ratio() < 0.85
    assert "CUDA" in answers["NVDA"]
    assert "iPhone" in answers["AAPL"]
    assert "Azure" in answers["MSFT"]


def test_financial_year_and_field_questions_are_year_specific():
    year_response = client.post("/ask", json={"ticker": "AOS", "question": "2021年财务", "language": "zh"})
    assert year_response.status_code == 200
    year_answer = year_response.json()["answer"]
    assert "2021" in year_answer
    assert "从 2021 到" not in year_answer
    assert "增长为" not in year_answer

    revenue_response = client.post("/ask", json={"ticker": "AOS", "question": "2021年收入", "language": "zh"})
    assert revenue_response.status_code == 200
    revenue_answer = revenue_response.json()["answer"]
    assert "2021" in revenue_answer
    assert "收入" in revenue_answer
    assert "净利润" not in revenue_answer


def test_text_irrelevant_question_does_not_load_10k(monkeypatch):
    def fail_load(ticker):
        raise AssertionError("irrelevant questions must not load 10-K chunks")

    monkeypatch.setattr(filing_chunks, "load_10k_chunks", fail_load)
    response = client.post("/ask", json={"ticker": "NVDA", "question": "明天大阪天气", "language": "zh"})

    assert response.status_code == 200
    assert response.json()["sources"] == []


def test_language_aware_retrieval_terms_for_chinese_and_japanese():
    business_query = parse_user_query("业务", "zh")
    business_terms = build_retrieval_terms("业务", business_query, "zh")
    assert {"business", "products", "services", "segments"}.issubset(set(business_terms))

    risk_query = parse_user_query("供应链风险", "zh")
    risk_terms = build_retrieval_terms("供应链风险", risk_query, "zh")
    assert {"risk", "supply chain", "suppliers"}.issubset(set(risk_terms))

    industry_query = parse_user_query("競争環境", "ja")
    industry_terms = build_retrieval_terms("競争環境", industry_query, "ja")
    assert {"industry", "competition"}.issubset(set(industry_terms))


def test_retriever_finds_english_10k_chunks_for_chinese_business_query(tmp_path, monkeypatch):
    monkeypatch.setattr(filing_chunks, "RAG_CHUNKS_DIR", tmp_path)
    _write_jsonl(
        tmp_path,
        "NVDA",
        [
            _chunk("NVDA", "Nvidia", "Item 1. Business", "biz1", "NVIDIA designs GPUs, CUDA software, networking products, and accelerated computing platforms for data center and gaming customers."),
            _chunk("NVDA", "Nvidia", "Item 1A. Risk Factors", "risk1", "NVIDIA faces export control and supply chain risks."),
        ],
    )

    parsed = parse_user_query("业务", "zh")
    chunks = retrieve_10k_chunks("NVDA", "业务", parsed, top_k=2)

    assert chunks
    assert chunks[0]["section"] == "Item 1. Business"
    assert "GPUs" in chunks[0]["text"]


def test_deduplicate_chunks_removes_near_duplicates():
    chunks = [
        {"text": "NVIDIA designs GPUs and accelerated computing platforms for data center customers."},
        {"text": "NVIDIA designs GPUs and accelerated computing platforms for data center customers."},
        {"text": "NVIDIA faces supply chain and export control risks."},
    ]

    deduped = deduplicate_chunks(chunks)

    assert len(deduped) == 2
