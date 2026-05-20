import json

from app import ticker_db
from app.ticker_db import (
    clear_ticker_cache,
    get_ticker_record,
    is_supported_ticker,
    load_tickers,
    resolve_ticker,
    safe_ticker_filename,
    search_tickers,
)


def test_load_tickers_reads_sp500_file():
    tickers = load_tickers()
    assert isinstance(tickers, list)
    assert len(tickers) == 503
    assert any(item["ticker"] == "NVDA" for item in tickers)


def test_load_tickers_falls_back_to_demo_file(tmp_path, monkeypatch):
    sp500_missing = tmp_path / "missing_sp500.json"
    fallback = tmp_path / "tickers.json"
    fallback.write_text(json.dumps([{"ticker": "TEST", "company": "Test Company"}]), encoding="utf-8")

    monkeypatch.setattr(ticker_db, "SP500_TICKERS_PATH", sp500_missing)
    monkeypatch.setattr(ticker_db, "TICKERS_PATH", fallback)
    clear_ticker_cache()
    try:
        assert load_tickers() == [{"ticker": "TEST", "company": "Test Company"}]
    finally:
        clear_ticker_cache()


def test_supported_ticker_returns_true():
    assert is_supported_ticker("NVDA") is True


def test_lowercase_ticker_works():
    assert is_supported_ticker("aapl") is True


def test_unsupported_ticker_returns_false():
    assert is_supported_ticker("UNKNOWN") is False


def test_get_ticker_record_uses_exact_symbol():
    assert get_ticker_record("NVDA")["ticker"] == "NVDA"
    assert get_ticker_record("nvda")["ticker"] == "NVDA"


def test_resolve_ticker_by_symbol_and_aliases():
    assert resolve_ticker("NVDA")["ticker"] == "NVDA"
    assert resolve_ticker("nvda")["ticker"] == "NVDA"
    assert resolve_ticker("NVIDIA")["ticker"] == "NVDA"
    assert resolve_ticker("英伟达")["ticker"] == "NVDA"
    assert resolve_ticker("Apple")["ticker"] == "AAPL"
    assert resolve_ticker("苹果")["ticker"] == "AAPL"
    assert resolve_ticker("google")["ticker"] == "GOOGL"
    assert search_tickers("google")[0]["ticker"] in {"GOOG", "GOOGL"}
    assert resolve_ticker("谷歌")["ticker"] == "GOOGL"
    assert resolve_ticker("unknown company") is None


def test_search_tickers():
    assert any(item["ticker"] == "NVDA" for item in search_tickers("n"))
    assert any(item["ticker"] == "MSFT" for item in search_tickers("micro"))
    assert search_tickers("微软")[0]["ticker"] == "MSFT"
    assert any(item["ticker"] == "NVDA" for item in search_tickers("semiconductor"))
    assert isinstance(search_tickers("", limit=10), list)


def test_safe_ticker_filename_supports_share_classes():
    assert safe_ticker_filename("BRK.B") == "BRK-B"
    assert safe_ticker_filename("BF.B") == "BF-B"
    assert safe_ticker_filename("brk.b") == "BRK-B"
    assert safe_ticker_filename("ABC/DEF") == "ABC-DEF"
