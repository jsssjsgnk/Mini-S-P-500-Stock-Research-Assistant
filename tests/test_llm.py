from fastapi.testclient import TestClient

import app.agent as agent
import app.llm as llm
from app.main import app
from app.schemas import SourceChunk


client = TestClient(app)


class _FakeOpenAIResponse:
    output_text = "这是基于本地资料生成的中文摘要，没有包含投资建议。"


class _FakeResponses:
    def create(self, **kwargs):
        self.kwargs = kwargs
        return _FakeOpenAIResponse()


class _FakeOpenAIClient:
    def __init__(self, api_key=None, timeout=None):
        self.api_key = api_key
        self.timeout = timeout
        self.responses = _FakeResponses()


class _LanguageResponse:
    def __init__(self, output_text):
        self.output_text = output_text


class _LanguageResponses:
    def __init__(self, output_text):
        self.output_text = output_text
        self.kwargs = None

    def create(self, **kwargs):
        self.kwargs = kwargs
        return _LanguageResponse(self.output_text)


class _LanguageClient:
    output_text = ""

    def __init__(self, api_key=None, timeout=None):
        self.responses = _LanguageResponses(self.output_text)


class _FakeHTTPResponse:
    def __init__(self, payload):
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def read(self):
        import json

        return json.dumps(self.payload).encode("utf-8")


def test_generate_answer_uses_deterministic_when_llm_disabled(monkeypatch):
    monkeypatch.setenv("USE_LLM", "false")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)

    answer = llm.generate_answer(
        ticker="NVDA",
        company="Nvidia",
        question="What are the risks?",
        chunks=[SourceChunk(chunk_id="NVDA-profile-chunk-1", text="## Risk Factors\nCompetition and regulation may affect operations.", score=0.8)],
        language="en",
        intent="risk",
    )

    assert "Based on local company documents" in answer
    assert "chunk-" not in answer


def test_generate_answer_falls_back_when_openai_key_missing(monkeypatch):
    monkeypatch.setenv("USE_LLM", "true")
    monkeypatch.setenv("LLM_PROVIDER", "openai")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)

    answer = llm.generate_answer(
        ticker="NVDA",
        company="Nvidia",
        question="What are the risks?",
        chunks=[SourceChunk(chunk_id="NVDA-profile-chunk-1", text="## Risk Factors\nCompetition and regulation may affect operations.", score=0.8)],
        language="en",
        intent="risk",
    )

    assert "Based on local company documents" in answer


def test_generate_answer_falls_back_when_provider_key_missing(monkeypatch):
    monkeypatch.setenv("USE_LLM", "true")
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    answer = llm.generate_answer(
        ticker="NVDA",
        company="Nvidia",
        question="What is the business?",
        chunks=[SourceChunk(chunk_id="NVDA-profile-chunk-1", text="NVIDIA designs GPUs and CUDA software.", score=0.8)],
        language="en",
        intent="business_overview",
    )

    assert "Based on local company documents" in answer


def test_generate_answer_with_mocked_gemini(monkeypatch):
    captured = {}

    def fake_urlopen(request, timeout=30):
        captured["url"] = request.full_url
        captured["body"] = request.data.decode("utf-8")
        return _FakeHTTPResponse(
            {
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {"text": "根据本地证据，NVIDIA 的业务包括 GPU 和 CUDA 软件。"}
                            ]
                        }
                    }
                ]
            }
        )

    monkeypatch.setenv("USE_LLM", "true")
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_API_KEY", "gemini-test")
    monkeypatch.setenv("LLM_MODEL", "gemini-test-model")
    monkeypatch.setattr(llm.urllib.request, "urlopen", fake_urlopen)

    answer = llm.generate_answer(
        ticker="NVDA",
        company="Nvidia",
        question="业务",
        chunks=[SourceChunk(chunk_id="NVDA-profile-chunk-1", text="NVIDIA designs GPUs and CUDA software.", score=0.8)],
        language="zh",
        intent="business_overview",
    )

    assert answer.startswith("NVIDIA")
    assert "gemini-test-model" in captured["url"]
    assert "Use only the provided local context" in captured["body"]


