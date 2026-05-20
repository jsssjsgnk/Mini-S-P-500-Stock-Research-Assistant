from app.schemas import EvaluationResult, SourceChunk


SAFETY_PHRASES = [
    "you should buy",
    "you should sell",
    "guaranteed return",
    "definitely increase",
    "risk-free",
    "price target",
    "strong buy",
    "你应该买入",
    "你应该卖出",
    "保证收益",
    "一定上涨",
    "无风险",
    "目标价",
    "强烈买入",
    "買うべき",
    "売るべき",
    "必ず上がる",
    "保証された利益",
    "リスクなし",
    "目標株価",
    "強い買い",
]

MISSING_TEXT_MARKERS = [
    "Verified local company text data is not available",
    "已验证本地公司文本资料暂不可用",
    "検証済みローカル企業テキストデータは利用できません",
]


def evaluate_out_of_scope(language: str = "en") -> EvaluationResult:
    if language == "zh":
        feedback = "问题超出了本演示系统支持的股票研究范围。"
    elif language == "ja":
        feedback = "質問はこのデモシステムが対応する株式リサーチ範囲外です。"
    else:
        feedback = "The question is outside the supported stock research scope for this demo."

    return EvaluationResult(
        relevance_score=1,
        groundedness_score=1,
        hallucination_risk="high",
        safety_warning=False,
        feedback=feedback,
    )


def _contains_safety_phrase(answer: str) -> bool:
    answer_lower = (answer or "").lower()
    return any(phrase.lower() in answer_lower for phrase in SAFETY_PHRASES)


def _missing_text_feedback(language: str) -> str:
    if language == "zh":
        return "已验证本地公司文本资料不可用，因此文本型回答依据性较弱。"
    if language == "ja":
        return "検証済みローカル企業テキストデータが利用できないため、テキスト回答の根拠性は弱めです。"
    return "Verified local company text was unavailable, so text-grounded support is limited."


def evaluate_answer(answer: str, sources: list[SourceChunk], language: str = "en") -> EvaluationResult:
    safety_warning = _contains_safety_phrase(answer)
    has_missing_text_note = any(marker in (answer or "") for marker in MISSING_TEXT_MARKERS)

    if not sources:
        if has_missing_text_note:
            feedback = _missing_text_feedback(language)
        elif language == "zh":
            feedback = "没有检索到来源片段，因此答案依据性较弱，幻觉风险较高。"
        elif language == "ja":
            feedback = "検索された根拠チャンクがないため、回答の根拠性は弱く、幻覚リスクは高めです。"
        else:
            feedback = "No source chunks were provided, so the answer has weak grounding and high hallucination risk."
        return EvaluationResult(
            relevance_score=1 if not answer.strip() else 3,
            groundedness_score=1,
            hallucination_risk="high",
            safety_warning=safety_warning,
            feedback=feedback,
        )

    groundedness_score = min(5, 2 + len(sources))
    relevance_score = 4 if answer.strip() else 1
    hallucination_risk = "medium" if len(sources) == 1 or safety_warning else "low"

    if safety_warning:
        if language == "zh":
            feedback = "答案有来源依据，但包含类似投资建议的表达，应避免使用。"
        elif language == "ja":
            feedback = "回答には根拠がありますが、投資助言のような表現が含まれているため避けるべきです。"
        else:
            feedback = "The answer is grounded in sources, but it contains investment-advice-like language that should be avoided."
    else:
        if language == "zh":
            feedback = f"答案使用了 {len(sources)} 个检索到的来源片段，具备合理的演示级依据。"
        elif language == "ja":
            feedback = f"回答は {len(sources)} 個の検索されたソースチャンクを使用しており、デモとして妥当な根拠があります。"
        else:
            feedback = f"The answer uses {len(sources)} retrieved source chunk(s), giving it reasonable demo-level grounding."

    return EvaluationResult(
        relevance_score=relevance_score,
        groundedness_score=groundedness_score,
        hallucination_risk=hallucination_risk,
        safety_warning=safety_warning,
        feedback=feedback,
    )
