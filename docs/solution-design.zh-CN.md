# 方案设计

## 架构概览

```mermaid
flowchart LR
  subgraph client [Web]
    UI[Vite_React]
  end
  subgraph server [Backend]
    API[FastAPI]
    JOB[APScheduler]
    AI[DeepSeek_Client]
    COL[Collectors]
    DB[(SQLite)]
  end
  UI -->|REST_SSE| API
  JOB --> COL
  COL --> AI
  COL --> DB
  API --> DB
  AI --> DeepSeek[DeepSeek_API]
  COL --> XApi[twitterapi.io]
  COL --> RSS[RSS]
  COL --> Search[Web_Search]
```

## 技术选型

| 层级 | 选型 | 说明 |
|------|------|------|
| API | FastAPI | 单体、异步友好、OpenAPI |
| 存储 | SQLAlchemy 2 + SQLite | 表：`watch_keywords`、`monitor_domains`、`raw_items`、`enriched_items`、`notifications`、`job_runs`、`domain_digests` |
| 调度 | APScheduler | 进程内定时，无外部队列 |
| AI | OpenAI SDK → `api.deepseek.com` | 模型 `deepseek-chat`，`response_format: json_object`，鉴别任务低温 |
| 前端 | Vite + React + Tailwind | 「信号雷达」主题；React Query + EventSource |

## 调度策略

| 任务 | 默认周期 | 说明 |
|------|----------|------|
| 关键词 `watch` | **30 分钟** | 环境变量 `WATCH_INTERVAL_MINUTES` |
| 领域 `domain` | 每 **15 分钟** 检查是否到期 | 每领域 `interval_minutes`，默认 **120** |
| 手动 | 随时 | `POST /api/v1/jobs/run` |

## 采集与去重

- 统一结构 `RawCandidate` → 持久化为 `raw_items`。
- 去重键：`external_id`（X 为 `x:{tweet_id}`，RSS/搜索为 hash URL）。
- 关键词流水线：粗筛 `coarse_match` → 落库 → DeepSeek 鉴别 → `enriched_items` → 阈值通过则 `notifications`。

## DeepSeek 契约

**单条鉴别**（`prompts/verdict_v1.txt`）输出：

- `is_relevant`、`relevance_score`、`authenticity_score`
- `flags`：`spam`、`likely_fake`、`possible_clickbait` 等
- `summary_zh`、`reason_zh`

**默认通过条件**：`is_relevant` 且 `relevance ≥ 0.7`、`authenticity ≥ 0.6`，且 `flags` 不含 `likely_fake` / `spam`。

**领域简报**（`prompts/digest_v1.txt`）：`topics[]` 含 `title_zh`、`heat`、`one_liner`、`sources`；合并为一条 digest 通知，避免刷屏。

## API 设计（`/api/v1`）

| 方法 | 路径 | 用途 |
|------|------|------|
| GET/POST/DELETE | `/watches` | 关键词 CRUD |
| GET/POST/PATCH/DELETE | `/domains` | 领域配置 |
| GET | `/feed` | 已鉴别热点流 |
| GET/PATCH | `/notifications` | 列表 / 标已读 |
| GET | `/notifications/stream` | SSE |
| POST | `/jobs/run` | 手动触发（可选 `JOB_TRIGGER_TOKEN`） |
| GET | `/health` | 健康与最近任务 |

## 前端信息架构

1. **雷达台**：时间线情报流 + AUTH 可信度条 + 来源标签  
2. **哨所配置**：关键词/领域 + 任务日志  
3. **通知中心**：未读 + SSE 更新  

视觉：墨绿黑底、荧光青主色、声纳环 CSS 动画；Syne / IBM Plex Sans SC / JetBrains Mono。

## 通知扩展点

`services/notify.py`：`WebNotifier`（已实现）、`EmailNotifier`（预留 no-op）。

## 目录结构

```text
trend-monitor/
├── backend/app/          # API、采集、管道、调度
├── backend/config/       # feeds.yaml
├── frontend/src/         # React UI
├── docs/                 # 需求、方案、中文 README
├── .cursor/skills/       # Agent Skill
└── data/                 # SQLite（gitignore）
```

## 风险与对策

| 风险 | 对策 |
|------|------|
| 中文源无 RSS | 以 X + 可订阅 RSS 为主，任务日志记录失败源 |
| API 额度 | 每轮每关键词条数上限、鉴别前粗筛 |
| 误判 | 前端展示 `flags` 与分数，后续可调阈值 |
| Python 3.9 类型 | SQLAlchemy 模型用 `Optional[...]`；路由参数避免 `str \| None` 或安装 `eval_type_backport` |

## 部署与运行

本地双进程：后端 `8000`，前端 `5173`（Vite 代理 `/api` → 后端）。生产可后续加 Docker / 反向静态资源，本期未包含。