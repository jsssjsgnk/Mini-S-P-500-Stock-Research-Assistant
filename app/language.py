import re


SUPPORTED_LANGUAGES = {"en", "zh", "ja"}


def normalize_language(language: str | None = None, question: str | None = None) -> str:
    """Normalize explicit language, or infer it from the question when needed."""
    normalized = (language or "").strip().lower()
    if normalized in {"en", "english"}:
        return "en"
    if normalized in {"zh", "cn", "zh-cn", "zh_hans", "chinese", "中文"}:
        return "zh"
    if normalized in {"ja", "jp", "ja-jp", "japanese", "日本語"}:
        return "ja"

    text = question or ""
    if re.search(r"[\u3040-\u30ff]", text):
        return "ja"
    if re.search(r"[\u4e00-\u9fff]", text):
        return "zh"
    return "en"
