import json
import re
import unicodedata
from pathlib import Path


DATA_DIR = Path(__file__).resolve().parent.parent / "data"
SP500_TICKERS_PATH = DATA_DIR / "tickers_sp500.json"
TICKERS_PATH = DATA_DIR / "tickers.json"

_TICKER_CACHE: list[dict] | None = None


def safe_ticker_filename(ticker: str) -> str:
    """Convert ticker symbols such as BRK.B into local-file-safe names."""
    return (ticker or "").strip().upper().replace(".", "-").replace("/", "-")


def normalize_text(text: str | None) -> str:
    normalized = unicodedata.normalize("NFKC", text or "")
    normalized = normalized.strip().lower()
    return re.sub(r"\s+", " ", normalized)


def _read_ticker_file(path: Path) -> list[dict]:
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    return data if isinstance(data, list) else []


def _merge_legacy_aliases(records: list[dict]) -> list[dict]:
    """Bring old demo aliases into the S&P 500 list without hardcoding them."""
    if not records or not TICKERS_PATH.exists() or SP500_TICKERS_PATH == TICKERS_PATH:
        return records

    legacy_records = _read_ticker_file(TICKERS_PATH)
    legacy_by_ticker = {
        normalize_text(record.get("ticker")): record
        for record in legacy_records
        if record.get("ticker")
    }

    merged = []
    for record in records:
        copy = dict(record)
        legacy = legacy_by_ticker.get(normalize_text(record.get("ticker")))
        if legacy:
            aliases = list(copy.get("aliases") or [])
            for alias in legacy.get("aliases") or []:
                if alias not in aliases:
                    aliases.append(alias)
            copy["aliases"] = aliases
        merged.append(copy)
    return merged


def clear_ticker_cache() -> None:
    global _TICKER_CACHE
    _TICKER_CACHE = None


def load_tickers() -> list[dict]:
    global _TICKER_CACHE
    if _TICKER_CACHE is not None:
        return _TICKER_CACHE

    records = _read_ticker_file(SP500_TICKERS_PATH)
    using_sp500 = bool(records)
    if not records:
        records = _read_ticker_file(TICKERS_PATH)

    _TICKER_CACHE = _merge_legacy_aliases(records) if using_sp500 else records
    return _TICKER_CACHE


def _public_record(record: dict) -> dict:
    return {
        "ticker": str(record.get("ticker", "")),
        "company": str(record.get("company", "")),
        "short_name": record.get("short_name"),
        "sector": record.get("sector"),
        "industry": record.get("industry"),
    }


def _aliases(record: dict) -> list[str]:
    aliases = record.get("aliases") or []
    if not isinstance(aliases, list):
        aliases = []
    return [str(alias) for alias in aliases if alias is not None]


def _record_text(record: dict | None, key: str) -> str:
    if not record:
        return ""
    value = record.get(key)
    return "" if value is None else str(value)


def list_supported_tickers() -> list[dict]:
    return [_public_record(record) for record in load_tickers()]


def get_ticker_record(ticker: str) -> dict | None:
    normalized = normalize_text(ticker)
    if not normalized:
        return None
    for record in load_tickers():
        if normalize_text(_record_text(record, "ticker")) == normalized:
            return record
    return None


def is_supported_ticker(ticker: str) -> bool:
    return get_ticker_record(ticker) is not None


def get_company_name(ticker: str) -> str | None:
    record = get_ticker_record(ticker)
    return _record_text(record, "company") if record else None


def _rank_record(record: dict, query: str, include_sector: bool = True) -> int | None:
    normalized_query = normalize_text(query)
    if not normalized_query:
        return None

    ticker = normalize_text(_record_text(record, "ticker"))
    company = normalize_text(_record_text(record, "company"))
    short_name = normalize_text(_record_text(record, "short_name"))
    aliases = [normalize_text(alias) for alias in _aliases(record)]
    sector = normalize_text(_record_text(record, "sector"))
    industry = normalize_text(_record_text(record, "industry"))

    if ticker == normalized_query:
        return 1
    if ticker.startswith(normalized_query):
        return 2
    if normalized_query in aliases:
        return 3
    if short_name == normalized_query:
        return 4
    if company == normalized_query:
        return 4
    if short_name.startswith(normalized_query):
        return 5
    if normalized_query in company:
        return 6
    if any(normalized_query in alias for alias in aliases):
        return 7
    if include_sector and (normalized_query in sector or normalized_query in industry):
        return 8
    return None


def resolve_ticker(query: str) -> dict | None:
    normalized_query = normalize_text(query)
    if not normalized_query:
        return None

    records = load_tickers()

    for record in records:
        if normalize_text(_record_text(record, "ticker")) == normalized_query:
            return record

    exact_checks = [
        lambda record: normalized_query in [normalize_text(alias) for alias in _aliases(record)],
        lambda record: normalize_text(_record_text(record, "short_name")) == normalized_query,
        lambda record: normalize_text(_record_text(record, "company")) == normalized_query,
    ]
    for check in exact_checks:
        matches = [record for record in records if check(record)]
        if len(matches) == 1:
            return matches[0]
        if len(matches) > 1:
            return None

    ranked_matches = []
    for index, record in enumerate(records):
        rank = _rank_record(record, normalized_query, include_sector=False)
        if rank is not None:
            ranked_matches.append((rank, index, record))

    if not ranked_matches:
        sector_matches = [
            record
            for record in records
            if _rank_record(record, normalized_query, include_sector=True) == 8
        ]
        return sector_matches[0] if len(sector_matches) == 1 else None

    ranked_matches.sort(key=lambda item: (item[0], item[1]))
    best_rank = ranked_matches[0][0]
    best_rank_matches = [item for item in ranked_matches if item[0] == best_rank]
    return best_rank_matches[0][2] if len(best_rank_matches) == 1 else None


def search_tickers(query: str, limit: int = 20) -> list[dict]:
    records = load_tickers()
    normalized_query = normalize_text(query)
    safe_limit = max(0, min(int(limit or 20), 100))

    if not normalized_query:
        return [_public_record(record) for record in records[:safe_limit]]

    matches = []
    for index, record in enumerate(records):
        rank = _rank_record(record, normalized_query, include_sector=True)
        if rank is not None:
            matches.append((rank, index, record))

    matches.sort(key=lambda item: (item[0], item[1], _record_text(item[2], "ticker")))
    return [_public_record(record) for _, _, record in matches[:safe_limit]]
