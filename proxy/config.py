import os

PROXY_BASE_URL = os.environ.get("PROXY_BASE_URL", "https://api.openai.com/v1")
PROVIDER_API_KEY = os.environ.get("PROVIDER_API_KEY", "")
PORT = int(os.environ.get("PORT", "8000"))

DEFAULT_MODEL = os.environ.get("DEFAULT_MODEL", "gpt-4o")
CHEAP_MODEL = os.environ.get("CHEAP_MODEL", "gpt-4o-mini")

MAX_OUTPUT_TOKENS = int(os.environ.get("MAX_OUTPUT_TOKENS", "1024"))
MAX_CONTEXT_CHARS = int(os.environ.get("MAX_CONTEXT_CHARS", "12000"))

CACHE_TTL_SECONDS = int(os.environ.get("CACHE_TTL_SECONDS", "3600"))
SEMANTIC_THRESHOLD = float(os.environ.get("SEMANTIC_THRESHOLD", "0.92"))
REDIS_URL = os.environ.get("REDIS_URL", "")

PRICING_PER_1M = {
    "gpt-4o": {"input": 2.50, "output": 10.00},
    "gpt-4o-mini": {"input": 0.15, "output": 0.60},
    "claude-haiku": {"input": 0.25, "output": 1.25},
    "claude-sonnet": {"input": 3.00, "output": 15.00},
}

COMPLEX_KEYWORDS = [
    "analyze", "analysis", "reason", "reasoning", "prove", "theorem",
    "code", "debug", "refactor", "algorithm", "summarize", "summary",
    "compare", "evaluate", "strategy", "architect", "translate",
    "explain why", "step by step", "step-by-step", "essay", "report",
]
