import json
import logging
import os
import re
import urllib.error
import urllib.request

from app.answer_style import clean_user_facing_answer
from app.rag import is_placeholder_text
from app.schemas import SourceChunk

try:
    from dotenv import load_dotenv

    load_dotenv()
except Exception:
    # dotenv is optional; tests and normal deterministic mode do not need it.
    pass

try:
    from openai import OpenAI as OpenAIClient
except Exception:
    OpenAIClient = None


logger = logging.getLogger(__name__)

OPENAI_COMPATIBLE_PROVIDERS = {
    "groq": {
        "api_key_env": "GROQ_API_KEY",
        "base_url": "https://api.groq.com/openai/v1/chat/completions",
        "default_model": "llama-3.1-8b-instant",
    },
    "openrouter": {
        "api_key_env": "OPENROUTER_API_KEY",
        "base_url": "https://openrouter.ai/api/v1/chat/completions",
        "default_model": "meta-llama/llama-3.1-8b-instruct:free",
    },
    "deepseek": {
        "api_key_env": "DEEPSEEK_API_KEY",
        "base_url": "https://api.deepseek.com/chat/completions",
        "default_model": "deepseek-chat",
    },
}

PROVIDER_DEFAULT_MODELS = {
    "openai": "gpt-4o-mini",
    "gemini": "gemini-1.5-flash",
    "bigmodel": "glm-4.7-flash",
    "groq": OPENAI_COMPATIBLE_PROVIDERS["groq"]["default_model"],
    "openrouter": OPENAI_COMPATIBLE_PROVIDERS["openrouter"]["default_model"],
    "deepseek": OPENAI_COMPATIBLE_PROVIDERS["deepseek"]["default_model"],
    "ollama": "qwen2.5:7b",
}


SAFETY_SENTENCES = {
    "en": "This answer is based only on local demo data and does not provide investment advice or price predictions.",
    "zh": "本回答仅基于本地演示数据生成，不构成买入、卖出或持有建议，也不预测未来股价。",
    "ja": "この回答はローカルのデモデータのみに基づくものであり、投資助言や株価予測ではありません。",
}

RISK_SAFETY_SENTENCES = {
    "en": "This summary is based on local public demo materials and does not provide investment advice or price predictions.",
    "zh": "本摘要基于本地公开资料整理，不构成投资建议，也不预测未来股价。",
    "ja": "この要約はローカルの公開デモ資料に基づくものであり、投資助言や株価予測ではありません。",
}

MISSING_TEXT_DATA = {
    "en": "Verified local company text data is not available for the selected company.",
    "zh": "所选公司的已验证本地公司文本资料暂不可用。",
    "ja": "選択した企業の検証済みローカル企業テキストデータは利用できません。",
}

MISSING_10K_TEXT_DATA = {
    "en": "Verified local 10-K text data is not available for the selected company.",
    "zh": "所选公司的已验证本地 10-K 文本资料暂不可用。",
    "ja": "選択した企業の検証済みローカル 10-K テキストデータは利用できません。",
}

STRUCTURED_SUMMARY_NOTICE = {
    "zh": "系统找到了相关英文 10-K 证据，但当前未启用 LLM，因此只能提供简短结构化摘要。若需要更自然的中文回答，请启用 LLM 生成模式。",
    "ja": "関連する英語の 10-K 証拠は見つかりましたが、現在 LLM が有効ではないため、簡潔な構造化要約のみ提供します。より自然な日本語回答には LLM 生成モードを有効にしてください。",
}

SAFE_REPLACEMENT = {
    "en": "The generated answer was removed because it may contain investment advice. This demo only provides educational summaries based on local data.",
    "zh": "由于生成内容可能包含投资建议，系统已移除该回答。本演示仅基于本地数据提供教学性摘要。",
    "ja": "生成された回答には投資助言が含まれる可能性があるため、削除しました。このデモはローカルデータに基づく教育用要約のみを提供します。",
}

BROKEN_FRAGMENT_PATTERNS = [
    r"\bthat,\s*other,\s*with(?:,\s*statements)?\b",
    r"\bother,\s*with,\s*statements\b",
    r"\b(?:that|other|with|statements)(?:\s*,\s*(?:that|other|with|statements))+\b",
    r"\bitem\s+\d+[a-z]?\b",
]

FILLER_TOKENS = {
    "that",
    "other",
    "with",
    "statements",
    "including",
    "includes",
    "include",
    "may",
    "also",
    "such",
    "related",
}

PROHIBITED_PHRASES = [
    "you should buy",
    "you should sell",
    "strong buy",
    "price target",
    "guaranteed return",
    "risk-free",
    "definitely increase",
    "will definitely rise",
    "你应该买入",
    "你应该卖出",
    "强烈买入",
    "目标价",
    "保证收益",
    "无风险",
    "一定上涨",
    "必然上涨",
    "買うべき",
    "売るべき",
    "強い買い",
    "目標株価",
    "保証された利益",
    "リスクなし",
    "必ず上がる",
]