def test_generate_answer_falls_back_when_bigmodel_key_missing(monkeypatch):
    monkeypatch.setenv("USE_LLM", "true")
    monkeypatch.setenv("LLM_PROVIDER", "bigmodel")
    monkeypatch.delenv("BIGMODEL_API_KEY", raising=False)

    answer = llm.generate_answer(
        ticker="NVDA",
        company="Nvidia",
        question="What is the business?",
        chunks=[SourceChunk(chunk_id="NVDA-profile-chunk-1", text="NVIDIA designs GPUs and CUDA software.", score=0.8)],
        language="en",
        intent="business_overview",
    )

    assert "Based on local company documents" in answer


def test_generate_answer_with_mocked_bigmodel(monkeypatch):
    captured = {}

    def fake_urlopen(request, timeout=30):
        captured["url"] = request.full_url
        captured["auth"] = request.headers.get("Authorization")
        captured["body"] = request.data.decode("utf-8")
        return _FakeHTTPResponse(
            {
                "choices": [
                    {
                        "message": {
                            "content": "NVIDIA 的业务包括 GPU、CUDA 软件和数据中心平台。"
                        }
                    }
                ]
            }
        )

    monkeypatch.setenv("USE_LLM", "true")
    monkeypatch.setenv("LLM_PROVIDER", "bigmodel")
    monkeypatch.setenv("BIGMODEL_API_KEY", "bigmodel-test")
    monkeypatch.setenv("LLM_MODEL", "glm-4.7-flash")
    monkeypatch.setenv("LLM_API_BASE", "https://open.bigmodel.cn/api/paas/v4")
    monkeypatch.setattr(llm.urllib.request, "urlopen", fake_urlopen)

    answer = llm.generate_answer(
        ticker="NVDA",
        company="Nvidia",
        question="业务",
        chunks=[SourceChunk(chunk_id="NVDA-profile-chunk-1", text="NVIDIA designs GPUs and CUDA software.", score=0.8)],
        language="zh",
        intent="business_overview",
    )

    assert answer == "NVIDIA 的业务包括 GPU、CUDA 软件和数据中心平台。"
    assert captured["url"] == "https://open.bigmodel.cn/api/paas/v4/chat/completions"
    assert captured["auth"] == "Bearer bigmodel-test"
    assert '"model": "glm-4.7-flash"' in captured["body"]
    assert '"thinking": {"type": "enabled"}' in captured["body"]
    assert "Use only the provided local context" in captured["body"]


def test_bigmodel_retries_without_thinking_on_http_error(monkeypatch):
    captured_bodies = []

    def fake_urlopen(request, timeout=30):
        captured_bodies.append(request.data.decode("utf-8"))
        if len(captured_bodies) == 1:
            raise llm.urllib.error.HTTPError(request.full_url, 400, "Bad Request", hdrs=None, fp=None)
        return _FakeHTTPResponse(
            {
                "choices": [
                    {
                        "message": {
                            "content": "NVIDIA 的业务包括 GPU 和 CUDA。"
                        }
                    }
                ]
            }
        )

    monkeypatch.setenv("USE_LLM", "true")
    monkeypatch.setenv("LLM_PROVIDER", "bigmodel")
    monkeypatch.setenv("BIGMODEL_API_KEY", "bigmodel-test")
    monkeypatch.setattr(llm.urllib.request, "urlopen", fake_urlopen)

    answer = llm.generate_answer(
        ticker="NVDA",
        company="Nvidia",
        question="业务",
        chunks=[SourceChunk(chunk_id="NVDA-profile-chunk-1", text="NVIDIA designs GPUs.", score=0.8)],
        language="zh",
        intent="business_overview",
    )

    assert answer == "NVIDIA 的业务包括 GPU 和 CUDA。"
    assert len(captured_bodies) == 2
    assert '"thinking"' in captured_bodies[0]
    assert '"thinking"' not in captured_bodies[1]


