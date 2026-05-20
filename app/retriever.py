import math
import re
from collections import Counter

from app.filing_chunks import load_10k_chunks, normalize_section_name
from app.query_parser import ParsedQuery, parse_user_query
from app.query_terms import build_retrieval_terms


SECTION_PRIORITIES = {
    "business_overview": ["Item 1. Business", "Business", "Item 7. MD&A"],
    "products_services": ["Item 1. Business", "Business"],
    "business_segments": ["Item 1. Business", "Business"],
    "customers_markets": ["Item 1. Business", "Item 7. MD&A", "Business", "MD&A"],
    "risk_summary": ["Item 1A. Risk Factors", "Risk Factors"],
    "specific_risk": ["Item 1A. Risk Factors", "Risk Factors"],
    "industry_context": ["Item 1. Business", "Item 7. MD&A", "Business", "MD&A"],
    "competitive_landscape": ["Item 1. Business", "Item 7. MD&A", "Business", "MD&A"],
    "general_company": ["Item 1. Business", "Item 1A. Risk Factors", "Item 7. MD&A"],
}

TOPIC_KEYWORDS = {
    "business_overview": ["business", "product", "service", "segment", "market", "customer", "operation", "platform"],
    "products_services": ["product", "service", "platform", "solution", "offering", "segment"],
    "business_segments": ["segment", "division", "business unit", "product line"],
    "customers_markets": ["customer", "client", "market", "end-market", "industry", "region"],
    "competitive_landscape": ["competition", "competitor", "competitive", "market position", "industry"],
    "industry_context": ["industry", "market", "demand", "trend", "competition", "customer"],
    "risk_summary": ["risk", "uncertainty", "adverse", "supply", "customer", "cyber", "security", "regulation", "litigation", "competition", "demand", "export", "manufacturing"],
    "specific_risk": ["risk", "uncertainty", "adverse", "supply", "customer", "cyber", "security", "regulation", "litigation", "competition", "demand", "export", "manufacturing"],
}

BOILERPLATE_PATTERNS = [
    "forward-looking statements",
    "safe harbor",
    "undue reliance",
    "actual results may differ",
    "we undertake no obligation",
    "table of contents",
    "form 10-k",
    "fiscal year we operate",
    "principles of consolidation",
    "deferred tax asset",
    "deferred tax assets and liabilities",
    "presented below",
    "exchange act, and sec rule",
    "taxing authorities",
]

ACCOUNTING_REPORTING_SIGNALS = [
    "report of independent registered public accounting firm",
    "consolidated balance sheets",
    "consolidated statements of income",
    "consolidated statements of cash flows",
    "notes to consolidated financial statements",
    "derivative financial instruments",
    "inventory provisions",
    "shareholders' equity",
    "audited the accompanying",
    "ernst & young",
    "deloitte",
    "kpmg",
    "pricewaterhousecoopers",
    "pwc",
    "controls and procedures",
    "exhibits",
    "signatures",
]


def _tokenize(text: str) -> list[str]:
    return re.findall(r"[a-zA-Z0-9\u4e00-\u9fff\u3040-\u30ff]+", (text or "").lower())


def _jaccard(a: str, b: str) -> float:
    left = set(_tokenize(a))
    right = set(_tokenize(b))
    if not left or not right:
        return 0.0
    return len(left & right) / len(left | right)


def is_boilerplate_chunk(text: str) -> bool:
    lowered = (text or "").lower()
    if len(_tokenize(text)) < 12:
        return True
    return any(pattern in lowered for pattern in BOILERPLATE_PATTERNS)


def is_valid_risk_chunk(chunk: dict) -> bool:
    section = normalize_section_name(chunk.get("section", "")).lower()
    text = (chunk.get("text") or "").lower()
    if "risk factors" not in section and "item 1a" not in section:
        return False
    return not any(signal in section or signal in text for signal in ACCOUNTING_REPORTING_SIGNALS)


def specificity_score(text: str, company: str, ticker: str) -> float:
    tokens = _tokenize(text)
    if not tokens:
        return 0.0
    text_lower = (text or "").lower()
    score = 0.0
    if (company or "").lower() in text_lower:
        score += 0.25
    if (ticker or "").lower() in text_lower:
        score += 0.1
    score += min(0.25, len(re.findall(r"\b[A-Z][A-Za-z0-9&.-]{2,}\b", text or "")) * 0.02)
    score += min(0.2, len(re.findall(r"\d", text or "")) * 0.01)
    longish = [token for token in tokens if len(token) >= 7]
    score += min(0.2, len(set(longish)) / max(len(tokens), 1))
    return round(score, 3)


def deduplicate_chunks(chunks: list[dict]) -> list[dict]:
    deduped = []
    for chunk in chunks:
        text = chunk.get("text", "")
        if any(_jaccard(text, existing.get("text", "")) > 0.82 for existing in deduped):
            continue
        deduped.append(chunk)
    return deduped


