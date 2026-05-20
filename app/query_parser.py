import re
from dataclasses import dataclass, field

from app.language import normalize_language


FINANCIAL_FIELD_KEYWORDS = {
    "revenue": ["revenue", "sales", "收入", "营收", "销售额", "売上", "収益"],
    "gross_profit": ["gross profit", "毛利", "毛利润", "粗利益"],
    "operating_income": ["operating income", "营业利润", "營業利益", "営業利益"],
    "net_income": ["net income", "profit", "利润", "净利润", "純利益", "利益"],
    "total_assets": ["assets", "total assets", "资产", "総資産", "資産"],
    "total_liabilities": ["liabilities", "total liabilities", "负债", "負債"],
    "operating_cash_flow": ["operating cash flow", "cash flow", "现金流", "经营现金流", "営業キャッシュフロー"],
    "free_cash_flow": ["free cash flow", "自由现金流", "フリーキャッシュフロー"],
    "r_and_d_expense": ["r&d", "research and development", "研发", "研发费用", "研究開発"],
}


@dataclass
class ParsedQuery:
    intent: str
    sub_intent: str | None = None
    target_year: int | None = None
    financial_fields: list[str] | None = None
    target_date: str | None = None
    target_month: str | None = None
    price_query_type: str = "full_history"
    text_focus: list[str] | None = None
    section_preferences: list[str] = field(default_factory=list)
    needs_text_context: bool = False
    needs_financial_data: bool = False
    needs_price_data: bool = False
    language: str = "en"


def _contains_any(text: str, keywords: list[str]) -> bool:
    lowered = text.lower()
    return any(keyword.lower() in lowered or keyword in text for keyword in keywords)


def extract_target_year(question: str) -> int | None:
    match = re.search(r"(?:fy|fiscal\s*year\s*)?(20\d{2})\s*(?:年|年度)?", question or "", flags=re.IGNORECASE)
    if not match:
        return None
    year = int(match.group(1))
    return year if 2000 <= year <= 2100 else None


def extract_financial_fields(question: str) -> list[str] | None:
    fields = []
    for field_name, keywords in FINANCIAL_FIELD_KEYWORDS.items():
        if _contains_any(question, keywords):
            fields.append(field_name)
    if "自由现金流" in (question or "") and "free_cash_flow" in fields and "operating_cash_flow" in fields:
        fields.remove("operating_cash_flow")
    if ("营业利润" in (question or "") or "毛利润" in (question or "") or "毛利" in (question or "")) and "net_income" in fields:
        fields.remove("net_income")
    return fields or None


def extract_price_date_info(question: str) -> dict:
    text = question or ""
    exact_match = re.search(r"(20\d{2})[-/年](1[0-2]|0?[1-9])[-/月](3[01]|[12]\d|0?[1-9])日?", text)
    if exact_match:
        year, month, day = exact_match.groups()
        return {
            "target_year": int(year),
            "target_month": f"{int(year):04d}-{int(month):02d}",
            "target_date": f"{int(year):04d}-{int(month):02d}-{int(day):02d}",
            "price_query_type": "exact_date",
        }

    month_match = re.search(r"(20\d{2})[-/年](1[0-2]|0?[1-9])月?", text)
    if month_match:
        year, month = month_match.groups()
        return {
            "target_year": int(year),
            "target_month": f"{int(year):04d}-{int(month):02d}",
            "target_date": None,
            "price_query_type": "month",
        }

    year_to_date_match = re.search(r"(20\d{2}).*(?:year to date|ytd|截至|年初至今)", text, flags=re.IGNORECASE)
    if year_to_date_match:
        year = int(year_to_date_match.group(1))
        return {
            "target_year": year,
            "target_month": None,
            "target_date": None,
            "price_query_type": "year_to_date",
        }

    return {
        "target_year": None,
        "target_month": None,
        "target_date": None,
        "price_query_type": "full_history",
    }


