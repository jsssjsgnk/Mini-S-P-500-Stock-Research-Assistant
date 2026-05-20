import re
from pathlib import Path

from app.schemas import SourceChunk
from app.ticker_db import safe_ticker_filename


DATA_DIR = Path(__file__).resolve().parent.parent / "data"
SUPPORTED_LANGUAGES = {"en", "zh", "ja"}
DOC_TYPE_DIRS = {
    "profile": "profiles",
    "research_notes": "research_notes",
}

STOPWORDS = {
    "the",
    "is",
    "are",
    "of",
    "and",
    "a",
    "to",
    "in",
    "for",
    "this",
    "that",
    "what",
    "with",
    "on",
    "as",
    "an",
    "by",
    "or",
    "from",
}

RISK_TERMS = {
    "risk",
    "risks",
    "competition",
    "regulation",
    "decline",
    "uncertainty",
    "风险",
    "竞争",
    "监管",
    "下降",
    "不确定",
    "リスク",
    "競争",
    "規制",
    "低下",
    "不確実",
}

BUSINESS_TERMS = {
    "business",
    "strength",
    "revenue",
    "product",
    "market",
    "业务",
    "优势",
    "收入",
    "营收",
    "产品",
    "市场",
    "事業",
    "強み",
    "売上",
    "収益",
    "製品",
    "市場",
}

PLACEHOLDER_PATTERNS = [
    "requires manual verification",
    "verified local text is not available",
    "local verified profile text is not available",
    "verified local company text data is not available",
    "manual-verification placeholder",
    "placeholder file",
    "本地已验证",
    "需要人工验证",
    "暂不可用",
    "占位文件",
    "本地已验证",
    "需要人工验证",
    "暂不可用",
    "已验证本地公司文本资料暂不可用",
    "検証済みローカル",
    "確認が必要",
    "利用できません",
    "プレースホルダー",
    "検証済みローカル",
    "確認が必要",
    "利用できません",
]


def normalize_language(language: str = "en") -> str:
    return language if language in SUPPORTED_LANGUAGES else "en"


def is_placeholder_text(text: str) -> bool:
    lowered = (text or "").lower()
    return any(pattern.lower() in lowered for pattern in PLACEHOLDER_PATTERNS)


def load_markdown_document(ticker: str, language: str = "en", doc_type: str = "profile") -> str:
    normalized_language = normalize_language(language)
    directory_name = DOC_TYPE_DIRS.get(doc_type, "profiles")
    filename = f"{safe_ticker_filename(ticker)}.md"

    localized_path = DATA_DIR / directory_name / normalized_language / filename
    fallback_path = DATA_DIR / directory_name / "en" / filename

    for path in (localized_path, fallback_path):
        try:
            if path.exists():
                return path.read_text(encoding="utf-8")
        except OSError:
            return ""
    return ""


def load_company_document(ticker: str, language: str = "en") -> str:
    """Backward-compatible helper for profile loading."""
    return load_markdown_document(ticker, language, doc_type="profile")


def split_into_chunks(text: str, ticker: str, doc_type: str = "profile") -> list[dict]:
    sections = re.split(r"\n(?=##\s+)", text.strip())
    chunks = []
    safe_ticker = safe_ticker_filename(ticker)
    for index, section in enumerate(sections, start=1):
        clean_text = section.strip()
        if clean_text:
            chunks.append(
                {
                    "chunk_id": f"{safe_ticker}-{doc_type}-chunk-{index}",
                    "text": clean_text,
                }
            )
    return chunks


def _tokenize(text: str) -> set[str]:
    lowered = text.lower()
    words = re.sub(r"[^\w\u4e00-\u9fff\u3040-\u30ff\s]", " ", lowered).split()
    return {word for word in words if word and word not in STOPWORDS}


def _contains_any(text: str, terms: set[str]) -> bool:
    lowered = text.lower()
    return any(term.lower() in lowered for term in terms)


def _score_chunk(question: str, chunk_text: str) -> float:
    question_tokens = _tokenize(question)
    chunk_tokens = _tokenize(chunk_text)

    score = 0.0
    if question_tokens:
        overlap = question_tokens.intersection(chunk_tokens)
        score = len(overlap) / len(question_tokens)

    if _contains_any(question, RISK_TERMS) and _contains_any(chunk_text, RISK_TERMS):
        score += 0.35

    if _contains_any(question, BUSINESS_TERMS) and _contains_any(chunk_text, BUSINESS_TERMS):
        score += 0.25

    return round(score, 3)


def retrieve_relevant_chunks(
    ticker: str,
    question: str,
    language: str = "en",
    doc_type: str = "profile",
    top_k: int = 3,
) -> list[SourceChunk]:
    document = load_markdown_document(ticker, language, doc_type)
    if not document or is_placeholder_text(document):
        return []

    chunks = split_into_chunks(document, ticker, doc_type)
    scored_chunks = [
        SourceChunk(
            chunk_id=chunk["chunk_id"],
            text=chunk["text"],
            score=_score_chunk(question, chunk["text"]),
        )
        for chunk in chunks
        if not is_placeholder_text(chunk["text"])
    ]
    relevant_chunks = [chunk for chunk in scored_chunks if chunk.score > 0]

    if not relevant_chunks:
        return scored_chunks[:2]

    return sorted(relevant_chunks, key=lambda chunk: chunk.score, reverse=True)[:top_k]
