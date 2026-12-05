# Solution Design

English summary. Full Chinese version: [solution-design.zh-CN.md](./solution-design.zh-CN.md).

## Stack

- **Backend**: FastAPI, SQLite, APScheduler, collectors (X / RSS / web search), DeepSeek via OpenAI-compatible client.
- **Frontend**: Vite, React, TanStack Query, SSE for notifications.
- **Docs & Skill**: `docs/`, `.cursor/skills/trend-monitor/SKILL.md`.

## Pipeline

Collect candidates → dedupe → DeepSeek verdict JSON → persist `enriched_items` → notify if thresholds met → expose via `/feed` and SSE.

## Key Files

- `backend/app/services/pipeline.py` — watch/domain jobs  
- `backend/app/services/deepseek.py` — AI calls  
- `backend/app/jobs/scheduler.py` — intervals  
- `frontend/src/App.tsx` — radar UI  

See the Chinese design doc for architecture diagram, API table, and risk mitigations.