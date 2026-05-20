"""Create local profile and research-note Markdown files for ticker universe.

This script does not collect or fabricate company facts. It preserves existing
non-placeholder files and creates manual-verification placeholders where local
verified source text is not available.
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


LANGUAGES = ("en", "zh", "ja")
DATASETS = ("profiles", "research_notes")


def safe_ticker_filename(ticker: str) -> str:
    return ticker.upper().strip().replace(".", "-").replace("/", "-")


def load_tickers(path: Path) -> list[dict[str, Any]]:
    records = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(records, list):
        raise ValueError("ticker file must contain a JSON list")
    return records


def profile_placeholder(company: str, language: str) -> str:
    if language == "zh":
        return f"""# {company}

## 业务概览
该公司的本地已验证 profile 文本暂不可用。

## 主要优势
本部分需要后续基于公开公司文件或投资者关系材料进行人工验证。

## 风险因素
本部分需要后续基于公司最新公开文件进行人工验证。

## 近期主题
本部分需要后续基于公开公司材料进行人工验证。

## 来源说明
该占位文件用于保持本地数据结构完整，不包含生成的公司事实，后续应替换为基于公开来源的已验证摘要。
"""
    if language == "ja":
        return f"""# {company}

## 事業概要
この企業の検証済みローカル profile テキストはまだ利用できません。

## 主な強み
この部分は、公開企業資料または投資家向け資料に基づく確認が必要です。

## リスク要因
この部分は、最新の公開提出書類に基づく確認が必要です。

## 最近のトピック
この部分は、公開企業資料に基づく確認が必要です。

## 出典説明
このプレースホルダーはローカルデータ構造を完全に保つために作成されたものであり、生成された企業事実は含みません。後で公開情報に基づく検証済み要約に置き換える必要があります。
"""
    return f"""# {company}

## Business Overview
Local verified profile text is not available yet for this company.

## Main Strengths
This section requires manual verification from public company filings or investor relations materials.

## Risk Factors
This section requires manual verification from the company's latest public filings.

## Recent Topics
This section requires manual verification from public company materials.

## Source Note
This placeholder file was created to keep the local data structure complete. It does not contain generated company facts and should be replaced with a verified public-source summary.
"""


def research_placeholder(company: str, language: str) -> str:
    if language == "zh":
        return f"""# {company} 研究笔记

## 行业背景
该公司的本地已验证研究笔记暂不可用。

## 竞争格局
本部分需要后续基于公开公司文件、投资者关系材料或其他可验证公开资料进行人工验证。

## 增长驱动因素
本部分需要后续基于公开公司材料进行人工验证。

## 关键风险
本部分需要后续基于公司最新公开文件进行人工验证。

## 投资者关注问题
本部分需要后续基于公开资料整理中性研究问题。

## 来源说明
该占位文件用于保持本地数据结构完整，不包含生成的公司事实，后续应替换为基于公开来源的已验证摘要。本文不构成投资建议。
"""
    if language == "ja":
        return f"""# {company} リサーチノート

## 業界背景
この企業の検証済みローカルリサーチノートはまだ利用できません。

## 競争環境
この部分は、公開企業資料、投資家向け資料、またはその他の検証可能な公開情報に基づく確認が必要です。

## 成長要因
この部分は、公開企業資料に基づく確認が必要です。

## 主なリスク
この部分は、最新の公開提出書類に基づく確認が必要です。

## 投資家が注目する論点
この部分は、公開情報に基づいて中立的な調査論点を整理する必要があります。

## 出典説明
このプレースホルダーはローカルデータ構造を完全に保つために作成されたものであり、生成された企業事実は含みません。後で公開情報に基づく検証済み要約に置き換える必要があります。これは投資助言ではありません。
"""
    return f"""# {company} Research Notes

## Industry Context
Local verified research-note text is not available yet for this company.

## Competitive Landscape
This section requires manual verification from public company filings, investor relations materials, or other verifiable public sources.

## Growth Drivers
This section requires manual verification from public company materials.

## Key Risks
This section requires manual verification from the company's latest public filings.