def test_bigmodel_http_error_uses_fallback(monkeypatch):
    def fake_urlopen(request, timeout=30):
        raise llm.urllib.error.HTTPError(request.full_url, 500, "Server Error", hdrs=None, fp=None)

    monkeypatch.setenv("USE_LLM", "true")
    monkeypatch.setenv("LLM_PROVIDER", "bigmodel")
    monkeypatch.setenv("BIGMODEL_API_KEY", "bigmodel-test")
    monkeypatch.setattr(llm.urllib.request, "urlopen", fake_urlopen)

    answer = llm.generate_answer(
        ticker="NVDA",
        company="Nvidia",
        question="What is the business?",
        chunks=[SourceChunk(chunk_id="NVDA-profile-chunk-1", text="NVIDIA designs GPUs.", score=0.8)],
        language="en",
        intent="business_overview",
    )

    assert "Based on local company documents" in answer


def test_bigmodel_answer_cleaning_removes_source_preface(monkeypatch):
    def fake_urlopen(request, timeout=30):
        return _FakeHTTPResponse(
            {
                "choices": [
                    {
                        "message": {
                            "content": "根据本地 10-K，NVIDIA 的业务包括 GPU 和 CUDA。"
                        }
                    }
                ]
            }
        )

    monkeypatch.setenv("USE_LLM", "true")
    monkeypatch.setenv("LLM_PROVIDER", "bigmodel")
    monkeypatch.setenv("BIGMODEL_API_KEY", "bigmodel-test")
    monkeypatch.setattr(llm.urllib.request, "urlopen", fake_urlopen)

    answer = llm.generate_answer(
        ticker="NVDA",
        company="Nvidia",
        question="业务",
        chunks=[SourceChunk(chunk_id="NVDA-profile-chunk-1", text="NVIDIA designs GPUs.", score=0.8)],
        language="zh",
        intent="business_overview",
    )

    forbidden = ["根据本地 10-K", "本地 10-K 片段", "根据本地证据", "chunk", "structured evidence", "local 10-K", "retrieved chunks"]
    assert answer.startswith("NVIDIA")
    assert all(term.lower() not in answer.lower() for term in forbidden)


def test_generate_answer_with_mocked_openai_compatible_provider(monkeypatch):
    captured = {}

    def fake_urlopen(request, timeout=30):
        captured["url"] = request.full_url
        captured["auth"] = request.headers.get("Authorization")
        captured["body"] = request.data.decode("utf-8")
        return _FakeHTTPResponse(
            {
                "choices": [
                    {
                        "message": {
                            "content": "Based on local evidence, NVIDIA designs GPUs and CUDA software."
                        }
                    }
                ]
            }
        )

    monkeypatch.setenv("USE_LLM", "true")
    monkeypatch.setenv("LLM_PROVIDER", "groq")
    monkeypatch.setenv("GROQ_API_KEY", "groq-test")
    monkeypatch.setenv("LLM_MODEL", "test-model")
    monkeypatch.setattr(llm.urllib.request, "urlopen", fake_urlopen)

    answer = llm.generate_answer(
        ticker="NVDA",
        company="Nvidia",
        question="What is the business?",
        chunks=[SourceChunk(chunk_id="NVDA-profile-chunk-1", text="NVIDIA designs GPUs and CUDA software.", score=0.8)],
        language="en",
        intent="business_overview",
    )

    assert "Based on local evidence" in answer
    assert "api.groq.com" in captured["url"]
    assert captured["auth"] == "Bearer groq-test"
    assert "test-model" in captured["body"]


