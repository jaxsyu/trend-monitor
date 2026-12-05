import json

from app.collectors.base import RawCandidate, coarse_match, normalize_url
from app.schemas import VerdictJSON
from app.services.deepseek import passes_verdict


def test_coarse_match():
    assert coarse_match("DeepSeek", "DeepSeek V3 released", "")
    assert not coarse_match("Claude", "DeepSeek news", "")


def test_url_hash_stable():
    a = RawCandidate.url_hash("https://Example.com/path/")
    b = RawCandidate.url_hash(normalize_url("https://example.com/path"))
    assert a == b


def test_passes_verdict():
    good = VerdictJSON(
        is_relevant=True,
        relevance_score=0.9,
        authenticity_score=0.8,
        flags=["possible_clickbait"],
    )
    bad = VerdictJSON(
        is_relevant=True,
        relevance_score=0.9,
        authenticity_score=0.8,
        flags=["spam"],
    )
    assert passes_verdict(good)
    assert not passes_verdict(bad)


def test_verdict_json_roundtrip():
    payload = {
        "is_relevant": True,
        "relevance_score": 0.5,
        "authenticity_score": 0.5,
        "flags": [],
        "summary_zh": "测试",
        "reason_zh": "测试理由",
    }
    v = VerdictJSON.model_validate(payload)
    assert json.loads(v.model_dump_json())["summary_zh"] == "测试"