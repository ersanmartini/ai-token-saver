import os
import sys
import time

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import config
from cache import ResponseCache
from router import clamp_max_tokens, compress_context, route_model

app = FastAPI(title="TokenSaver Proxy")
cache = ResponseCache()

stats = {
    "requests": 0,
    "cache_hits": 0,
    "input_tokens": 0,
    "output_tokens": 0,
    "actual_cost": 0.0,
    "baseline_cost": 0.0,
    "routed_cheap": 0,
}


def _price(model, input_tokens, output_tokens):
    p = config.PRICING_PER_1M.get(model, config.PRICING_PER_1M[config.DEFAULT_MODEL])
    return (input_tokens * p["input"] + output_tokens * p["output"]) / 1_000_000


def _usage(data):
    u = data.get("usage", {})
    return u.get("prompt_tokens", 0), u.get("completion_tokens", 0)


@app.post("/v1/chat/completions")
async def chat_completions(request: Request):
    body = await request.json()
    messages = body.get("messages", [])

    stats["requests"] += 1

    cached = cache.get_exact(cache.exact_key(body)) or cache.get_semantic(messages)
    if cached:
        stats["cache_hits"] += 1
        cached = dict(cached)
        cached["x-tokensaver"] = "cache-hit"
        return JSONResponse(cached)

    messages = compress_context(messages)
    model = route_model(messages, body.get("model"))
    if model == config.CHEAP_MODEL:
        stats["routed_cheap"] += 1

    out = dict(body)
    out["messages"] = messages
    out["model"] = model
    out["max_tokens"] = clamp_max_tokens(body.get("max_tokens"))

    async with httpx.AsyncClient(timeout=120) as client:
        resp = await client.post(
            f"{config.PROXY_BASE_URL}/chat/completions",
            json=out,
            headers={"Authorization": f"Bearer {config.PROVIDER_API_KEY}"},
        )
    data = resp.json()
    if resp.status_code >= 400:
        return JSONResponse(data, status_code=resp.status_code)

    in_t, out_t = _usage(data)
    stats["input_tokens"] += in_t
    stats["output_tokens"] += out_t
    stats["actual_cost"] += _price(model, in_t, out_t)
    baseline_model = body.get("model") or config.DEFAULT_MODEL
    stats["baseline_cost"] += _price(baseline_model, in_t, out_t)

    data["x-tokensaver"] = f"routed:{model}"
    cache.set_exact(cache.exact_key(out), data)
    cache.set_semantic(messages, data)
    return JSONResponse(data)


@app.get("/stats")
async def get_stats():
    saved = stats["baseline_cost"] - stats["actual_cost"]
    pct = (saved / stats["baseline_cost"] * 100) if stats["baseline_cost"] else 0.0
    return {
        **stats,
        "estimated_savings": round(saved, 6),
        "savings_percent": round(pct, 2),
        "cache_hit_rate": round(stats["cache_hits"] / stats["requests"] * 100, 2) if stats["requests"] else 0.0,
    }


@app.get("/health")
async def health():
    return {"status": "ok", "ts": time.time()}