RISK_CATEGORIES = {
    "regulatory": {
        "keywords": ["regulation", "regulatory", "compliance", "export control", "law", "legal", "policy", "government", "监管", "合规", "規制"],
        "en": ("Regulation and compliance risk", "The company may be affected by changing laws, compliance requirements, export controls, and government policy."),
        "zh": ("监管与合规风险", "公司可能受到法律法规、合规要求、出口管制和政府政策变化的影响。"),
        "ja": ("規制・コンプライアンスリスク", "法規制、コンプライアンス要件、輸出規制、政府政策の変化から影響を受ける可能性があります。"),
    },
    "supply_chain": {
        "keywords": ["supply chain", "supplier", "third party", "third-party", "manufacturing", "dependence", "dependency", "供应链", "第三方", "サプライ"],
        "en": ("Supply chain and third-party dependence risk", "Operations may depend on suppliers, manufacturing partners, logistics providers, or other third parties."),
        "zh": ("供应链、运营或第三方依赖风险", "业务可能依赖供应商、制造伙伴、物流服务商或其他第三方，相关中断会影响运营稳定性。"),
        "ja": ("サプライチェーンおよび第三者依存リスク", "事業運営が供給業者、製造パートナー、物流事業者などの第三者に依存する場合があります。"),
    },
    "cyber": {
        "keywords": ["cyber", "security", "technology systems", "information system", "data", "privacy", "network", "网络安全", "技术系统", "サイバー"],
        "en": ("Cybersecurity and technology systems risk", "Cybersecurity incidents, data protection issues, or technology system failures could disrupt operations or damage trust."),
        "zh": ("技术系统与网络安全风险", "网络安全事件、数据保护问题或技术系统故障可能扰乱运营，并影响客户和合作伙伴信任。"),
        "ja": ("サイバーセキュリティと技術システムのリスク", "サイバー攻撃、データ保護上の問題、技術システム障害が事業運営や信頼性に影響する可能性があります。"),
    },
    "litigation": {
        "keywords": ["litigation", "lawsuit", "claim", "claims", "legal proceeding", "intellectual property", "索赔", "诉讼", "訴訟", "請求"],
        "en": ("Litigation and claims risk", "The company may face litigation, claims, intellectual property disputes, or other legal proceedings."),
        "zh": ("法律诉讼、索赔或合规成本风险", "公司可能面临诉讼、索赔、知识产权争议或其他法律程序，从而带来成本和不确定性。"),
        "ja": ("訴訟・請求関連リスク", "訴訟、請求、知的財産権をめぐる紛争、その他の法的手続きにより費用や不確実性が生じる可能性があります。"),
    },
    "macro": {
        "keywords": ["international", "foreign", "macroeconomic", "economic", "currency", "inflation", "interest rate", "geopolitical", "国际", "宏观", "インフレ", "国際"],
        "en": ("International business and macroeconomic risk", "Global operations may be affected by foreign market conditions, currency changes, inflation, interest rates, or geopolitical events."),
        "zh": ("宏观经济、需求变化或国际业务风险", "全球业务可能受到海外市场环境、汇率变化、通胀、利率和地缘政治事件影响。"),
        "ja": ("国際事業およびマクロ経済リスク", "海外市場の状況、為替変動、インフレ、金利、地政学的要因がグローバル事業に影響する可能性があります。"),
    },
    "competition": {
        "keywords": ["competition", "competitive", "competitor", "market share", "pricing", "竞争", "競争"],
        "en": ("Competition risk", "The company may face pressure from existing competitors, new entrants, pricing changes, and rapid product cycles."),
        "zh": ("竞争风险", "公司可能面临现有竞争者、新进入者、价格变化和产品迭代速度带来的压力。"),
        "ja": ("競争リスク", "既存競合、新規参入、価格変動、製品サイクルの速さによる圧力を受ける可能性があります。"),
    },
    "demand": {
        "keywords": ["demand", "customer", "capital spending", "revenue", "growth", "market", "需求", "客户", "市场", "需要"],
        "en": ("Demand and market-cycle risk", "Demand may fluctuate with customer spending, product cycles, market conditions, and broader growth trends."),
        "zh": ("需求和市场周期风险", "客户支出、产品周期、市场环境和整体增长趋势变化，可能导致需求波动。"),
        "ja": ("需要および市場サイクルのリスク", "顧客支出、製品サイクル、市場環境、成長トレンドの変化により需要が変動する可能性があります。"),
    },
}

GENERAL_POINTS = {
    "business": {
        "keywords": ["business", "operations", "segment", "service", "platform", "业务", "事業"],
        "en": "The local documents describe the company's main business activities and operating focus.",
        "zh": "本地资料显示，公司的业务由核心产品、服务和运营能力共同支撑。",
        "ja": "ローカル資料では、同社の主な事業活動と運営上の重点が説明されています。",
    },
    "products": {
        "keywords": ["product", "software", "hardware", "cloud", "semiconductor", "device", "产品", "製品"],
        "en": "The materials highlight products, platforms, and technology capabilities as important parts of the company profile.",
        "zh": "资料强调产品、平台和技术能力是公司概况中的重要内容。",
        "ja": "資料では、製品、プラットフォーム、技術力が企業プロフィールの重要な要素として示されています。",
    },
    "market": {
        "keywords": ["market", "customer", "industry", "competition", "市场", "客户", "業界", "市場"],
        "en": "The company operates within competitive markets shaped by customers, industry trends, and changing demand.",
        "zh": "公司所处市场受到客户需求、行业趋势和竞争格局影响。",
        "ja": "同社は、顧客需要、業界トレンド、競争環境に左右される市場で事業を行っています。",
    },
    "growth": {
        "keywords": ["growth", "investment", "research", "innovation", "ai", "增长", "创新", "成長", "研究"],
        "en": "The notes point to innovation, investment, and market expansion as themes to monitor.",
        "zh": "资料中的关注点包括创新投入、市场扩展和长期增长主题。",
        "ja": "資料では、イノベーション、投資、市場拡大が注目すべきテーマとして示されています。",
    },
}


def _env_bool(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _env_int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, str(default)))
    except ValueError:
        return default


def _provider_model(provider: str) -> str:
    configured = (os.getenv("LLM_MODEL") or "").strip()
    return configured or PROVIDER_DEFAULT_MODELS.get(provider, PROVIDER_DEFAULT_MODELS["openai"])


def _normalize_language(language: str | None) -> str:
    return language if language in {"en", "zh", "ja"} else "en"


def clean_chunk_text(text: str) -> str:
    clean = text or ""
    clean = re.sub(r"```.*?```", " ", clean, flags=re.DOTALL)
    clean = re.sub(r"^#{1,6}\s+.*$", " ", clean, flags=re.MULTILINE)
    clean = re.sub(r"\b[A-Z0-9./-]+-(profile|research_notes)-chunk-\d+\b", " ", clean)
    clean = re.sub(r"\bchunk-\d+\b", " ", clean, flags=re.IGNORECASE)
    clean = re.sub(r"\bretrieval score\s*[:=]?\s*[\d.]+", " ", clean, flags=re.IGNORECASE)
    clean = re.sub(r"date\s*,\s*open\s*,\s*high\s*,\s*low\s*,\s*close\s*,\s*adj_close\s*,\s*volume", " ", clean, flags=re.IGNORECASE)
    clean = re.sub(r"[{}[\]]", " ", clean)
    clean = re.sub(r"[*_`>#]+", " ", clean)
    for pattern in BROKEN_FRAGMENT_PATTERNS:
        clean = re.sub(pattern, " ", clean, flags=re.IGNORECASE)
    clean = re.sub(r"\b(?:that|other|with|statements)\b(?:\s*,\s*\b(?:that|other|with|statements)\b)+", " ", clean, flags=re.IGNORECASE)
    clean = re.sub(r"\s+", " ", clean).strip()
    return clean


def deduplicate_points(points: list[str]) -> list[str]:
    seen = set()
    deduped = []
    for point in points:
        clean = re.sub(r"\s+", " ", point or "").strip()
        key = re.sub(r"[^\w\u4e00-\u9fff\u3040-\u30ff]+", "", clean.lower())
        if not clean or len(key) < 4 or key in seen:
            continue
        seen.add(key)
        deduped.append(clean)
    return deduped


