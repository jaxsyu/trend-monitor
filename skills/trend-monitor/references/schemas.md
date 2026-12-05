# JSON 契约（与 trend-monitor Web 版对齐）

## Query Expansion

字段：`aliases`, `search_queries`, `x_handles`, `x_search_queries`, `bilibili_mids`, `notes_zh`

提示词文件：`prompts/query_expansion_v1.txt`

## 单条鉴别 Verdict

字段：`is_relevant`, `relevance_score`, `keyword_mentioned`, `relation_zh`, `reason_zh`, `summary_zh`, `flags`

提示词文件：`prompts/verdict_v2.txt`

默认**通知级通过**（由 `scripts/passes_verdict.py` 执行）：

- `is_relevant` 为 true
- `relevance_score` ≥ 0.7
- `flags` 不含 `spam`, `reference_not_hot`, `off_topic`

热点流展示可包含未达通知阈值但 `is_relevant=true` 的条目；简报中区分「推送级」与「相关仅供参考」。

## 领域简报 Digest

```json
{
  "generated_at": "ISO8601",
  "topics": [
    {
      "title_zh": "热点标题",
      "heat": 0.0,
      "one_liner": "一句话说明",
      "sources": ["url1"]
    }
  ]
}
```

提示词文件：`prompts/digest_v1.txt`。最多 8 条话题，合并重复。

## 候选 RawCandidate（采集阶段）

Agent 在内存中维护列表，每条建议包含：

| 字段 | 说明 |
|------|------|
| `external_id` | `x:{id}`、`bilibili:{bvid}`、或 URL 归一化后 sha256 前 32 位 |
| `source` | `search_news_general`, `search_news_en`, `bilibili`, `rss`, `x` 等 |
| `url`, `title`, `text`, `author` | 必填（text 可摘要） |
| `published_at` | ISO8601 或 null（搜索无日期时可 null） |
| `is_reply` | X 回复则为 true，prefilter 丢弃 |
| `is_official` | 命中 `config/official_x_accounts.yaml` 或 from: 官号查询 |
| 互动 | `view_count`, `like_count` 等，能采则填 |

## 鉴别结果 Enriched（鉴别后）

在候选字段基础上增加 verdict 各字段，以及 `passes_notify`（布尔，脚本输出）。