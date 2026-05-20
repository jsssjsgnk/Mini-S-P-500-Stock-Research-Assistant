import re

from app.query_parser import ParsedQuery


BASE_TERMS = {
    "business_overview": [
        "business",
        "products",
        "services",
        "segments",
        "operations",
        "customers",
        "markets",
        "platform",
        "solutions",
    ],
    "products_services": ["products", "services", "platform", "solution", "offering", "segments"],
    "business_segments": ["segments", "business units", "division", "operations"],
    "customers_markets": ["customers", "clients", "markets", "end markets", "industry", "region"],
    "risk_summary": [
        "risk",
        "risk factors",
        "supply chain",
        "suppliers",
        "regulation",
        "compliance",
        "cybersecurity",
        "litigation",
        "macroeconomic",
    ],
    "specific_risk": [
        "risk",
        "risk factors",
        "supply chain",
        "suppliers",
        "manufacturing",
        "third-party",
        "regulation",
        "compliance",
        "cybersecurity",
        "litigation",
    ],
    "industry_context": ["industry", "market", "competition", "competitive", "competitors", "market position"],
    "competitive_landscape": ["industry", "market", "competition", "competitive", "competitors", "market position"],
    "financial_year": ["revenue", "sales", "net income", "operating income", "cash flow", "assets", "liabilities"],
    "financial_field": ["revenue", "sales", "net income", "operating income", "cash flow", "assets", "liabilities"],
    "financial_trend": ["revenue", "sales", "net income", "operating cash flow", "growth", "margin"],
    "price_history": ["stock price", "historical price", "close", "volume", "performance", "trend"],
    "general_company": ["business", "products", "services", "segments", "markets", "risk", "industry"],
}

FIELD_TERMS = {
    "revenue": ["revenue", "sales"],
    "gross_profit": ["gross profit"],
    "operating_income": ["operating income"],
    "net_income": ["net income", "profit"],
    "total_assets": ["assets", "total assets"],
    "total_liabilities": ["liabilities", "total liabilities"],
    "operating_cash_flow": ["operating cash flow", "cash flow"],
    "free_cash_flow": ["free cash flow"],
    "r_and_d_expense": ["research and development", "r&d"],
}

PHRASE_MAP = {
    "业务": ["business", "products", "services", "segments", "operations"],
    "主营业务": ["business", "segments", "operations"],
    "公司做什么": ["business", "products", "services"],
    "主要产品": ["products", "services", "platform", "solutions"],
    "客户": ["customers", "clients"],
    "市场": ["markets", "end markets"],
    "风险": ["risk", "risk factors"],
    "供应链": ["supply chain", "suppliers", "manufacturing", "third-party"],
    "供应商": ["suppliers", "supply chain"],
    "监管": ["regulation", "compliance"],
    "合规": ["regulation", "compliance"],
    "网络安全": ["cybersecurity", "data security", "information systems"],
    "诉讼": ["litigation", "legal proceedings", "claims"],
    "行业": ["industry", "market"],
    "行业地位": ["industry", "market position", "competition"],
    "竞争": ["competition", "competitive", "competitors"],
    "竞争格局": ["competition", "competitive", "industry", "market position"],
    "收入": ["revenue", "sales"],
    "营收": ["revenue", "sales"],
    "净利润": ["net income"],
    "现金流": ["operating cash flow", "cash flow"],
    "股价": ["stock price", "historical price"],
    "历史股价": ["historical price", "stock price", "close"],
    "事業": ["business", "products", "services", "segments", "operations"],
    "主な事業": ["business", "segments", "operations"],
    "主要製品": ["products", "services", "platform"],
    "リスク": ["risk", "risk factors"],
    "サプライチェーン": ["supply chain", "suppliers", "manufacturing"],
    "業界": ["industry", "market"],
    "競争環境": ["industry", "competition", "competitive landscape"],
    "競争": ["competition", "competitive", "competitors"],
    "株価": ["stock price", "historical price", "close"],
}


def _question_tokens(question: str) -> list[str]:
    return re.findall(r"[A-Za-z0-9&.-]+|[\u4e00-\u9fff]+|[\u3040-\u30ff]+", question or "")


def _append_unique(terms: list[str], value: str) -> None:
    clean = re.sub(r"\s+", " ", value or "").strip()
    if clean and clean.lower() not in {term.lower() for term in terms}:
        terms.append(clean)


def build_retrieval_terms(question: str, parsed_query: ParsedQuery, language: str) -> list[str]:
    """Build English-heavy retrieval terms for a mostly English 10-K corpus."""
    terms: list[str] = []

    for token in _question_tokens(question):
        _append_unique(terms, token)

    for term in BASE_TERMS.get(parsed_query.intent, []):
        _append_unique(terms, term)

    for field in parsed_query.financial_fields or []:
        for term in FIELD_TERMS.get(field, []):
            _append_unique(terms, term)

    for term in parsed_query.text_focus or []:
        _append_unique(terms, term)

    for phrase, mapped_terms in PHRASE_MAP.items():
        if phrase.lower() in (question or "").lower() or phrase in (question or ""):
            for term in mapped_terms:
                _append_unique(terms, term)

    return terms
