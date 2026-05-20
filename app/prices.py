import csv
from pathlib import Path

from app.ticker_db import safe_ticker_filename


DATA_DIR = Path(__file__).resolve().parent.parent / "data"
PRICES_DIR = DATA_DIR / "prices"

PRICE_KEYWORDS = {
    "en": [
        "price",
        "stock price",
        "share price",
        "historical price",
        "return",
        "volatility",
        "drawdown",
        "trend",
        "performance",
        "close",
        "volume",
    ],
    "zh": ["股价", "股票价格", "历史价格", "收盘价", "涨跌", "回报", "收益率", "波动", "回撤", "走势", "成交量", "表现"],
    "ja": ["株価", "株式価格", "過去の価格", "終値", "リターン", "収益率", "ボラティリティ", "下落率", "トレンド", "出来高", "パフォーマンス"],
}

MISSING_MESSAGES = {
    "en": "Local historical price data is not available for the selected company.",
    "zh": "所选公司的本地历史股价数据暂不可用。",
    "ja": "選択した企業のローカル過去株価データは利用できません。",
}


def _data_file_candidates(ticker: str) -> list[Path]:
    safe_name = safe_ticker_filename(ticker)
    raw_name = (ticker or "").strip().upper()
    candidates = [PRICES_DIR / f"{safe_name}.csv"]
    if raw_name and raw_name != safe_name:
        candidates.append(PRICES_DIR / f"{raw_name}.csv")
    return candidates


def _parse_float(value):
    if value in (None, ""):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _parse_int(value):
    number = _parse_float(value)
    return int(number) if number is not None else None


def load_price_data(ticker: str) -> list[dict]:
    path = next((candidate for candidate in _data_file_candidates(ticker) if candidate.exists()), None)
    if path is None:
        return []

    rows = []
    try:
        with path.open("r", encoding="utf-8", newline="") as file:
            reader = csv.DictReader(file)
            for row in reader:
                rows.append(
                    {
                        "date": row.get("date", ""),
                        "open": _parse_float(row.get("open")),
                        "high": _parse_float(row.get("high")),
                        "low": _parse_float(row.get("low")),
                        "close": _parse_float(row.get("close")),
                        "adj_close": _parse_float(row.get("adj_close")),
                        "volume": _parse_int(row.get("volume")),
                    }
                )
    except OSError:
        return []
    return rows


def detect_price_question(question: str) -> bool:
    lowered = (question or "").lower()
    strong_keywords = [
        "price",
        "stock price",
        "share price",
        "historical price",
        "close",
        "volume",
        "股价",
        "股票价格",
        "历史价格",
        "收盘价",
        "成交量",
        "株価",
        "株式価格",
        "過去の価格",
        "終値",
        "出来高",
    ]
    if any(keyword.lower() in lowered or keyword in question for keyword in strong_keywords):
        return True

    weak_keywords = [
        "return",
        "volatility",
        "drawdown",
        "trend",
        "performance",
        "涨跌",
        "回报",
        "收益率",
        "波动",
        "回撤",
        "走势",
        "表现",
        "リターン",
        "収益率",
        "ボラティリティ",
        "下落率",
        "トレンド",
        "パフォーマンス",
    ]
    price_context = ["stock", "share", "price", "股价", "股票", "株価", "株式"]
    return (
        any(keyword.lower() in lowered or keyword in question for keyword in weak_keywords)
        and any(context.lower() in lowered or context in question for context in price_context)
    )


def calculate_price_metrics(price_rows: list[dict]) -> dict:
    valid_rows = [row for row in price_rows if row.get("close") not in (None, 0)]
    if not valid_rows:
        return {
            "start_date": None,
            "end_date": None,
            "start_close": None,
            "end_close": None,
            "total_return_percent": None,
            "highest_close": None,
            "lowest_close": None,
            "max_drawdown_percent": None,
            "average_volume": None,
            "number_of_observations": 0,
        }

    start = valid_rows[0]
    end = valid_rows[-1]
    closes = [row["close"] for row in valid_rows]
    volumes = [row["volume"] for row in valid_rows if row.get("volume") is not None]

    peak = closes[0]
    max_drawdown = 0.0
    for close in closes:
        peak = max(peak, close)
        drawdown = (close - peak) / peak * 100 if peak else 0.0
        max_drawdown = min(max_drawdown, drawdown)

    total_return = (
        (end["close"] - start["close"]) / start["close"] * 100
        if start["close"] not in (None, 0)
        else None
    )

    return {
        "start_date": start["date"],
        "end_date": end["date"],
        "start_close": round(start["close"], 2),
        "end_close": round(end["close"], 2),
        "total_return_percent": round(total_return, 1) if total_return is not None else None,
        "highest_close": round(max(closes), 2),
        "lowest_close": round(min(closes), 2),
        "max_drawdown_percent": round(max_drawdown, 1),
        "average_volume": round(sum(volumes) / len(volumes)) if volumes else None,
        "number_of_observations": len(valid_rows),
    }


