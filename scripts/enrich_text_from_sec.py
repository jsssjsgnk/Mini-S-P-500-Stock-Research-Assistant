"""Enrich placeholder profile/research-note text from SEC 10-K public filings.

The script does not touch financial JSON, price CSV, or ticker data. It replaces
manual-verification placeholders only when it can fetch and parse a recent 10-K.
"""
from __future__ import annotations

import argparse
import html
import json
import re
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import requests
from bs4 import BeautifulSoup


SEC_TICKER_CIK_URL = "https://www.sec.gov/files/company_tickers.json"
SEC_SUBMISSIONS_URL = "https://data.sec.gov/submissions/CIK{cik}.json"
SEC_ARCHIVE_URL = "https://www.sec.gov/Archives/edgar/data/{cik_int}/{accession}/{document}"

ORIGINAL_DEMO_TICKERS = {"AAPL", "MSFT", "NVDA", "GOOGL", "AMZN"}
PLACEHOLDER_MARKERS = (
    "This placeholder file was created",
    "Local verified profile text is not available yet",
    "Local verified research-note text is not available yet",
    "该占位文件用于保持本地数据结构完整",
    "该公司的本地已验证",
    "このプレースホルダーはローカルデータ構造を完全に保つため",
    "この企業の検証済みローカル",
)
STOPWORDS = {
    "company",
    "business",
    "products",
    "services",
    "including",
    "through",
    "customers",
    "operations",
    "segment",
    "segments",
    "market",
    "markets",
    "financial",
    "results",
    "annual",
    "report",
    "item",
    "risk",
    "factors",
    "may",
    "could",
    "also",
    "primarily",
    "certain",
    "various",
    "related",
    "including",
    "information",
    "management",
}

RISK_THEME_KEYWORDS = {
    "competition": ("competition", "competitive", "competitors"),
    "regulation and compliance": ("regulation", "regulatory", "compliance", "laws", "legal"),
    "macroeconomic and demand conditions": ("macroeconomic", "economic", "demand", "inflation", "recession"),
    "cybersecurity and technology systems": ("cybersecurity", "cyber", "information technology", "systems", "data security"),
    "supply chain and third-party dependence": ("supply chain", "suppliers", "third parties", "vendors", "manufacturing"),
    "international operations": ("international", "foreign", "currency", "geopolitical"),
    "talent and labor": ("employees", "labor", "workforce", "talent", "union"),
    "litigation and claims": ("litigation", "claims", "lawsuits", "proceedings"),
    "acquisitions and integration": ("acquisitions", "integration", "mergers", "divestitures"),
    "environmental and climate matters": ("environmental", "climate", "emissions", "sustainability"),
    "intellectual property": ("intellectual property", "patents", "licenses", "trademarks"),
    "capital markets and interest rates": ("interest rates", "credit", "capital markets", "liquidity"),
}


def safe_ticker_filename(ticker: str) -> str:
    return ticker.upper().strip().replace(".", "-").replace("/", "-")


def is_placeholder(path: Path) -> bool:
    if not path.exists():
        return True
    text = path.read_text(encoding="utf-8")
    return any(marker in text for marker in PLACEHOLDER_MARKERS)


def sec_headers(user_agent: str) -> dict[str, str]:
    return {"User-Agent": user_agent, "Accept": "application/json,text/html,*/*"}


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def ticker_lookup_keys(ticker: str) -> list[str]:
    normalized = ticker.upper()
    keys = [normalized]
    if "." in normalized:
        keys.append(normalized.replace(".", "-"))
    if "/" in normalized:
        keys.append(normalized.replace("/", "-"))
        keys.append(normalized.replace("/", "."))
    return list(dict.fromkeys(keys))


def fetch_cik_map(session: requests.Session, user_agent: str) -> dict[str, str]:
    response = session.get(SEC_TICKER_CIK_URL, headers=sec_headers(user_agent), timeout=30)
    response.raise_for_status()
    mapping: dict[str, str] = {}
    for item in response.json().values():
        ticker = str(item.get("ticker", "")).upper()
        cik = str(item.get("cik_str", "")).zfill(10)
        if ticker and cik:
            mapping[ticker] = cik
    return mapping