def _chunk_text(chunk) -> str:
    if isinstance(chunk, dict):
        return str(chunk.get("text", ""))
    return str(getattr(chunk, "text", ""))


def _chunk_id(chunk) -> str:
    if isinstance(chunk, dict):
        return str(chunk.get("chunk_id", ""))
    return str(getattr(chunk, "chunk_id", ""))


def _combined_text(chunks: list[SourceChunk]) -> str:
    return " ".join(clean_chunk_text(_chunk_text(chunk)) for chunk in chunks)


def _detect_categories(chunks: list[SourceChunk], catalog: dict) -> list[str]:
    text = _combined_text(chunks).lower()
    matches = []
    for key, data in catalog.items():
        if any(keyword.lower() in text for keyword in data["keywords"]):
            matches.append(key)
    return matches


def _extract_english_sentences(chunks: list[SourceChunk], max_sentences: int = 4) -> list[str]:
    sentences = []
    for chunk in chunks:
        parts = re.split(r"(?<=[.!?。！？])\s+", clean_chunk_text(_chunk_text(chunk)))
        for part in parts:
            sentence = part.strip()
            words = [w for w in re.findall(r"[A-Za-z\u4e00-\u9fff\u3040-\u30ff]+", sentence) if w.lower() not in FILLER_TOKENS]
            if len(words) >= 5:
                sentences.append(sentence)
            if len(sentences) >= max_sentences:
                return deduplicate_points(sentences)
    return deduplicate_points(sentences)


def _risk_answer(ticker: str, company: str, chunks: list[SourceChunk], language: str) -> str:
    categories = _detect_categories(chunks, RISK_CATEGORIES)
    preferred = ["regulatory", "supply_chain", "cyber", "litigation", "macro"]
    ordered = [key for key in preferred if key in categories]
    ordered.extend(key for key in ["competition", "demand"] if key in categories and key not in ordered)
    if len(ordered) < 5:
        ordered.extend(key for key in preferred if key not in ordered)
    ordered = ordered[:5]

    if language == "zh":
        lines = [f"根据本地公司资料和研究笔记，{company}（{ticker.upper()}）主要面临以下几类风险："]
        for index, key in enumerate(ordered, start=1):
            title, detail = RISK_CATEGORIES[key]["zh"]
            lines.append(f"{index}. {title}：{detail}")
        lines.append(RISK_SAFETY_SENTENCES["zh"])
        return "\n\n".join(lines)

    if language == "ja":
        lines = [f"ローカルの企業資料とリサーチノートに基づくと、{company}（{ticker.upper()}）の主なリスクは以下のように整理できます。"]
        for index, key in enumerate(ordered, start=1):
            title, detail = RISK_CATEGORIES[key]["ja"]
            lines.append(f"{index}. {title}：{detail}")
        lines.append(RISK_SAFETY_SENTENCES["ja"])
        return "\n\n".join(lines)

    lines = [f"Based on local company documents and research notes, {company} ({ticker.upper()}) mainly faces these risk categories:"]
    for index, key in enumerate(ordered, start=1):
        title, detail = RISK_CATEGORIES[key]["en"]
        lines.append(f"{index}. {title}: {detail}")
    lines.append(RISK_SAFETY_SENTENCES["en"])
    return "\n\n".join(lines)


def _localized_general_points(chunks: list[SourceChunk], language: str) -> list[str]:
    keys = _detect_categories(chunks, GENERAL_POINTS)
    if not keys:
        keys = ["business", "market"]
    points = [GENERAL_POINTS[key][language] for key in keys[:4]]
    return deduplicate_points(points)


def _general_answer(
    ticker: str,
    company: str,
    chunks: list[SourceChunk],
    language: str,
    financial_summary: str | None,
    price_summary: str | None,
) -> str:
    parts = []
    if language == "zh":
        if chunks:
            parts.append(f"根据本地公司资料，{company}（{ticker.upper()}）可以概括如下。")
            parts.extend(_localized_general_points(chunks, "zh"))
        if financial_summary:
            parts.append(financial_summary)
        if price_summary:
            parts.append(price_summary)
        if not chunks and not financial_summary and not price_summary:
            parts.append(MISSING_TEXT_DATA["zh"])
        parts.append(SAFETY_SENTENCES["zh"])
        return "\n\n".join(parts)

    if language == "ja":
        if chunks:
            parts.append(f"ローカルの企業資料に基づくと、{company}（{ticker.upper()}）は次のように整理できます。")
            parts.extend(_localized_general_points(chunks, "ja"))
        if financial_summary:
            parts.append(financial_summary)
        if price_summary:
            parts.append(price_summary)
        if not chunks and not financial_summary and not price_summary:
            parts.append(MISSING_TEXT_DATA["ja"])
        parts.append(SAFETY_SENTENCES["ja"])
        return "\n\n".join(parts)

    if chunks:
        parts.append(f"Based on local company documents, {company} ({ticker.upper()}) can be summarized as follows.")
        parts.extend(_extract_english_sentences(chunks))
    if financial_summary:
        parts.append(financial_summary)
    if price_summary:
        parts.append(price_summary)
    if not chunks and not financial_summary and not price_summary:
        parts.append(MISSING_TEXT_DATA["en"])
    parts.append(SAFETY_SENTENCES["en"])
    return "\n\n".join(parts)


def contains_investment_advice(answer: str) -> bool:
    lowered = (answer or "").lower()
    return any(phrase.lower() in lowered for phrase in PROHIBITED_PHRASES)


def sanitize_llm_answer(answer: str, language: str = "en") -> str:
    normalized_language = _normalize_language(language)
    clean = (answer or "").strip()
    clean = re.sub(r"```.*?```", " ", clean, flags=re.DOTALL)
    clean = re.sub(r"\b[A-Z0-9./-]+-(profile|research_notes)-chunk-\d+\b", " ", clean)
    clean = re.sub(r"\bretrieval score\s*[:=]?\s*[\d.]+", " ", clean, flags=re.IGNORECASE)
    clean = re.sub(r"date\s*,\s*open\s*,\s*high\s*,\s*low\s*,\s*close\s*,\s*adj_close\s*,\s*volume", " ", clean, flags=re.IGNORECASE)
    clean = re.sub(r"\s+\n", "\n", clean)
    clean = re.sub(r"\n{3,}", "\n\n", clean)
    clean = clean.strip()
    clean = clean_user_facing_answer(clean, normalized_language)
    if contains_investment_advice(clean):
        return SAFE_REPLACEMENT[normalized_language]
    return clean


def _source_label(chunk) -> str:
    chunk_id = _chunk_id(chunk).lower()
    if "research_notes" in chunk_id:
        return "Local research note"
    return "Local profile"


