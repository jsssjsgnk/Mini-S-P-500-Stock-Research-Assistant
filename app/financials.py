import json
from pathlib import Path

from app.query_parser import extract_financial_fields, extract_target_year
from app.ticker_db import safe_ticker_filename


DATA_DIR = Path(__file__).resolve().parent.parent / "data"
FINANCIALS_DIR = DATA_DIR / "financials"

FINANCIAL_KEYWORDS = {
    "en": [
        "revenue",
        "sales",
        "profit",
        "income",
        "margin",
        "cash flow",
        "cashflow",
        "assets",
        "liabilities",
        "financial",
        "growth",
        "balance sheet",
        "income statement",
        "earnings",
    ],
    "zh": [
        "营收",
        "收入",
        "销售额",
        "利润",
        "净利润",
        "营业利润",
        "毛利",
        "毛利润",
        "现金流",
        "自由现金流",
        "研发费用",
        "资产",
        "负债",
        "财务",
        "增长",
        "资产负债表",
        "利润表",
        "业绩",
    ],
    "ja": ["売上", "収益", "利益", "純利益", "粗利益", "キャッシュフロー", "資産", "負債", "財務", "成長", "貸借対照表", "損益計算書", "業績"],
}

MISSING_MESSAGES = {
    "en": "Local financial statement data is not available for the selected company.",
    "zh": "所选公司的本地财务报表数据暂不可用。",
    "ja": "選択した企業のローカル財務諸表データは利用できません。",
}

FIELD_LABELS = {
    "revenue": {"en": "Revenue", "zh": "收入", "ja": "売上高"},
    "gross_profit": {"en": "Gross profit", "zh": "毛利", "ja": "粗利益"},
    "operating_income": {"en": "Operating income", "zh": "营业利润", "ja": "営業利益"},
    "net_income": {"en": "Net income", "zh": "净利润", "ja": "純利益"},
    "total_assets": {"en": "Total assets", "zh": "总资产", "ja": "総資産"},
    "total_liabilities": {"en": "Total liabilities", "zh": "总负债", "ja": "総負債"},
    "operating_cash_flow": {"en": "Operating cash flow", "zh": "经营现金流", "ja": "営業キャッシュフロー"},
    "capital_expenditure": {"en": "Capital expenditure", "zh": "资本开支", "ja": "設備投資"},
    "free_cash_flow": {"en": "Free cash flow", "zh": "自由现金流", "ja": "フリーキャッシュフロー"},
    "r_and_d_expense": {"en": "R&D expense", "zh": "研发费用", "ja": "研究開発費"},
}

DEFAULT_FIELDS = [
    "revenue",
    "gross_profit",
    "operating_income",
    "net_income",
    "total_assets",
    "total_liabilities",
    "operating_cash_flow",
    "capital_expenditure",
    "free_cash_flow",
    "r_and_d_expense",
]


def _data_file_candidates(ticker: str) -> list[Path]:
    safe_name = safe_ticker_filename(ticker)
    raw_name = (ticker or "").strip().upper()
    candidates = [FINANCIALS_DIR / f"{safe_name}.json"]
    if raw_name and raw_name != safe_name:
        candidates.append(FINANCIALS_DIR / f"{raw_name}.json")
    return candidates


def load_financials(ticker: str) -> dict | None:
    for path in _data_file_candidates(ticker):
        if not path.exists():
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return None
        return data if isinstance(data, dict) else None
    return None


def _as_float(value) -> float | None:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _years(financials: dict | None) -> list[dict]:
    raw_years = (financials or {}).get("years", [])
    if not isinstance(raw_years, list):
        return []
    return sorted([year for year in raw_years if isinstance(year, dict)], key=lambda item: item.get("fiscal_year") or 0)


def format_number(value, currency: str = "USD", unit: str = "raw_usd") -> str:
    number = _as_float(value)
    if number is None:
        return "N/A"

    display_number = number * 1_000_000 if unit == "millions" else number
    prefix = "$" if currency == "USD" else f"{currency} "
    abs_number = abs(display_number)
    if abs_number >= 1_000_000_000_000:
        return f"{prefix}{display_number / 1_000_000_000_000:.2f}T"
    if abs_number >= 1_000_000_000:
        return f"{prefix}{display_number / 1_000_000_000:.1f}B"
    if abs_number >= 1_000_000:
        return f"{prefix}{display_number / 1_000_000:.1f}M"
    return f"{prefix}{display_number:,.0f}"


def _growth_rate(start_value, end_value) -> str:
    start = _as_float(start_value)
    end = _as_float(end_value)
    if start in (None, 0) or end is None:
        return "N/A"
    growth = ((end - start) / abs(start)) * 100
    return f"{growth:.1f}%"


