from datetime import datetime, timezone

from bson import ObjectId
from bson.errors import InvalidId
from sqlalchemy import select
from sqlalchemy.orm import Session

from core import config
from core.mastery_logic import compute_score, level_for
from core.models import Mastery, Notion
from core.schemas import MasteryItem


def now() -> datetime:
    return datetime.now(timezone.utc)


def find_by_id(collection, id_str: str):
    doc = None
    try:
        doc = collection.find_one({"_id": ObjectId(id_str)})
    except (InvalidId, TypeError):
        pass
    if doc is None:
        doc = collection.find_one({"_id": id_str})
    return doc


def log_event(mongo, user_id: int, type_: str, payload: dict) -> None:
    mongo.events.insert_one({"user_id": user_id, "type": type_, "payload": payload, "timestamp": now()})


def notion_names(db: Session) -> dict[int, str]:
    return {n.id: n.name for n in db.scalars(select(Notion))}


def mastery_item(row: Mastery, names: dict[int, str]) -> MasteryItem:
    return MasteryItem(
        notion_id=row.notion_id,
        notion_name=names.get(row.notion_id),
        score=row.score,
        level=row.level,
        updated_at=row.updated_at,
    )


def recompute_mastery(db: Session, mongo, user_id: int, notion_id: int) -> Mastery:
    cursor = mongo.attempts.find({"user_id": user_id, "notion_id": notion_id}).sort("created_at", -1)
    score = compute_score([a["score"] for a in cursor], config.RECENCY_DECAY)
    level = level_for(score, config.GAP_THRESHOLD, config.MASTERED_THRESHOLD)
    row = db.get(Mastery, (user_id, notion_id))
    if row is None:
        row = Mastery(user_id=user_id, notion_id=notion_id)
        db.add(row)
    row.score, row.level, row.updated_at = score, level, now()
    db.commit()
    db.refresh(row)
    return row


def fiche_done_set(mongo, user_id: int) -> set[int]:
    oldest = datetime.min.replace(tzinfo=timezone.utc)
    last_attempt: dict[int, datetime] = {}
    for a in mongo.attempts.find({"user_id": user_id}, {"notion_id": 1, "created_at": 1}):
        nid = a["notion_id"]
        last_attempt[nid] = max(last_attempt.get(nid, oldest), a["created_at"])
    done: set[int] = set()
    for e in mongo.events.find({"user_id": user_id, "type": "fiche_generated"}, {"payload": 1, "timestamp": 1}):
        nid = e["payload"]["notion_id"]
        if e["timestamp"] > last_attempt.get(nid, oldest):
            done.add(nid)
    return done