def build_llm_context(
    ticker: str,
    company: str,
    intent: str,
    chunks: list,
    financial_summary: str | None,
    price_summary: str | None,
    language: str,
    max_chars: int = 8000,
) -> str:
    normalized_language = _normalize_language(language)
    lines = [
        f"Company: {company}",
        f"Ticker: {ticker.upper()}",
        f"Intent: {intent}",
    ]

    clean_sections = []
    for chunk in chunks or []:
        raw_text = _chunk_text(chunk)
        clean_text = clean_chunk_text(raw_text)
        if is_placeholder_text(raw_text) or is_placeholder_text(clean_text):
            continue
        if len(clean_text) < 40:
            continue
        clean_sections.append(f"{_source_label(chunk)}: {clean_text}")

    clean_sections = deduplicate_points(clean_sections)
    if clean_sections:
        lines.append("Retrieved local text context:")
        lines.extend(clean_sections[:8])
    elif not financial_summary and not price_summary:
        lines.append(f"Retrieved local text context: {MISSING_TEXT_DATA[normalized_language]}")

    if financial_summary:
        lines.append(f"Financial summary: {clean_chunk_text(financial_summary)}")
    if price_summary:
        lines.append(f"Historical price summary: {clean_chunk_text(price_summary)}")

    context = "\n".join(lines)
    if len(context) > max_chars:
        context = context[: max_chars - 80].rstrip() + "\n[Context truncated to configured limit.]"
    return context


def build_llm_context_from_chunks(
    ticker: str,
    company: str,
    parsed_query,
    chunks: list[dict],
    financial_summary: str | None = None,
    price_summary: str | None = None,
    max_chars: int = 8000,
) -> str:
    language = getattr(parsed_query, "language", "en")
    intent = getattr(parsed_query, "intent", "general_company")
    safe_chunks = []
    for chunk in chunks or []:
        text = clean_chunk_text(str(chunk.get("text") or ""))
        if is_placeholder_text(text) or len(text) < 40:
            continue
        safe_chunks.append(
            {
                "chunk_id": chunk.get("chunk_id"),
                "text": text,
                "section": chunk.get("section"),
                "filing_year": chunk.get("filing_year"),
                "filing_date": chunk.get("filing_date"),
                "source_url": chunk.get("source_url"),
            }
        )

    context_object = {
        "company": company,
        "ticker": ticker,
        "intent": intent,
        "target_year": getattr(parsed_query, "target_year", None),
        "financial_fields": getattr(parsed_query, "financial_fields", None),
        "section_preferences": getattr(parsed_query, "section_preferences", []),
        "retrieved_10k_chunks": safe_chunks[:8],
        "financial_summary": financial_summary,
        "price_summary": price_summary,
    }
    if not safe_chunks and not financial_summary and not price_summary:
        context_object["context_note"] = "Verified local 10-K context is insufficient."
    context = json.dumps(context_object, ensure_ascii=False, indent=2)
    if len(context) > max_chars:
        context = context[: max_chars - 80].rstrip() + "\n[Context truncated to configured limit.]"
    return context


def _parsed_query_to_dict(parsed_query) -> dict:
    if not parsed_query:
        return {}
    fields = [
        "intent",
        "sub_intent",
        "target_year",
        "target_date",
        "target_month",
        "price_query_type",
        "financial_fields",
        "text_focus",
        "section_preferences",
        "needs_text_context",
        "needs_financial_data",
        "needs_price_data",
        "language",
    ]
    return {field: getattr(parsed_query, field, None) for field in fields}


def build_llm_context_from_evidence(evidence: dict, max_chars: int = 8000, parsed_query=None) -> str:
    safe_evidence = {
        key: value
        for key, value in (evidence or {}).items()
        if key not in {"raw_json", "raw_csv", "debug"}
    }
    context_object = {
        "parsed_query": _parsed_query_to_dict(parsed_query),
        "structured_evidence": safe_evidence,
    }
    context = json.dumps(context_object, ensure_ascii=False, indent=2)
    if len(context) > max_chars:
        context = context[: max_chars - 80].rstrip() + "\n[Context truncated to configured limit.]"
    return context


def _system_prompt() -> str:
    return (
        "You are an educational S&P 500 company research assistant.\n\n"
        "You are given structured evidence extracted from local SEC 10-K chunks and local structured financial/price data.\n"
        "You must answer only using the provided local context and structured evidence.\n"
        "Do not use outside knowledge.\n"
        "Do not invent missing facts.\n"
        "If the local context is insufficient, say that verified local data is unavailable.\n"
        "Do not provide investment advice.\n"
        "Do not provide buy, sell, or hold recommendations.\n"
        "Do not provide price targets.\n"
        "Do not predict future stock prices.\n"
        "Do not mention internal implementation details.\n"
        "Do not mention chunk IDs, retrieval scores, raw JSON, or raw CSV rows.\n"
        "Do not mention local 10-K, local evidence, chunks, retrieved text, or structured evidence in the final answer unless the user explicitly asks about sources.\n"
        "Use the evidence silently and answer naturally.\n"
        "Do not include irrelevant accounting or audit text.\n"
        "The retrieved evidence may be in English.\n"
        "The final answer must be written in the requested language.\n"
        "Translate and summarize English evidence instead of pasting it into Chinese or Japanese answers.\n"
        "Product names and official company names may remain in English if appropriate.\n"
        "Write the answer in the requested language.\n"
        "For Chinese, write fluent Chinese.\n"
        "For Japanese, write fluent Japanese.\n"
        "Do not paste raw English source chunks into Chinese or Japanese answers.\n"
        "Answer the user's exact question, not just the broad category.\n"
        "Keep the answer concise, clear, and educational."
    )


