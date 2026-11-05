"""Persistent storage for complete model responses and original call metadata."""

import hashlib
import json
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Any


def canonical_key(request: dict[str, Any]) -> str:
    """Hash a JSON request identity without depending on dict insertion order."""
    return hashlib.sha256(_json(request).encode("utf-8")).hexdigest()


def _json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


class OfflineCacheMiss(LookupError):
    """Offline replay has no completion for the effective request."""


class SQLiteCache:
    """File-backed cache; the first completed response for a key wins."""

    def __init__(self, path: str | Path):
        if str(path) == ":memory:":
            raise ValueError("SQLiteCache requires a file path")
        self.path = Path(path).resolve()
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("CREATE TABLE IF NOT EXISTS completions_v1 "
                       "(key TEXT PRIMARY KEY, result TEXT NOT NULL)")

    def get(self, key: str) -> dict[str, Any] | None:
        """Read the saved completion, or return None on a miss."""
        with closing(sqlite3.connect(self.path)) as db:
            row = db.execute("SELECT result FROM completions_v1 WHERE key = ?", (key,)).fetchone()
        return json.loads(row[0]) if row else None

    def put(self, key: str, result: dict[str, Any]) -> None:
        """Store a successful result without replacing an existing completion."""
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("INSERT OR IGNORE INTO completions_v1 VALUES (?, ?)", (key, _json(result)))
