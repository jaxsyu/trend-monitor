import json

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import EnrichedItem, RawItem, WatchKeyword


def test_feed_includes_fetched_at_and_engagement(test_client: TestClient, db: Session):
    watch = WatchKeyword(keyword="DeepSeek")
    db.add(watch)
    db.commit()
    db.refresh(watch)
    raw = RawItem(
        external_id="x:feed-test-1",
        source="x",
        author="nvidia",
        url="https://x.com/nvidia/status/1",
        title="Release",
        text="body",
        metrics_json=json.dumps({"views": 9000, "likes": 120, "retweets": 40, "replies": 8}),
        watch_keyword_id=watch.id,
    )
    db.add(raw)
    db.commit()
    db.refresh(raw)
    en = EnrichedItem(
        raw_item_id=raw.id,
        is_relevant=True,
        relevance_score=0.85,
        flags_json="[]",
        summary_zh="摘要",
        reason_zh="理由",
        ai_payload_json=json.dumps({"keyword_mentioned": True, "relation_zh": "关联"}),
    )
    db.add(en)
    db.commit()

    res = test_client.get("/api/v1/feed")
    assert res.status_code == 200
    items = res.json()["items"]
    assert len(items) >= 1
    hit = next(i for i in items if i["url"] == "https://x.com/nvidia/status/1")
    assert hit["fetched_at"]
    assert hit["engagement"]["views"] == 9000
    assert hit["engagement"]["likes"] == 120
    assert hit["is_official"] is True