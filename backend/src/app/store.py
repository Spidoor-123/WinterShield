"""Key-value store: in-memory locally, DynamoDB single table on AWS.

Every payload is stored as a JSON string in attribute `data` so DynamoDB never sees Python
floats (it rejects them and wants Decimal). `ttl` is epoch seconds; DynamoDB deletes expired
items lazily, so both stores also check `ttl` on read.
"""

from __future__ import annotations

import json
import threading
import time
from functools import lru_cache
from typing import Any, Protocol

from app.config import get_settings


class Store(Protocol):
    kind: str

    def get(self, pk: str, sk: str, allow_expired: bool = False) -> dict | None: ...
    def put(self, pk: str, sk: str, data: Any, ttl_seconds: int | None = None) -> None: ...
    def query(self, pk: str, limit: int = 100, newest_first: bool = False) -> list[dict]: ...
    def delete(self, pk: str, sk: str) -> None: ...


def _expired(ttl: int | None) -> bool:
    return ttl is not None and ttl <= int(time.time())


class MemoryStore:
    """Dict-backed store for local dev and tests."""

    kind = "memory"

    def __init__(self) -> None:
        self._items: dict[tuple[str, str], tuple[str, int | None]] = {}
        self._lock = threading.Lock()

    def get(self, pk: str, sk: str, allow_expired: bool = False) -> dict | None:
        with self._lock:
            item = self._items.get((pk, sk))
        if item is None:
            return None
        raw, ttl = item
        if _expired(ttl) and not allow_expired:
            return None
        return json.loads(raw)

    def put(self, pk: str, sk: str, data: Any, ttl_seconds: int | None = None) -> None:
        ttl = int(time.time()) + ttl_seconds if ttl_seconds else None
        with self._lock:
            self._items[(pk, sk)] = (json.dumps(data, separators=(",", ":")), ttl)

    def query(self, pk: str, limit: int = 100, newest_first: bool = False) -> list[dict]:
        with self._lock:
            rows = sorted(
                ((sk, raw) for (p, sk), (raw, ttl) in self._items.items() if p == pk and not _expired(ttl)),
                reverse=newest_first,
            )
        return [json.loads(raw) for _, raw in rows[:limit]]

    def delete(self, pk: str, sk: str) -> None:
        with self._lock:
            self._items.pop((pk, sk), None)


class DynamoStore:
    """DynamoDB single-table store (pk/sk/data/ttl)."""

    kind = "dynamodb"

    def __init__(self, table_name: str) -> None:
        import boto3  # provided by the Lambda runtime; dev-only dependency locally

        self._table = boto3.resource("dynamodb").Table(table_name)

    def get(self, pk: str, sk: str, allow_expired: bool = False) -> dict | None:
        item = self._table.get_item(Key={"pk": pk, "sk": sk}).get("Item")
        if not item:
            return None
        ttl = int(item["ttl"]) if "ttl" in item else None
        if _expired(ttl) and not allow_expired:
            return None
        return json.loads(item["data"])

    def put(self, pk: str, sk: str, data: Any, ttl_seconds: int | None = None) -> None:
        item: dict[str, Any] = {"pk": pk, "sk": sk, "data": json.dumps(data, separators=(",", ":"))}
        if ttl_seconds:
            item["ttl"] = int(time.time()) + ttl_seconds
        self._table.put_item(Item=item)

    def query(self, pk: str, limit: int = 100, newest_first: bool = False) -> list[dict]:
        from boto3.dynamodb.conditions import Key

        now = int(time.time())
        out: list[dict] = []
        kwargs: dict[str, Any] = {
            "KeyConditionExpression": Key("pk").eq(pk),
            "ScanIndexForward": not newest_first,
        }
        while len(out) < limit:
            resp = self._table.query(**kwargs)
            for item in resp.get("Items", []):
                if "ttl" in item and int(item["ttl"]) <= now:
                    continue
                out.append(json.loads(item["data"]))
                if len(out) >= limit:
                    break
            if "LastEvaluatedKey" not in resp:
                break
            kwargs["ExclusiveStartKey"] = resp["LastEvaluatedKey"]
        return out

    def delete(self, pk: str, sk: str) -> None:
        self._table.delete_item(Key={"pk": pk, "sk": sk})


@lru_cache
def get_store() -> Store:
    settings = get_settings()
    if settings.table_name:
        return DynamoStore(settings.table_name)
    return MemoryStore()
