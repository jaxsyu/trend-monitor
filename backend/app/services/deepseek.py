from __future__ import annotations

import json
import logging
from pathlib import Path

from openai import OpenAI

from app.config import get_settings
from app.schemas import QueryExpansionJSON, VerdictJSON

logger = logging.getLogger(__name__)

_PROMPTS_DIR = Path(__file__).resolve().parent.parent / "prompts"


def _read_prompt(name: str) -> str:
    path = _PROMPTS_DIR / name
    return path.read_text(encoding="utf-8")


def _client() -> OpenAI | None:
    settings = get_settings()
    if not settings.deepseek_api_key.strip():
        logger.warning("DEEPSEEK_API_KEY not set")
        return None
    return OpenAI(
        api_key=settings.deepseek_api_key,
        base_url=settings.deepseek_base_url,
        timeout=60.0,
    )


def _chat_json(system: str, user: str) -> dict:
    settings = get_settings()
    client = _client()
    if client is None:
        return {}

    try:
        response = client.chat.completions.create(
            model=settings.deepseek_model,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            temperature=0.1,
            response_format={"type": "json_object"},
            extra_body={"thinking": {"type": "disabled"}},
        )
        content = response.choices[0].message.content or "{}"
        return json.loads(content)
    except Exception as exc:  # noqa: BLE001
        logger.exception("DeepSeek request failed: %s", exc)
        return {}


def _verdict_prompt_name() -> str:
    settings = get_settings()
    ver = settings.prompt_version
    candidate = f"verdict_{ver}.txt"
    path = _PROMPTS_DIR / candidate
    if path.exists():
        return candidate
    return "verdict_v2.txt"


def judge_item(
    keyword: str,
    title: str,
    text: str,
    source: str,
    url: str,
    expansion: QueryExpansionJSON | None = None,
) -> VerdictJSON:
    system = _read_prompt(_verdict_prompt_name())
    user = json.dumps(
        {
            "keyword": keyword,
            "query_expansion": (expansion.model_dump() if expansion else {}),
            "source": source,
            "url": url,
            "title": title,
            "text": text[:4000],
        },
        ensure_ascii=False,
    )
    payload = _chat_json(system, user)
    if not payload:
        return VerdictJSON(
            is_relevant=False,
            relevance_score=0.0,
            flags=["ai_unavailable"],
            summary_zh="",
            reason_zh="AI 服务未配置或调用失败",
        )
    try:
        return VerdictJSON.model_validate(payload)
    except Exception:  # noqa: BLE001
        return VerdictJSON(
            is_relevant=False,
            relevance_score=0.0,
            flags=["ai_parse_error"],
            summary_zh="",
            reason_zh="AI 返回格式异常",
        )


def generate_domain_digest(domain_scope: str, candidates: list[dict]) -> dict:
    system = _read_prompt("digest_v1.txt")
    user = json.dumps(
        {"domain_scope": domain_scope, "candidates": candidates[:40]},
        ensure_ascii=False,
    )
    payload = _chat_json(system, user)
    return payload or {"generated_at": None, "topics": []}


def passes_verdict(verdict: VerdictJSON) -> bool:
    settings = get_settings()
    blocked = {"spam", "reference_not_hot", "off_topic"}
    if not verdict.is_relevant:
        return False
    if verdict.relevance_score < settings.relevance_threshold:
        return False
    if blocked.intersection(set(verdict.flags)):
        return False
    return True