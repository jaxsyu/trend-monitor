import json

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import EnrichedItem, Notification, RawItem, WatchKeyword


def test_patch_watch_enabled(test_client: TestClient, db: Session):
    w = WatchKeyword(keyword="toggle-me", enabled=True)
    db.add(w)
    db.commit()
    db.refresh(w)

    res = test_client.patch(f"/api/v1/watches/{w.id}", json={"enabled": False})
    assert res.status_code == 200
    assert res.json()["enabled"] is False


def test_stats_endpoint(test_client: TestClient, db: Session):
    w = WatchKeyword(keyword="a", enabled=True)
    w2 = WatchKeyword(keyword="b", enabled=False)
    db.add_all([w, w2])
    db.commit()
    res = test_client.get("/api/v1/stats")
    assert res.status_code == 200
    body = res.json()
    assert body["watches_enabled"] == 1
    assert body["watches_total"] == 2


def test_delete_feed_item_keeps_raw(test_client: TestClient, db: Session):
    raw = RawItem(
        external_id="rss:clear-test",
        source="rss",
        url="https://example.com/clear",
        title="t",
        text="",
    )
    db.add(raw)
    db.commit()
    db.refresh(raw)
    en = EnrichedItem(
        raw_item_id=raw.id,
        is_relevant=True,
        relevance_score=0.8,
        flags_json="[]",
        summary_zh="s",
        ai_payload_json="{}",
    )
    db.add(en)
    db.commit()
    db.refresh(en)
    en_id, raw_id = en.id, raw.id

    res = test_client.delete(f"/api/v1/feed/{en_id}")
    assert res.status_code == 200
    assert db.scalar(select(EnrichedItem).where(EnrichedItem.id == en_id)) is None
    assert db.scalar(select(RawItem).where(RawItem.id == raw_id)) is not None


def test_notifications_pagination_and_delete(test_client: TestClient, db: Session):
    n = Notification(kind="system", title="t", body="b")
    db.add(n)
    db.commit()
    db.refresh(n)
    note_id = n.id

    page = test_client.get("/api/v1/notifications?page=1&page_size=10")
    assert page.status_code == 200
    assert page.json()["total"] >= 1

    res = test_client.delete(f"/api/v1/notifications/{note_id}")
    assert res.status_code == 200
    assert db.scalar(select(Notification).where(Notification.id == note_id)) is None