def fetch_latest_10k_metadata(session: requests.Session, cik: str, user_agent: str) -> dict[str, str] | None:
    response = session.get(SEC_SUBMISSIONS_URL.format(cik=cik), headers=sec_headers(user_agent), timeout=30)
    response.raise_for_status()
    recent = response.json().get("filings", {}).get("recent", {})
    forms = recent.get("form", [])
    accession_numbers = recent.get("accessionNumber", [])
    primary_documents = recent.get("primaryDocument", [])
    filing_dates = recent.get("filingDate", [])
    for form, accession, document, filing_date in zip(forms, accession_numbers, primary_documents, filing_dates):
        if form == "10-K" and accession and document:
            accession_no_dash = str(accession).replace("-", "")
            url = SEC_ARCHIVE_URL.format(
                cik_int=int(cik),
                accession=accession_no_dash,
                document=document,
            )
            return {
                "accession": str(accession),
                "document": str(document),
                "filing_date": str(filing_date),
                "url": url,
            }
    return None


def fetch_filing_text(session: requests.Session, url: str, user_agent: str) -> str:
    response = session.get(url, headers=sec_headers(user_agent), timeout=45)
    response.raise_for_status()
    soup = BeautifulSoup(response.text, "html.parser")
    for tag in soup(["script", "style", "table"]):
        tag.decompose()
    text = soup.get_text(" ")
    text = html.unescape(text)
    return re.sub(r"\s+", " ", text)


def extract_between(text: str, start_patterns: list[str], end_patterns: list[str], fallback_start: int = 0) -> str:
    lowered = text.lower()
    candidates: list[tuple[int, int, int]] = []
    for pattern in start_patterns:
        for match in re.finditer(pattern, lowered):
            start = match.start()
            search_area = lowered[start + 10 :]
            ends: list[int] = []
            for end_pattern in end_patterns:
                end_match = re.search(end_pattern, search_area)
                if end_match:
                    ends.append(start + 10 + end_match.start())
            end = min((value for value in ends if value > start), default=min(len(text), start + 90000))
            if end > start:
                candidates.append((end - start, start, end))
    if candidates:
        _, start, end = max(candidates, key=lambda item: item[0])
        return text[start:end].strip()

    start = fallback_start
    if start < 0:
        start = fallback_start
    end = -1
    search_area = lowered[start + 20 :]
    for pattern in end_patterns:
        match = re.search(pattern, search_area)
        if match:
            end = start + 20 + match.start()
            break
    if end < 0 or end <= start:
        end = min(len(text), start + 45000)
    return text[start:end].strip()


def extract_risk_fallback(text: str) -> str:
    lowered = text.lower()
    start_patterns = [
        r"the\s+following\s+risks",
        r"risk\s+factors",
        r"risks\s+and\s+uncertainties",
    ]
    end_patterns = [
        r"general\s+business\s+description",
        r"description\s+of\s+business",
        r"form\s+10-k\s+index",
        r"item\s+1[\.\-\s]+business",
        r"item\s+1\s+business",
    ]
    candidates: list[tuple[int, int, int]] = []
    for start_pattern in start_patterns:
        for match in re.finditer(start_pattern, lowered):
            start = max(0, match.start() - 500)
            search_area = lowered[match.end() :]
            ends: list[int] = []
            for end_pattern in end_patterns:
                end_match = re.search(end_pattern, search_area)
                if end_match:
                    ends.append(match.end() + end_match.start())
            end = min((value for value in ends if value > start), default=min(len(text), start + 90000))
            if end - start >= 2000:
                candidates.append((end - start, start, end))
    if not candidates:
        return ""
    _, start, end = max(candidates, key=lambda item: item[0])
    return text[start:end].strip()


def extract_sections(text: str) -> tuple[str, str]:
    business = extract_between(
        text,
        [r"item\s+1[\.\-\s]+business", r"item\s+1\s+business"],
        [r"item\s+1a[\.\-\s]+risk\s+factors", r"item\s+1a\s+risk\s+factors"],
        0,
    )
    risk = extract_between(
        text,
        [r"item\s+1a[\.\-\s]+risk\s+factors", r"item\s+1a\s+risk\s+factors"],
        [r"item\s+1b[\.\-\s]+", r"item\s+2[\.\-\s]+properties", r"item\s+2\s+properties"],
        min(len(text), len(business)),
    )
    if len(risk) < 2000:
        fallback_risk = extract_risk_fallback(text)
        if len(fallback_risk) > len(risk):
            risk = fallback_risk
    return business[:60000], risk[:70000]


