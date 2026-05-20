import re

from app.prices import calculate_price_metrics
from app.query_parser import ParsedQuery


RISK_TOPICS = [
    {
        "topic": "product_and_technology_transition",
        "keywords": ["new product", "architecture", "platform", "technology transition", "product transition", "innovation", "blackwell", "rubin", "gpu"],
        "terms": ["products", "technology", "architecture", "platform"],
        "en": "Product and technology transitions may affect customer adoption, revenue timing, or execution if new architectures and platforms are delayed or do not meet expectations.",
        "zh": "产品和技术迭代风险：公司需要持续推出新架构、新平台和新产品，如果转换不顺利，可能影响收入节奏和客户采用。",
        "ja": "製品・技術移行リスク：新しいアーキテクチャ、プラットフォーム、製品の投入が遅れたり期待に届かなかったりすると、顧客採用や収益時期に影響する可能性があります。",
    },
    {
        "topic": "supply_chain_and_manufacturing",
        "keywords": ["supply", "supplier", "manufacturing", "capacity", "foundry", "third party", "third-party", "component"],
        "terms": ["supply chain", "supplier", "manufacturing", "capacity"],
        "en": "Supply chain and manufacturing dependence may constrain availability, cost, or delivery if suppliers, foundries, logistics providers, or other third parties face disruption.",
        "zh": "供应链和制造依赖风险：产品、系统和相关硬件依赖复杂供应链与第三方制造能力，供应或产能中断可能影响交付和成本。",
        "ja": "サプライチェーンおよび第三者依存リスク：製品や関連ハードウェアは複雑な供給網と第三者の製造能力に依存しており、供給や生産能力の混乱が納期やコストに影響する可能性があります。",
    },
    {
        "topic": "export_controls_and_compliance",
        "keywords": ["export control", "export", "regulation", "regulatory", "compliance", "government", "china", "restriction", "license"],
        "terms": ["export controls", "regulation", "compliance"],
        "en": "Export controls, regulations, and compliance requirements may limit sales to certain countries, customers, or products and may change with policy decisions.",
        "zh": "监管与合规风险：面向部分国家、客户或产品的销售可能受到出口管制、许可要求、合规规则或政策变化影响。",
        "ja": "輸出規制・コンプライアンスリスク：一部の国、顧客、製品への販売は、輸出制限、許認可、規制、政策変更の影響を受ける可能性があります。",
    },
    {
        "topic": "demand_and_customer_concentration",
        "keywords": ["demand", "customer", "concentration", "data center", "cloud", "ai", "capital spending", "purchase", "market demand"],
        "terms": ["demand", "customers", "data center", "AI"],
        "en": "Demand and customer concentration risk may arise if major customers change purchase timing, data center spending, deployment plans, or expectations for AI infrastructure.",
        "zh": "数据中心需求和客户集中风险：AI 与数据中心需求增长较快，但大客户采购节奏、部署计划、资本开支或市场预期变化可能影响业绩。",
        "ja": "データセンター需要・顧客集中リスク：AI やデータセンター需要は大きい一方、大口顧客の購入時期、導入計画、設備投資、期待の変化が業績に影響する可能性があります。",
    },
    {
        "topic": "cybersecurity_and_systems",
        "keywords": ["cyber", "security", "data", "privacy", "information system", "systems", "service interruption"],
        "terms": ["cybersecurity", "systems", "data"],
        "en": "Cybersecurity incidents, data issues, or technology system failures could disrupt operations, customer deployments, or trust.",
        "zh": "网络安全和系统稳定性风险：安全事件、数据问题、技术系统故障或服务中断可能影响运营、客户部署和客户信任。",
        "ja": "サイバーセキュリティ・システム安定性リスク：セキュリティ事故、データ問題、技術システム障害、サービス中断が運営、顧客導入、信頼に影響する可能性があります。",
    },
    {
        "topic": "competition",
        "keywords": ["competition", "competitor", "competitive", "pricing", "market share"],
        "terms": ["competition", "pricing", "market share"],
        "en": "Competition risk may come from established competitors, new entrants, pricing pressure, rapid product cycles, or shifts in market share.",
        "zh": "竞争风险：公司可能面临既有竞争者、新进入者、价格压力、产品周期加快或市场份额变化带来的影响。",
        "ja": "競争リスク：既存競合、新規参入、価格圧力、製品サイクルの短期化、市場シェア変動の影響を受ける可能性があります。",
    },
    {
        "topic": "macroeconomic_and_geopolitical",
        "keywords": ["macroeconomic", "economic", "inflation", "interest rate", "currency", "geopolitical", "international"],
        "terms": ["macroeconomic", "geopolitical", "international"],
        "en": "Macroeconomic and geopolitical conditions may affect demand, costs, currency exposure, international operations, or customer spending.",
        "zh": "宏观经济和地缘政治风险：经济环境、汇率、通胀、利率、国际业务或地缘政治变化可能影响需求、成本和客户支出。",
        "ja": "マクロ経済・地政学リスク：経済環境、為替、インフレ、金利、国際事業、地政学的変化が需要、コスト、顧客支出に影響する可能性があります。",
    },
    {
        "topic": "litigation_and_intellectual_property",
        "keywords": ["litigation", "lawsuit", "claim", "intellectual property", "patent", "legal proceedings"],
        "terms": ["litigation", "claims", "intellectual property"],
        "en": "Litigation, claims, or intellectual property disputes may create costs, management distraction, or operational uncertainty.",
        "zh": "诉讼和知识产权风险：诉讼、索赔或知识产权争议可能带来成本、管理层分心和经营不确定性。",
        "ja": "訴訟・知的財産リスク：訴訟、請求、知的財産紛争により、費用、経営資源の分散、事業上の不確実性が生じる可能性があります。",
    },
    {
        "topic": "inventory_and_product_lifecycle",
        "keywords": ["inventory", "obsolescence", "lifecycle", "excess", "write-down", "forecast"],
        "terms": ["inventory", "product lifecycle", "forecast"],
        "en": "Inventory and product lifecycle risk may occur when demand forecasts, product transitions, or inventory levels do not align with market conditions.",
        "zh": "库存和产品生命周期风险：如果需求预测、产品转换或库存水平与市场变化不匹配，可能产生库存调整或产品周期压力。",
        "ja": "在庫・製品ライフサイクルリスク：需要予測、製品移行、在庫水準が市場環境と合わない場合、在庫調整や製品サイクル上の負担が生じる可能性があります。",
    },
]


