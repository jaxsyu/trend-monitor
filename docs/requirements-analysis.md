# Requirements Analysis

English summary. Full Chinese version: [requirements-analysis.zh-CN.md](./requirements-analysis.zh-CN.md).

## Goals

Automatically discover trending topics and keyword-related news (e.g. LLM releases) without manual searching. Notify the user quickly while keeping the stack lightweight and agile.

## Core Features

1. **Keyword watch** — User-defined keywords; AI (DeepSeek) judges relevance and authenticity; in-app notifications on hits; deduplication by `external_id`.
2. **Domain digest** — User-defined scopes (e.g. “AI coding”); periodic aggregation and AI-generated briefings on the web UI.
3. **Notifications** — In-app only for MVP; email/Webhook reserved.
4. **Delivery** — Responsive web UI with a distinct “signal radar” visual style; Cursor Agent Skill for API automation.

## Data Sources (priority)

X via [twitterapi.io](https://twitterapi.io/) → tech RSS → Chinese RSS where available → throttled HTML web search (≥60s per keyword).

## Scheduling

- Keyword poll: **30 minutes** (`WATCH_INTERVAL_MINUTES`).
- Domain digest: per-domain interval, default **2 hours**; scheduler checks every 15 minutes.

## Out of Scope (v1)

Multi-tenant auth, real email/Webhook delivery, distributed job queues.