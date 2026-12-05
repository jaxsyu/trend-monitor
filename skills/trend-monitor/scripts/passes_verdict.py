#!/usr/bin/env python3
"""Verdict 是否达推送阈值（与 Web 版 passes_verdict 一致）。仅 stdlib。"""
from __future__ import annotations

import argparse
import json
import sys

BLOCKED_FLAGS = frozenset({"spam", "reference_not_hot", "off_topic"})
DEFAULT_THRESHOLD = 0.7


def passes(verdict: dict, threshold: float = DEFAULT_THRESHOLD) -> bool:
    if not verdict.get("is_relevant"):
        return False
    score = verdict.get("relevance_score")
    if score is None or float(score) < threshold:
        return False
    flags = set(verdict.get("flags") or [])
    if flags & BLOCKED_FLAGS:
        return False
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description="Check verdict JSON against notify threshold")
    parser.add_argument("--threshold", type=float, default=DEFAULT_THRESHOLD)
    parser.add_argument("--stdin", action="store_true", help="Read verdict JSON from stdin")
    parser.add_argument("path", nargs="?", help="Path to verdict JSON file")
    args = parser.parse_args()

    if args.stdin:
        raw = sys.stdin.read()
    elif args.path:
        with open(args.path, encoding="utf-8") as f:
            raw = f.read()
    else:
        parser.error("provide --stdin or a file path")

    verdict = json.loads(raw)
    ok = passes(verdict, args.threshold)
    out = {**verdict, "passes_notify": ok}
    json.dump(out, sys.stdout, ensure_ascii=False, indent=2)
    sys.stdout.write("\n")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())