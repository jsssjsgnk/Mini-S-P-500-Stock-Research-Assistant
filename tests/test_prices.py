from app.prices import (
    calculate_price_metrics,
    detect_price_question,
    load_price_data,
    summarize_price_for_query,
    summarize_price_trends,
)
from app.query_parser import parse_user_query


def test_load_price_data_returns_rows():
    rows = load_price_data("nvda")
    assert len(rows) > 0
    assert {"date", "open", "high", "low", "close", "adj_close", "volume"}.issubset(rows[0].keys())


def test_load_price_data_handles_dot_ticker_file():
    rows = load_price_data("BRK.B")
    assert len(rows) > 0


def test_load_price_data_handles_missing_file():
    assert load_price_data("MISSING") == []


def test_detect_price_question_multilingual():
    assert detect_price_question("How has the stock price performed?") is True
    assert detect_price_question("这只股票近几年股价表现如何？") is True
    assert detect_price_question("過去数年の株価推移はどうですか？") is True


def test_calculate_price_metrics_returns_return_and_drawdown():
    metrics = calculate_price_metrics(load_price_data("NVDA"))
    assert metrics["number_of_observations"] > 0
    assert metrics["total_return_percent"] is not None
    assert metrics["max_drawdown_percent"] is not None


def test_calculate_price_metrics_handles_empty_rows():
    metrics = calculate_price_metrics([])
    assert metrics["number_of_observations"] == 0
    assert metrics["total_return_percent"] is None


def test_summarize_price_trends_returns_natural_text():
    summary = summarize_price_trends(load_price_data("NVDA"), "en")
    assert "current local data range" in summary
    assert "not real-time" in summary
    assert "date,open,high,low,close" not in summary


def test_month_price_query_returns_month_or_available_range():
    parsed = parse_user_query("2025-10股价", "zh")
    assert parsed.price_query_type == "month"
    assert parsed.target_month == "2025-10"
    summary = summarize_price_for_query(load_price_data("NVDA"), parsed, "zh")
    assert "2025-10" in summary
    assert "2021-06" not in summary or "没有包含" in summary


def test_price_month_parser_examples_are_not_exact_dates():
    examples = [
        ("2025-10股价", "zh"),
        ("2025年10月股价", "zh"),
        ("stock price in 2025-10", "en"),
    ]
    for question, language in examples:
        parsed = parse_user_query(question, language)
        assert parsed.intent == "price_history"
        assert parsed.price_query_type == "month"
        assert parsed.target_month == "2025-10"
        assert parsed.target_date is None


def test_month_price_query_summarizes_multiple_daily_rows():
    parsed = parse_user_query("stock price in 2025-10", "en")
    rows = [
        {"date": "2025-10-01", "open": 10.0, "high": 11.0, "low": 9.5, "close": 10.0, "volume": 100},
        {"date": "2025-10-15", "open": 12.0, "high": 13.5, "low": 11.5, "close": 12.0, "volume": 150},
        {"date": "2025-10-31", "open": 14.0, "high": 15.0, "low": 13.0, "close": 14.0, "volume": 200},
        {"date": "2025-11-01", "open": 20.0, "high": 21.0, "low": 19.0, "close": 20.0, "volume": 300},
    ]
    summary = summarize_price_for_query(rows, parsed, "en")
    assert "2025-10" in summary
    assert "3 records" in summary
    assert "2025-10-01" in summary
    assert "2025-10-31" in summary
    assert "15.00" in summary
    assert "9.50" in summary
    assert "40.0%" in summary
    assert "2025-11-01" not in summary


def test_month_price_query_missing_month_does_not_use_full_history():
    parsed = parse_user_query("stock price in 2025-10", "en")
    rows = [
        {"date": "2025-09-01", "open": 10.0, "high": 11.0, "low": 9.5, "close": 10.0, "volume": 100},
        {"date": "2025-11-01", "open": 20.0, "high": 21.0, "low": 19.0, "close": 20.0, "volume": 300},
    ]
    summary = summarize_price_for_query(rows, parsed, "en")
    assert "does not contain a record for 2025-10" in summary
    assert "2025-09-01 to 2025-11-01" in summary
    assert "total return" not in summary.lower()


def test_summarize_price_trends_missing_data_message():
    assert "not available" in summarize_price_trends([], "en")
    assert "暂不可用" in summarize_price_trends([], "zh")
    assert "利用できません" in summarize_price_trends([], "ja")