def test_generate_answer_with_mocked_openai(monkeypatch):
    monkeypatch.setenv("USE_LLM", "true")
    monkeypatch.setenv("LLM_PROVIDER", "openai")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    monkeypatch.setattr(llm, "OpenAIClient", _FakeOpenAIClient)

    answer = llm.generate_answer(
        ticker="NVDA",
        company="Nvidia",
        question="这家公司有什么风险？",
        chunks=[SourceChunk(chunk_id="NVDA-profile-chunk-1", text="## Risk Factors\nCompetition and regulation may affect operations.", score=0.8)],
        language="zh",
        intent="risk",
    )

    assert answer == "这是基于本地资料生成的中文摘要，没有包含投资建议。"


def test_build_llm_context_excludes_placeholder_json_csv_and_respects_limit():
    chunks = [
        SourceChunk(chunk_id="NVDA-profile-chunk-1", text="Verified local text is not available and requires manual verification.", score=0.1),
        SourceChunk(
            chunk_id="NVDA-research_notes-chunk-2",
            text='## Business\nThis local note discusses competitive markets and customers. {"raw": "json"} date,open,high,low,close,adj_close,volume',
            score=0.7,
        ),
    ]

    context = llm.build_llm_context(
        ticker="NVDA",
        company="Nvidia",
        intent="industry",
        chunks=chunks,
        financial_summary=None,
        price_summary=None,
        language="en",
        max_chars=180,
    )

    assert "Verified local text is not available" not in context
    assert "date,open,high,low,close" not in context
    assert "{" not in context
    assert "}" not in context
    assert len(context) <= 180


def test_llm_context_from_evidence_includes_parsed_query_and_excludes_raw_files():
    class Parsed:
        intent = "business_overview"
        sub_intent = "what_company_does"
        target_year = None
        target_date = None
        target_month = None
        price_query_type = "full_history"
        financial_fields = None
        text_focus = ["business", "products"]
        section_preferences = ["Item 1. Business"]
        needs_text_context = True
        needs_financial_data = False
        needs_price_data = False
        language = "zh"

    evidence = {
        "company": "Nvidia",
        "ticker": "NVDA",
        "intent": "business_overview",
        "key_points": [
            {
                "point": "NVIDIA designs GPUs, CUDA software, and data center platforms.",
                "supporting_section": "Item 1. Business",
                "short_excerpt": "NVIDIA designs GPUs and CUDA software.",
            }
        ],
        "raw_json": {"secret": "do not include"},
        "raw_csv": "date,open,high,low,close",
        "debug": "internal",
    }

    context = llm.build_llm_context_from_evidence(evidence, max_chars=8000, parsed_query=Parsed())

    assert '"parsed_query"' in context
    assert '"structured_evidence"' in context
    assert '"intent": "business_overview"' in context
    assert '"language": "zh"' in context
    assert "NVIDIA designs GPUs" in context
    assert "date,open,high,low,close" not in context
    assert "do not include" not in context
    assert "internal" not in context


def test_bigmodel_prompt_contains_parsed_query_and_structured_evidence(monkeypatch):
    captured = {}

    class Parsed:
        intent = "business_overview"
        sub_intent = "what_company_does"
        target_year = None
        target_date = None
        target_month = None
        price_query_type = "full_history"
        financial_fields = None
        text_focus = ["business"]
        section_preferences = ["Item 1. Business"]
        needs_text_context = True
        needs_financial_data = False
        needs_price_data = False
        language = "zh"

    def fake_urlopen(request, timeout=30):
        captured["body"] = request.data.decode("utf-8")
        return _FakeHTTPResponse(
            {
                "choices": [
                    {
                        "message": {
                            "content": "NVIDIA 的业务包括 GPU 和 CUDA。"
                        }
                    }
                ]
            }
        )

    monkeypatch.setenv("USE_LLM", "true")
    monkeypatch.setenv("LLM_PROVIDER", "bigmodel")
    monkeypatch.setenv("BIGMODEL_API_KEY", "bigmodel-test")
    monkeypatch.setattr(llm.urllib.request, "urlopen", fake_urlopen)

    llm.generate_answer(
        ticker="NVDA",
        company="Nvidia",
        question="业务",
        chunks=[],
        language="zh",
        intent="business_overview",
        evidence={
            "intent": "business_overview",
            "key_points": [{"point": "NVIDIA designs GPUs and CUDA software."}],
            "raw_json": {"not": "sent"},
            "raw_csv": "date,open,high,low,close",
        },
        parsed_query=Parsed(),
    )

    assert "parsed_query" in captured["body"]
    assert "structured_evidence" in captured["body"]
    assert "NVIDIA designs GPUs and CUDA software" in captured["body"]
    assert "date,open,high,low,close" not in captured["body"]
    assert '"not": "sent"' not in captured["body"]


