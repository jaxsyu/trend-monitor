#!/usr/bin/env python3
"""URL/标题是否应作为百科资料硬拒。读取 skill 内 references/config/url_policy.yaml。仅 stdlib。"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from urllib.parse import urlparse


def _skill_root() -> Path:
    return Path(__file__).resolve().parent.parent


def _parse_simple_lists(yaml_text: str) -> dict:
    """极简 YAML 解析：仅支持本项目的 blocked_* 列表块。"""
    out: dict[str, list[str]] = {
        "blocked_domains": [],
        "blocked_path_fragments": [],
        "blocked_title_keywords": [],
    }
    key = None
    for line in yaml_text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if stripped.endswith(":") and not stripped.startswith("-"):
            name = stripped[:-1]
            if name in out:
                key = name
            continue
        if stripped.startswith("- ") and key:
            out[key].append(stripped[2:].strip())
    return out


def load_policy(path: Path | None = None) -> dict:
    path = path or (_skill_root() / "references" / "config" / "url_policy.yaml")
    if not path.exists():
        return {
            "blocked_domains": [],
            "blocked_path_fragments": [],
            "blocked_title_keywords": [],
        }
    return _parse_simple_lists(path.read_text(encoding="utf-8"))


def is_reference_url(url: str, title: str = "", snippet: str = "", policy: dict | None = None) -> bool:
    policy = policy or load_policy()
    parsed = urlparse(url.strip())
    host = parsed.netloc.lower()
    if host.startswith("www."):
        host = host[4:]
    path = parsed.path.lower()

    for blocked in policy.get("blocked_domains") or []:
        b = str(blocked).lower()
        if host == b or host.endswith("." + b):
            return True

    for frag in policy.get("blocked_path_fragments") or []:
        if str(frag).lower() in path:
            return True

    blob = f"{title} {snippet}".lower()
    for kw in policy.get("blocked_title_keywords") or []:
        if str(kw).lower() in blob:
            return True
    return False


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", required=True)
    parser.add_argument("--title", default="")
    parser.add_argument("--snippet", default="")
    parser.add_argument("--json", action="store_true", help="Output JSON object")
    args = parser.parse_args()

    blocked = is_reference_url(args.url, args.title, args.snippet)
    if args.json:
        json.dump({"url": args.url, "blocked": blocked}, sys.stdout, ensure_ascii=False)
        sys.stdout.write("\n")
    else:
        sys.stdout.write("blocked\n" if blocked else "ok\n")
    return 2 if blocked else 0


if __name__ == "__main__":
    raise SystemExit(main())