---
name: trend-monitor
description: >-
  Runs multi-source trend radar scans (keyword watch and domain digests) like the
  trend-monitor product: query expansion, web/Bilibili/RSS/X collection, URL
  prefilter, relevance verdicts, and Chinese briefing output. Use whenever the
  user asks to monitor keywords, scan hotspots, filter spam or蹭词, track AI/tech
  news, domain briefings (e.g. AI coding), or says 热点监控、关键词监控、实时热点雷达,
  even if they do not name this skill. Single-shot scans only—no API keys or
  local state files required; uses session model plus the host agent search/MCP tools.
---

# 实时热点雷达（trend-monitor）

将本目录安装到宿主 Agent 的 skills 目录（文件夹名保持 `trend-monitor`）即可使用。不要求 clone trend-monitor 仓库、不配置 `.env`、不写入状态文件。

## 能力边界

- **能做**：用户触发的一次关键词扫描或领域简报；当次批次去重；与 Web 版一致的多源顺序、prefilter 规则、Verdict 阈值与中文卡片字段。
- **不能做**：定时轮询、跨会话去重、站内通知/SSE、历史库。若用户要 7×24 监控，说明需运行 trend-monitor Web 应用（本仓库 backend + frontend）。

## 资源索引

| 路径 | 何时阅读 |
|------|----------|
| [references/pipeline.md](references/pipeline.md) | 开始扫描前：顺序、prefilter、工具优先级 |
| [references/schemas.md](references/schemas.md) | 构造/校验 JSON 时 |
| [references/prompts/](references/prompts/) | Expansion / Verdict / Digest 系统提示词 |
| [references/config/](references/config/) | feeds、URL 拒收、X 官号表 |
| [assets/briefing-template.md](assets/briefing-template.md) | 输出字段清单 |
| `scripts/` | 确定性校验与排版（Python 3 stdlib） |

## 关键词 watch 工作流

复制进度清单并逐项完成：

```
- [ ] 1. 明确关键词（或从用户消息提取）
- [ ] 2. Query Expansion（读 prompts/query_expansion_v1.txt，输出 JSON）
- [ ] 3. 多源采集（见 pipeline.md 顺序与条数上限）
- [ ] 4. Prefilter + 当次去重
- [ ] 5. 单条鉴别（读 prompts/verdict_v2.txt）
- [ ] 6. passes_verdict + format_briefing
- [ ] 7. 将 Markdown 简报呈现给用户
```

### 1–2. 扩展

以用户关键词为输入，按 `query_expansion_v1.txt` 只输出 JSON，勿包 markdown 代码 fences 再嵌套一层（内部结构仍是 JSON）。

### 3. 采集

按 **搜索 → 哔哩哔哩 → RSS → X** 拉候选，共用 expansion。每源控制规模（合计约十几条即可）。

- 网页：用 Firecrawl `firecrawl_search` 或 WebSearch，`search_queries` 与 aliases 组合中英查询。
- B 站：搜索视频/UP，注意 `bilibili_mids` 消歧。
- RSS：`config/feeds.yaml` 列表；对标题/摘要做扩展词轻量匹配。
- X：XSearch 或等价工具；官号见 `official_x_accounts.yaml`；查询可带 `-filter:replies` 语义。

为每条候选填写 `external_id`、`source`、`url`、`title`、`text`、`author`、`published_at`（可选）、互动字段（可选）、`is_reply`、`is_official`。`external_id` 规则见 `schemas.md`。

### 4. Prefilter 与去重

对每条 URL 执行（路径相对于本 skill 根目录）：

```bash
python3 scripts/check_url_policy.py --url "..." --title "..." --snippet "..." --json
```

返回 `blocked` 则丢弃。此外：

- X 回复丢弃；非官号点赞 < 50 丢弃；有浏览量且 < 1000 丢弃。
- 有发布时间且早于 10 天丢弃（`search_*` 无日期可保留）。

当次运行内：同一 `external_id` 或同一 URL 只保留一条。

### 5–6. 鉴别与阈值

对每条保留候选，按 `verdict_v2.txt` 构造 user JSON（keyword、query_expansion、source、url、title、text 截断 4000 字），得到 Verdict 后合并进条目。

对每条 verdict 对象跑：

```bash
python3 scripts/passes_verdict.py --stdin
```

将 stdin 设为该条 verdict JSON；把输出中的 `passes_notify` 合并到条目。exit code 1 仍保留条目，仅表示未达推送级。

汇总为：

```json
{
  "kind": "watch",
  "keyword": "用户关键词",
  "scan_notes": "失败源、降级说明（可选）",
  "items": [ { "...候选...", "...verdict...", "passes_notify": true } ]
}
```

生成简报：

```bash
python3 scripts/format_briefing.py --stdin
```

将上述 JSON 传入 stdin，把输出的 Markdown 交给用户。

## 领域 domain 工作流

1. 从用户消息取得**领域名**与 **query_scope**（监测范围说明）。
2. 以 scope 为语义做多源采集（可不做完整 expansion，但建议生成 2~4 条 search_queries）。
3. 同样 prefilter、当次去重；可对候选做简要相关性筛选后再送入 digest。
4. 读 `prompts/digest_v1.txt`，输入 `{ "domain_scope": "...", "candidates": [ ... ] }`（≤40 条），得 digest JSON。
5. 构造 `{ "kind": "domain", "domain_name": "...", "query_scope": "...", "digest": { ... } }`，用 `format_briefing.py --stdin` 输出。

领域简报**一条消息**呈现全部 topics，不要按 topic 连发多条通知。

## 呈现要求

- 使用脚本生成的 Markdown 为主，保证含来源、作者（若有）、官号、相关度、flags、关联说明、链接；互动数据有则显示。
- 区分 **推送级** 与 **相关但未达阈值** 两节（脚本已分节）。
- 脚注说明：未用的源、MCP 不可用、当次扫描无持久化。

## 示例意图（非 exhaustive）

**关键词**：「帮我扫一下 DeepSeek 最近有没有真热点，去掉百科和蹭词的」→ watch 工作流，keyword=`DeepSeek`。

**领域**：「AI 编程这个方向今天有什么值得跟进的，给个简报」→ domain 工作流，name=`AI 编程`，scope 由用户句中语义整理成一句 query_scope。

## 脚本说明

| 脚本 | 作用 |
|------|------|
| `check_url_policy.py` | 百科/资料 URL 硬拒 |
| `passes_verdict.py` | `relevance_score≥0.7` 且 flags 规则 |
| `format_briefing.py` | 中文 Markdown 简报 |

均在 skill 目录下执行；仅依赖 Python 3 标准库。