#!/usr/bin/env python3
"""将 enriched 条目或 domain digest 格式化为中文 Markdown 简报。仅 stdlib。"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path


def _skill_root() -> Path:
    return Path(__file__).resolve().parent.parent


def _fmt_engagement(metrics: dict | None) -> str:
    if not metrics:
        return ""
    parts = []
    labels = [
        ("views", "浏览"),
        ("likes", "赞"),
        ("retweets", "转"),
        ("replies", "评"),
        ("danmaku", "弹幕"),
        ("favorites", "藏"),
        ("coins", "投"),
    ]
    for key, label in labels:
        v = metrics.get(key)
        if v is not None:
            parts.append(f"{label} {v}")
    return " · ".join(parts)


def _source_label(source: str) -> str:
    mapping = {
        "x": "X",
        "bilibili": "哔哩哔哩",
        "rss": "RSS",
    }
    if source in mapping:
        return mapping[source]
    if source.startswith("search_"):
        return "网页搜索"
    return source


def format_watch_briefing(
    *,
    keyword: str,
    items: list[dict],
    scan_notes: str = "",
) -> str:
    now = datetime.now(timezone.utc).astimezone().strftime("%Y-%m-%d %H:%M %Z")
    notify = [i for i in items if i.get("passes_notify")]
    relevant = [i for i in items if i.get("is_relevant")]

    lines = [
        "# 实时热点雷达 · 关键词扫描",
        "",
        f"- **关键词**：{keyword}",
        f"- **扫描时间**：{now}",
        f"- **推送级**：{len(notify)} 条 · **相关**：{len(relevant)} 条 · **入选**：{len(items)} 条",
        "",
    ]
    if scan_notes.strip():
        lines.extend(["## 说明", "", scan_notes.strip(), ""])

    lines.append("## 推送级热点")
    lines.append("")
    if not notify:
        lines.append("_本轮无达推送阈值的条目。_")
        lines.append("")
    else:
        lines.extend(_format_cards(notify))

    other = [i for i in items if i.get("is_relevant") and not i.get("passes_notify")]
    if other:
        lines.extend(["## 相关（未达推送阈值）", ""])
        lines.extend(_format_cards(other))

    lines.extend(
        [
            "---",
            "",
            "_由 trend-monitor Skill 生成；单次扫描、无持久状态。长期监控请使用 trend-monitor Web 应用。_",
        ]
    )
    return "\n".join(lines)


def _format_cards(items: list[dict]) -> list[str]:
    out: list[str] = []
    for i, it in enumerate(items, 1):
        title = it.get("title") or "(无标题)"
        url = it.get("url") or ""
        source = _source_label(it.get("source") or "")
        author = it.get("author") or ""
        score = it.get("relevance_score")
        flags = it.get("flags") or []
        relation = it.get("relation_zh") or ""
        summary = it.get("summary_zh") or ""
        official = it.get("is_official")
        eng = _fmt_engagement(it.get("engagement") or it.get("metrics"))

        meta = [f"**来源** {source}"]
        if author:
            meta.append(f"**作者** {author}")
        if official:
            meta.append("**官号**")
        if score is not None:
            try:
                meta.append(f"**相关度** {float(score):.2f}")
            except (TypeError, ValueError):
                meta.append(f"**相关度** {score}")
        if flags:
            meta.append(f"**flags** {', '.join(flags)}")
        if eng:
            meta.append(f"**互动** {eng}")
        pub = it.get("published_at")
        if pub:
            meta.append(f"**发布** {pub}")

        out.append(f"### {i}. {title}")
        out.append("")
        out.append(" · ".join(meta))
        out.append("")
        if relation:
            out.append(f"> **关联**：{relation}")
            out.append("")
        if summary:
            out.append(summary)
            out.append("")
        if url:
            out.append(f"[打开链接]({url})")
            out.append("")
    return out


def format_domain_briefing(*, domain_name: str, query_scope: str, digest: dict) -> str:
    now = datetime.now(timezone.utc).astimezone().strftime("%Y-%m-%d %H:%M %Z")
    topics = digest.get("topics") or []
    lines = [
        "# 实时热点雷达 · 领域简报",
        "",
        f"- **领域**：{domain_name}",
        f"- **范围**：{query_scope}",
        f"- **生成时间**：{digest.get('generated_at') or now}",
        "",
        "## 热点话题",
        "",
    ]
    if not topics:
        lines.append("_本轮未归纳出话题。_")
    else:
        for i, t in enumerate(topics, 1):
            heat = t.get("heat")
            heat_s = f"（热度 {heat:.2f}）" if heat is not None else ""
            lines.append(f"### {i}. {t.get('title_zh', '未命名')}{heat_s}")
            lines.append("")
            if t.get("one_liner"):
                lines.append(t["one_liner"])
                lines.append("")
            for u in t.get("sources") or []:
                lines.append(f"- {u}")
            lines.append("")
    lines.extend(["---", "", "_由 trend-monitor Skill 生成。_"])
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--stdin", action="store_true")
    parser.add_argument("path", nargs="?")
    args = parser.parse_args()
    raw = sys.stdin.read() if args.stdin else Path(args.path).read_text(encoding="utf-8")
    payload = json.loads(raw)

    kind = payload.get("kind")
    if kind == "domain":
        text = format_domain_briefing(
            domain_name=payload["domain_name"],
            query_scope=payload["query_scope"],
            digest=payload["digest"],
        )
    else:
        text = format_watch_briefing(
            keyword=payload.get("keyword", ""),
            items=payload.get("items", []),
            scan_notes=payload.get("scan_notes", ""),
        )
    sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())