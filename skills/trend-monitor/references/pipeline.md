# 流水线（Skill 版）

Skill 版为**单次按需扫描**：无 SQLite、无定时任务、无跨会话去重。仅在**当次运行**内按 `external_id` 与 URL 去重。

## 采集顺序（与 Web watch 任务一致）

对每个关键词或领域 scope：

1. **Query Expansion**（关键词 watch 必须；领域可用 scope 文案代替）
   - 读 `prompts/query_expansion_v1.txt`，对当前关键词生成 JSON。

2. **多源采集**（共用 expansion，限制每源条数约 ≤15/轮）
   - **网页新闻**：中英文新闻向查询（`search_queries` + aliases），优先 Firecrawl / Web 搜索；计划名对应 `search_news_general`、`search_news_en`。
   - **哔哩哔哩**：视频/UP 搜索，结合 `bilibili_mids` 消歧。
   - **RSS**：读 `config/feeds.yaml`，用扩展词对条目做轻量子串匹配（被动源）。
   - **X / Twitter**：`x_search_queries`、官号 `from:`；见 `config/official_x_accounts.yaml`。优先 XSearch 或可用的搜索/抓取 MCP。

3. **Prefilter**（非 AI，丢弃则不进入鉴别）
   - `scripts/check_url_policy.py`：百科/资料 URL。
   - X：丢弃回复；非官号需点赞 ≥50；若有浏览量则 ≥1000。
   - 时效：有 `published_at` 时默认 **10 天内**；`search_*` 无日期可保留。

4. **当次去重**：`external_id` 与归一化 URL 哈希。

5. **单条鉴别**：读 `prompts/verdict_v2.txt`，对每条候选输出 Verdict JSON。

6. **判定**：`scripts/passes_verdict.py` 标记是否达推送级。

7. **输出**：`scripts/format_briefing.py` 或按 `assets/briefing-template.md` 排版。

某源失败**不阻塞**整轮；在简报脚注列出失败源。

## 领域 domain 流程

1. 以用户给出的**领域名 + query_scope** 为多源查询语义（可做轻量 expansion）。
2. 采集与 prefilter 同上，鉴别时 keyword 传领域名或 scope。
3. 将通过 prefilter 的候选（≤40 条）送入 `prompts/digest_v1.txt`，得到**一条**合并简报（≤8 topics），避免刷屏。

## 与 Web 版的差异

| Web 版 | Skill 版 |
|--------|----------|
| 30 分钟轮询、站内通知 SSE | 用户对话触发的一次扫描 |
| DeepSeek API、twitterapi.io | 会话模型 + Cursor 自带搜索/MCP |
| SQLite 持久去重 | 仅当次批次去重 |

需要 7×24 监控与历史热点库时，使用本仓库 Web 应用，而非本 Skill。

## 工具优先级

1. 环境已连接的 **Firecrawl**（`firecrawl_search` / `firecrawl_scrape`）做网页与新闻。
2. **XSearch** 或等价 X 检索（若不可用则跳过 X 并在脚注说明）。
3. Cursor **WebSearch** 作为补充。
4. RSS：对 `feeds.yaml` 中的 URL 抓取或搜索「站点 feed 标题 + scope」。

不要求用户配置 trend-monitor 的 `.env` 或 API Key。