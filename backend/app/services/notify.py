from __future__ import annotations

import asyncio
import json
import logging
from typing import Any

from sqlalchemy.orm import Session

from app.models import Notification, NotificationKind

logger = logging.getLogger(__name__)

_subscribers: list[asyncio.Queue[str]] = []


class WebNotifier:
    def send(self, db: Session, kind: NotificationKind, title: str, body: str, url: str = "", **ids: int | None) -> Notification:
        note = Notification(
            kind=kind.value,
            title=title,
            body=body,
            url=url,
            enriched_item_id=ids.get("enriched_item_id"),
            domain_digest_id=ids.get("domain_digest_id"),
        )
        db.add(note)
        db.commit()
        db.refresh(note)
        publish_sse(
            {
                "type": "notification",
                "id": note.id,
                "kind": note.kind,
                "title": note.title,
                "body": note.body,
                "url": note.url,
                "created_at": note.created_at.isoformat() if note.created_at else None,
            }
        )
        return note


class EmailNotifier:
    def send(self, *args: Any, **kwargs: Any) -> None:
        logger.info("EmailNotifier reserved for future use (not implemented)")


def subscribe() -> asyncio.Queue[str]:
    q: asyncio.Queue[str] = asyncio.Queue()
    _subscribers.append(q)
    return q


def unsubscribe(q: asyncio.Queue[str]) -> None:
    if q in _subscribers:
        _subscribers.remove(q)


def publish_sse(payload: dict) -> None:
    data = json.dumps(payload, ensure_ascii=False)
    for q in list(_subscribers):
        try:
            q.put_nowait(data)
        except Exception:  # noqa: BLE001
            pass