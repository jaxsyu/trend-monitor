---
name: trend-monitor
description: >-
  Operate the Trend Monitor (热点雷达) local API: add keyword watches, domain scopes,
  trigger collection jobs, and read in-app notifications. Use when the user asks
  to monitor AI/news hotspots or run trend-monitor in this repository.
---

# Trend Monitor Agent Skill

## When to use

- User wants to add/remove keyword watches or domain hotspots
- User asks to run a scan immediately or check notification results
- User references `trend-monitor` Web UI or `/api/v1` endpoints

## Prerequisites

1. Backend running: `cd backend && source .venv/bin/activate && uvicorn app.main:app --port 8000`
2. Environment in project root `.env`:
   - `DEEPSEEK_API_KEY`
   - `TWITTERAPI_IO_API_KEY`
   - `WATCH_INTERVAL_MINUTES=30` (optional)

## Workflows

### Add keyword watch

```bash
curl -s -X POST http://127.0.0.1:8000/api/v1/watches \
  -H 'Content-Type: application/json' \
  -d '{"keyword":"DeepSeek"}'
```

### Remove keyword watch

```bash
curl -s -X DELETE http://127.0.0.1:8000/api/v1/watches/{id}
```

### Add domain digest scope

```bash
curl -s -X POST http://127.0.0.1:8000/api/v1/domains \
  -H 'Content-Type: application/json' \
  -d '{"name":"AI 编程","query_scope":"AI coding agents IDE","interval_minutes":120}'
```

### Remove domain

```bash
curl -s -X DELETE http://127.0.0.1:8000/api/v1/domains/{id}
```

### Trigger scan now

```bash
curl -s -X POST http://127.0.0.1:8000/api/v1/jobs/run \
  -H 'Content-Type: application/json' \
  -d '{"job_type":"all"}'
```

If `JOB_TRIGGER_TOKEN` is set, include `"token":"..."` in the JSON body.

### Read notifications

```bash
curl -s http://127.0.0.1:8000/api/v1/notifications
```

### Health / last jobs

```bash
curl -s http://127.0.0.1:8000/api/v1/health
curl -s http://127.0.0.1:8000/api/v1/jobs
```

## Notes

- Scheduled keyword polling defaults to **30 minutes**; domain digests respect per-domain `interval_minutes`.
- AI verdict uses DeepSeek JSON mode; items below relevance/authenticity thresholds do not notify.
- Email notifications are reserved; only in-app notifications are implemented.