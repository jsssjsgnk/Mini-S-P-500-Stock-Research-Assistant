from app.financials import (
    calculate_trends,
    detect_financial_question,
    format_number,
    load_financials,
    summarize_financial_trends,
)


def test_load_financials_returns_years():
    data = load_financials("nvda")
    assert data is not None
    assert data["ticker"] == "NVDA"
    assert len(data["years"]) >= 5
    assert "data_sources" in data


def test_load_financials_handles_dot_ticker_file():
    data = load_financials("BRK.B")
    assert data is not None
    assert data["ticker"] == "BRK.B"


def test_load_financials_handles_missing_file():
    assert load_financials("MISSING") is None


def test_format_number_handles_raw_usd():
    assert format_number(1_300_000_000, "USD", "raw_usd") == "$1.3B"
    assert format_number(1_300_000_000_000, "USD", "raw_usd") == "$1.30T"


def test_calculate_trends_handles_valid_data():
    data = load_financials("NVDA")
    trends = calculate_trends(data)
    assert trends["revenue_growth"] != "N/A"
    assert trends["latest_revenue"].startswith("$")


def test_calculate_trends_handles_null_values():
    trends = calculate_trends({"years": [{"fiscal_year": 2024, "revenue": None, "net_income": None}]})
    assert trends["revenue_growth"] == "N/A"


def test_detect_financial_question_english():
    assert detect_financial_question("How did revenue and profit grow?") is True


def test_detect_financial_question_chinese():
    assert detect_financial_question("公司的营收和净利润趋势如何？") is True


def test_detect_financial_question_japanese():
    assert detect_financial_question("売上と純利益の成長はどうですか？") is True


def test_summarize_financial_trends_is_natural_text():
    data = load_financials("NVDA")
    summary = summarize_financial_trends(data, "en")
    assert "local historical financial statement data" in summary
    assert "{" not in summary
    assert "}" not in summary


def test_summarize_financial_trends_missing_data_message():
    assert "not available" in summarize_financial_trends(None, "en")
    assert "暂不可用" in summarize_financial_trends(None, "zh")
    assert "利用できません" in summarize_financial_trends(None, "ja")