def _first_and_last_valid(years: list[dict], field: str) -> tuple[dict | None, dict | None]:
    valid = [year for year in years if _as_float(year.get(field)) not in (None, 0)]
    if not valid:
        return None, None
    return valid[0], valid[-1]


def calculate_trends(financials: dict | None) -> dict:
    years = _years(financials)
    if not years:
        return {}

    latest = years[-1]
    revenue_start, revenue_end = _first_and_last_valid(years, "revenue")
    income_start, income_end = _first_and_last_valid(years, "net_income")

    margins = []
    for year in years:
        revenue = _as_float(year.get("revenue"))
        net_income = _as_float(year.get("net_income"))
        if revenue not in (None, 0) and net_income is not None:
            margins.append(net_income / revenue)
    average_net_margin = sum(margins) / len(margins) if margins else None

    latest_assets = _as_float(latest.get("total_assets"))
    latest_liabilities = _as_float(latest.get("total_liabilities"))
    debt_to_assets = latest_liabilities / latest_assets if latest_assets not in (None, 0) and latest_liabilities is not None else None

    currency = (financials or {}).get("currency", "USD")
    unit = (financials or {}).get("unit", "raw_usd")

    return {
        "earliest_year": years[0].get("fiscal_year"),
        "latest_year": latest.get("fiscal_year"),
        "latest_revenue": format_number(latest.get("revenue"), currency, unit),
        "latest_gross_profit": format_number(latest.get("gross_profit"), currency, unit),
        "latest_operating_income": format_number(latest.get("operating_income"), currency, unit),
        "latest_net_income": format_number(latest.get("net_income"), currency, unit),
        "latest_operating_cash_flow": format_number(latest.get("operating_cash_flow"), currency, unit),
        "latest_free_cash_flow": format_number(latest.get("free_cash_flow"), currency, unit),
        "latest_total_assets": format_number(latest_assets, currency, unit),
        "latest_total_liabilities": format_number(latest_liabilities, currency, unit),
        "revenue_growth": _growth_rate(revenue_start.get("revenue") if revenue_start else None, revenue_end.get("revenue") if revenue_end else None),
        "net_income_growth": _growth_rate(income_start.get("net_income") if income_start else None, income_end.get("net_income") if income_end else None),
        "average_net_margin": f"{average_net_margin * 100:.1f}%" if average_net_margin is not None else "N/A",
        "latest_debt_to_assets": f"{debt_to_assets * 100:.1f}%" if debt_to_assets is not None else "N/A",
    }


def detect_financial_question(question: str) -> bool:
    lowered = (question or "").lower()
    return any(keyword.lower() in lowered or keyword in question for keywords in FINANCIAL_KEYWORDS.values() for keyword in keywords)


def _has_useful_trend(trends: dict) -> bool:
    useful_keys = ["latest_revenue", "latest_net_income", "latest_operating_cash_flow", "latest_total_assets", "revenue_growth", "net_income_growth"]
    return bool(trends) and any(trends.get(key) not in (None, "N/A") for key in useful_keys)


def _field_label(field: str, language: str) -> str:
    return FIELD_LABELS.get(field, {}).get(language, field)


def _available_years_message(financials: dict | None, target_year: int, language: str) -> str:
    available = [str(year.get("fiscal_year")) for year in _years(financials) if year.get("fiscal_year")]
    available_text = ", ".join(available) if available else "N/A"
    if language == "zh":
        return f"本地财务数据中没有 {target_year} 财年的记录。当前可用年份包括：{available_text}。"
    if language == "ja":
        return f"ローカル財務データには {target_year} 年度の記録がありません。利用可能な年度は {available_text} です。"
    return f"Local financial data does not include fiscal year {target_year}. Available years: {available_text}."


def _format_field_lines(year_data: dict, fields: list[str], currency: str, unit: str, language: str) -> list[str]:
    return [f"{_field_label(field, language)}: {format_number(year_data.get(field), currency, unit)}" for field in fields]


def summarize_financial_year(financials: dict | None, target_year: int | None, language: str = "en") -> str:
    if not financials or target_year is None:
        return MISSING_MESSAGES.get(language, MISSING_MESSAGES["en"])

    year_data = next((year for year in _years(financials) if year.get("fiscal_year") == target_year), None)
    if not year_data:
        return _available_years_message(financials, target_year, language)

    company = financials.get("company") or financials.get("ticker") or "The company"
    currency = financials.get("currency", "USD")
    unit = financials.get("unit", "raw_usd")
    lines = _format_field_lines(year_data, DEFAULT_FIELDS, currency, unit, language)

    if language == "zh":
        return f"根据本地年度财务数据，{company} 在 {target_year} 财年的主要财务数据如下：\n" + "\n".join(f"- {line}" for line in lines)
    if language == "ja":
        return f"ローカル年度財務データによると、{company} の {target_year} 年度の主な財務データは次の通りです。\n" + "\n".join(f"- {line}" for line in lines)
    return f"Based on local annual financial data, {company}'s main fiscal {target_year} figures are:\n" + "\n".join(f"- {line}" for line in lines)


