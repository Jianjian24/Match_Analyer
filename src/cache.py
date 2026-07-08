"""File-based cache with TTL support."""

from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from config import (
    CACHE_DIR,
    DETAIL_CACHE_DIR,
    FIXTURES_CACHE_DIR,
    META_CACHE_DIR,
    TTL_FINISHED,
    TTL_LIVE,
    TTL_ONGOING_SEASON_LIST,
)


def _ensure_dirs() -> None:
    for directory in (CACHE_DIR, FIXTURES_CACHE_DIR, DETAIL_CACHE_DIR, META_CACHE_DIR):
        directory.mkdir(parents=True, exist_ok=True)


def _meta_path(key: str) -> Path:
    safe = key.replace("/", "_").replace("\\", "_")
    return META_CACHE_DIR / f"{safe}.meta.json"


def _resolve_path(key: str) -> Path:
    return CACHE_DIR / key


class FileCache:
    """JSON file cache with optional TTL."""

    def __init__(self) -> None:
        _ensure_dirs()
        self._index_path = META_CACHE_DIR / "cache_index.json"
        self._index: dict[str, Any] = self._load_index()

    def _load_index(self) -> dict[str, Any]:
        if not self._index_path.exists():
            return {"entries": {}}
        with self._index_path.open(encoding="utf-8") as f:
            return json.load(f)

    def _save_index(self) -> None:
        with self._index_path.open("w", encoding="utf-8") as f:
            json.dump(self._index, f, ensure_ascii=False, indent=2)

    def _read_meta(self, key: str) -> dict[str, Any] | None:
        meta_file = _meta_path(key)
        if not meta_file.exists():
            return None
        with meta_file.open(encoding="utf-8") as f:
            return json.load(f)

    def _write_meta(self, key: str, ttl: int | None, extra: dict[str, Any] | None = None) -> None:
        meta: dict[str, Any] = {
            "key": key,
            "fetched_at": datetime.now(timezone.utc).isoformat(),
            "ttl": ttl,
        }
        if extra:
            meta.update(extra)
        with _meta_path(key).open("w", encoding="utf-8") as f:
            json.dump(meta, f, ensure_ascii=False, indent=2)

        self._index.setdefault("entries", {})[key] = {
            "fetched_at": meta["fetched_at"],
            "ttl": ttl,
        }
        self._save_index()

    def is_valid(self, key: str) -> bool:
        path = _resolve_path(key)
        if not path.exists():
            return False

        meta = self._read_meta(key)
        if meta is None:
            return True

        ttl = meta.get("ttl")
        if ttl is None:
            return True

        fetched_at = meta.get("fetched_at")
        if not fetched_at:
            return False

        fetched_ts = datetime.fromisoformat(fetched_at).timestamp()
        return (time.time() - fetched_ts) < ttl

    def get(self, key: str) -> Any | None:
        if not self.is_valid(key):
            return None

        path = _resolve_path(key)
        if not path.exists():
            return None

        with path.open(encoding="utf-8") as f:
            return json.load(f)

    def set(self, key: str, data: Any, ttl: int | None = None, extra_meta: dict[str, Any] | None = None) -> None:
        path = _resolve_path(key)
        path.parent.mkdir(parents=True, exist_ok=True)

        with path.open("w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

        self._write_meta(key, ttl, extra_meta)

    def invalidate(self, key: str) -> None:
        path = _resolve_path(key)
        meta_file = _meta_path(key)

        if path.exists():
            path.unlink()
        if meta_file.exists():
            meta_file.unlink()

        if key in self._index.get("entries", {}):
            del self._index["entries"][key]
            self._save_index()


def league_list_cache_key(league_id: int, season: int) -> str:
    return f"fixtures/league_{league_id}_season_{season}.json"


def fixture_detail_cache_key(fixture_id: int) -> str:
    return f"fixtures/detail/{fixture_id}.json"


def ttl_for_fixture_status(status: str) -> int | None:
    if status in ("FT", "AET", "PEN"):
        return TTL_FINISHED
    if status in ("1H", "HT", "2H", "ET", "BT", "P", "LIVE"):
        return TTL_LIVE
    return TTL_ONGOING_SEASON_LIST


def ttl_for_league_list(season: int, current_year: int | None = None) -> int | None:
    year = current_year or datetime.now(timezone.utc).year
    if season < year:
        return TTL_FINISHED
    return TTL_ONGOING_SEASON_LIST
