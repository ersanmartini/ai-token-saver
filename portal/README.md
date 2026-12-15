# TokenSaver Customer Portal

A working customer portal for the TokenSaver proxy: account login, live cost
analytics, all six savings features, batching, alerts, billing, and API keys.

## Run

```bash
pip install -r portal/requirements.txt
python -m portal.app.seed   # creates demo user + 30 days of demo data (idempotent)
uvicorn portal.app.main:app --port 8080
```

Open http://localhost:8080 and sign in with **demo@tokensaver.io / demo1234**,
or register a new account at `/register`.

## Features

| Page | What it does |
|---|---|
| `/dashboard` | Spend, verified savings, requests, cache hit rate, charts, recent requests, unacked alerts |
| `/analytics` | 90-day daily spend/savings, savings per feature, spend per model (`GET /api/analytics` for JSON) |
| `/features` | Toggle each savings lever: routing, prompt cache, compression, output control, semantic cache, batching |
| `/batch` | Queue non-urgent prompts for ~50%-off batch processing |
| `/alerts` | Threshold rules (e.g. daily spend) + alert history with acknowledge |
| `/billing` | Free / Starter / Growth / Enterprise plans, switch plan, invoice history |
| `/keys` | Create/revoke API keys |
| `/settings` | Profile + change password |

## Auth

PBKDF2-SHA256 password hashing (120k iterations, per-user salt), server-side
sessions in SQLite with an HttpOnly cookie (`ts_session`, 7-day expiry).

## Usage ingestion

The proxy (or any client) can report usage events to the portal:

```bash
curl -X POST http://localhost:8080/api/v1/usage \
  -H "X-Api-Key: ts_live_..." -H "Content-Type: application/json" \
  -d '{"model":"gpt-4o-mini","input_tokens":120,"output_tokens":40,"cost":0.00004,"baseline_cost":0.0004,"cache_hit":false,"feature":"routing"}'
```

Ingested events feed the analytics and are evaluated against alert rules.

## Config

| Env var | Default | Meaning |
|---|---|---|
| `PORTAL_DB` | `portal/app/portal.db` | SQLite database path |

## Tests

```bash
python -m pytest portal/tests/ -q
```
