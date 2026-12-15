import hashlib
import json
import re
import time

try:
    import redis
except ImportError:
    redis = None

import config


def _normalize(text):
    return re.sub(r"[^a-z0-9 ]", " ", text.lower()).split()


def _jaccard(a, b):
    sa, sb = set(a), set(b)
    if not sa or not sb:
        return 0.0
    return len(sa & sb) / len(sa | sb)


class ResponseCache:
    def __init__(self):
        self._exact = {}
        self._semantic = []
        self._redis = None
        if config.REDIS_URL and redis is not None:
            self._redis = redis.Redis.from_url(config.REDIS_URL, decode_responses=True)

    @staticmethod
    def exact_key(body):
        return hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()

    def get_exact(self, key):
        if self._redis:
            raw = self._redis.get(f"ts:exact:{key}")
            return json.loads(raw) if raw else None
        entry = self._exact.get(key)
        if entry and entry[0] > time.time():
            return entry[1]
        self._exact.pop(key, None)
        return None

    def set_exact(self, key, value):
        if self._redis:
            self._redis.setex(f"ts:exact:{key}", config.CACHE_TTL_SECONDS, json.dumps(value))
            return
        self._exact[key] = (time.time() + config.CACHE_TTL_SECONDS, value)

    def get_semantic(self, messages):
        text = " ".join(str(m.get("content", "")) for m in messages)
        tokens = _normalize(text)
        best, best_score = None, 0.0
        for entry in self._semantic:
            if entry[0] <= time.time():
                continue
            score = _jaccard(tokens, entry[1])
            if score > best_score:
                best, best_score = entry, score
        if best and best_score >= config.SEMANTIC_THRESHOLD:
            return best[2]
        return None

    def set_semantic(self, messages, value):
        text = " ".join(str(m.get("content", "")) for m in messages)
        self._semantic.append((time.time() + config.CACHE_TTL_SECONDS, _normalize(text), value))
        if len(self._semantic) > 1000:
            now = time.time()
            self._semantic = [e for e in self._semantic if e[0] > now][-1000:]
