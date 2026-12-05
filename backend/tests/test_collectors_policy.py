import json
from datetime import datetime, timedelta, timezone

from app.collectors.base import RawCandidate, coarse_match, normalize_url
from app.schemas import VerdictJSON
from app.services.deepseek import passes_verdict
from app.collectors.prefilter import is_within_freshness, prefilter_candidate, reset_drop_stats
from app.collectors.search_plans import plans_for_ids
from app.collectors.search_url_rules import search_result_allowed
from app.collectors.url_policy import is_reference_url


def test_search_undated_passes_prefilter():
    reset_drop_stats()
    cand = RawCandidate(
        external_id="search:abc",
        source="search_weibo",
        url="https://weibo.com/1/2",
        title="DeepSeek 热议",
        text="snippet",
        author="web",
        published_at=None,
    )
    assert prefilter_candidate(cand) is True


def test_reference_url_baike():
    assert is_reference_url("https://baike.baidu.com/item/DeepSeek", "DeepSeek_百度百科", "")
    assert not is_reference_url("https://weibo.com/123/status/456", "讨论", "")


def test_search_plan_build():
    plans = plans_for_ids(["news_general", "news_en"])
    assert len(plans) == 2
    news_q = plans[0].build_query("DeepSeek")
    assert "-site:baike.baidu.com" in news_q


def test_search_url_plan_guard():
    x_url = "https://x.com/OpenAI/status/1"
    weibo_url = "https://weibo.com/1/2"
    assert not search_result_allowed(x_url, "site_weibo")
    assert not search_result_allowed(x_url, "news_general")
    assert search_result_allowed(weibo_url, "site_weibo")
    assert not search_result_allowed(weibo_url, "news_general")


def test_prefilter_stale():
    reset_drop_stats()
    old = datetime.now(timezone.utc) - timedelta(days=11)
    cand = RawCandidate(
        external_id="rss:abc",
        source="rss",
        url="https://example.com/a",
        title="DeepSeek news",
        text="",
        author="hn",
        published_at=old,
    )
    assert prefilter_candidate(cand) is False


def test_prefilter_x_engagement():
    reset_drop_stats()
    now = datetime.now(timezone.utc)
    low = RawCandidate(
        external_id="x:1",
        source="x",
        url="https://x.com/u/1",
        title="DeepSeek",
        text="DeepSeek",
        author="u",
        published_at=now,
        like_count=10,
        view_count=5000,
    )
    assert prefilter_candidate(low) is False
    ok = RawCandidate(
        external_id="x:2",
        source="x",
        url="https://x.com/u/2",
        title="DeepSeek",
        text="DeepSeek",
        author="u",
        published_at=now,
        like_count=60,
        view_count=2000,
    )
    assert prefilter_candidate(ok) is True
    official = RawCandidate(
        external_id="x:3",
        source="x",
        url="https://x.com/nvidia/3",
        title="NVIDIA",
        text="NVIDIA release",
        author="nvidia",
        published_at=now,
        like_count=5,
        view_count=100,
        is_official=True,
    )
    assert prefilter_candidate(official) is True


def test_raw_candidate_metrics_dict():
    cand = RawCandidate(
        external_id="x:1",
        source="x",
        url="https://x.com/u/1",
        title="t",
        text="",
        author="u",
        published_at=None,
        view_count=1000,
        like_count=50,
        retweet_count=10,
        reply_count=3,
    )
    assert cand.metrics_dict() == {
        "views": 1000,
        "likes": 50,
        "retweets": 10,
        "replies": 3,
    }


def test_url_hash_stable():
    a = RawCandidate.url_hash("https://Example.com/path/")
    b = RawCandidate.url_hash(normalize_url("https://example.com/path"))
    assert a == b


def test_coarse_match_rss_helper():
    assert coarse_match("DeepSeek", "DeepSeek V3 released", "")
    assert not coarse_match("Claude", "DeepSeek news", "")
    assert coarse_match("程序员鱼皮", "鱼皮分享了新视频", "")


def test_passes_verdict():
    good = VerdictJSON(
        is_relevant=True,
        relevance_score=0.9,
        keyword_mentioned=False,
        relation_zh="作者为监控对象本人，话题一致",
        flags=["possible_clickbait"],
    )
    bad = VerdictJSON(
        is_relevant=True,
        relevance_score=0.9,
        flags=["spam"],
    )
    assert passes_verdict(good)
    assert not passes_verdict(bad)


def test_verdict_json_roundtrip():
    payload = {
        "is_relevant": True,
        "relevance_score": 0.5,
        "keyword_mentioned": True,
        "relation_zh": "测试关联",
        "flags": [],
        "summary_zh": "测试",
        "reason_zh": "测试理由",
    }
    v = VerdictJSON.model_validate(payload)
    assert json.loads(v.model_dump_json())["summary_zh"] == "测试"


def test_freshness_window():
    now = datetime.now(timezone.utc)
    assert is_within_freshness(now - timedelta(days=9), source="x")
    assert not is_within_freshness(now - timedelta(days=11), source="x")
    assert is_within_freshness(None, source="search_weibo")
    assert not is_within_freshness(None, source="rss")