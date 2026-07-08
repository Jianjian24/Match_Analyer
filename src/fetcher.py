"""Fetch fixtures and match details from API-Football with caching."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from config import API_DEFAULT_MAX_CALLS_PER_RUN
from src.api_client import ApiFootballClient, ApiQuotaExceededError
from src.cache import (
    FileCache,
    fixture_detail_cache_key,
    league_list_cache_key,
    ttl_for_fixture_status,
    ttl_for_league_list,
)
from src.models import MatchSummary, parse_match_summary


FINISHED_STATUSES = "FT-AET-PEN"


class FixtureFetcher:
    def __init__(self, client: ApiFootballClient | None = None, cache: FileCache | None = None) -> None:
        self.client = client or ApiFootballClient()
        self.cache = cache or FileCache()

    def fetch_league_fixtures(
        self, league_id: int, season: int, force: bool = False
    ) -> tuple[list[dict[str, Any]], dict[str, int]]:
        cache_key = league_list_cache_key(league_id, season)
        stats = {"fetched": 0, "cached": 0, "api_calls": 0}

        if not force:
            cached = self.cache.get(cache_key)
            if cached is not None:
                stats["cached"] = 1
                return cached.get("response", []), stats

        payload = self.client.get(
            "fixtures",
            {"league": league_id, "season": season, "status": FINISHED_STATUSES},
        )
        stats["api_calls"] += 1
        stats["fetched"] = 1

        response = payload.get("response", [])
        ttl = ttl_for_league_list(season)
        self.cache.set(
            cache_key,
            payload,
            ttl=ttl,
            extra_meta={"league_id": league_id, "season": season, "count": len(response)},
        )
        return response, stats

    def _fetch_single_fixture(self, fixture_id: int, force: bool = False) -> tuple[MatchSummary | None, dict[str, int]]:
        stats = {"fetched": 0, "cached": 0, "api_calls": 0}
        cache_key = fixture_detail_cache_key(fixture_id)

        if not force:
            cached = self.cache.get(cache_key)
            if cached is not None:
                items = cached.get("response", [])
                if items:
                    stats["cached"] = 1
                    return parse_match_summary(items[0]), stats

        payload = self.client.get("fixtures", {"id": fixture_id})
        stats["api_calls"] += 1

        items = payload.get("response", [])
        if not items:
            return None, stats

        item = items[0]
        status = item["fixture"]["status"]["short"]
        single_payload = {"response": [item], "results": 1}
        self.cache.set(
            cache_key,
            single_payload,
            ttl=ttl_for_fixture_status(status),
            extra_meta={"fixture_id": fixture_id, "status": status},
        )
        stats["fetched"] = 1
        return parse_match_summary(item), stats

    def fetch_fixture_details(
        self,
        fixture_ids: list[int],
        force: bool = False,
        limit: int | None = None,
        max_api_calls: int | None = API_DEFAULT_MAX_CALLS_PER_RUN,
        on_progress: Callable[[int, int, str], None] | None = None,
    ) -> tuple[list[MatchSummary], dict[str, int]]:
        """Fetch fixture details one-by-one (required for free API plan)."""
        stats = {"fetched": 0, "cached": 0, "api_calls": 0, "skipped_quota": 0, "pending": 0}
        matches: list[MatchSummary] = []
        api_calls_made = 0

        ids_to_process = fixture_ids
        if limit is not None:
            ids_to_process = ids_to_process[:limit]

        for idx, fixture_id in enumerate(ids_to_process):
            if on_progress:
                on_progress(idx + 1, len(ids_to_process), f"处理比赛 {fixture_id}")

            if max_api_calls is not None and api_calls_made >= max_api_calls:
                cache_key = fixture_detail_cache_key(fixture_id)
                if force or not self.cache.is_valid(cache_key):
                    stats["skipped_quota"] += 1
                    continue

            try:
                match, single_stats = self._fetch_single_fixture(fixture_id, force=force)
            except ApiQuotaExceededError:
                stats["skipped_quota"] += len(ids_to_process) - ids_to_process.index(fixture_id)
                break

            stats["fetched"] += single_stats["fetched"]
            stats["cached"] += single_stats["cached"]
            stats["api_calls"] += single_stats["api_calls"]
            api_calls_made += single_stats["api_calls"]

            if match is not None:
                matches.append(match)

        uncached_pending = sum(
            1
            for fid in fixture_ids
            if not self.cache.is_valid(fixture_detail_cache_key(fid))
        )
        stats["pending"] = uncached_pending
        matches.sort(key=lambda m: m.date, reverse=True)
        return matches, stats

    def fetch_league_season(
        self,
        league_id: int,
        season: int,
        force: bool = False,
        limit: int | None = None,
        max_api_calls: int | None = API_DEFAULT_MAX_CALLS_PER_RUN,
        on_progress: Callable[[int, int, str], None] | None = None,
    ) -> tuple[list[MatchSummary], dict[str, int]]:
        fixtures, list_stats = self.fetch_league_fixtures(league_id, season, force=force)
        fixture_ids = [item["fixture"]["id"] for item in fixtures]
        matches, detail_stats = self.fetch_fixture_details(
            fixture_ids, force=force, limit=limit, max_api_calls=max_api_calls, on_progress=on_progress
        )

        combined = {
            "fetched": list_stats["fetched"] + detail_stats["fetched"],
            "cached": list_stats["cached"] + detail_stats["cached"],
            "api_calls": list_stats["api_calls"] + detail_stats["api_calls"],
            "fixtures_total": len(fixture_ids),
            "skipped_quota": detail_stats.get("skipped_quota", 0),
            "pending": detail_stats.get("pending", 0),
            "matches_loaded": len(matches),
        }
        return matches, combined

    def ensure_fixture_cached(self, fixture_id: int, force: bool = False) -> MatchSummary | None:
        """Load one fixture from cache or API (for lazy loading in demo)."""
        match, _ = self._fetch_single_fixture(fixture_id, force=force)
        return match


def load_cached_matches(league_id: int, season: int) -> list[MatchSummary]:
    """Load matches from cache only (no API calls)."""
    cache = FileCache()
    list_key = league_list_cache_key(league_id, season)
    list_data = cache.get(list_key)
    if not list_data:
        return []

    matches: list[MatchSummary] = []
    for item in list_data.get("response", []):
        fixture_id = item["fixture"]["id"]
        detail_key = fixture_detail_cache_key(fixture_id)
        detail_data = cache.get(detail_key)
        if detail_data and detail_data.get("response"):
            matches.append(parse_match_summary(detail_data["response"][0]))
        else:
            # Include list-only summary so UI can show all fixtures
            matches.append(parse_match_summary({**item, "events": []}))

    matches.sort(key=lambda m: m.date, reverse=True)
    return matches
