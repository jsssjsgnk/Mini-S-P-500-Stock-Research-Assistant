import re


INTERNAL_PATTERNS = [
    r"\bchunk[_-]?id\b",
    r"\bretrieval score\b",
    r"\blocal\s+10-k\s+chunks?\b",
    r"\blocal\s+10-k\b",
    r"\bretrieved\s+chunks?\b",
    r"\bstructured evidence\b",
    r"\bevidence object\b",
    r"\bdemo data\b",
    r"本地\s*10-K\s*片段",
    r"本地\s*10-K",
    r"结构化证据",
    r"证据",
    r"证据对象",
    r"演示数据",
]


def _strip_source_prefaces(answer: str, language: str) -> str:
    clean = answer
    if language == "zh":
        replacements = [
            (r"^根据本地\s*10-K\s*证据，?", ""),
            (r"^根据本地\s*10-K\s*[，,]?", ""),
            (r"^根据本地证据，?", ""),
            (r"^根据本地\s*10-K\s*风险因素部分，?", ""),
            (r"^根据本地\s*10-K\s*文本，?", ""),
            (r"^根据本地历史股价演示数据，?", "在当前本地数据覆盖区间内，"),
            (r"^本地\s*10-K\s*片段提到", ""),
            (r"^系统找到了相关英文\s*10-K\s*证据.*?\n", ""),
        ]
    elif language == "ja":
        replacements = [
            (r"^ローカル\s*10-K\s*に基づくと、?", ""),
            (r"^ローカル証拠に基づくと、?", ""),
            (r"^ローカルの過去株価デモデータによると、?", "現在のローカルデータ対象期間では、"),
        ]
    else:
        replacements = [
            (r"^Based on local\s*10-K[^,]*,\s*", ""),
            (r"^Based on local Risk Factors section,\s*", ""),
            (r"^Local\s*10-K\s*chunks?\s+mention\s*", ""),
            (r"^Based on local historical price demo data,\s*", "In the current local data range, "),
        ]
    for pattern, replacement in replacements:
        clean = re.sub(pattern, replacement, clean, flags=re.IGNORECASE | re.DOTALL)
    return clean


def clean_user_facing_answer(answer: str, language: str) -> str:
    """Remove internal source/debug wording from the user-facing answer."""
    clean = (answer or "").strip()
    clean = _strip_source_prefaces(clean, language)

    lines = []
    for line in clean.splitlines():
        stripped = line.strip()
        if not stripped:
            lines.append("")
            continue
        if language == "zh" and stripped.startswith("系统找到了相关英文 10-K 证据"):
            continue
        if "本地 10-K 片段提到" in stripped:
            stripped = stripped.replace("本地 10-K 片段提到", "")
        if "Local 10-K chunks mention" in stripped:
            stripped = stripped.replace("Local 10-K chunks mention", "")
        for pattern in INTERNAL_PATTERNS:
            stripped = re.sub(pattern, "", stripped, flags=re.IGNORECASE)
        stripped = re.sub(r"\s{2,}", " ", stripped).strip()
        stripped = re.sub(r"\s+([。，、；：,.])", r"\1", stripped)
        if stripped:
            lines.append(stripped)
    clean = "\n".join(lines)
    clean = re.sub(r"\n{3,}", "\n\n", clean).strip()
    return clean