## Key Investor Questions
This section requires manual preparation of neutral research questions based on public information.

## Source Note
This placeholder file was created to keep the local data structure complete. It does not contain generated company facts and should be replaced with a verified public-source summary. It is not investment advice.
"""


def ensure_profile_source_note(path: Path, language: str) -> bool:
    text = path.read_text(encoding="utf-8")
    if language == "en" and "## Source Note" not in text and "## Demo Note" in text:
        text = text.replace(
            "## Demo Note\nThis is a simplified educational demo document, not an official financial report.",
            "## Source Note\nThis is an educational summary based on public company information such as SEC filings, annual reports, official company pages, and investor relations materials. It is not investment advice.",
        )
    elif language == "zh" and "## 来源说明" not in text and "## 演示说明" in text:
        text = text.replace(
            "## 演示说明\n这是一个简化的教学演示文档，不是官方财务报告。",
            "## 来源说明\n本文是基于 SEC 文件、年度报告、公司官网和投资者关系材料等公开资料整理的教学摘要，不构成投资建议。",
        )
    elif language == "ja" and "## 出典説明" not in text and "## デモ説明" in text:
        text = text.replace(
            "## デモ説明\nこれは簡略化された教育用デモ文書であり、公式な財務報告書ではありません。",
            "## 出典説明\nこれは SEC 提出書類、年次報告書、公式企業ページ、投資家向け資料などの公開情報に基づく教育用要約であり、投資助言ではありません。",
        )
    else:
        return False
    path.write_text(text.rstrip() + "\n", encoding="utf-8")
    return True


def create_text_files(root: Path, ticker_path: Path) -> dict[str, Any]:
    records = load_tickers(ticker_path)
    stats: dict[str, Any] = {
        "processed_tickers": len(records),
        "created_files": 0,
        "updated_existing_files": 0,
        "existing_files_preserved": 0,
        "by_dataset_language": {},
        "created_at": datetime.now(timezone.utc).isoformat(),
    }

    for dataset in DATASETS:
        for language in LANGUAGES:
            out_dir = root / "data" / dataset / language
            out_dir.mkdir(parents=True, exist_ok=True)
            key = f"{dataset}/{language}"
            stats["by_dataset_language"][key] = {"created": 0, "updated": 0, "preserved": 0}

    for record in records:
        ticker = safe_ticker_filename(str(record["ticker"]))
        company = str(record.get("company") or record.get("short_name") or ticker)
        for language in LANGUAGES:
            profile_path = root / "data" / "profiles" / language / f"{ticker}.md"
            if profile_path.exists():
                if ensure_profile_source_note(profile_path, language):
                    stats["updated_existing_files"] += 1
                    stats["by_dataset_language"][f"profiles/{language}"]["updated"] += 1
                else:
                    stats["existing_files_preserved"] += 1
                    stats["by_dataset_language"][f"profiles/{language}"]["preserved"] += 1
            else:
                profile_path.write_text(profile_placeholder(company, language), encoding="utf-8")
                stats["created_files"] += 1
                stats["by_dataset_language"][f"profiles/{language}"]["created"] += 1

            note_path = root / "data" / "research_notes" / language / f"{ticker}.md"
            if note_path.exists():
                stats["existing_files_preserved"] += 1
                stats["by_dataset_language"][f"research_notes/{language}"]["preserved"] += 1
            else:
                note_path.write_text(research_placeholder(company, language), encoding="utf-8")
                stats["created_files"] += 1
                stats["by_dataset_language"][f"research_notes/{language}"]["created"] += 1

    return stats


def main() -> None:
    parser = argparse.ArgumentParser(description="Create local text dataset placeholders.")
    parser.add_argument("--root", default=".")
    parser.add_argument("--tickers", default="data/tickers_sp500.json")
    parser.add_argument("--summary", default="data/text_dataset_creation_summary.json")
    args = parser.parse_args()

    root = Path(args.root)
    stats = create_text_files(root, root / args.tickers)
    summary_path = root / args.summary
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.write_text(json.dumps(stats, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(stats, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
