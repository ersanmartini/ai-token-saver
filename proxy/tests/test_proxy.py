import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import config
from cache import ResponseCache
from router import clamp_max_tokens, compress_context, route_model

SIMPLE = [{"role": "user", "content": "hi"}]
COMPLEX = [{"role": "user", "content": "Analyze this dataset and explain why the trend changed"}]


def test_route_simple_to_cheap():
    assert route_model(SIMPLE) == config.CHEAP_MODEL


def test_route_complex_to_default():
    assert route_model(COMPLEX) == config.DEFAULT_MODEL


def test_route_long_context_to_default():
    long = [{"role": "user", "content": "x" * (config.MAX_CONTEXT_CHARS)}]
    assert route_model(long) == config.DEFAULT_MODEL


def test_clamp_max_tokens():
    assert clamp_max_tokens(99999) == config.MAX_OUTPUT_TOKENS
    assert clamp_max_tokens(100) == 100
    assert clamp_max_tokens(None) == config.MAX_OUTPUT_TOKENS


def test_compress_context_trims_oldest():
    msgs = [{"role": "system", "content": "sys"}]
    msgs += [{"role": "user", "content": "old" * 100}]
    msgs += [{"role": "assistant", "content": "ans"}]
    msgs += [{"role": "user", "content": "new question"}]
    config.MAX_CONTEXT_CHARS = 60
    try:
        out = compress_context(msgs)
        assert out[-1]["content"] == "new question"
        assert all("old" * 100 not in m["content"] for m in out)
    finally:
        config.MAX_CONTEXT_CHARS = 12000


def test_exact_cache_roundtrip():
    c = ResponseCache()
    body = {"messages": SIMPLE, "model": "gpt-4o"}
    k = c.exact_key(body)
    assert c.get_exact(k) is None
    c.set_exact(k, {"ok": True})
    assert c.get_exact(k) == {"ok": True}


def test_semantic_cache_hit():
    c = ResponseCache()
    c.set_semantic(SIMPLE, {"ok": True})
    similar = [{"role": "user", "content": "hi"}]
    assert c.get_semantic(similar) == {"ok": True}
    different = [{"role": "user", "content": "completely different topic about quantum physics"}]
    assert c.get_semantic(different) is None
