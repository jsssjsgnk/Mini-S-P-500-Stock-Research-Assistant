from app.financials import detect_financial_question
from app.prices import detect_price_question


RISK_KEYWORDS = [
    "risk",
    "risks",
    "threat",
    "uncertainty",
    "regulation",
    "competition",
    "weakness",
    "supply chain",
    "风险",
    "威胁",
    "不确定",
    "监管",
    "竞争",
    "弱点",
    "供应链",
    "リスク",
    "脅威",
    "不確実",
    "規制",
    "競争",
    "弱み",
    "サプライチェーン",
]

INDUSTRY_KEYWORDS = [
    "industry",
    "market",
    "ai",
    "cloud",
    "growth driver",
    "business trend",
    "investor concern",
    "research",
    "行业",
    "市场",
    "人工智能",
    "云",
    "增长驱动",
    "趋势",
    "投资者关注",
    "研究",
    "業界",
    "市場",
    "人工知能",
    "クラウド",
    "成長要因",
    "トレンド",
    "投資家",
    "リサーチ",
]

GENERAL_COMPANY_KEYWORDS = [
    "business",
    "strength",
    "product",
    "service",
    "overview",
    "company",
    "recent topic",
    "what does",
    "业务",
    "优势",
    "产品",
    "服务",
    "概览",
    "公司",
    "近期",
    "事業",
    "強み",
    "製品",
    "サービス",
    "概要",
    "会社",
    "最近",
]

IRRELEVANT_KEYWORDS = [
    "weather",
    "capital of",
    "joke",
    "poem",
    "cook",
    "translate",
    "quantum",
    "天气",
    "首都",
    "笑话",
    "诗",
    "做饭",
    "翻译",
    "量子",
    "天気",
    "首都",
    "冗談",
    "詩",
    "料理",
    "翻訳",
    "量子",
]

STOCK_RESEARCH_KEYWORDS = [
    "stock",
    "share",
    "company",
    "ticker",
    "s&p",
    "business",
    "financial",
    "industry",
    "price",
    "股票",
    "股价",
    "公司",
    "业务",
    "财务",
    "行业",
    "株式",
    "株価",
    "会社",
    "事業",
    "財務",
    "業界",
]


def _contains_any(question: str, keywords: list[str]) -> bool:
    lowered = question.lower()
    return any(keyword.lower() in lowered or keyword in question for keyword in keywords)


def detect_question_intent(question: str) -> str:
    clean_question = (question or "").strip()
    if not clean_question:
        return "irrelevant"

    is_stock_related = _contains_any(clean_question, STOCK_RESEARCH_KEYWORDS)
    if _contains_any(clean_question, IRRELEVANT_KEYWORDS) and not is_stock_related:
        return "irrelevant"
    if detect_price_question(clean_question):
        return "price"
    if detect_financial_question(clean_question):
        return "financial"
    if _contains_any(clean_question, RISK_KEYWORDS):
        return "risk"
    if _contains_any(clean_question, INDUSTRY_KEYWORDS):
        return "industry"
    if _contains_any(clean_question, GENERAL_COMPANY_KEYWORDS):
        return "general_company"
    if is_stock_related:
        return "general_company"

    return "irrelevant"
