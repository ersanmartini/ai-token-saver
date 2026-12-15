import config


def estimate_chars(messages):
    return sum(len(str(m.get("content", ""))) for m in messages)


def compress_context(messages):
    total = estimate_chars(messages)
    if total <= config.MAX_CONTEXT_CHARS:
        return messages
    system = [m for m in messages if m.get("role") == "system"]
    rest = [m for m in messages if m.get("role") != "system"]
    kept = []
    used = sum(len(str(m.get("content", ""))) for m in system)
    for m in reversed(rest):
        n = len(str(m.get("content", "")))
        if used + n > config.MAX_CONTEXT_CHARS:
            break
        kept.append(m)
        used += n
    return system + list(reversed(kept))


def route_model(messages, requested_model=None):
    text = " ".join(str(m.get("content", "")) for m in messages).lower()
    chars = estimate_chars(messages)
    if any(k in text for k in config.COMPLEX_KEYWORDS) or chars > config.MAX_CONTEXT_CHARS // 2:
        return requested_model or config.DEFAULT_MODEL
    return config.CHEAP_MODEL


def clamp_max_tokens(max_tokens):
    if not max_tokens or max_tokens > config.MAX_OUTPUT_TOKENS:
        return config.MAX_OUTPUT_TOKENS
    return max_tokens
