# mini-sp500-stock-agent 日本語説明

これは FastAPI を使った教育用デモプロジェクトです。ローカルの S&P 500 構成銘柄データを使い、簡易的な株式リサーチ Agent を実装しています。

通常の FastAPI 実行時には `data/` 配下のローカルファイルのみを読み込みます。SEC、Yahoo Finance、yfinance、リアルタイム市場 API、Web スクレイピングは実行しません。

本プロジェクトは授業用デモであり、投資助言、売買推奨、保有推奨、目標株価、取引シグナル、将来株価予測を提供しません。

## 起動方法

```bash
pip install -r requirements.txt
uvicorn app.main:app --reload
```

開くページ：

- API ドキュメント：`http://127.0.0.1:8000/docs`
- テスト UI：`http://127.0.0.1:8000/test-ui`

テスト UI には次の内容だけを表示します。

- 回答
- 免責事項

API の `/ask` レスポンスには、検証用として `sources` と `evaluation` が残ります。

## 主な機能

- 約 503 件の S&P 500 ticker レコードに対応。
- ticker、企業名、略称、セクター、業種で検索可能。
- 事業、製品、顧客、リスク、業界、競争環境の質問はローカル 10-K RAG chunks を優先。
- 財務年度、財務項目、財務トレンドの質問はローカル financial JSON を使用。
- 過去株価と月指定の株価質問はローカル price CSV を使用。
- 英語、中国語、日本語に対応。
- デフォルトは deterministic なローカル回答生成。
- 任意で LLM を利用できますが、LLM はバックエンドが構築した構造化証拠を自然文に整えるだけです。

## ドキュメント

詳細ドキュメントは [docs/INDEX.md](docs/INDEX.md) に整理されています。

- [Architecture](docs/ARCHITECTURE.md)
- [Features](docs/FEATURES.md)
- [Data Layout](docs/DATA_LAYOUT.md)
- [LLM Setup](docs/LLM_SETUP.md)
- [Development](docs/DEVELOPMENT.md)
