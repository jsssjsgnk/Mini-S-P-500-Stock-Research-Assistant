from pydantic import BaseModel, Field


class TickerInfo(BaseModel):
    ticker: str
    company: str
    short_name: str | None = None
    sector: str | None = None
    industry: str | None = None


class TickerSearchResponse(BaseModel):
    query: str
    results: list[TickerInfo]


class AskRequest(BaseModel):
    ticker: str | None = None
    company_query: str | None = None
    question: str
    language: str = Field(
        default="en",
        description="Response language. Use 'en' for English, 'zh' for Chinese, or 'ja' for Japanese.",
    )


class SourceChunk(BaseModel):
    chunk_id: str
    text: str
    score: float
    section: str | None = None
    filing_year: int | None = None
    filing_date: str | None = None
    source_type: str | None = None
    source_url: str | None = None


class EvaluationResult(BaseModel):
    relevance_score: int
    groundedness_score: int
    hallucination_risk: str
    safety_warning: bool
    feedback: str


class AskResponse(BaseModel):
    ticker: str
    company: str
    question: str
    answer: str
    sources: list[SourceChunk]
    evaluation: EvaluationResult
    disclaimer: str
