"""The document side: load the COUNTRY and STADIUM documents and run the ten pipelines.

``mongomock`` is the default backend, so the aggregations run in-process with no MongoDB server
installed. The pipelines are plain JSON and are handed to the driver untouched, so the same files
run against a real server (local ``mongod`` or Atlas) through ``--mongo-uri``.
"""

from __future__ import annotations

from typing import Any


class DocumentStore:
    """A loaded document database. Use as a context manager."""

    def __init__(self, uri: str | None = None, database: str = "fifa_2022"):
        self.uri = uri
        if uri:
            from pymongo import MongoClient

            self._client: Any = MongoClient(uri, serverSelectionTimeoutMS=5000)
        else:
            import mongomock

            self._client = mongomock.MongoClient()
        self.db = self._client[database]

    @property
    def backend(self) -> str:
        return "mongodb" if self.uri else "mongomock"

    def load(self, countries: list[dict], stadiums: list[dict]) -> dict[str, int]:
        counts = {}
        for name, docs in (("countries", countries), ("stadiums", stadiums)):
            collection = self.db[name]
            collection.delete_many({})
            if docs:
                collection.insert_many([dict(d) for d in docs])  # copy: insert_many adds _id
            counts[name] = collection.count_documents({})
        self.db["countries"].create_index("Cname")
        self.db["stadiums"].create_index("Stadium")
        return counts

    def aggregate(self, collection: str, pipeline: list[dict]) -> list[dict]:
        return [dict(doc) for doc in self.db[collection].aggregate(pipeline)]

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> DocumentStore:
        return self

    def __exit__(self, *exc) -> None:
        self.close()


def build(countries: list[dict], stadiums: list[dict], uri: str | None = None,
          database: str = "fifa_2022") -> DocumentStore:
    store = DocumentStore(uri=uri, database=database)
    store.load(countries, stadiums)
    return store
