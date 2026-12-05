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
- `TWITTERAPI_IO_API_KEY` — [twitterapi.io](https://twitterapi.io/)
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

1. Under **监控管理**, add and **delete** keywords and domain scopes.
2. Click **立即扫描** and confirm jobs in the log.
3. Valid keys + fresh content → cards on the feed and notifications (SSE).
4. Re-running a scan must not duplicate alerts for the same `external_id`.

## API quick reference

| Method | Path |
|--------|------|
| GET | `/api/v1/health` |
| POST / DELETE | `/api/v1/watches` · `/api/v1/watches/{id}` |
| POST / DELETE | `/api/v1/domains` · `/api/v1/domains/{id}` |
| POST | `/api/v1/jobs/run` `{ "job_type": "all", "token": null }` |
| GET | `/api/v1/notifications/stream` (SSE) |

Deleting a watch or domain clears foreign-key links on stored items; historical feed rows are kept.

## Tests

```bash
cd backend && source .venv/bin/activate && pytest -q
```

## Notes

- Email/Webhook notifiers are stubbed; only web notifications are implemented.
- Cursor Agent Skill is out of scope for the current phase; use REST API under `/api/v1` instead.