def summarize_financial_fields(financials: dict | None, target_year: int | None, fields: list[str] | None, language: str = "en") -> str:
    if not financials:
        return MISSING_MESSAGES.get(language, MISSING_MESSAGES["en"])
    if target_year is None:
        return summarize_financial_trends(financials, language)

    year_data = next((year for year in _years(financials) if year.get("fiscal_year") == target_year), None)
    if not year_data:
        return _available_years_message(financials, target_year, language)

    selected_fields = fields or DEFAULT_FIELDS
    company = financials.get("company") or financials.get("ticker") or "The company"
    currency = financials.get("currency", "USD")
    unit = financials.get("unit", "raw_usd")
    lines = _format_field_lines(year_data, selected_fields, currency, unit, language)

    if language == "zh":
        return f"根据本地年度财务数据，{company} 在 {target_year} 财年的相关财务字段如下：\n" + "\n".join(f"- {line}" for line in lines)
    if language == "ja":
        return f"ローカル年度財務データによると、{company} の {target_year} 年度の関連財務項目は次の通りです。\n" + "\n".join(f"- {line}" for line in lines)
    return f"Based on local annual financial data, {company}'s fiscal {target_year} requested fields are:\n" + "\n".join(f"- {line}" for line in lines)


def summarize_financial_trends(financials: dict | None, language: str = "en", fields: list[str] | None = None) -> str:
    trends = calculate_trends(financials)
    if not _has_useful_trend(trends):
        return MISSING_MESSAGES.get(language, MISSING_MESSAGES["en"])

    company = financials.get("company") or financials.get("ticker") or "The company"
    start = trends.get("earliest_year") or "the earliest local year"
    end = trends.get("latest_year") or "the latest local year"

    if language == "zh":
        return (
            f"根据本地历史财务报表数据，{company} 从 {start} 到 {end} 的收入增长为 {trends['revenue_growth']}，"
            f"净利润增长为 {trends['net_income_growth']}。最近年度收入约为 {trends['latest_revenue']}，"
            f"毛利约为 {trends['latest_gross_profit']}，营业利润约为 {trends['latest_operating_income']}，"
            f"净利润约为 {trends['latest_net_income']}，经营现金流约为 {trends['latest_operating_cash_flow']}，"
            f"自由现金流约为 {trends['latest_free_cash_flow']}。最近年度资产规模约为 {trends['latest_total_assets']}，"
            f"负债约为 {trends['latest_total_liabilities']}，负债占资产比例约为 {trends['latest_debt_to_assets']}。"
            "这些数据来自本地历史财务数据，不是实时数据。"
        )

    if language == "ja":
        return (
            f"ローカルの過去財務諸表データによると、{company} の {start} 年から {end} 年までの売上成長率は {trends['revenue_growth']}、"
            f"純利益成長率は {trends['net_income_growth']} です。直近年度の売上は約 {trends['latest_revenue']}、"
            f"粗利益は約 {trends['latest_gross_profit']}、営業利益は約 {trends['latest_operating_income']}、"
            f"純利益は約 {trends['latest_net_income']}、営業キャッシュフローは約 {trends['latest_operating_cash_flow']}、"
            f"フリーキャッシュフローは約 {trends['latest_free_cash_flow']} です。直近年度の総資産は約 {trends['latest_total_assets']}、"
            f"負債は約 {trends['latest_total_liabilities']}、負債の資産比率は約 {trends['latest_debt_to_assets']} です。"
            "これはローカルの過去財務データであり、リアルタイムデータではありません。"
        )

    return (
        f"Based on local historical financial statement data, {company}'s revenue growth from {start} to {end} was {trends['revenue_growth']}, "
        f"while net income growth was {trends['net_income_growth']}. Latest-year revenue was about {trends['latest_revenue']}, "
        f"gross profit was about {trends['latest_gross_profit']}, operating income was about {trends['latest_operating_income']}, "
        f"net income was about {trends['latest_net_income']}, operating cash flow was about {trends['latest_operating_cash_flow']}, "
        f"and free cash flow was about {trends['latest_free_cash_flow']}. The latest balance sheet scale was about "
        f"{trends['latest_total_assets']} in assets and {trends['latest_total_liabilities']} in liabilities, with liabilities equal to about "
        f"{trends['latest_debt_to_assets']} of assets. These figures are local historical financial data, not real-time data."
    )
