import re

from fastapi import HTTPException

from app.evaluator import evaluate_answer, evaluate_out_of_scope
from app.evidence_builder import build_evidence
from app.financials import (
    load_financials,
    summarize_financial_fields,
    summarize_financial_trends,
    summarize_financial_year,
)
from app.llm import generate_answer
from app.language import normalize_language
from app.prices import load_price_data, summarize_price_for_query
from app.query_parser import ParsedQuery, parse_user_query
from app.rag import retrieve_relevant_chunks
from app.retriever import retrieve_10k_chunks
from app.schemas import AskResponse, SourceChunk
from app.ticker_db import resolve_ticker


DISCLAIMERS = {
    "en": "For educational demonstration only. This system does not provide financial advice, buy/sell recommendations, or price predictions.",
    "zh": "仅用于教学演示。本系统不提供金融建议、买卖建议或股价预测。",
    "ja": "教育用デモのみを目的としています。本システムは金融助言、売買推奨、株価予測を提供しません。",
}

OUT_OF_SCOPE = {
    "en": (
        "This demo is designed only for simple S&P 500 company research based on local 10-K text, "
        "financial data, and historical price data. Please ask a question about the selected company’s "
        "business, risks, industry position, financial trends, or historical price trends."
    ),
    "zh": "这个演示系统只用于基于本地资料的 S&P 500 公司研究，包括本地 10-K 文本、财务数据和历史股价数据。请提问与所选公司的业务、风险、行业地位、财务趋势或历史股价走势有关的问题。",
    "ja": "このデモシステムは、ローカルの 10-K テキスト、財務データ、過去株価データに基づく簡単な S&P 500 企業リサーチ専用です。選択した企業の事業内容、リスク、業界での位置づけ、財務トレンド、または過去の株価推移に関する質問を入力してください。",
}

NOT_FOUND = {
    "en": "The company or ticker could not be found in the local demo dataset. Please search again using a ticker symbol or company name.",
    "zh": "在本地演示数据集中找不到该公司或股票代码。请使用股票代码、公司名称或常见简称重新搜索。",
    "ja": "ローカルのデモデータセット内で該当する企業またはティッカーが見つかりません。ティッカー、企業名、または一般的な略称で再検索してください。",
}

QUESTION_REQUIRED = {
    "en": "Question must not be empty.",
    "zh": "问题不能为空。",
    "ja": "質問は空にできません。",
}


def _short_excerpt(text: str, max_chars: int = 520) -> str:
    clean = re.sub(r"\s+", " ", text or "").strip()
    if len(clean) <= max_chars:
        return clean
    return clean[:max_chars].rsplit(" ", 1)[0].rstrip(".,;:") + "..."


def _source_from_10k_chunk(chunk: dict) -> SourceChunk:
    return SourceChunk(
        chunk_id=str(chunk.get("chunk_id") or ""),
        text=_short_excerpt(str(chunk.get("text") or "")),
        score=float(chunk.get("score") or 0.0),
        section=chunk.get("section"),
        filing_year=chunk.get("filing_year"),
        filing_date=chunk.get("filing_date"),
        source_type=chunk.get("source_type"),
        source_url=chunk.get("source_url"),
    )


def _fallback_chunks(
    ticker: str,
    question: str,
    language: str,
    parsed_query: ParsedQuery,
) -> tuple[list[dict], list[SourceChunk]]:
    if parsed_query.intent in {"risk_summary", "specific_risk"}:
        raw_chunks = retrieve_relevant_chunks(ticker, question, language, "profile", top_k=2)
        raw_chunks += retrieve_relevant_chunks(ticker, question, language, "research_notes", top_k=2)
    elif parsed_query.intent in {"industry_context", "competitive_landscape", "customers_markets"}:
        raw_chunks = retrieve_relevant_chunks(ticker, question, language, "research_notes", top_k=3)
        raw_chunks += retrieve_relevant_chunks(ticker, question, language, "profile", top_k=1)
    else:
        raw_chunks = retrieve_relevant_chunks(ticker, question, language, "profile", top_k=3)
        if not raw_chunks:
            raw_chunks = retrieve_relevant_chunks(ticker, question, language, "research_notes", top_k=2)

    chunk_dicts = []
    sources = []
    for chunk in raw_chunks:
        section = "Fallback local profile/research note"
        chunk_dicts.append(
            {
                "chunk_id": chunk.chunk_id,
                "text": chunk.text,
                "score": chunk.score,
                "section": section,
                "source_type": "Local fallback markdown",
                "source_url": "",
                "filing_year": None,
                "filing_date": "",
            }
        )
        sources.append(
            SourceChunk(
                chunk_id=chunk.chunk_id,
                text=_short_excerpt(chunk.text),
                score=chunk.score,
                section=section,
                source_type="Local fallback markdown",
            )
        )
    return chunk_dicts, sources


