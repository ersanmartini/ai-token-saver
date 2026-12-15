# TokenSaver Proxy

A drop-in reverse proxy that sits between your app and any OpenAI-compatible LLM
API and cuts spend via routing, caching, context compression, and output limits.

## Run

```bash
pip install -r proxy/requirements.txt
PROVIDER_API_KEY=sk-... python -m uvicorn proxy.main:app --port 8000
```

Then point your SDK at the proxy instead of the provider:

```python
from openai import OpenAI
client = OpenAI(base_url="http://localhost:8000/v1", api_key="anything")
```

## What it does per request

1. **Cache check** — exact-hash hit returns instantly at ~zero cost; otherwise a
   semantic (token-similarity) hit above `SEMANTIC_THRESHOLD` also short-circuits.
2. **Context compression** — oldest non-system messages are dropped once the
   context exceeds `MAX_CONTEXT_CHARS`.
3. **Smart routing** — simple/short requests go to `CHEAP_MODEL` (e.g. gpt-4o-mini);
   complex keyword hits, long contexts, or large `max_tokens` stay on the default model.
4. **Output clamp** — `max_tokens` is capped at `MAX_OUTPUT_TOKENS`.
5. **Analytics** — every call is priced against a baseline (what it would have cost
   on the originally requested model) so savings are measurable.

## Endpoints

| Endpoint | Purpose |
|---|---|
| `POST /v1/chat/completions` | Proxied chat completions (drop-in) |
| `GET /stats` | Requests, cache hit rate, tokens, actual vs baseline cost, savings % |
| `GET /health` | Liveness |

## Configuration (env vars)

| Var | Default | Meaning |
|---|---|---|
| `PROVIDER_API_KEY` | — | API key for the upstream provider |
| `PROXY_BASE_URL` | `https://api.openai.com/v1` | Any OpenAI-compatible base URL |
| `DEFAULT_MODEL` | `gpt-4o` | Model for complex requests |
| `CHEAP_MODEL` | `gpt-4o-mini` | Model for simple requests |
| `MAX_OUTPUT_TOKENS` | `1024` | Hard cap on output tokens |
| `MAX_CONTEXT_CHARS` | `12000` | Context size before trimming |
| `CACHE_TTL_SECONDS` | `3600` | Cache entry lifetime |
| `SEMANTIC_THRESHOLD` | `0.92` | Similarity needed for a semantic cache hit |
| `REDIS_URL` | — | Set to use Redis for the exact cache instead of memory |

## Tests

```bash
python -m pytest proxy/tests/ -q
```
