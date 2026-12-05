from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app
from app.models import RawItem, WatchKeyword

engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(bind=engine)


def setup_module() -> None:
    Base.metadata.create_all(bind=engine)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db
client = TestClient(app)


def test_delete_watch_with_linked_raw_items():
    db = TestingSessionLocal()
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
    db.close()

    res = client.delete(f"/api/v1/watches/{watch_id}")
    assert res.status_code == 200
    assert res.json()["ok"] is True
    assert client.get("/api/v1/watches").json() == []