def _clean_excerpt(text: str, max_chars: int = 360) -> str:
    clean = re.sub(r"\s+", " ", text or "").strip()
    clean = re.sub(r"^#{1,6}\s+", "", clean)
    if len(clean) <= max_chars:
        return clean
    cut = clean[:max_chars].rsplit(" ", 1)[0]
    return cut.rstrip(".,;:") + "..."


def extract_risk_points(chunks: list[dict], company: str, ticker: str, language: str) -> list[dict]:
    combined_by_topic = {}
    for chunk in chunks:
        text = (chunk.get("text") or "").lower()
        for topic in RISK_TOPICS:
            if topic["topic"] in combined_by_topic:
                continue
            if any(keyword in text for keyword in topic["keywords"]):
                combined_by_topic[topic["topic"]] = {
                    "topic": topic["topic"],
                    "point": topic.get(language) or topic["en"],
                    "supporting_terms": topic["terms"],
                    "supporting_section": chunk.get("section") or "Item 1A. Risk Factors",
                    "source_url": chunk.get("source_url") or "",
                    "filing_year": chunk.get("filing_year"),
                    "filing_date": chunk.get("filing_date") or "",
                    "chunk_id": chunk.get("chunk_id") or "",
                }
                break

    points = list(combined_by_topic.values())
    if not points and chunks:
        chunk = chunks[0]
        fallback = {
            "en": f"{company} faces business risks described in its Risk Factors section, but the available text is too broad to classify into a specific topic.",
            "zh": f"{company} 存在风险因素，但当前可用文本较宽泛，无法可靠归类到更具体的风险主题。",
            "ja": f"{company} にはリスク要因がありますが、利用可能なテキストが広すぎるため、より具体的なリスクテーマには分類できません。",
        }
        points.append(
            {
                "topic": "general_risk",
                "point": fallback.get(language, fallback["en"]),
                "supporting_terms": [],
                "supporting_section": chunk.get("section") or "Item 1A. Risk Factors",
                "source_url": chunk.get("source_url") or "",
                "filing_year": chunk.get("filing_year"),
                "filing_date": chunk.get("filing_date") or "",
                "chunk_id": chunk.get("chunk_id") or "",
            }
        )
    return points[:5]


def _source_sections(chunks: list[dict]) -> list[str]:
    sections = []
    seen = set()
    for chunk in chunks:
        section = chunk.get("section") or "Unknown Section"
        key = section.lower()
        if key not in seen:
            seen.add(key)
            sections.append(section)
    return sections


def build_evidence(
    ticker: str,
    company: str,
    parsed_query: ParsedQuery,
    retrieved_chunks: list[dict],
    financial_summary: str | None,
    price_summary: str | None,
    financials: dict | None = None,
    price_rows: list[dict] | None = None,
) -> dict:
    evidence = {
        "company": company,
        "ticker": ticker,
        "intent": parsed_query.intent,
        "sub_intent": parsed_query.sub_intent,
        "language": parsed_query.language,
        "insufficient_context": False,
    }

    if parsed_query.needs_financial_data:
        years = sorted(
            [year for year in (financials or {}).get("years", []) if isinstance(year, dict)],
            key=lambda item: item.get("fiscal_year") or 0,
        )
        evidence["target_year"] = parsed_query.target_year
        evidence["financial_fields"] = parsed_query.financial_fields
        evidence["available_years"] = [year.get("fiscal_year") for year in years if year.get("fiscal_year")]
        evidence["financial_summary"] = financial_summary
        if parsed_query.target_year:
            selected = next((year for year in years if year.get("fiscal_year") == parsed_query.target_year), None)
            evidence["fields"] = selected or {}
            evidence["insufficient_context"] = selected is None
        return evidence

    if parsed_query.needs_price_data:
        metrics = calculate_price_metrics(price_rows or [])
        evidence.update(metrics)
        evidence["price_summary"] = price_summary
        evidence["target_date"] = parsed_query.target_date
        evidence["target_month"] = parsed_query.target_month
        evidence["price_query_type"] = parsed_query.price_query_type
        evidence["insufficient_context"] = metrics.get("number_of_observations", 0) == 0
        return evidence

    if parsed_query.intent in {"risk_summary", "specific_risk"}:
        key_points = extract_risk_points(retrieved_chunks, company, ticker, parsed_query.language)
    else:
        key_points = []
        for chunk in retrieved_chunks:
            point = _clean_excerpt(chunk.get("text", ""))
            if not point:
                continue
            key_points.append(
                {
                    "point": point,
                    "supporting_section": chunk.get("section") or "Unknown Section",
                    "source_url": chunk.get("source_url") or "",
                    "filing_year": chunk.get("filing_year"),
                    "filing_date": chunk.get("filing_date") or "",
                    "chunk_id": chunk.get("chunk_id") or "",
                }
            )

    evidence["key_points"] = key_points
    evidence["source_sections"] = _source_sections(retrieved_chunks)
    evidence["insufficient_context"] = len(key_points) == 0
    return evidence
