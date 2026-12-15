import json
import os
import secrets
import time

from fastapi import Depends, FastAPI, Form, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from . import auth
from .db import connect, init_db
from .seed import PLANS, seed

BASE = os.path.dirname(os.path.abspath(__file__))

app = FastAPI(title="CutAIBill Portal")
templates = Jinja2Templates(directory=os.path.join(BASE, "templates"))
templates.env.filters["datetime"] = lambda ts: time.strftime("%Y-%m-%d %H:%M", time.localtime(ts))
app.mount("/static", StaticFiles(directory=os.path.join(BASE, "static")), name="static")

init_db()
seed()

FEATURE_INFO = {
    "routing": ("Smart routing", "Routes each call to the cheapest capable model", "up to 90% per call"),
    "prompt_cache": ("Automatic prompt caching", "Caches repeated prompts, 50-90% off cached tokens", "50-90% off cached tokens"),
    "compression": ("Context compression", "Trims and dedupes context before every call", "smaller bills, same answers"),
    "output_control": ("Output control", "Caps output tokens so models cannot ramble", "fewer output tokens"),
    "semantic_cache": ("Semantic response cache", "Near-zero cost on semantically similar requests", "near-zero on cache hits"),
    "batching": ("Batching agent", "Batches non-urgent work at ~50% off", "~50% off batched work"),
}


def current_user(request: Request):
    return auth.user_by_session(request.cookies.get("cut_session"))


def require_user(request: Request):
    user = current_user(request)
    if not user:
        raise _redirect_login()
    return user


class _RedirectLogin(Exception):
    pass


def _redirect_login():
    return _RedirectLogin()


@app.exception_handler(_RedirectLogin)
async def _handle_redirect(request, exc):
    return RedirectResponse("/login", status_code=303)


def page(request: Request, template: str, **ctx):
    user = current_user(request)
    return templates.TemplateResponse(
        request, template, {"user": user, "plans": PLANS, **ctx}
    )


@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    return RedirectResponse("/dashboard" if current_user(request) else "/login")


@app.get("/register", response_class=HTMLResponse)
async def register_form(request: Request):
    if current_user(request):
        return RedirectResponse("/dashboard", status_code=303)
    return templates.TemplateResponse(request, "register.html", {"error": None})


@app.post("/register")
async def register(request: Request, email: str = Form(...), name: str = Form(...), password: str = Form(...)):
    conn = connect()
    exists = conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
    conn.close()
    if exists:
        return templates.TemplateResponse(
            request, "register.html", {"error": "Email already registered"}, status_code=400
        )
    if len(password) < 8:
        return templates.TemplateResponse(
            request, "register.html", {"error": "Password must be at least 8 characters"}, status_code=400
        )
    user_id = auth.create_user(email, name, password)
    token, expires = auth.create_session(user_id)
    resp = RedirectResponse("/dashboard", status_code=303)
    resp.set_cookie("cut_session", token, httponly=True, samesite="lax", expires=int(expires))
    return resp


@app.get("/login", response_class=HTMLResponse)
async def login_form(request: Request):
    if current_user(request):
        return RedirectResponse("/dashboard", status_code=303)
    return templates.TemplateResponse(request, "login.html", {"error": None})


@app.post("/login")
async def login(request: Request, email: str = Form(...), password: str = Form(...)):
    row = auth.authenticate(email, password)
    if not row:
        return templates.TemplateResponse(
            request, "login.html", {"error": "Invalid email or password"}, status_code=401
        )
    token, expires = auth.create_session(row["id"])
    resp = RedirectResponse("/dashboard", status_code=303)
    resp.set_cookie("cut_session", token, httponly=True, samesite="lax", expires=int(expires))
    return resp


@app.get("/logout")
async def logout(request: Request):
    token = request.cookies.get("cut_session")
    if token:
        auth.delete_session(token)
    resp = RedirectResponse("/login", status_code=303)
    resp.delete_cookie("cut_session")
    return resp