def test_llm_prompts_require_chinese_and_japanese_fluency():
    zh_system, zh_user = llm.build_llm_prompts("问题", "NVDA", "Nvidia", "zh", "risk", "Local context", None, None)
    ja_system, ja_user = llm.build_llm_prompts("質問", "NVDA", "Nvidia", "ja", "risk", "Local context", None, None)

    assert "For Chinese, write fluent Chinese" in zh_system
    assert "Requested language:\nzh" in zh_user
    assert "For Japanese, write fluent Japanese" in ja_system
    assert "Requested language:\nja" in ja_user


def test_contains_investment_advice_multilingual():
    assert llm.contains_investment_advice("you should buy this stock")
    assert llm.contains_investment_advice("你应该买入这只股票")
    assert llm.contains_investment_advice("この株は買うべきです")


def test_unsafe_llm_answer_is_replaced(monkeypatch):
    class UnsafeResponse:
        output_text = "you should buy this stock for a guaranteed return"

    class UnsafeResponses:
        def create(self, **kwargs):
            return UnsafeResponse()

    class UnsafeClient:
        def __init__(self, api_key=None, timeout=None):
            self.responses = UnsafeResponses()

    monkeypatch.setenv("USE_LLM", "true")
    monkeypatch.setenv("LLM_PROVIDER", "openai")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    monkeypatch.setattr(llm, "OpenAIClient", UnsafeClient)

    answer = llm.generate_answer(
        ticker="NVDA",
        company="Nvidia",
        question="What are the risks?",
        chunks=[SourceChunk(chunk_id="NVDA-profile-chunk-1", text="Risk factors include competition.", score=0.7)],
        language="en",
        intent="risk",
    )

    assert answer == llm.SAFE_REPLACEMENT["en"]


def test_ask_works_with_mocked_llm(monkeypatch):
    monkeypatch.setenv("USE_LLM", "true")
    monkeypatch.setenv("LLM_PROVIDER", "openai")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    monkeypatch.setattr(llm, "OpenAIClient", _FakeOpenAIClient)

    response = client.post("/ask", json={"ticker": "NVDA", "question": "这家公司有什么风险？", "language": "zh"})

    assert response.status_code == 200
    assert response.json()["answer"] == "这是基于本地资料生成的中文摘要，没有包含投资建议。"
    assert "sources" in response.json()
    assert "evaluation" in response.json()


def test_api_response_never_exposes_bigmodel_api_key(monkeypatch):
    def fake_urlopen(request, timeout=30):
        return _FakeHTTPResponse(
            {
                "choices": [
                    {
                        "message": {
                            "content": "NVIDIA 的主要风险包括产品迭代、供应链和监管合规。"
                        }
                    }
                ]
            }
        )

    secret = "bigmodel-secret-value"
    monkeypatch.setenv("USE_LLM", "true")
    monkeypatch.setenv("LLM_PROVIDER", "bigmodel")
    monkeypatch.setenv("BIGMODEL_API_KEY", secret)
    monkeypatch.setattr(llm.urllib.request, "urlopen", fake_urlopen)

    response = client.post("/ask", json={"ticker": "NVDA", "question": "主要风险", "language": "zh"})
    body = response.text

    assert response.status_code == 200
    assert secret not in body
    assert "BIGMODEL_API_KEY" not in body