def build_llm_prompts(
    question: str,
    ticker: str,
    company: str,
    language: str,
    intent: str,
    context: str,
    financial_summary: str | None,
    price_summary: str | None,
) -> tuple[str, str]:
    financial_text = financial_summary or "Not available in the provided local context."
    price_text = price_summary or "Not available in the provided local context."
    if language == "zh":
        language_rule = (
            "Write the final answer in fluent Chinese. The evidence may be English; translate and summarize it. "
            "Do not paste long English source text. Company names, ticker symbols, and official product names may remain in English."
        )
    elif language == "ja":
        language_rule = (
            "Write the final answer in fluent Japanese. The evidence may be English; translate and summarize it. "
            "Do not paste long English source text. Company names, ticker symbols, and official product names may remain in English."
        )
    else:
        language_rule = "Write the final answer in fluent English."
    user_prompt = f"""Question:
{question}

Company:
{company} ({ticker.upper()})

Requested language:
{language}

Intent:
{intent}

Local context:
{context}

Financial summary:
{financial_text}

Historical price summary:
{price_text}

Language rule:
{language_rule}

Task:
Write a concise answer for the user.

Requirements:
- Use only the provided local context.
- If the local context is insufficient, say so clearly.
- Do not fabricate facts.
- Do not give investment advice.
- Do not recommend buying, selling, or holding.
- Do not provide a price target.
- Do not predict future stock prices.
- Do not paste raw source text.
- Do not mention "local 10-K", "local evidence", "chunks", "retrieved text", or "structured evidence" in the final answer unless the user explicitly asks about sources.
- Use the evidence silently.
- Answer naturally as an educational company research assistant.
- Do not include irrelevant accounting or audit text.
- Answer the user's specific question, not just the broad category.
- Do not include chunk IDs.
- Do not include JSON or CSV.
- The evidence may be in English.
- The final answer must be written in {language}.
- For Chinese or Japanese, translate and summarize evidence instead of pasting raw English chunks.
- Answer in the requested language."""
    return _system_prompt(), user_prompt


def _build_generation_inputs(
    ticker: str,
    company: str,
    question: str,
    language: str,
    intent: str,
    chunks: list,
    financial_summary: str | None,
    price_summary: str | None,
    evidence: dict | None,
    parsed_query=None,
) -> tuple[str, str, str]:
    max_chars = _env_int("LLM_MAX_CONTEXT_CHARS", 8000)
    context = (
        build_llm_context_from_evidence(evidence, max_chars, parsed_query)
        if evidence
        else build_llm_context(ticker, company, intent, chunks, financial_summary, price_summary, language, max_chars)
    )
    system_prompt, user_prompt = build_llm_prompts(
        question=question,
        ticker=ticker,
        company=company,
        language=language,
        intent=intent,
        context=context,
        financial_summary=financial_summary,
        price_summary=price_summary,
    )
    return context, system_prompt, user_prompt


def _post_json(url: str, payload: dict, headers: dict, timeout: int) -> dict:
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def generate_answer_deterministic(
    ticker: str,
    company: str,
    question: str,
    chunks: list[SourceChunk] | None = None,
    language: str = "en",
    financial_summary: str | None = None,
    price_summary: str | None = None,
    intent: str = "general_company",
    disclaimer: str | None = None,
) -> str:
    normalized_language = _normalize_language(language)
    safe_chunks = [chunk for chunk in (chunks or []) if not is_placeholder_text(_chunk_text(chunk))]
    if intent == "risk" and safe_chunks:
        answer = _risk_answer(ticker, company, safe_chunks, normalized_language)
    else:
        answer = _general_answer(ticker, company, safe_chunks, normalized_language, financial_summary, price_summary)
    return sanitize_llm_answer(answer, normalized_language)


def _risk_label_for_point(point: str, language: str) -> str | None:
    lowered = point.lower()
    labels = [
        (["regulation", "regulatory", "compliance", "export", "law", "legal", "监管", "合规", "出口", "規制"], {"zh": "监管与合规风险", "ja": "規制・コンプライアンスリスク", "en": "Regulation and compliance risk"}),
        (["supply", "supplier", "manufacturing", "third-party", "third party", "供应", "制造", "第三方", "サプライ", "供給"], {"zh": "供应链和第三方依赖风险", "ja": "サプライチェーンおよび第三者依存リスク", "en": "Supply chain and third-party dependence risk"}),
        (["cyber", "security", "data", "privacy", "system", "网络安全", "データ", "サイバー"], {"zh": "网络安全和技术系统风险", "ja": "サイバーセキュリティと技術システムのリスク", "en": "Cybersecurity and technology systems risk"}),
        (["litigation", "lawsuit", "claim", "legal proceeding", "诉讼", "索赔", "訴訟"], {"zh": "法律诉讼和索赔风险", "ja": "訴訟・請求関連リスク", "en": "Litigation and claims risk"}),
        (["macro", "economic", "inflation", "interest", "currency", "geopolitical", "宏观", "通胀", "利率", "マクロ"], {"zh": "国际业务和宏观经济风险", "ja": "国際事業およびマクロ経済リスク", "en": "International business and macroeconomic risk"}),
        (["competition", "competitor", "competitive", "竞争", "競争"], {"zh": "竞争风险", "ja": "競争リスク", "en": "Competition risk"}),
    ]
    matched = []
    for keywords, localized in labels:
        if any(keyword in lowered or keyword in point for keyword in keywords):
            label = localized.get(language)
            if label and label not in matched:
                matched.append(label)
    if not matched:
        return None
    separator = "、" if language in {"zh", "ja"} else " / "
    return separator.join(matched[:2])


def _risk_label_from_topic(topic: str | None, language: str) -> str | None:
    labels = {
        "product_and_technology_transition": {
            "zh": "产品和技术迭代风险",
            "ja": "製品・技術移行リスク",
            "en": "Product and technology transition risk",
        },
        "supply_chain_and_manufacturing": {
            "zh": "供应链和制造依赖风险",
            "ja": "サプライチェーンおよび製造依存リスク",
            "en": "Supply chain and manufacturing dependence risk",
        },
        "export_controls_and_compliance": {
            "zh": "出口管制和合规风险",
            "ja": "輸出規制・コンプライアンスリスク",
            "en": "Export controls and compliance risk",
        },
        "demand_and_customer_concentration": {
            "zh": "需求波动和客户集中风险",
            "ja": "需要変動および顧客集中リスク",
            "en": "Demand and customer concentration risk",
        },
        "cybersecurity_and_systems": {
            "zh": "网络安全和技术系统风险",
            "ja": "サイバーセキュリティと技術システムのリスク",
            "en": "Cybersecurity and technology systems risk",
        },
        "competition": {
            "zh": "竞争风险",
            "ja": "競争リスク",
            "en": "Competition risk",
        },
        "macroeconomic_and_geopolitical": {
            "zh": "宏观经济和地缘政治风险",
            "ja": "マクロ経済・地政学リスク",
            "en": "Macroeconomic and geopolitical risk",
        },
        "litigation_and_intellectual_property": {
            "zh": "诉讼和知识产权风险",
            "ja": "訴訟・知的財産リスク",
            "en": "Litigation and intellectual property risk",
        },
        "inventory_and_product_lifecycle": {
            "zh": "库存和产品生命周期风险",
            "ja": "在庫および製品ライフサイクルリスク",
            "en": "Inventory and product lifecycle risk",
        },
    }
    if not topic:
        return None
    return labels.get(topic, {}).get(language) or labels.get(topic, {}).get("en")