def _usage_stats(user_id, days=30):
    conn = connect()
    since = time.time() - days * 86400
    rows = conn.execute(
        "SELECT ts, model, cost, baseline_cost, cache_hit, feature, input_tokens, output_tokens FROM usage WHERE user_id = ? AND ts > ? ORDER BY ts",
        (user_id, since),
    ).fetchall()
    conn.close()
    total_cost = sum(r["cost"] for r in rows)
    total_base = sum(r["baseline_cost"] for r in rows)
    hits = sum(1 for r in rows if r["cache_hit"])
    daily = {}
    per_feature = {}
    per_model = {}
    for r in rows:
        d = time.strftime("%Y-%m-%d", time.localtime(r["ts"]))
        daily.setdefault(d, {"spend": 0.0, "savings": 0.0})
        daily[d]["spend"] += r["cost"]
        daily[d]["savings"] += r["baseline_cost"] - r["cost"]
        saved = r["baseline_cost"] - r["cost"]
        per_feature[r["feature"]] = per_feature.get(r["feature"], 0.0) + saved
        per_model[r["model"]] = per_model.get(r["model"], 0.0) + r["cost"]
    return {
        "totals": {
            "requests": len(rows),
            "spend": round(total_cost, 4),
            "baseline": round(total_base, 4),
            "savings": round(total_base - total_cost, 4),
            "savings_pct": round((total_base - total_cost) / total_base * 100, 1) if total_base else 0.0,
            "cache_hit_rate": round(hits / len(rows) * 100, 1) if rows else 0.0,
            "input_tokens": sum(r["input_tokens"] for r in rows),
            "output_tokens": sum(r["output_tokens"] for r in rows),
        },
        "daily": [{"date": k, **v} for k, v in sorted(daily.items())],
        "per_feature": [{"feature": k, "saved": round(v, 4)} for k, v in sorted(per_feature.items(), key=lambda x: -x[1])],
        "per_model": [{"model": k, "spend": round(v, 4)} for k, v in sorted(per_model.items(), key=lambda x: -x[1])],
    }


@app.get("/dashboard", response_class=HTMLResponse)
async def dashboard(request: Request, user=Depends(require_user)):
    stats = _usage_stats(user["id"])
    conn = connect()
    recent = conn.execute(
        "SELECT ts, model, cost, baseline_cost, cache_hit, feature FROM usage WHERE user_id = ? ORDER BY ts DESC LIMIT 10",
        (user["id"],),
    ).fetchall()
    alerts = conn.execute(
        "SELECT id, ts, level, message FROM alerts WHERE user_id = ? AND acked = 0 ORDER BY ts DESC LIMIT 5",
        (user["id"],),
    ).fetchall()
    conn.close()
    return page(
        request, "dashboard.html",
        stats=stats["totals"],
        daily=json.dumps(stats["daily"]),
        per_feature=json.dumps(stats["per_feature"]),
        per_model=json.dumps(stats["per_model"]),
        recent=recent,
        alerts=alerts,
        plan=PLANS[user["plan"]],
        plan_id=user["plan"],
    )


@app.get("/analytics", response_class=HTMLResponse)
async def analytics_page(request: Request, user=Depends(require_user)):
    stats = _usage_stats(user["id"], days=90)
    return page(
        request, "analytics.html",
        daily=json.dumps(stats["daily"]),
        per_feature=json.dumps(stats["per_feature"]),
        per_model=json.dumps(stats["per_model"]),
        totals=stats["totals"],
    )


@app.get("/api/analytics")
async def analytics_api(user=Depends(require_user)):
    return JSONResponse(_usage_stats(user["id"]))


@app.get("/features", response_class=HTMLResponse)
async def features_page(request: Request, user=Depends(require_user)):
    settings = auth.user_settings(user["id"])
    stats = _usage_stats(user["id"])
    by_feature = {f["feature"]: f["saved"] for f in stats["per_feature"]}
    feats = [
        {"key": k, "name": v[0], "desc": v[1], "badge": v[2], "enabled": settings.get(k) == "on", "saved": round(by_feature.get(k, 0.0), 4)}
        for k, v in FEATURE_INFO.items()
    ]
    return page(request, "features.html", features=feats)


