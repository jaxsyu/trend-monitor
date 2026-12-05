from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import RawItem, WatchKeyword


def test_delete_watch_with_linked_raw_items(test_client: TestClient, db: Session):
    watch = WatchKeyword(keyword="linked-kw")
    db.add(watch)
    db.commit()
    db.refresh(watch)
    db.add(
        RawItem(
            external_id="rss:test-linked",
            source="rss",
            url="https://example.com/a",
            title="t",
            watch_keyword_id=watch.id,
        )
    )
    db.commit()
    watch_id = watch.id

    res = test_client.delete(f"/api/v1/watches/{watch_id}")
    assert res.status_code == 200
    assert res.json()["ok"] is True
    assert test_client.get("/api/v1/watches").json() == []