def _english_ratio(text: str) -> float:
    letters = len(re.findall(r"[A-Za-z]", text or ""))
    cjk = len(re.findall(r"[\u4e00-\u9fff\u3040-\u30ff]", text or ""))
    total = letters + cjk
    return letters / total if total else 0.0


def _extract_proper_terms(text: str, limit: int = 8) -> list[str]:
    candidates = re.findall(
        r"\b(?:[A-Z][A-Za-z0-9&.-]{2,}|[A-Za-z]+[A-Z][A-Za-z0-9]+|[A-Z]{2,}(?:\s+\d{2,4})?|[A-Z][a-z]+(?:\s+\d{2,4})?)\b",
        text or "",
    )
    blocked = {
        "Item",
        "Fiscal",
        "Year",
        "Risk",
        "Factors",
        "Form",
        "Table",
        "Statements",
        "Sections",
        "The",
        "Our",
        "Company",
        "Corporation",
        "Approximately",
        "Note",
        "Derivative",
        "Financial",
        "Instruments",
        "When",
        "Exchange",
        "Act",
        "Rule",
        "Rules",
        "Regulation",
        "Regulations",
        "General",
        "Report",
        "Annual",
        "Management",
        "Discussion",
        "Analysis",
        "Business",
        "Markets",
        "Examples",
        "Example",
        "Researchers",
        "Research",
        "Built",
        "Unless",
        "Commitments",
        "Contingencies",
        "Notes",
        "Consolidated",
        "Services",
        "Content",
        "United",
        "States",
        "Plaintiffs",
        "Section",
        "Principles",
        "Consolidation",
    }
    terms = []
    for candidate in candidates:
        clean = candidate.strip(".,;:()[]")
        if clean in blocked or len(clean) < 3:
            continue
        if clean not in terms:
            terms.append(clean)
        if len(terms) >= limit:
            break
    return terms


def _localized_point_text(point: str, language: str, intent: str | None, label: str | None) -> str:
    if language not in {"zh", "ja"} or _english_ratio(point) < 0.55:
        return point

    terms = _extract_proper_terms(point)
    term_text = "、".join(terms[:6]) if terms else ""
    if language == "zh":
        if intent in {"risk_summary", "specific_risk"}:
            base = f"{label}：" if label else ""
            detail = f"{term_text} 等事项可能影响公司的经营、合规或业务稳定性。" if term_text else "该主题可能影响公司的经营、合规或业务稳定性。"
            return base + detail
        detail = f"公司业务涉及 {term_text} 等产品、平台、市场或运营主题。" if term_text else "公司业务涉及多个产品、市场或运营主题。"
        return detail

    if intent in {"risk_summary", "specific_risk"}:
        base = f"{label}：" if label else ""
        detail = f"{term_text} などに関連する事項が、事業運営、コンプライアンス、または安定性に影響する可能性があります。" if term_text else "このテーマが事業運営、コンプライアンス、または安定性に影響する可能性があります。"
        return base + detail
    detail = f"事業内容には {term_text} などの製品、プラットフォーム、市場、または運営テーマが含まれます。" if term_text else "事業内容には複数の製品、市場、または運営テーマが含まれます。"
    return detail


def _format_key_points(points: list[dict], language: str, intent: str | None = None) -> str:
    lines = []
    for index, item in enumerate(points[:5], start=1):
        point = clean_chunk_text(str(item.get("point") or ""))
        label = None
        if intent in {"risk_summary", "specific_risk"}:
            label = _risk_label_from_topic(item.get("topic"), language) or _risk_label_for_point(point, language)
        localized_point = _localized_point_text(point, language, intent, label)
        already_labeled = language in {"zh", "ja"} and "：" in localized_point[:30]
        display_point = (
            localized_point
            if already_labeled or localized_point.startswith(str(label or ""))
            else f"{label}：{localized_point}"
            if label and language in {"zh", "ja"}
            else f"{label}: {localized_point}"
            if label
            else localized_point
        )
        lines.append(f"{index}. {display_point}")
    return "\n".join(lines)


def generate_answer_from_evidence_deterministic(
    ticker: str,
    company: str,
    question: str,
    evidence: dict,
    language: str = "en",
) -> str:
    normalized_language = _normalize_language(language)
    intent = evidence.get("intent", "general_company")
    if evidence.get("insufficient_context") and intent not in {"financial_year", "financial_field", "financial_trend", "price_history"}:
        return MISSING_10K_TEXT_DATA[normalized_language]

    if intent in {"financial_year", "financial_field", "financial_trend"}:
        answer = evidence.get("financial_summary") or MISSING_TEXT_DATA[normalized_language]
        return sanitize_llm_answer(answer, normalized_language)

    if intent == "price_history":
        answer = evidence.get("price_summary") or MISSING_TEXT_DATA[normalized_language]
        return sanitize_llm_answer(answer, normalized_language)

    points = evidence.get("key_points") or []
    point_text = _format_key_points(points, normalized_language, intent)
    if not point_text:
        return MISSING_10K_TEXT_DATA[normalized_language]
    notice = ""

    if normalized_language == "zh":
        headings = {
            "business_overview": "{company}（{ticker}）的业务主要包括：",
            "products_services": "{company}（{ticker}）的主要产品和服务包括：",
            "business_segments": "{company}（{ticker}）的业务板块可整理为：",
            "customers_markets": "{company}（{ticker}）涉及的客户和市场包括：",
            "risk_summary": "{company}（{ticker}）主要面临以下几类风险：",
            "specific_risk": "{company}（{ticker}）与该主题相关的风险包括：",
            "industry_context": "{company}（{ticker}）的行业背景可整理为：",
            "competitive_landscape": "{company}（{ticker}）的竞争格局可整理为：",
            "general_company": "{company}（{ticker}）可以概括如下：",
        }
        answer = headings.get(intent, headings["general_company"]).format(company=company, ticker=ticker.upper()) + "\n" + notice + point_text
        return sanitize_llm_answer(answer, normalized_language)

    if normalized_language == "ja":
        headings = {
            "business_overview": "{company}（{ticker}）の事業は主に次の内容で構成されます。",
            "products_services": "{company}（{ticker}）の主な製品・サービスは次の通りです。",
            "business_segments": "{company}（{ticker}）の事業セグメントは次のように整理できます。",
            "customers_markets": "{company}（{ticker}）の顧客・市場は次のように整理できます。",
            "risk_summary": "{company}（{ticker}）の主なリスクは以下のように整理できます。",
            "specific_risk": "{company}（{ticker}）のこのテーマに関するリスクは次の通りです。",
            "industry_context": "{company}（{ticker}）の業界背景は次のように整理できます。",
            "competitive_landscape": "{company}（{ticker}）の競争環境は次のように整理できます。",
            "general_company": "{company}（{ticker}）は次のように要約できます。",
        }
        answer = headings.get(intent, headings["general_company"]).format(company=company, ticker=ticker.upper()) + "\n" + notice + point_text
        return sanitize_llm_answer(answer, normalized_language)

    headings = {
        "business_overview": "{company} ({ticker}) mainly does the following:",
        "products_services": "{company} ({ticker})'s main products and services include:",
        "business_segments": "{company} ({ticker})'s business segments can be summarized as:",
        "customers_markets": "{company} ({ticker})'s customers and markets include:",
        "risk_summary": "{company} ({ticker}) mainly faces these risks:",
        "specific_risk": "{company} ({ticker}) has these risks related to the requested topic:",
        "industry_context": "{company} ({ticker})'s industry context can be summarized as:",
        "competitive_landscape": "{company} ({ticker})'s competitive landscape can be summarized as:",
        "general_company": "{company} ({ticker}) can be summarized as follows:",
    }
    answer = headings.get(intent, headings["general_company"]).format(company=company, ticker=ticker.upper()) + "\n" + point_text
    return sanitize_llm_answer(answer, normalized_language)