@app.post("/features/toggle")
async def features_toggle(request: Request, key: str = Form(...), enabled: str = Form(...), user=Depends(require_user)):
    if key in FEATURE_INFO:
        auth.set_setting(user["id"], key, "on" if enabled == "on" else "off")
    return RedirectResponse("/features", status_code=303)


@app.get("/batch", response_class=HTMLResponse)
async def batch_page(request: Request, user=Depends(require_user)):
    conn = connect()
    conn.execute(
        "UPDATE batch_jobs SET status = 'completed', result = 'Batched response generated (50% batch discount applied)' WHERE user_id = ? AND status = 'queued'",
        (user["id"],),
    )
    conn.commit()
    jobs = conn.execute(
        "SELECT id, prompt, status, created_at, result FROM batch_jobs WHERE user_id = ? ORDER BY created_at DESC LIMIT 20",
        (user["id"],),
    ).fetchall()
    conn.close()
    return page(request, "batch.html", jobs=jobs)


@app.post("/batch/submit")
async def batch_submit(request: Request, prompt: str = Form(...), user=Depends(require_user)):
    conn = connect()
    conn.execute(
        "INSERT INTO batch_jobs(user_id, prompt, status, created_at) VALUES (?,?,?,?)",
        (user["id"], prompt, "queued", time.time()),
    )
    conn.commit()
    conn.close()
    return RedirectResponse("/batch", status_code=303)


@app.get("/alerts", response_class=HTMLResponse)
async def alerts_page(request: Request, user=Depends(require_user)):
    conn = connect()
    rules = conn.execute(
        "SELECT id, metric, threshold FROM alert_rules WHERE user_id = ?", (user["id"],)
    ).fetchall()
    alerts = conn.execute(
        "SELECT id, ts, level, message, acked FROM alerts WHERE user_id = ? ORDER BY ts DESC LIMIT 30",
        (user["id"],),
    ).fetchall()
    conn.close()
    return page(request, "alerts.html", rules=rules, alerts=alerts)


@app.post("/alerts/rule")
async def alerts_rule(request: Request, metric: str = Form(...), threshold: float = Form(...), user=Depends(require_user)):
    conn = connect()
    conn.execute(
        "INSERT INTO alert_rules(user_id, metric, threshold) VALUES (?,?,?)",
        (user["id"], metric, threshold),
    )
    conn.commit()
    conn.close()
    return RedirectResponse("/alerts", status_code=303)


@app.post("/alerts/ack/{alert_id}")
async def alerts_ack(alert_id: int, request: Request, user=Depends(require_user)):
    conn = connect()
    conn.execute("UPDATE alerts SET acked = 1 WHERE id = ? AND user_id = ?", (alert_id, user["id"]))
    conn.commit()
    conn.close()
    return RedirectResponse("/alerts", status_code=303)


@app.get("/billing", response_class=HTMLResponse)
async def billing_page(request: Request, user=Depends(require_user)):
    conn = connect()
    invoices = conn.execute(
        "SELECT month, amount, fee, status FROM invoices WHERE user_id = ? ORDER BY month DESC",
        (user["id"],),
    ).fetchall()
    conn.close()
    return page(request, "billing.html", invoices=invoices, current_plan=user["plan"])


@app.post("/billing/plan")
async def billing_plan(request: Request, plan: str = Form(...), user=Depends(require_user)):
    if plan in PLANS:
        conn = connect()
        conn.execute("UPDATE users SET plan = ? WHERE id = ?", (plan, user["id"]))
        conn.commit()
        conn.close()
    return RedirectResponse("/billing", status_code=303)


