# Trend Monitor

Lightweight trend radar: keyword alerts and domain digests with **DeepSeek** query expansion, multi-source collectors (X, Bilibili WBI, RSS, DDG/Bing news search), and relevance verdicts, plus in-app notifications.

**中文文档**: [docs/README.zh-CN.md](docs/README.zh-CN.md)

**Design docs (中文)**: [需求分析](docs/需求分析.md) · [方案设计](docs/方案设计.md)

## Prerequisites

```bash
cp .env.example .env
```

Set in `.env`:

- `DEEPSEEK_API_KEY` — [DeepSeek Platform](https://platform.deepseek.com/)
- Optional X search — set `SORSA_API_KEY` with a separate [Sorsa key](https://api.sorsa.io/migrate-from-twitterapi-io). It takes precedence over the legacy `TWITTERAPI_IO_API_KEY` following the TwitterAPI.io shutdown. Each expanded query or account search can consume one paid request per poll. Leave both keys unset to skip X.
- Optional: `WATCH_INTERVAL_MINUTES=30` (keyword poll interval)

## Backend

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

## Frontend

```bash
cd frontend
npm install
npm run dev
```

Open **http://127.0.0.1:5173** (API proxied to port 8000). If you see a blank page, stop duplicate Vite processes, run `cd frontend && rm -rf node_modules/.vite && npm install && npm run dev`, then hard-refresh.

## Acceptance checks

1. Under **监控管理**, add keywords and domain scopes; **toggle** keywords off without deleting; delete when needed.
2. Click **立即扫描** and confirm jobs in the log.
3. **热点流** shows stat cards, filters/sort/pagination, publish & fetch times, engagement chips (X/Bilibili) on newly ingested items.
4. Valid keys + fresh content → feed cards and notifications (SSE); clear feed or notifications via UI.
5. Re-running a scan must not duplicate alerts for the same `external_id`.

## API quick reference

| Method | Path |
|--------|------|
| GET | `/api/v1/health` · `/api/v1/stats` |
| GET/POST/PATCH/DELETE | `/api/v1/watches` · `/api/v1/watches/{id}` |
| POST / DELETE | `/api/v1/domains` · `/api/v1/domains/{id}` |
| GET/DELETE | `/api/v1/feed` · `/api/v1/feed/{id}` |
| GET/DELETE | `/api/v1/notifications` · `/api/v1/notifications/{id}` |
| POST | `/api/v1/jobs/run` `{ "job_type": "all", "token": null }` |
| GET | `/api/v1/notifications/stream` (SSE) |

Deleting a watch or domain clears foreign-key links on stored items. Clearing the feed removes `enriched_items` only; `raw_items` stay for dedup.

## Tests

```bash
cd backend && source .venv/bin/activate && pytest -q
```

## Agent Skill

Portable **Agent Skill** for on-demand hotspot scans (no local Web app or project API keys for skill-only users): install [skills/trend-monitor/](skills/trend-monitor/) into your agent’s skills directory—the folder name should stay `trend-monitor` (e.g. personal skills path for Cursor, Claude Code, or other compatible hosts).

## Notes

- Email/Webhook notifiers are stubbed; only web notifications are implemented.
- For scheduled monitoring and persistence, use the Web app and REST API under `/api/v1`.
