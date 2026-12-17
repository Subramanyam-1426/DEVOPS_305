from typing import Any

from pymongo import MongoClient

from config import settings


class InMemoryRepository:
    """Development repository. It is being isolated and clearly not persistent."""

    def __init__(self) -> None:
        self.collections: dict[str, list[dict[str, Any]]] = {}

    def insert_one(self, collection: str, document: dict[str, Any]) -> dict[str, Any]:
        record = dict(document)
        record.setdefault("id", str(len(self.collections.setdefault(collection, [])) + 1))
        self.collections.setdefault(collection, []).append(record)
        return record

    def find(self, collection: str) -> list[dict[str, Any]]:
        return list(self.collections.get(collection, []))


class MongoRepository:
    def __init__(self, uri: str, database_name: str) -> None:
        self.client = MongoClient(uri, serverSelectionTimeoutMS=5000)
        self.database = self.client[database_name]

    def insert_one(self, collection: str, document: dict[str, Any]) -> dict[str, Any]:
        inserted = self.database[collection].insert_one(document)
        record = dict(document)
        record["id"] = str(inserted.inserted_id)
        return record

    def find(self, collection: str) -> list[dict[str, Any]]:
        return [dict(record) for record in self.database[collection].find()]


def create_repository() -> InMemoryRepository | MongoRepository:
    if settings.mongodb_uri:
        return MongoRepository(settings.mongodb_uri, settings.mongodb_database)
    return InMemoryRepository()

