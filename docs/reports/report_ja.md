# Mini S&P 500 Research Agent レポート

## 1. Introduction

本 FastAPI 授業用デモは、完成済みのローカル S&P 500 構成銘柄データセットに対応しました。データセットには 503 件の ticker record があります。S&P 500 は約 500 社を含みますが、一部の企業には複数の株式クラスがあるため、ticker symbol は約 503 件になることがあります。例として GOOG/GOOGL、FOX/FOXA、NWS/NWSA、BRK.B があります。

通常実行時はローカルファイルのみを読み込みます。投資助言、売買推奨、目標株価、将来株価予測は提供しません。

## 2. Developed Program

プログラムは `data/tickers_sp500.json`、多言語会社プロフィール、多言語リサーチノート、ローカル財務 JSON、ローカル過去月次価格 CSV を利用します。財務値は `raw_usd` として保存され、表示時に百万、十億、兆ドル単位へ整形されます。

UI は 503 件の記録に対応するため検索型 ticker 選択を使用します。通常の `/test-ui` は回答と免責事項のみを表示し、`/ask` API は V&V 用に `sources` と `evaluation` を保持します。

回答生成はデフォルトで決定論的テンプレートを使います。`app/llm.py` では決定論的生成と将来の `generate_answer_with_llm` 接続点を分離しています。

## 3. Development Process

開発は反復的に進めました。FastAPI 骨格、ticker 検証、ローカル RAG、多言語回答、評価器、財務と価格モジュール、検索型 UI、S&P 500 規模 ticker 読み込み、placeholder 検出、最終テストと文書化を行いました。

## 4. Verification

| テストケース | 目的 |
| --- | --- |
| `/health` | バックエンドの動作確認。 |
| `/tickers` | 503 件のローカル ticker record を返すことを確認。 |
| `/tickers/search` | ticker、企業名、別名、sector、industry 検索を確認。 |
| `/ask` with ticker | 指定 ticker のワークフロー確認。 |
| `/ask` with company_query | 検索型 query 解決の確認。 |
| 財務質問 | ローカル `raw_usd` 財務要約の確認。 |
| 価格質問 | ローカル過去月次価格要約の確認。 |
| placeholder text | 未検証テキストを事実根拠にしないことを確認。 |
| 範囲外質問 | 範囲外応答の確認。 |
| `/test-ui` | 回答と免責事項のみ表示されることを確認。 |

## 5. Validation

本システムは、事業、リスク、業界、財務トレンド、過去株価に関する質問を別々のローカルデータソースから回答できるため、授業用の研究支援として有用です。実行時に外部 API を呼ばず、範囲外質問も拒否できます。

## 6. Use of Generative AI in V&V

生成 AI はテストケース案、境界条件の確認、多言語文書の改善に役立ちます。ただし、要件漏れや浅いテストの可能性があるため、人間による確認が必要です。

## 7. Limitations and Future Work

- ローカルデータは原資料との人間による確認が必要な場合があります。
- 価格データは過去月次データであり、リアルタイムではありません。
- ベクトルデータベースや実 embeddings は使用していません。
- LLM 接続点は準備済みですが、デフォルトでは無効です。
- 教育用であり、投資判断には適していません。

## 8. 任意の LLM 生成レイヤー

当初の設計は、ローカルデータ、簡単な RAG 検索、決定論的な回答生成、ルールベース評価器で構成されていました。検証の過程で、決定論的生成は制御しやすい一方、SEC 由来の文章が反復的で法律文書的なため、中国語や日本語の回答が不自然になる場合があることが分かりました。

改善後の設計では、ローカルデータと検索処理を維持し、回答生成層に任意の LLM を追加しました。LLM に渡すのは圧縮済みのローカル文脈のみで、外部の株式、市場、SEC、Yahoo Finance、yfinance API は通常実行時に呼び出しません。決定論的フォールバック、ルール評価、安全フレーズ検出も維持し、投資助言、売買推奨、目標株価、将来株価予測を避けます。

V&V では、フォールバック動作、prompt 構築、placeholder 除外、禁止表現検出、`/test-ui` の可読性を確認します。LLM は多言語の自然さを改善できますが、幻覚の可能性があるため、ローカル文脈制限と人間による確認が必要です。

## Appendix: Development Environment

Python、FastAPI、Pydantic、pytest、Docker、ローカル markdown、JSON、CSV ファイル。

## 9. 10-K RAG アーキテクチャ更新

旧バージョンは profiles と research_notes の要約、および粗い intent 分類と固定テンプレートに依存していました。そのため、企業ごとの差が小さい回答になったり、中国語・日本語の回答に英語の SEC 断片が混ざる問題がありました。

改良後のメインアプリでは、テキスト質問の主要データソースとして `data/rag_chunks/{SAFE_TICKER}.jsonl` を使用します。事業、製品、顧客、市場、リスク、業界、競争環境の質問はローカル 10-K chunks を優先し、年度別・項目別の財務質問は `data/financials/{SAFE_TICKER}.json`、過去株価質問は `data/prices/{SAFE_TICKER}.csv` を使用します。

構造化 query parser は intent、sub_intent、target_year、financial_fields、text_focus、section_preferences、必要なデータ種別を出力します。中国語・日本語の質問では英語の検索語に展開し、主に英語で構成されたローカル 10-K corpus から証拠を検索したうえで、最終回答をユーザーの言語で生成します。LLM は表現のためだけに使われ、ticker、年度、財務項目、事実ソースの選択はバックエンドが決定します。
