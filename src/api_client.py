"""API-Football HTTP client with quota tracking."""

from __future__ import annotations

import json
import os
import time
from datetime import date
from typing import Any

import requests
from dotenv import load_dotenv

from config import (
    API_BASE_URL,
    API_DAILY_LIMIT,
    API_REQUEST_INTERVAL_SEC,
    API_RETRY_COUNT,
    API_RETRY_DELAY_SEC,
    API_WARN_THRESHOLD,
    META_CACHE_DIR,
    PROJECT_ROOT,
)

load_dotenv(PROJECT_ROOT / ".env")


class ApiQuotaExceededError(RuntimeError):
    """Raised when daily API quota is nearly exhausted."""


class ApiFootballError(RuntimeError):
    """Raised when API returns an error response."""


class ApiFootballClient:
    def __init__(self, api_key: str | None = None) -> None:
        self.api_key = api_key or os.getenv("API_FOOTBALL_KEY", "")
        if not self.api_key:
            raise ValueError("API_FOOTBALL_KEY is not set. Copy .env.example to .env and add your key.")

        self.session = requests.Session()
        self.session.headers.update({"x-apisports-key": self.api_key})
        META_CACHE_DIR.mkdir(parents=True, exist_ok=True)
        self._usage_path = META_CACHE_DIR / "api_usage.json"
        self._last_request_at = 0.0

    def _load_usage(self) -> dict[str, Any]:
        if not self._usage_path.exists():
            return {"days": {}}
        with self._usage_path.open(encoding="utf-8") as f:
            return json.load(f)

    def _save_usage(self, usage: dict[str, Any]) -> None:
        with self._usage_path.open("w", encoding="utf-8") as f:
            json.dump(usage, f, ensure_ascii=False, indent=2)

    def get_today_count(self) -> int:
        usage = self._load_usage()
        today = date.today().isoformat()
        return int(usage.get("days", {}).get(today, 0))

    def _increment_usage(self) -> int:
        usage = self._load_usage()
        today = date.today().isoformat()
        days = usage.setdefault("days", {})
        days[today] = int(days.get(today, 0)) + 1
        self._save_usage(usage)
        return days[today]

    def _check_quota(self) -> None:
        count = self.get_today_count()
        if count >= API_WARN_THRESHOLD:
            raise ApiQuotaExceededError(
                f"Daily API quota nearly exhausted ({count}/{API_DAILY_LIMIT}). "
                "Try again tomorrow or use cached data."
            )

    def _wait_for_interval(self) -> None:
        elapsed = time.time() - self._last_request_at
        if elapsed < API_REQUEST_INTERVAL_SEC:
            time.sleep(API_REQUEST_INTERVAL_SEC - elapsed)

    def _backoff_delay(self, attempt: int) -> float:
        return API_RETRY_DELAY_SEC * (2**attempt)

    def get(self, endpoint: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        self._check_quota()

        url = f"{API_BASE_URL}/{endpoint.lstrip('/')}"
        last_error: Exception | None = None

        for attempt in range(API_RETRY_COUNT):
            self._wait_for_interval()

            response = self.session.get(url, params=params or {}, timeout=30)
            self._last_request_at = time.time()

            if response.status_code == 429:
                delay = self._backoff_delay(attempt)
                last_error = ApiFootballError(
                    f"HTTP 429 rate limit, retry in {delay:.0f}s (attempt {attempt + 1}/{API_RETRY_COUNT})"
                )
                time.sleep(delay)
                continue

            if response.status_code != 200:
                raise ApiFootballError(f"HTTP {response.status_code}: {response.text[:300]}")

            payload = response.json()
            errors = payload.get("errors")
            if errors:
                if errors.get("rateLimit"):
                    delay = self._backoff_delay(attempt)
                    last_error = ApiFootballError(
                        f"API rate limit, retry in {delay:.0f}s (attempt {attempt + 1}/{API_RETRY_COUNT})"
                    )
                    time.sleep(delay)
                    continue
                raise ApiFootballError(f"API errors: {errors}")

            self._increment_usage()
            remaining = response.headers.get("x-ratelimit-requests-remaining")
            if remaining is not None:
                payload["_rate_limit_remaining"] = remaining

            return payload

        raise last_error or ApiFootballError("Request failed after retries")

    def usage_summary(self) -> dict[str, Any]:
        count = self.get_today_count()
        return {
            "date": date.today().isoformat(),
            "count": count,
            "limit": API_DAILY_LIMIT,
            "remaining": max(0, API_DAILY_LIMIT - count),
            "warn_threshold": API_WARN_THRESHOLD,
            "request_interval_sec": API_REQUEST_INTERVAL_SEC,
        }