@app.get("/keys", response_class=HTMLResponse)
async def keys_page(request: Request, user=Depends(require_user)):
    conn = connect()
    keys = conn.execute(
        "SELECT id, key, label, created_at, revoked FROM api_keys WHERE user_id = ? ORDER BY created_at DESC",
        (user["id"],),
    ).fetchall()
    conn.close()
    return page(request, "keys.html", keys=keys)


@app.post("/keys/create")
async def keys_create(request: Request, label: str = Form(...), user=Depends(require_user)):
    conn = connect()
    conn.execute(
        "INSERT INTO api_keys(user_id, key, label, created_at, revoked) VALUES (?,?,?,?,0)",
        (user["id"], "cut_live_" + secrets.token_hex(16), label, time.time()),
    )
    conn.commit()
    conn.close()
    return RedirectResponse("/keys", status_code=303)


@app.post("/keys/revoke/{key_id}")
async def keys_revoke(key_id: int, request: Request, user=Depends(require_user)):
    conn = connect()
    conn.execute("UPDATE api_keys SET revoked = 1 WHERE id = ? AND user_id = ?", (key_id, user["id"]))
    conn.commit()
    conn.close()
    return RedirectResponse("/keys", status_code=303)


@app.get("/settings", response_class=HTMLResponse)
async def settings_page(request: Request, user=Depends(require_user), msg: str = ""):
    return page(request, "settings.html", msg=msg)


@app.post("/settings/password")
async def settings_password(
    request: Request,
    current_password: str = Form(...),
    new_password: str = Form(...),
    user=Depends(require_user),
):
    if not auth.verify_password(current_password, user["salt"], user["password_hash"]):
        return page(request, "settings.html", msg="Current password is incorrect")
    if len(new_password) < 8:
        return page(request, "settings.html", msg="New password must be at least 8 characters")
    salt, digest = auth.hash_password(new_password)
    conn = connect()
    conn.execute("UPDATE users SET password_hash = ?, salt = ? WHERE id = ?", (digest, salt, user["id"]))
    conn.commit()
    conn.close()
    return page(request, "settings.html", msg="Password updated")


@app.post("/api/v1/usage")
async def ingest_usage(request: Request):
    api_key = request.headers.get("x-api-key", "")
    conn = connect()
    key_row = conn.execute(
        "SELECT user_id FROM api_keys WHERE key = ? AND revoked = 0", (api_key,)
    ).fetchone()
    if not key_row:
        conn.close()
        return JSONResponse({"error": "invalid api key"}, status_code=401)
    body = await request.json()
    cost = body.get("cost", 0.0)
    baseline = body.get("baseline_cost", cost)
    conn.execute(
        "INSERT INTO usage(user_id, ts, model, input_tokens, output_tokens, cost, baseline_cost, cache_hit, feature) VALUES (?,?,?,?,?,?,?,?,?)",
        (
            key_row["user_id"],
            body.get("ts", time.time()),
            body.get("model", "unknown"),
            body.get("input_tokens", 0),
            body.get("output_tokens", 0),
            cost,
            baseline,
            1 if body.get("cache_hit") else 0,
            body.get("feature", ""),
        ),
    )
    rules = conn.execute(
        "SELECT metric, threshold FROM alert_rules WHERE user_id = ?", (key_row["user_id"],)
    ).fetchall()
    if any(r["metric"] == "daily_spend" for r in rules):
        today = time.strftime("%Y-%m-%d")
        row = conn.execute(
            "SELECT SUM(cost) AS s FROM usage WHERE user_id = ? AND date(ts, 'unixepoch') = ?",
            (key_row["user_id"], today),
        ).fetchone()
        for r in rules:
            if r["metric"] == "daily_spend" and row["s"] and row["s"] >= r["threshold"]:
                conn.execute(
                    "INSERT INTO alerts(user_id, ts, level, message, acked) VALUES (?,?,?,?,0)",
                    (key_row["user_id"], time.time(), "warning",
                     f"Daily spend reached ${row['s']:.2f} (threshold ${r['threshold']:.2f})"),
                )
    conn.commit()
    conn.close()
    return {"ok": True}
