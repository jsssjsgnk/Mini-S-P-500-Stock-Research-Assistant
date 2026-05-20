# Optional LLM Setup

The app works without any LLM API key. Deterministic generation is the default and fastest mode.

## Disable LLM

```env
USE_LLM=false
```

## Enable BigModel GLM-4.7-Flash

```env
USE_LLM=true
LLM_PROVIDER=bigmodel
BIGMODEL_API_KEY=your_key_here
LLM_MODEL=glm-4.7-flash
LLM_API_BASE=https://open.bigmodel.cn/api/paas/v4
LLM_TIMEOUT_SECONDS=30
LLM_MAX_CONTEXT_CHARS=8000
```

Restart the server after editing `.env`.

## Other Providers

Supported provider names:

```text
openai
gemini
groq
openrouter
deepseek
bigmodel
ollama
```

## LLM Contract

The backend builds structured evidence before calling any provider.

The LLM receives:

- user question
- requested language
- company and ticker
- parsed query
- structured evidence
- selected short excerpts
- financial summary or price summary when relevant

The LLM does not receive:

- full 10-K filings
- full CSV files
- full financial JSON files
- all chunks
- API keys
- debug objects

The final answer is cleaned before returning to the user. It must not mention internal terms such as chunks, retrieved evidence, structured evidence, or local 10-K.
