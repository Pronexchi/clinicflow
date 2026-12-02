"""Conexão com o MongoDB (o prontuário não usa modelos do Django)."""
from functools import lru_cache

from django.conf import settings
from pymongo import DESCENDING, ASCENDING, MongoClient

COLLECTION = "evolutions"


@lru_cache(maxsize=1)
def _client(url: str) -> MongoClient:
    # tz_aware: as datas voltam como UTC com fuso, nunca "ingênuas".
    return MongoClient(url, tz_aware=True, serverSelectionTimeoutMS=3000)


@lru_cache(maxsize=None)
def _prepare(url: str, db_name: str) -> bool:
    collection = _client(url)[db_name][COLLECTION]
    collection.create_index([("patient_id", ASCENDING), ("created_at", DESCENDING)])
    return True


def get_collection():
    url, db_name = settings.MONGO_URL, settings.MONGO_DB
    _prepare(url, db_name)
    return _client(url)[db_name][COLLECTION]