def word_counts(text: str) -> Counter[str]:
    words = re.findall(r"[A-Za-z][A-Za-z\-]{3,}", text.lower())
    return Counter(word for word in words if word not in STOPWORDS)


def top_terms(text: str, limit: int = 8) -> list[str]:
    counts = word_counts(text)
    terms = [word for word, _ in counts.most_common(limit * 3)]
    cleaned: list[str] = []
    for term in terms:
        if term not in cleaned:
            cleaned.append(term)
        if len(cleaned) >= limit:
            break
    return cleaned


def risk_themes(text: str, limit: int = 6) -> list[str]:
    lowered = text.lower()
    scored: list[tuple[int, str]] = []
    for theme, keywords in RISK_THEME_KEYWORDS.items():
        score = sum(lowered.count(keyword) for keyword in keywords)
        if score > 0:
            scored.append((score, theme))
    scored.sort(reverse=True)
    return [theme for _, theme in scored[:limit]]


def sentence_join(items: list[str]) -> str:
    if not items:
        return "public filing themes requiring manual review"
    if len(items) == 1:
        return items[0]
    return ", ".join(items[:-1]) + ", and " + items[-1]


def build_content(record: dict[str, Any], cik: str, filing: dict[str, str], business: str, risk: str) -> dict[str, str]:
    ticker = str(record["ticker"]).upper()
    company = str(record.get("company") or ticker)
    sector = str(record.get("sector") or "its sector")
    industry = str(record.get("industry") or "its industry")
    business_terms = top_terms(business, 8)
    risk_terms = risk_themes(risk, 6)
    source_url = filing["url"]
    filing_date = filing.get("filing_date", "")

    business_theme = sentence_join(business_terms)
    risk_theme = sentence_join(risk_terms)
    source_line = (
        "This educational summary is based on public company information such as SEC filings, annual reports, official company pages, and investor relations materials. "
        f"The automated enrichment used the company's latest available SEC 10-K filing in EDGAR ({filing_date}, CIK {cik}, {source_url}). It is not investment advice."
    )
    note_source_line = (
        "This simplified educational research note is prepared from public company information, annual filings, investor relations materials, official company pages, and general public market information. "
        f"The automated enrichment used the company's latest available SEC 10-K filing in EDGAR ({filing_date}, CIK {cik}, {source_url}). It is not copied from paid analyst reports and is not investment advice."
    )

    profile_en = f"""# {company}

## Business Overview
{company} is an S&P 500 constituent in the {sector} sector and the {industry} industry. Its latest SEC 10-K Business section is the primary source for this local summary. That filing discusses business themes including {business_theme}, which should be reviewed against the original filing for complete detail.

## Main Strengths
Public company materials point to strengths connected with the company's established operating scale, customer and market relationships, product or service portfolio, and industry position. In the latest 10-K Business section, recurring operating themes include {business_theme}; these themes are summarized here neutrally and are not a recommendation.

## Risk Factors
The latest SEC 10-K Risk Factors section emphasizes risks related to {risk_theme}. These risks can include changes in demand, execution challenges, legal or regulatory developments, operating disruptions, and other company-specific uncertainties described in the filing.

## Recent Topics
Recent public filing themes for {company} include the operating and risk topics summarized above: {business_theme} on the business side and {risk_theme} on the risk side. This section is based on the latest available 10-K used by the enrichment script, not on live news or real-time market data.

## Source Note
{source_line}
"""

    note_en = f"""# {company} Research Notes

## Industry Context
{company} operates in the {sector} sector, within the {industry} industry. The company's latest SEC 10-K Business section frames the public-company context around themes including {business_theme}.

## Competitive Landscape
The filing context indicates that competitive analysis should focus on the company's industry position, product and service portfolio, customer relationships, execution capability, and sector-specific operating conditions. The summary is intentionally neutral and based on public filing themes rather than analyst opinions.

## Growth Drivers
Potential business drivers for further research include execution in the operating areas highlighted by the 10-K Business section, including {business_theme}. These are business topics for educational research, not forecasts or stock-price predictions.

## Key Risks
Key risks for additional review include {risk_theme}. Researchers should read the full SEC Risk Factors section before relying on this local summary.

## Key Investor Questions
- Which business areas described in the latest 10-K are most important to revenue durability and customer demand?
- How could the risk themes identified in the filing affect operations, margins, or strategic flexibility?
- What public filings or investor-relations updates should be reviewed to verify changes after the latest 10-K?
- How does the company's industry context compare with peers using only public, non-proprietary information?

## Source Note
{note_source_line}
"""

    profile_zh = f"""# {company}

## 业务概览
{company} 是标普 500 成分证券，所属行业为 {sector}，细分行业为 {industry}。本地摘要主要依据该公司最新 SEC 10-K 的 Business 章节。该文件反复涉及的业务主题包括 {business_theme}，正式使用前应回到原始文件核对完整内容。

## 主要优势
公开公司资料显示，公司的主要优势与既有经营规模、客户和市场关系、产品或服务组合以及行业位置有关。最新 10-K Business 章节中的高频经营主题包括 {business_theme}；这里仅作中性教学摘要，不构成任何建议。

## 风险因素
最新 SEC 10-K Risk Factors 章节强调的风险主题包括 {risk_theme}。这些风险可能涉及需求变化、执行挑战、法律或监管变化、运营中断以及文件中描述的其他公司特定不确定性。

## 近期主题
{company} 的近期公开文件主题包括上文概括的经营和风险内容：业务侧的 {business_theme}，以及风险侧的 {risk_theme}。本节依据增强脚本使用的最新 10-K，不是实时新闻或实时市场分析。

## 来源说明
本文是基于 SEC 文件、年度报告、公司官网和投资者关系材料等公开资料整理的教学摘要。自动增强使用了该公司在 EDGAR 中可用的最新 10-K 文件（{filing_date}，CIK {cik}，{source_url}）。本文不构成投资建议。
"""

    note_zh = f"""# {company} 研究笔记

## 行业背景
{company} 所属行业为 {sector}，细分行业为 {industry}。该公司最新 SEC 10-K Business 章节围绕 {business_theme} 等主题描述其公开公司背景。

## 竞争格局
基于公开文件，竞争分析应关注公司的行业位置、产品和服务组合、客户关系、执行能力以及行业特定经营环境。本摘要保持中性，不使用分析师观点。

## 增长驱动因素
后续研究可关注 10-K Business 章节提到的经营领域，包括 {business_theme}。这些是教学研究主题，不是预测或股价判断。

## 关键风险
需要进一步阅读的关键风险包括 {risk_theme}。研究者应阅读完整 SEC Risk Factors 章节后再使用本地摘要。

## 投资者关注问题
- 最新 10-K 描述的哪些业务领域对收入稳定性和客户需求最重要？
- 文件识别的风险主题可能如何影响运营、利润率或战略灵活性？
- 需要查看哪些公开文件或投资者关系更新来确认最新 10-K 之后的变化？
- 只使用公开、非专有信息时，公司行业背景与同行相比有哪些需要进一步验证的问题？

## 来源说明
本文是基于公开公司资料、年度报告、SEC 文件、投资者关系材料和一般公开市场信息整理的教学演示笔记。自动增强使用了该公司在 EDGAR 中可用的最新 10-K 文件（{filing_date}，CIK {cik}，{source_url}）。本文并非复制付费券商研报，也不构成投资建议。
"""

    profile_ja = f"""# {company}

## 事業概要
{company} は S&P 500 の構成証券であり、セクターは {sector}、サブインダストリーは {industry} です。このローカル要約は、同社の最新 SEC 10-K の Business セクションを主な情報源にしています。同提出書類では {business_theme} などの事業テーマが確認されます。正式な利用前には原文で確認してください。

## 主な強み
公開企業資料からは、既存の事業規模、顧客・市場との関係、製品またはサービスのポートフォリオ、業界内の位置づけに関連する強みが示唆されます。最新 10-K Business セクションで見られる運営上のテーマには {business_theme} が含まれます。これは中立的な教育用要約であり、推奨ではありません。

## リスク要因
最新 SEC 10-K の Risk Factors セクションでは、{risk_theme} に関連するリスクが示されています。これらには需要変化、実行上の課題、法規制の変化、事業中断、その他提出書類に記載された企業固有の不確実性が含まれる可能性があります。

## 最近のトピック
{company} の公開提出書類で確認できる最近のテーマには、事業面の {business_theme} とリスク面の {risk_theme} が含まれます。本節は強化スクリプトが使用した最新 10-K に基づくもので、リアルタイムニュースや市場分析ではありません。

## 出典説明
これは SEC 提出書類、年次報告書、公式企業ページ、投資家向け資料などの公開情報に基づく教育用要約です。自動強化では EDGAR で利用可能な同社の最新 10-K（{filing_date}、CIK {cik}、{source_url}）を使用しました。投資助言ではありません。
"""

    note_ja = f"""# {company} リサーチノート

## 業界背景
{company} は {sector} セクター、{industry} 業界に属します。同社の最新 SEC 10-K Business セクションは、{business_theme} などのテーマを通じて公開企業としての文脈を示しています。

## 競争環境
公開提出書類に基づくと、競争分析では業界内の位置づけ、製品・サービスのポートフォリオ、顧客関係、実行力、業界固有の事業環境を確認する必要があります。本要約は中立的であり、アナリスト意見には基づきません。

## 成長要因
追加調査の対象となる事業ドライバーには、10-K Business セクションで示された {business_theme} などの運営領域があります。これは教育用の調査テーマであり、予測や株価判断ではありません。

## 主なリスク
追加確認すべき主なリスクには {risk_theme} が含まれます。このローカル要約に依拠する前に、SEC Risk Factors セクション全体を読む必要があります。

## 投資家が注目する論点
- 最新 10-K に記載されたどの事業領域が、収益の持続性や顧客需要にとって重要か。
- 提出書類で確認されたリスクテーマは、事業運営、利益率、戦略的柔軟性にどのような影響を与え得るか。
- 最新 10-K 後の変化を確認するために、どの公開提出書類や投資家向け更新を読むべきか。
- 公開情報だけを使った場合、同業他社との比較でさらに検証すべき点は何か。

## 出典説明
これは公開企業情報、年次報告書、SEC 提出書類、投資家向け資料、一般公開市場情報に基づいて作成した教育用デモのリサーチノートです。自動強化では EDGAR で利用可能な同社の最新 10-K（{filing_date}、CIK {cik}、{source_url}）を使用しました。有料アナリストレポートのコピーではなく、投資助言でもありません。
"""

    return {
        "profile_en": profile_en,
        "note_en": note_en,
        "profile_zh": profile_zh,
        "note_zh": note_zh,
        "profile_ja": profile_ja,
        "note_ja": note_ja,
        "business_terms": business_terms,
        "risk_themes": risk_terms,
    }