def _section_score(section: str, preferred_sections: list[str]) -> float:
    normalized = normalize_section_name(section).lower()
    normalized_preferences = [normalize_section_name(item).lower() for item in preferred_sections]
    for index, preferred in enumerate(normalized_preferences):
        if normalized == preferred or preferred in normalized:
            return max(0.0, 1.0 - index * 0.2)
    return 0.05


def _keyword_score(text: str, question: str, keywords: list[str]) -> float:
    lowered = (text or "").lower()
    question_tokens = set(_tokenize(question))
    text_tokens = set(_tokenize(text))
    overlap = len(question_tokens & text_tokens) / max(len(question_tokens), 1)
    keyword_hits = sum(1 for keyword in keywords if keyword.lower() in lowered)
    phrase_bonus = 0.0
    for keyword in keywords:
        if " " in keyword and keyword.lower() in lowered:
            phrase_bonus += 0.08
    return min(1.0, overlap + keyword_hits * 0.12 + phrase_bonus)


def _recency_score(chunk: dict, latest_year: int | None) -> float:
    year = chunk.get("filing_year")
    if not year or not latest_year:
        return 0.0
    try:
        distance = max(0, latest_year - int(year))
    except (TypeError, ValueError):
        return 0.0
    return max(0.0, 0.3 - distance * 0.05)


def _risk_diversity_key(text: str) -> str:
    lowered = text.lower()
    categories = {
        "supply_chain": ["supply", "supplier", "manufacturing", "third party"],
        "cyber": ["cyber", "security", "data", "privacy", "system"],
        "regulation": ["regulation", "compliance", "law", "export"],
        "litigation": ["litigation", "lawsuit", "claim", "legal"],
        "macro": ["inflation", "currency", "interest", "geopolitical", "economic"],
        "competition": ["competition", "competitor", "pricing"],
        "customer": ["customer", "demand", "concentration"],
    }
    for key, words in categories.items():
        if any(word in lowered for word in words):
            return key
    return "other"


def retrieve_10k_chunks(
    ticker: str,
    question: str,
    intent: str | ParsedQuery,
    top_k: int = 6,
) -> list[dict]:
    parsed_query = intent if isinstance(intent, ParsedQuery) else parse_user_query(question)
    chunks = load_10k_chunks(ticker)
    if not chunks:
        return []

    preferred_sections = parsed_query.section_preferences or SECTION_PRIORITIES.get(parsed_query.intent, SECTION_PRIORITIES["general_company"])
    topic_keywords = list(TOPIC_KEYWORDS.get(parsed_query.intent, []))
    retrieval_terms = build_retrieval_terms(question, parsed_query, parsed_query.language)
    retrieval_question = " ".join([question or "", *retrieval_terms])
    topic_keywords.extend(retrieval_terms)
    if parsed_query.text_focus:
        topic_keywords.extend(parsed_query.text_focus)
    latest_year = max((chunk.get("filing_year") or 0 for chunk in chunks), default=0) or None
    company = next((chunk.get("company") for chunk in chunks if chunk.get("company")), "")

    scored = []
    for chunk in chunks:
        text = chunk.get("text", "")
        if is_boilerplate_chunk(text):
            continue
        section = normalize_section_name(chunk.get("section", ""))
        if parsed_query.intent in {"risk_summary", "specific_risk"} and not is_valid_risk_chunk({**chunk, "section": section}):
            continue
        section_component = _section_score(section, preferred_sections)
        if parsed_query.intent in {"business_overview", "products_services", "business_segments"} and "risk" in section.lower():
            section_component = 0.0
        score = (
            section_component * 2.0
            + _keyword_score(text, retrieval_question, topic_keywords)
            + specificity_score(text, company, ticker)
            + _recency_score(chunk, latest_year)
        )
        scored.append({**chunk, "section": section, "_score": round(score, 4)})

    scored.sort(key=lambda item: item["_score"], reverse=True)
    scored = deduplicate_chunks(scored)

    if parsed_query.intent == "risk_summary":
        diverse = []
        seen_categories = Counter()
        for chunk in scored:
            category = _risk_diversity_key(chunk.get("text", ""))
            if seen_categories[category] >= 1 and len(diverse) < top_k:
                continue
            seen_categories[category] += 1
            diverse.append(chunk)
            if len(diverse) >= top_k:
                break
        if len(diverse) < min(top_k, len(scored)):
            for chunk in scored:
                if chunk not in diverse:
                    diverse.append(chunk)
                if len(diverse) >= top_k:
                    break
        scored = diverse

    for chunk in scored:
        chunk["score"] = float(chunk.pop("_score", 0.0))
    return scored[:top_k]