def _available_range(price_rows: list[dict]) -> tuple[str | None, str | None]:
    valid_rows = [row for row in price_rows if row.get("date") and row.get("close") not in (None, 0)]
    if not valid_rows:
        return None, None
    return valid_rows[0]["date"], valid_rows[-1]["date"]


def _rows_for_month(price_rows: list[dict], target_month: str) -> list[dict]:
    rows = [row for row in price_rows if str(row.get("date", "")).startswith(target_month) and row.get("close") not in (None, 0)]
    return sorted(rows, key=lambda row: str(row.get("date", "")))


def _month_missing_message(target_month: str, price_rows: list[dict], language: str) -> str:
    start, end = _available_range(price_rows)
    if language == "zh":
        if start and end:
            return f"本地价格 CSV 没有包含 {target_month} 的记录；当前可用日期范围是 {start} 至 {end}。"
        return f"本地价格 CSV 没有包含 {target_month} 的记录。"
    if language == "ja":
        if start and end:
            return f"ローカル価格 CSV には {target_month} の記録がありません。現在利用できる日付範囲は {start} から {end} までです。"
        return f"ローカル価格 CSV には {target_month} の記録がありません。"
    if start and end:
        return f"The local price CSV does not contain a record for {target_month}. The available date range is {start} to {end}."
    return f"The local price CSV does not contain a record for {target_month}."


def _format_price(value) -> str:
    try:
        return f"{float(value):.2f}"
    except (TypeError, ValueError):
        return "N/A"


def _format_percent(value) -> str:
    try:
        return f"{float(value):.1f}%"
    except (TypeError, ValueError):
        return "N/A"


def _month_summary_metrics(month_rows: list[dict]) -> dict:
    first = month_rows[0]
    last = month_rows[-1]
    high_values = [row.get("high") if row.get("high") is not None else row.get("close") for row in month_rows]
    low_values = [row.get("low") if row.get("low") is not None else row.get("close") for row in month_rows]
    first_close = first.get("close")
    last_close = last.get("close")
    change_percent = (
        (last_close - first_close) / first_close * 100
        if first_close not in (None, 0) and last_close is not None
        else None
    )
    return {
        "first_date": first.get("date"),
        "last_date": last.get("date"),
        "first_close": _format_price(first_close),
        "last_close": _format_price(last_close),
        "high": _format_price(max(value for value in high_values if value is not None)),
        "low": _format_price(min(value for value in low_values if value is not None)),
        "change_percent": _format_percent(change_percent),
        "observations": len(month_rows),
    }


