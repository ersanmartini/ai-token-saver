import random
import time

from .auth import create_user
from .db import connect

random.seed(42)

FEATURES = [
    ("routing", 0.45),
    ("prompt_cache", 0.25),
    ("semantic_cache", 0.15),
    ("compression", 0.10),
    ("output_control", 0.05),
]

MODELS = [("gpt-4o", 2.50, 10.00), ("gpt-4o-mini", 0.15, 0.60), ("claude-haiku", 0.25, 1.25)]

PLANS = {
    "free": {"name": "Free", "price": 0, "fee": 0.0},
    "starter": {"name": "Starter", "price": 99, "fee": 0.10},
    "growth": {"name": "Growth", "price": 499, "fee": 0.10},
    "enterprise": {"name": "Enterprise", "price": 2500, "fee": 0.06},
}


def seed():
    conn = connect()
    exists = conn.execute("SELECT COUNT(*) AS c FROM users").fetchone()["c"]
    if exists:
        conn.close()
        return False
    conn.close()

    user_id = create_user("demo@tokensaver.io", "Demo User", "demo1234", plan="growth")

    conn = connect()
    now = time.time()
    day = 86400
    for d in range(30):
        ts_day = now - (29 - d) * day
        n = random.randint(40, 120)
        for _ in range(n):
            ts = ts_day + random.uniform(0, day)
            model, pin, pout = random.choice(MODELS)
            in_t = random.randint(50, 2000)
            out_t = random.randint(20, 800)
            cost = (in_t * pin + out_t * pout) / 1_000_000
            baseline = cost * random.uniform(1.4, 2.8)
            cache_hit = 1 if random.random() < 0.35 else 0
            feature, _ = random.choices(FEATURES, weights=[f[1] for f in FEATURES])[0]
            conn.execute(
                "INSERT INTO usage(user_id, ts, model, input_tokens, output_tokens, cost, baseline_cost, cache_hit, feature) VALUES (?,?,?,?,?,?,?,?,?)",
                (user_id, ts, model, in_t, out_t, cost, baseline, cache_hit, feature),
            )

    conn.execute(
        "INSERT INTO alert_rules(user_id, metric, threshold) VALUES (?,?,?)",
        (user_id, "daily_spend", 50.0),
    )
    conn.execute(
        "INSERT INTO alerts(user_id, ts, level, message, acked) VALUES (?,?,?,?,?)",
        (user_id, now - 2 * day, "warning", "Daily spend reached $48.20 (threshold $50.00)", 0),
    )
    conn.execute(
        "INSERT INTO alerts(user_id, ts, level, message, acked) VALUES (?,?,?,?,?)",
        (user_id, now - 9 * day, "info", "Semantic cache hit rate above 30% this week", 1),
    )

    for m in range(3):
        month = time.strftime("%Y-%m", time.localtime(now - m * 30 * day))
        spend = random.uniform(300, 900)
        conn.execute(
            "INSERT INTO invoices(user_id, month, amount, fee, status) VALUES (?,?,?,?,?)",
            (user_id, month, spend, spend * PLANS["growth"]["fee"] + PLANS["growth"]["price"], "paid"),
        )

    import secrets

    conn.execute(
        "INSERT INTO api_keys(user_id, key, label, created_at, revoked) VALUES (?,?,?,?,?)",
        (user_id, "ts_live_" + secrets.token_hex(16), "production", now - 20 * day, 0),
    )
    conn.commit()
    conn.close()
    return True


if __name__ == "__main__":
    from .db import init_db

    init_db()
    print("seeded" if seed() else "already seeded")