def _retrieve_text_context(
    ticker: str,
    question: str,
    language: str,
    parsed_query: ParsedQuery,
) -> tuple[list[dict], list[SourceChunk]]:
    chunks = retrieve_10k_chunks(ticker, question, parsed_query, top_k=6)
    if chunks:
        return chunks, [_source_from_10k_chunk(chunk) for chunk in chunks]
    return _fallback_chunks(ticker, question, language, parsed_query)


def run_stock_research_agent(
    question: str,
    language: str = "en",
    ticker: str | None = None,
    company_query: str | None = None,
) -> AskResponse:
    clean_question = question.strip() if question else ""
    normalized_language = normalize_language(language, clean_question)

    query = ticker if ticker else company_query
    if not query:
        raise HTTPException(status_code=400, detail=NOT_FOUND[normalized_language])

    record = resolve_ticker(query)
    if not record:
        raise HTTPException(status_code=404, detail=NOT_FOUND[normalized_language])

    if not clean_question:
        raise HTTPException(status_code=400, detail=QUESTION_REQUIRED[normalized_language])

    resolved_ticker = str(record.get("ticker", "")).upper()
    company = record.get("company") or resolved_ticker
    disclaimer = DISCLAIMERS[normalized_language]
    parsed_query = parse_user_query(clean_question, normalized_language)

    if parsed_query.intent == "irrelevant":
        return AskResponse(
            ticker=resolved_ticker,
            company=company,
            question=clean_question,
            answer=OUT_OF_SCOPE[normalized_language],
            sources=[],
            evaluation=evaluate_out_of_scope(normalized_language),
            disclaimer=disclaimer,
        )

    financial_summary = None
    price_summary = None
    retrieved_chunks: list[dict] = []
    sources: list[SourceChunk] = []
    financials = None
    price_rows: list[dict] = []

    if parsed_query.needs_financial_data:
        financials = load_financials(resolved_ticker)
        if parsed_query.intent == "financial_year":
            financial_summary = summarize_financial_year(financials, parsed_query.target_year, normalized_language)
        elif parsed_query.intent == "financial_field":
            financial_summary = summarize_financial_fields(
                financials,
                parsed_query.target_year,
                parsed_query.financial_fields,
                normalized_language,
            )
        else:
            financial_summary = summarize_financial_trends(financials, normalized_language, parsed_query.financial_fields)

    elif parsed_query.needs_price_data:
        price_rows = load_price_data(resolved_ticker)
        price_summary = summarize_price_for_query(price_rows, parsed_query, normalized_language)

    elif parsed_query.needs_text_context:
        retrieved_chunks, sources = _retrieve_text_context(resolved_ticker, clean_question, normalized_language, parsed_query)

    evidence = build_evidence(
        ticker=resolved_ticker,
        company=company,
        parsed_query=parsed_query,
        retrieved_chunks=retrieved_chunks,
        financial_summary=financial_summary,
        price_summary=price_summary,
        financials=financials,
        price_rows=price_rows,
    )

    answer = generate_answer(
        ticker=resolved_ticker,
        company=company,
        question=clean_question,
        chunks=sources,
        language=normalized_language,
        financial_summary=financial_summary,
        price_summary=price_summary,
        intent=parsed_query.intent,
        disclaimer=disclaimer,
        evidence=evidence,
        parsed_query=parsed_query,
    )
    evaluation = evaluate_answer(answer, sources, normalized_language)

    return AskResponse(
        ticker=resolved_ticker,
        company=company,
        question=clean_question,
        answer=answer,
        sources=sources,
        evaluation=evaluation,
        disclaimer=disclaimer,
    )