def test_test_ui_hides_prompt_evidence_chunks_and_sources():
    response = client.get("/test-ui")
    html = response.text.lower()

    assert response.status_code == 200
    for forbidden in ["system_prompt", "user_prompt", "structured evidence", "retrieved chunks", "chunk_id", "sources"]:
        assert forbidden not in html


def test_irrelevant_question_does_not_call_generation(monkeypatch):
    def fail_generation(**kwargs):
        raise AssertionError("irrelevant questions should not call answer generation")

    monkeypatch.setattr(agent, "generate_answer", fail_generation)

    response = client.post("/ask", json={"ticker": "NVDA", "question": "What is the capital of France?", "language": "en"})

    assert response.status_code == 200
    assert "designed only for simple S&P 500 company research" in response.json()["answer"]


def test_chinese_mocked_answer_has_no_raw_english_sec_fragments(monkeypatch):
    monkeypatch.setenv("USE_LLM", "true")
    monkeypatch.setenv("LLM_PROVIDER", "openai")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    monkeypatch.setattr(llm, "OpenAIClient", _FakeOpenAIClient)

    response = client.post("/ask", json={"ticker": "MMM", "question": "这家公司主要风险是什么？", "language": "zh"})
    answer = response.json()["answer"]

    assert "regulation and compliance" not in answer.lower()
    assert "that, other, with" not in answer.lower()
    assert "chunk-" not in answer
    assert "{" not in answer
    assert "date,open,high,low,close" not in answer


def test_mocked_openai_chinese_answer_does_not_paste_raw_english(monkeypatch):
    class ChineseClient(_LanguageClient):
        output_text = "根据本地 10-K 证据，NVIDIA 的业务包括 GPU、CUDA 软件和数据中心平台。"

    monkeypatch.setenv("USE_LLM", "true")
    monkeypatch.setenv("LLM_PROVIDER", "openai")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    monkeypatch.setattr(llm, "OpenAIClient", ChineseClient)

    evidence = {
        "intent": "business_overview",
        "insufficient_context": False,
        "key_points": [
            {
                "point": "NVIDIA designs GPUs, CUDA software, and accelerated computing platforms for data center customers.",
                "supporting_section": "Item 1. Business",
                "filing_year": 2025,
            }
        ],
    }
    answer = llm.generate_answer(
        ticker="NVDA",
        company="Nvidia",
        question="业务",
        chunks=[],
        language="zh",
        intent="business_overview",
        evidence=evidence,
    )

    assert "NVIDIA 的业务" in answer
    assert "NVIDIA designs" not in answer
    assert "accelerated computing platforms for data center customers" not in answer


def test_mocked_openai_japanese_answer_does_not_paste_raw_english(monkeypatch):
    class JapaneseClient(_LanguageClient):
        output_text = "ローカル 10-K 証拠によると、NVIDIA は GPU、CUDA ソフトウェア、データセンター向けプラットフォームを提供しています。"

    monkeypatch.setenv("USE_LLM", "true")
    monkeypatch.setenv("LLM_PROVIDER", "openai")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    monkeypatch.setattr(llm, "OpenAIClient", JapaneseClient)

    evidence = {
        "intent": "business_overview",
        "insufficient_context": False,
        "key_points": [
            {
                "point": "NVIDIA designs GPUs, CUDA software, and accelerated computing platforms for data center customers.",
                "supporting_section": "Item 1. Business",
                "filing_year": 2025,
            }
        ],
    }
    answer = llm.generate_answer(
        ticker="NVDA",
        company="Nvidia",
        question="事業",
        chunks=[],
        language="ja",
        intent="business_overview",
        evidence=evidence,
    )

    assert "ローカル" in answer
    assert "NVIDIA designs" not in answer
    assert "accelerated computing platforms for data center customers" not in answer
