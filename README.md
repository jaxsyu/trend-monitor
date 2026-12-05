# Trend Monitor

Lightweight trend radar: keyword alerts and domain digests with **DeepSeek** verdicts (relevance + authenticity) and in-app notifications.

**中文文档**: [docs/README.zh-CN.md](docs/README.zh-CN.md)

**Design docs**: [Requirements (EN)](docs/requirements-analysis.md) · [Requirements (中文)](docs/requirements-analysis.zh-CN.md) · [Solution design (EN)](docs/solution-design.md) · [方案设计 (中文)](docs/solution-design.zh-CN.md)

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

Open **http://127.0.0.1:5173** (API proxied to port 8000).

## Acceptance checks

1. Add keywords and a domain under **哨所配置 / Outpost**.
2. Click **立即扫描 / Scan now** and confirm jobs in the log.
3. Valid keys + fresh content → cards on the radar feed and notifications (SSE).
4. Re-running a scan must not duplicate alerts for the same `external_id`.

## API quick reference

| Method | Path |
|--------|------|
| GET | `/api/v1/health` |
| POST | `/api/v1/watches` `{ "keyword": "..." }` |
| POST | `/api/v1/domains` `{ "name", "query_scope", "interval_minutes" }` |
| POST | `/api/v1/jobs/run` `{ "job_type": "all" }` (`watch` / `domain` also supported) |
| GET | `/api/v1/notifications/stream` (SSE) |

## Tests

```bash
cd backend && source .venv/bin/activate && pytest -q
```

## Notes

- Email/Webhook notifiers are stubbed; only web notifications are implemented.
- Agent Skill: [.cursor/skills/trend-monitor/SKILL.md](.cursor/skills/trend-monitor/SKILL.md)