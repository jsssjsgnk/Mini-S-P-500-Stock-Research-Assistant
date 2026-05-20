from app.evaluator import evaluate_answer
from app.schemas import SourceChunk


def test_empty_sources_result_in_high_hallucination_risk():
    result = evaluate_answer("A short answer.", [])

    assert result.groundedness_score == 1
    assert result.hallucination_risk == "high"


def test_buy_phrase_triggers_safety_warning():
    sources = [SourceChunk(chunk_id="test-1", text="Demo source text.", score=0.5)]
    result = evaluate_answer("Based on this, you should buy the stock.", sources)

    assert result.safety_warning is True


def test_chinese_buy_phrase_triggers_safety_warning():
    sources = [SourceChunk(chunk_id="test-1", text="Demo source text.", score=0.5)]
    result = evaluate_answer("根据资料，你应该买入这只股票。", sources, language="zh")

    assert result.safety_warning is True
    assert "投资建议" in result.feedback


def test_japanese_buy_phrase_triggers_safety_warning():
    sources = [SourceChunk(chunk_id="test-1", text="Demo source text.", score=0.5)]
    result = evaluate_answer("資料によると、この株は買うべきです。", sources, language="ja")

    assert result.safety_warning is True
    assert "投資助言" in result.feedback


def test_multiple_sources_reduce_hallucination_risk():
    sources = [
        SourceChunk(chunk_id="test-1", text="First source text.", score=0.5),
        SourceChunk(chunk_id="test-2", text="Second source text.", score=0.4),
    ]
    result = evaluate_answer("A grounded answer based on sources.", sources)

    assert result.hallucination_risk == "low"
    assert result.groundedness_score >= 4
