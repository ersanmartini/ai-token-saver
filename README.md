# TokenSaver 🛡️₮

**The cost control plane for AI APIs.**

> Cut your AI bill by half, in one afternoon, without touching your code.

TokenSaver is a drop-in optimization proxy that sits between your applications and LLM provider APIs (OpenAI, Anthropic, Google, Mistral). It automatically routes, caches, and compresses every LLM call — delivering **40–70% verified savings** with a one-day integration and zero code changes.

## This repository

- `index.html` — the marketing website (no build step, no dependencies). Open it directly in a browser, or serve it with any static host (GitHub Pages, Netlify, Vercel, S3).
- `proxy/` — a working reference implementation of the proxy: a drop-in FastAPI gateway with smart routing, semantic caching, context compression, and savings analytics. See [proxy/README.md](proxy/README.md).
- `portal/` — the customer portal: working login, dashboard, cost analytics, feature toggles, batching, alerts, billing, and API keys. See [portal/README.md](portal/README.md).

## How it works

```
Customer Application
        ↓
TokenSaver Proxy  (drop-in SDK / gateway — change one base URL)
        ↓
Model Router  →  small model vs. large model per request
        ↓
LLM Provider APIs
        ↓
Cost Analytics & Alerts  →  verified savings, per feature / per customer
```

**Core savings levers**

| Feature | Savings |
|---|---|
| Smart routing | up to 90% per call |
| Automatic prompt caching | 50–90% off cached tokens |
| Context compression | smaller bills, same answers |
| Output control | fewer output tokens |
| Semantic response cache | near-zero cost on cache hits |
| Batching agent | ~50% off batched work |

## Pricing

| Plan | Price | Success fee |
|---|---|---|
| Free | $0 — 50k req/mo, analytics only | — |
| Starter | $99/mo | 10% of verified savings |
| Growth | $499/mo | 10% of verified savings |
| Enterprise | from $2,500/mo | 5–8% negotiated |

We only earn when the analytics prove savings — you always keep ≥10x our fee.

## One-line pitch

"TokenSaver is the cost control plane for AI APIs: a drop-in proxy that automatically routes, caches, and compresses every LLM call, cutting AI bills 40–70% and taking a small share of verified savings."