def _parsed(
    intent: str,
    language: str,
    sub_intent: str | None = None,
    target_year: int | None = None,
    financial_fields: list[str] | None = None,
    target_date: str | None = None,
    target_month: str | None = None,
    price_query_type: str = "full_history",
    text_focus: list[str] | None = None,
    section_preferences: list[str] | None = None,
    needs_text_context: bool = False,
    needs_financial_data: bool = False,
    needs_price_data: bool = False,
) -> ParsedQuery:
    return ParsedQuery(
        intent=intent,
        sub_intent=sub_intent,
        target_year=target_year,
        financial_fields=financial_fields,
        target_date=target_date,
        target_month=target_month,
        price_query_type=price_query_type,
        text_focus=text_focus,
        section_preferences=section_preferences or [],
        needs_text_context=needs_text_context,
        needs_financial_data=needs_financial_data,
        needs_price_data=needs_price_data,
        language=language,
    )


def parse_user_query(question: str, language: str = "en") -> ParsedQuery:
    clean_question = (question or "").strip()
    normalized_language = normalize_language(language, clean_question)
    lowered = clean_question.lower()
    target_year = extract_target_year(clean_question)
    financial_fields = extract_financial_fields(clean_question)
    price_date_info = extract_price_date_info(clean_question)

    financial_terms = [
        "financial",
        "financials",
        "income statement",
        "balance sheet",
        "cash flow",
        "earnings",
        "财务",
        "财务类",
        "财务相关",
        "财务方面",
        "财务分析",
        "财务表现",
        "财务状况",
        "财务数据",
        "财务趋势",
        "业绩",
        "收入",
        "营收",
        "销售额",
        "利润",
        "净利润",
        "营业利润",
        "毛利润",
        "毛利",
        "资产",
        "负债",
        "现金流",
        "自由现金流",
        "研发费用",
        "財務",
        "業績",
        "利益",
        "売上",
        "収益",
        "資産",
        "負債",
        "キャッシュフロー",
    ]
    trend_terms = ["trend", "over time", "recent years", "multi-year", "趋势", "最近几年", "近几年", "推移", "トレンド", "数年"]

    if not clean_question:
        return _parsed("irrelevant", normalized_language)

    if target_year and financial_fields:
        return _parsed("financial_field", normalized_language, target_year=target_year, financial_fields=financial_fields, needs_financial_data=True)
    if target_year and _contains_any(clean_question, financial_terms):
        return _parsed("financial_year", normalized_language, target_year=target_year, needs_financial_data=True)
    if financial_fields and _contains_any(clean_question, trend_terms):
        return _parsed(
            "financial_trend",
            normalized_language,
            sub_intent="financial_overview",
            financial_fields=financial_fields,
            needs_financial_data=True,
        )
    if financial_fields:
        return _parsed("financial_field", normalized_language, financial_fields=financial_fields, needs_financial_data=True)
    if _contains_any(clean_question, financial_terms):
        return _parsed(
            "financial_trend",
            normalized_language,
            sub_intent="financial_overview",
            needs_financial_data=True,
        )

    irrelevant_keywords = [
        "weather",
        "capital of",
        "joke",
        "poem",
        "translate",
        "quantum",
        "天气",
        "天気",
        "大阪",
        "首都",
        "笑话",
        "冗談",
        "诗",
        "詩",
        "翻译",
        "翻訳",
        "量子",
    ]
    stock_related_terms = [
        "company",
        "business",
        "risk",
        "industry",
        "financial",
        "price",
        "revenue",
        "公司",
        "业务",
        "风险",
        "行业",
        "财务",
        "股价",
        "收入",
        "会社",
        "事業",
        "リスク",
        "業界",
        "財務",
        "株価",
    ]
    if _contains_any(clean_question, irrelevant_keywords) and not _contains_any(clean_question, stock_related_terms):
        return _parsed("irrelevant", normalized_language)

    price_terms = ["stock price", "share price", "historical price", "price history", "close", "volume", "股价", "历史股价", "股票价格", "收盘价", "走势", "株価", "過去株価", "終値"]
    if _contains_any(clean_question, price_terms):
        return _parsed(
            "price_history",
            normalized_language,
            target_year=price_date_info["target_year"],
            target_date=price_date_info["target_date"],
            target_month=price_date_info["target_month"],
            price_query_type=price_date_info["price_query_type"],
            needs_price_data=True,
        )

    specific_risk_topics = [
        ("supply_chain", ["supply chain", "supplier", "manufacturing", "third-party", "供应链", "供应商", "制造", "第三方", "サプライチェーン", "供給"]),
        ("cybersecurity", ["cyber", "security", "data", "privacy", "网络安全", "数据", "隐私", "サイバー", "データ"]),
        ("regulation", ["regulation", "compliance", "export control", "监管", "合规", "規制", "コンプライアンス"]),
        ("litigation", ["litigation", "lawsuit", "claim", "诉讼", "索赔", "訴訟", "請求"]),
        ("macro", ["macro", "inflation", "interest rate", "geopolitical", "宏观", "通胀", "利率", "マクロ", "インフレ"]),
        ("customer_concentration", ["customer concentration", "major customer", "客户集中", "大客户", "顧客集中"]),
    ]
    risk_terms = ["risk", "risk factors", "风险", "主要风险", "リスク"]
    if _contains_any(clean_question, risk_terms):
        for sub_intent, keywords in specific_risk_topics:
            if _contains_any(clean_question, keywords):
                return _parsed(
                    "specific_risk",
                    normalized_language,
                    sub_intent=sub_intent,
                    text_focus=keywords,
                    section_preferences=["Item 1A. Risk Factors"],
                    needs_text_context=True,
                )
        return _parsed(
            "risk_summary",
            normalized_language,
            section_preferences=["Item 1A. Risk Factors"],
            needs_text_context=True,
        )

    competition_terms = ["competition", "competitive landscape", "competitor", "market position", "竞争", "竞争格局", "竞争对手", "競争", "競争環境"]
    if _contains_any(clean_question, competition_terms):
        return _parsed(
            "competitive_landscape",
            normalized_language,
            sub_intent="competition",
            text_focus=["competition", "competitor", "competitive", "market position", "industry"],
            section_preferences=["Item 1. Business", "Item 7. MD&A"],
            needs_text_context=True,
        )

    customer_terms = ["customer", "client", "market", "end-market", "region", "客户", "市场", "终端市场", "地区", "顧客", "市場", "地域"]
    if _contains_any(clean_question, customer_terms):
        return _parsed(
            "customers_markets",
            normalized_language,
            sub_intent="customers_end_markets",
            text_focus=["customer", "client", "market", "end-market", "industry", "region"],
            section_preferences=["Item 1. Business", "Item 7. MD&A"],
            needs_text_context=True,
        )

    industry_terms = ["industry", "industry context", "market trend", "market position", "行业", "行业背景", "行业地位", "業界"]
    if _contains_any(clean_question, industry_terms):
        return _parsed(
            "industry_context",
            normalized_language,
            section_preferences=["Item 1. Business", "Item 7. MD&A"],
            needs_text_context=True,
        )

    product_terms = ["product", "products", "service", "services", "platform", "solution", "主要产品", "产品", "服务", "平台", "製品", "サービス", "プラットフォーム"]
    if _contains_any(clean_question, product_terms):
        return _parsed(
            "products_services",
            normalized_language,
            sub_intent="products",
            text_focus=["product", "service", "platform", "solution", "segment", "offering"],
            section_preferences=["Item 1. Business"],
            needs_text_context=True,
        )

    segment_terms = ["segment", "business segment", "division", "业务板块", "业务部门", "分部", "セグメント", "部門"]
    if _contains_any(clean_question, segment_terms):
        return _parsed(
            "business_segments",
            normalized_language,
            sub_intent="segments",
            text_focus=["segment", "division", "business unit"],
            section_preferences=["Item 1. Business"],
            needs_text_context=True,
        )

    business_terms = ["business", "what does", "main business", "business model", "company overview", "业务", "主营业务", "这家公司做什么", "公司介绍", "业务模式", "事業", "主な事業", "会社概要", "ビジネスモデル"]
    if _contains_any(clean_question, business_terms):
        return _parsed(
            "business_overview",
            normalized_language,
            sub_intent="what_company_does",
            text_focus=["business", "product", "service", "segment", "market", "customer"],
            section_preferences=["Item 1. Business"],
            needs_text_context=True,
        )

    if any(token in lowered for token in ["s&p", "stock", "ticker"]) or _contains_any(clean_question, ["公司", "会社"]):
        return _parsed("general_company", normalized_language, section_preferences=["Item 1. Business", "Item 1A. Risk Factors", "Item 7. MD&A"], needs_text_context=True)

    return _parsed("irrelevant", normalized_language)