def generate_answer_with_openai(
    ticker: str,
    company: str,
    question: str,
    language: str,
    intent: str,
    chunks: list,
    financial_summary: str | None = None,
    price_summary: str | None = None,
    disclaimer: str | None = None,
    evidence: dict | None = None,
    parsed_query=None,
) -> str | None:
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key or OpenAIClient is None:
        logger.info("OpenAI LLM mode requested but API key or SDK is unavailable; using deterministic fallback.")
        return None

    model = _provider_model("openai")
    timeout = _env_int("LLM_TIMEOUT_SECONDS", 30)
    context, system_prompt, user_prompt = _build_generation_inputs(
        ticker,
        company,
        question,
        language,
        intent,
        chunks,
        financial_summary,
        price_summary,
        evidence,
        parsed_query,
    )

    try:
        logger.info("Attempting OpenAI answer generation. provider=openai model=%s context_chars=%s", model, len(context))
        client = OpenAIClient(api_key=api_key, timeout=timeout)
        response = client.responses.create(
            model=model,
            input=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        )
        answer = getattr(response, "output_text", "") or ""
        return sanitize_llm_answer(answer, language) if answer.strip() else None
    except Exception as exc:
        logger.warning("OpenAI answer generation failed; using deterministic fallback. error=%s: %s", type(exc).__name__, exc)
        return None


def generate_answer_with_gemini(
    ticker: str,
    company: str,
    question: str,
    language: str,
    intent: str,
    chunks: list,
    financial_summary: str | None = None,
    price_summary: str | None = None,
    disclaimer: str | None = None,
    evidence: dict | None = None,
    parsed_query=None,
) -> str | None:
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        logger.info("Gemini LLM mode requested but GEMINI_API_KEY is unavailable; using deterministic fallback.")
        return None

    model = _provider_model("gemini")
    timeout = _env_int("LLM_TIMEOUT_SECONDS", 30)
    context, system_prompt, user_prompt = _build_generation_inputs(
        ticker,
        company,
        question,
        language,
        intent,
        chunks,
        financial_summary,
        price_summary,
        evidence,
        parsed_query,
    )
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
    payload = {
        "systemInstruction": {"parts": [{"text": system_prompt}]},
        "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
    }

    try:
        logger.info("Attempting Gemini answer generation. provider=gemini model=%s context_chars=%s", model, len(context))
        data = _post_json(url, payload, {"Content-Type": "application/json"}, timeout)
        parts = data.get("candidates", [{}])[0].get("content", {}).get("parts", [])
        answer = " ".join(str(part.get("text", "")).strip() for part in parts if part.get("text")).strip()
        return sanitize_llm_answer(answer, language) if answer else None
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError, KeyError, IndexError) as exc:
        logger.warning("Gemini answer generation failed; using deterministic fallback. error=%s: %s", type(exc).__name__, exc)
        return None


def generate_answer_with_openai_compatible(
    provider: str,
    ticker: str,
    company: str,
    question: str,
    language: str,
    intent: str,
    chunks: list,
    financial_summary: str | None = None,
    price_summary: str | None = None,
    disclaimer: str | None = None,
    evidence: dict | None = None,
    parsed_query=None,
) -> str | None:
    config = OPENAI_COMPATIBLE_PROVIDERS.get(provider)
    if not config:
        return None

    api_key = os.getenv(config["api_key_env"])
    if not api_key:
        logger.info("%s LLM mode requested but %s is unavailable; using deterministic fallback.", provider, config["api_key_env"])
        return None

    model = _provider_model(provider)
    timeout = _env_int("LLM_TIMEOUT_SECONDS", 30)
    context, system_prompt, user_prompt = _build_generation_inputs(
        ticker,
        company,
        question,
        language,
        intent,
        chunks,
        financial_summary,
        price_summary,
        evidence,
        parsed_query,
    )
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key}",
    }
    if provider == "openrouter":
        headers["HTTP-Referer"] = os.getenv("OPENROUTER_SITE_URL", "http://127.0.0.1:8000")
        headers["X-Title"] = os.getenv("OPENROUTER_APP_NAME", "mini-sp500-stock-agent")
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": 0.2,
    }

    try:
        logger.info("Attempting %s answer generation. provider=%s model=%s context_chars=%s", provider, provider, model, len(context))
        data = _post_json(config["base_url"], payload, headers, timeout)
        answer = str(data.get("choices", [{}])[0].get("message", {}).get("content", "")).strip()
        return sanitize_llm_answer(answer, language) if answer else None
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError, KeyError, IndexError) as exc:
        logger.warning("%s answer generation failed; using deterministic fallback. error=%s: %s", provider, type(exc).__name__, exc)
        return None


