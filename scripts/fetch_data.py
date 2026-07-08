#!/usr/bin/env python3
"""CLI to fetch and cache football match data."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from config import DEFAULT_LEAGUE_ID, DEFAULT_SEASONS
from src.api_client import ApiFootballClient, ApiQuotaExceededError
from src.fetcher import FixtureFetcher


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Fetch and cache football fixtures from API-Football")
    parser.add_argument("--league", type=int, default=DEFAULT_LEAGUE_ID, help="League ID (default: 39 Premier League)")
    parser.add_argument(
        "--seasons",
        type=str,
        default=",".join(str(s) for s in DEFAULT_SEASONS),
        help="Comma-separated seasons, e.g. 2024,2025",
    )
    parser.add_argument("--force", action="store_true", help="Bypass cache and refetch from API")
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Max number of fixtures to fetch details for (default: all uncached)",
    )
    parser.add_argument(
        "--max-api-calls",
        type=int,
        default=None,
        help="Max API calls per run (default: from config, 90)",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    seasons = [int(s.strip()) for s in args.seasons.split(",") if s.strip()]

    try:
        client = ApiFootballClient()
        fetcher = FixtureFetcher(client=client)

        print(f"League ID: {args.league}")
        print(f"Seasons: {seasons}")
        print(f"Force refresh: {args.force}")
        print()

        total_api_calls = 0
        for season in seasons:
            print(f"--- Season {season} ---")
            matches, stats = fetcher.fetch_league_season(
                args.league,
                season,
                force=args.force,
                limit=args.limit,
                max_api_calls=args.max_api_calls,
            )
            total_api_calls += stats["api_calls"]
            print(f"  Fixtures total: {stats['fixtures_total']}")
            print(f"  Matches loaded: {stats['matches_loaded']}")
            print(f"  Fetched: {stats['fetched']}, Cached: {stats['cached']}, API calls: {stats['api_calls']}")
            if stats.get("pending"):
                print(f"  Pending (not cached): {stats['pending']}")
            if stats.get("skipped_quota"):
                print(f"  Skipped (quota limit): {stats['skipped_quota']} — re-run tomorrow or increase --max-api-calls")

        usage = client.usage_summary()
        print()
        print(f"API usage today: {usage['count']}/{usage['limit']} (remaining: {usage['remaining']})")
        print(f"Total API calls this run: {total_api_calls}")
        return 0

    except ApiQuotaExceededError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