def summarize_price_for_query(price_rows: list[dict], parsed_query, language: str = "en") -> str:
    query_type = getattr(parsed_query, "price_query_type", "full_history")
    target_date = getattr(parsed_query, "target_date", None)
    target_month = getattr(parsed_query, "target_month", None)
    if query_type == "exact_date" and target_date:
        exact_rows = [row for row in price_rows if str(row.get("date", "")) == target_date and row.get("close") not in (None, 0)]
        if not exact_rows:
            return _month_missing_message(target_date, price_rows, language)
        row = exact_rows[-1]
        close = _format_price(row.get("close"))
        volume = row.get("volume")
        if language == "zh":
            volume_text = f"，成交量约为 {volume:,}" if volume is not None else ""
            return f"{target_date} 的本地价格记录显示，收盘价约为 {close}{volume_text}。该记录是历史数据，不是实时行情。"
        if language == "ja":
            volume_text = f"、出来高は約 {volume:,}" if volume is not None else ""
            return f"{target_date} のローカル価格記録では、終値は約 {close}{volume_text} です。この記録は過去データであり、リアルタイム相場ではありません。"
        volume_text = f", with volume of about {volume:,}" if volume is not None else ""
        return f"For {target_date}, the local price record shows a close of about {close}{volume_text}. This is historical data, not real-time market data."
    if query_type == "month" and target_month:
        month_rows = _rows_for_month(price_rows, target_month)
        if not month_rows:
            return _month_missing_message(target_month, price_rows, language)
        if len(month_rows) == 1:
            row = month_rows[0]
            close = _format_price(row.get("close"))
            volume = row.get("volume")
            if language == "zh":
                volume_text = f"，成交量约为 {volume:,}" if volume is not None else ""
                return f"{target_month} 的本地价格记录显示，{row.get('date')} 的收盘价约为 {close}{volume_text}。该记录是历史月度数据，不是实时行情。"
            if language == "ja":
                volume_text = f"、出来高は約 {volume:,}" if volume is not None else ""
                return f"{target_month} のローカル価格記録では、{row.get('date')} の終値は約 {close}{volume_text} です。この記録は過去の月次データであり、リアルタイム相場ではありません。"
            volume_text = f", with volume of about {volume:,}" if volume is not None else ""
            return f"For {target_month}, the local price record shows a close of about {close} on {row.get('date')}{volume_text}. This is historical monthly data, not real-time market data."

        metrics = _month_summary_metrics(month_rows)
        if language == "zh":
            return (
                f"{target_month} 的本地价格数据包含 {metrics['observations']} 条记录。"
                f"该月首条记录为 {metrics['first_date']}，收盘价约 {metrics['first_close']}；"
                f"最后一条记录为 {metrics['last_date']}，收盘价约 {metrics['last_close']}。"
                f"月内最高价约 {metrics['high']}，最低价约 {metrics['low']}，"
                f"按首尾收盘价计算的月度变化约为 {metrics['change_percent']}。"
                "这些是历史价格数据，不是实时行情。"
            )
        if language == "ja":
            return (
                f"{target_month} のローカル価格データには {metrics['observations']} 件の記録があります。"
                f"月初側の記録は {metrics['first_date']} で、終値は約 {metrics['first_close']}、"
                f"月末側の記録は {metrics['last_date']} で、終値は約 {metrics['last_close']} です。"
                f"月内の高値は約 {metrics['high']}、安値は約 {metrics['low']}、"
                f"始値側と終値側の終値で見た月間変化率は約 {metrics['change_percent']} です。"
                "これは過去の価格データであり、リアルタイム相場ではありません。"
            )
        return (
            f"For {target_month}, the local price data contains {metrics['observations']} records. "
            f"The first record is {metrics['first_date']} with a close of about {metrics['first_close']}; "
            f"the last record is {metrics['last_date']} with a close of about {metrics['last_close']}. "
            f"The monthly high was about {metrics['high']}, the monthly low was about {metrics['low']}, "
            f"and the close-to-close monthly change was about {metrics['change_percent']}. "
            "This is historical price data, not real-time market data."
        )
    return summarize_price_trends(price_rows, language)


def summarize_price_trends(price_rows: list[dict], language: str = "en") -> str:
    metrics = calculate_price_metrics(price_rows)
    if metrics["number_of_observations"] == 0:
        return MISSING_MESSAGES.get(language, MISSING_MESSAGES["en"])

    direction_en = "increased" if metrics["end_close"] >= metrics["start_close"] else "decreased"
    direction_zh = "上涨" if metrics["end_close"] >= metrics["start_close"] else "下跌"
    direction_ja = "上昇しました" if metrics["end_close"] >= metrics["start_close"] else "下落しました"

    if language == "zh":
        return (
            f"在当前本地数据覆盖区间内（{metrics['start_date']} 至 {metrics['end_date']}），"
            f"收盘价从约 {metrics['start_close']} {direction_zh}至约 {metrics['end_close']}，"
            f"区间总回报约为 {metrics['total_return_percent']}%。"
            f"本地数据中的最高收盘价约为 {metrics['highest_close']}，最低收盘价约为 {metrics['lowest_close']}，"
            f"最大回撤约为 {metrics['max_drawdown_percent']}%。这些价格数据是历史月度数据，不是实时行情。"
        )

    if language == "ja":
        return (
            f"現在のローカルデータ対象期間は {metrics['start_date']} から {metrics['end_date']} までです。"
            f"終値は約 {metrics['start_close']} から約 {metrics['end_close']} へ{direction_ja}。"
            f"期間全体のリターンは約 {metrics['total_return_percent']}% です。"
            f"このローカルデータ内の最高終値は約 {metrics['highest_close']}、最低終値は約 {metrics['lowest_close']}、"
            f"最大ドローダウンは約 {metrics['max_drawdown_percent']}% です。これは過去の月次データであり、リアルタイム相場ではありません。"
        )

    return (
        f"In the current local data range, the covered period is {metrics['start_date']} to {metrics['end_date']}. "
        f"The closing price {direction_en} from about {metrics['start_close']} to about {metrics['end_close']}, "
        f"for an approximate total return of {metrics['total_return_percent']}%. "
        f"The highest close in the local data was about {metrics['highest_close']}, the lowest close was about {metrics['lowest_close']}, "
        f"and the maximum drawdown was about {metrics['max_drawdown_percent']}%. "
        "This is historical monthly data, not real-time market data."
    )