def selected_records(records: list[dict[str, Any]], offset: int, limit: int, include_demo: bool, only_tickers: set[str] | None = None) -> list[dict[str, Any]]:
    if only_tickers:
        return [record for record in records if str(record["ticker"]).upper() in only_tickers]
    start = max(offset, 0)
    end = start + limit if limit > 0 else len(records)
    selected = records[start:end]
    if include_demo:
        by_ticker = {str(record["ticker"]).upper(): record for record in records}
        for ticker in ORIGINAL_DEMO_TICKERS:
            record = by_ticker.get(ticker)
            if record and record not in selected:
                selected.append(record)
    return selected


def write_enriched_files(root: Path, ticker: str, content: dict[str, str]) -> dict[str, int]:
    safe = safe_ticker_filename(ticker)
    paths = {
        "profile_en": root / "data" / "profiles" / "en" / f"{safe}.md",
        "note_en": root / "data" / "research_notes" / "en" / f"{safe}.md",
        "profile_zh": root / "data" / "profiles" / "zh" / f"{safe}.md",
        "note_zh": root / "data" / "research_notes" / "zh" / f"{safe}.md",
        "profile_ja": root / "data" / "profiles" / "ja" / f"{safe}.md",
        "note_ja": root / "data" / "research_notes" / "ja" / f"{safe}.md",
    }
    counts = {"profiles_en": 0, "notes_en": 0, "profiles_zh": 0, "notes_zh": 0, "profiles_ja": 0, "notes_ja": 0}
    if is_placeholder(paths["profile_en"]):
        paths["profile_en"].write_text(content["profile_en"], encoding="utf-8")
        counts["profiles_en"] += 1
        paths["profile_zh"].write_text(content["profile_zh"], encoding="utf-8")
        paths["profile_ja"].write_text(content["profile_ja"], encoding="utf-8")
        counts["profiles_zh"] += 1
        counts["profiles_ja"] += 1
    if is_placeholder(paths["note_en"]):
        paths["note_en"].write_text(content["note_en"], encoding="utf-8")
        counts["notes_en"] += 1
        paths["note_zh"].write_text(content["note_zh"], encoding="utf-8")
        paths["note_ja"].write_text(content["note_ja"], encoding="utf-8")
        counts["notes_zh"] += 1
        counts["notes_ja"] += 1
    return counts


