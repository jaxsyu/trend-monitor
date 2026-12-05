# 简报字段（与 Web 热点卡片对齐）

每条入选条目尽量包含：

| 字段 | 必填 | 说明 |
|------|------|------|
| title | 是 | 标题 |
| url | 是 | 可点击链接 |
| source | 是 | x / bilibili / rss / search_* |
| author | 否 | X @handle 或 B 站 UP 名 |
| is_official | 否 | 品牌官号徽章语义 |
| published_at | 否 | 能解析则填 |
| engagement | 否 | views/likes/retweets/replies/danmaku 等，采不到可省略 |
| relevance_score | 鉴别后 | 0~1 |
| keyword_mentioned | 鉴别后 | 是否字面出现原关键词 |
| relation_zh | 鉴别后 | 关联说明 |
| summary_zh | 鉴别后 | 摘要 |
| flags | 鉴别后 | 含 spam 等则可能影响推送 |
| passes_notify | 脚本 | `passes_verdict.py` 输出 |

最终对用户展示时优先使用 `scripts/format_briefing.py` 生成 Markdown，避免字段遗漏。