def generate_answer_with_bigmodel(
    ticker: str,
    company: str,
    question: str,
    language: str,
    intent: str,
    chunks: list,
    financial_summary: str | None = None,
    price_summary: str | None = None,
    disclaimer: str | None = None,
    evidence: dict | None = None,
    parsed_query=None,
) -> str | None:
    api_key = os.getenv("BIGMODEL_API_KEY")
    if not api_key:
        logger.info("BigModel LLM mode requested but BIGMODEL_API_KEY is unavailable; using deterministic fallback.")
        return None

    model = _provider_model("bigmodel")
    timeout = _env_int("LLM_TIMEOUT_SECONDS", 30)
    base_url = os.getenv("LLM_API_BASE", "https://open.bigmodel.cn/api/paas/v4").rstrip("/")
    url = base_url if base_url.endswith("/chat/completions") else f"{base_url}/chat/completions"
    context, system_prompt, user_prompt = _build_generation_inputs(
        ticker,
        company,
        question,
        language,
        intent,
        chunks,
        financial_summary,
        price_summary,
        evidence,
        parsed_query,
    )
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key}",
    }
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "thinking": {"type": "enabled"},
        "max_tokens": 2048,
        "temperature": 0.2,
    }

    try:
        logger.info("Attempting BigModel answer generation. provider=bigmodel model=%s context_chars=%s", model, len(context))
        try:
            data = _post_json(url, payload, headers, timeout)
        except urllib.error.HTTPError as exc:
            logger.warning(
                "BigModel answer generation failed with thinking enabled; retrying without thinking. error=%s: %s",
                type(exc).__name__,
                exc,
            )
            retry_payload = dict(payload)
            retry_payload.pop("thinking", None)
            data = _post_json(url, retry_payload, headers, timeout)
        answer = str(data.get("choices", [{}])[0].get("message", {}).get("content", "")).strip()
        return sanitize_llm_answer(answer, language) if answer else None
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError, KeyError, IndexError) as exc:
        logger.warning("BigModel answer generation failed; using deterministic fallback. error=%s: %s", type(exc).__name__, exc)
        return None


def generate_answer_with_ollama(
    ticker: str,
    company: str,
    question: str,
    language: str,
    intent: str,
    chunks: list,
    financial_summary: str | None = None,
    price_summary: str | None = None,
    disclaimer: str | None = None,
    evidence: dict | None = None,
    parsed_query=None,
) -> str | None:
    base_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/")
    model = os.getenv("OLLAMA_MODEL") or _provider_model("ollama")
    timeout = _env_int("LLM_TIMEOUT_SECONDS", 30)
    max_chars = _env_int("LLM_MAX_CONTEXT_CHARS", 8000)
    context = (
        build_llm_context_from_evidence(evidence, max_chars, parsed_query)
        if evidence
        else build_llm_context(ticker, company, intent, chunks, financial_summary, price_summary, language, max_chars)
    )
    system_prompt, user_prompt = build_llm_prompts(question, ticker, company, language, intent, context, financial_summary, price_summary)
    payload = json.dumps(
        {
            "model": model,
            "prompt": f"{system_prompt}\n\n{user_prompt}",
            "stream": False,
        }
    ).encode("utf-8")

    try:
        logger.info("Attempting Ollama answer generation. provider=ollama model=%s context_chars=%s", model, len(context))
        request = urllib.request.Request(
            f"{base_url}/api/generate",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(request, timeout=timeout) as response:
            data = json.loads(response.read().decode("utf-8"))
        answer = str(data.get("response", "")).strip()
        return sanitize_llm_answer(answer, language) if answer else None
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
        logger.warning("Ollama answer generation failed; using deterministic fallback. error=%s: %s", type(exc).__name__, exc)
        return None


def generate_answer_with_llm(
    ticker: str,
    company: str,
    question: str,
    chunks: list[SourceChunk] | None = None,
    language: str = "en",
    financial_summary: str | None = None,
    price_summary: str | None = None,
    intent: str = "general_company",
    disclaimer: str | None = None,
    evidence: dict | None = None,
    parsed_query=None,
) -> str | None:
    provider = os.getenv("LLM_PROVIDER", "openai").strip().lower()
    if provider == "openai":
        return generate_answer_with_openai(
            ticker=ticker,
            company=company,
            question=question,
            language=language,
            intent=intent,
            chunks=chunks or [],
            financial_summary=financial_summary,
            price_summary=price_summary,
            disclaimer=disclaimer,
            evidence=evidence,
            parsed_query=parsed_query,
        )
    if provider == "gemini":
        return generate_answer_with_gemini(
            ticker=ticker,
            company=company,
            question=question,
            language=language,
            intent=intent,
            chunks=chunks or [],
            financial_summary=financial_summary,
            price_summary=price_summary,
            disclaimer=disclaimer,
            evidence=evidence,
            parsed_query=parsed_query,
        )
    if provider == "bigmodel":
        return generate_answer_with_bigmodel(
            ticker=ticker,
            company=company,
            question=question,
            language=language,
            intent=intent,
            chunks=chunks or [],
            financial_summary=financial_summary,
            price_summary=price_summary,
            disclaimer=disclaimer,
            evidence=evidence,
            parsed_query=parsed_query,
        )
    if provider in OPENAI_COMPATIBLE_PROVIDERS:
        return generate_answer_with_openai_compatible(
            provider=provider,
            ticker=ticker,
            company=company,
            question=question,
            language=language,
            intent=intent,
            chunks=chunks or [],
            financial_summary=financial_summary,
            price_summary=price_summary,
            disclaimer=disclaimer,
            evidence=evidence,
            parsed_query=parsed_query,
        )
    if provider == "ollama":
        return generate_answer_with_ollama(
            ticker=ticker,
            company=company,
            question=question,
            language=language,
            intent=intent,
            chunks=chunks or [],
            financial_summary=financial_summary,
            price_summary=price_summary,
            disclaimer=disclaimer,
            evidence=evidence,
            parsed_query=parsed_query,
        )
    logger.info("Unsupported LLM provider '%s'; using deterministic fallback.", provider)
    return None


def generate_answer(
    ticker: str,
    company: str,
    question: str,
    chunks: list[SourceChunk] | None = None,
    language: str = "en",
    financial_summary: str | None = None,
    price_summary: str | None = None,
    intent: str = "general_company",
    use_llm: bool | None = None,
    research_note_used: bool | None = None,
    disclaimer: str | None = None,
    evidence: dict | None = None,
    parsed_query=None,
) -> str:
    normalized_language = _normalize_language(language)
    llm_requested = _env_bool("USE_LLM", False) if use_llm is None else use_llm
    if llm_requested:
        llm_answer = generate_answer_with_llm(
            ticker=ticker,
            company=company,
            question=question,
            chunks=chunks or [],
            language=normalized_language,
            financial_summary=financial_summary,
            price_summary=price_summary,
            intent=intent,
            disclaimer=disclaimer,
            evidence=evidence,
            parsed_query=parsed_query,
        )
        if llm_answer:
            return sanitize_llm_answer(llm_answer, normalized_language)

    if evidence:
        return generate_answer_from_evidence_deterministic(
            ticker=ticker,
            company=company,
            question=question,
            evidence=evidence,
            language=normalized_language,
        )

    return generate_answer_deterministic(
        ticker=ticker,
        company=company,
        question=question,
        chunks=chunks or [],
        language=normalized_language,
        financial_summary=financial_summary,
        price_summary=price_summary,
        intent=intent,
        disclaimer=disclaimer,
    )