def enrich(root: Path, ticker_path: Path, user_agent: str, offset: int, limit: int, include_demo: bool, sleep_seconds: float, only_tickers: set[str] | None = None) -> dict[str, Any]:
    records = load_json(ticker_path)
    session = requests.Session()
    cik_map = fetch_cik_map(session, user_agent)
    stats: dict[str, Any] = {
        "enriched_at": datetime.now(timezone.utc).isoformat(),
        "offset": offset,
        "limit": limit,
        "only_tickers": sorted(only_tickers) if only_tickers else None,
        "selected_tickers": 0,
        "successful_tickers": [],
        "skipped_non_placeholder_tickers": [],
        "failed_tickers": {},
        "english_profiles_replaced": 0,
        "english_research_notes_replaced": 0,
        "chinese_profiles_updated": 0,
        "chinese_research_notes_updated": 0,
        "japanese_profiles_updated": 0,
        "japanese_research_notes_updated": 0,
    }
    for record in selected_records(records, offset, limit, include_demo, only_tickers):
        ticker = str(record["ticker"]).upper()
        safe = safe_ticker_filename(ticker)
        profile_en = root / "data" / "profiles" / "en" / f"{safe}.md"
        note_en = root / "data" / "research_notes" / "en" / f"{safe}.md"
        if not is_placeholder(profile_en) and not is_placeholder(note_en):
            stats["skipped_non_placeholder_tickers"].append(ticker)
            continue
        stats["selected_tickers"] += 1
        cik = next((cik_map.get(key) for key in ticker_lookup_keys(ticker) if cik_map.get(key)), None)
        if not cik:
            stats["failed_tickers"][ticker] = "SEC CIK not found"
            continue
        try:
            filing = fetch_latest_10k_metadata(session, cik, user_agent)
            if not filing:
                stats["failed_tickers"][ticker] = "latest 10-K not found"
                continue
            filing_text = fetch_filing_text(session, filing["url"], user_agent)
            business, risk = extract_sections(filing_text)
            if len(business) < 2000 or len(risk) < 2000:
                stats["failed_tickers"][ticker] = "10-K section extraction too short"
                continue
            content = build_content(record, cik, filing, business, risk)
            counts = write_enriched_files(root, ticker, content)
            stats["english_profiles_replaced"] += counts["profiles_en"]
            stats["english_research_notes_replaced"] += counts["notes_en"]
            stats["chinese_profiles_updated"] += counts["profiles_zh"]
            stats["chinese_research_notes_updated"] += counts["notes_zh"]
            stats["japanese_profiles_updated"] += counts["profiles_ja"]
            stats["japanese_research_notes_updated"] += counts["notes_ja"]
            if counts["profiles_en"] or counts["notes_en"]:
                stats["successful_tickers"].append(ticker)
        except Exception as exc:
            stats["failed_tickers"][ticker] = str(exc)
        time.sleep(sleep_seconds)
    return stats


