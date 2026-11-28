import logging

from pymongo import MongoClient

from app.config import settings

log = logging.getLogger("zaad")

_client = None


def get_db():
    global _client
    if _client is None:
        _client = MongoClient(settings.mongodb_uri, serverSelectionTimeoutMS=3000)
    return _client[settings.mongodb_db]


def ping_db() -> bool:
    try:
        get_db().command("ping")
        return True
    except Exception as exc:
        log.warning("MongoDB ping failed: %s", exc)
        return False