def update_creation_summary(root: Path, enrichment_stats: dict[str, Any]) -> None:
    path = root / "data" / "text_dataset_creation_summary.json"
    data = load_json(path) if path.exists() else {}
    data["latest_enrichment"] = enrichment_stats
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Enrich placeholder text files from SEC 10-K public filings.")
    parser.add_argument("--root", default=".")
    parser.add_argument("--tickers", default="data/tickers_sp500.json")
    parser.add_argument("--user-agent", required=True)
    parser.add_argument("--limit", type=int, default=50)
    parser.add_argument("--offset", type=int, default=0)
    parser.add_argument("--include-demo", action="store_true")
    parser.add_argument("--only", default="", help="Comma-separated tickers to process instead of offset/limit selection.")
    parser.add_argument("--sleep", type=float, default=0.2)
    parser.add_argument("--summary", default="data/text_enrichment_summary.json")
    args = parser.parse_args()

    root = Path(args.root)
    only_tickers = {item.strip().upper() for item in args.only.split(",") if item.strip()}
    stats = enrich(root, root / args.tickers, args.user_agent, args.offset, args.limit, args.include_demo, args.sleep, only_tickers or None)
    summary_path = root / args.summary
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.write_text(json.dumps(stats, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    update_creation_summary(root, stats)
    print(json.dumps(stats, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
