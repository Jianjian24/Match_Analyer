"""Score reconstruction from match events."""

from __future__ import annotations

from typing import Any

from src.models import MatchSummary, parse_goal_events


def score_at_minute(events: list[dict[str, Any]], minute: int, home_team_id: int, away_team_id: int) -> tuple[int, int]:
    home = 0
    away = 0

    for event in events:
        if event.get("type") != "Goal":
            continue

        time_info = event.get("time") or {}
        elapsed = time_info.get("elapsed")
        if elapsed is None or int(elapsed) > minute:
            continue

        team_id = (event.get("team") or {}).get("id")
        if team_id == home_team_id:
            home += 1
        elif team_id == away_team_id:
            away += 1

    return home, away


def compare_at_minute(match: MatchSummary, minute: int = 80) -> dict[str, Any]:
    home_at, away_at = score_at_minute(
        match.events, minute, match.home_team_id, match.away_team_id
    )
    final_home = match.home_goals if match.home_goals is not None else home_at
    final_away = match.away_goals if match.away_goals is not None else away_at

    score_at = f"{home_at}:{away_at}"
    final_score = f"{final_home}:{final_away}"
    changed = score_at != final_score

    return {
        "minute": minute,
        "score_at_minute": score_at,
        "home_at_minute": home_at,
        "away_at_minute": away_at,
        "final_score": final_score,
        "final_home": final_home,
        "final_away": final_away,
        "changed": changed,
    }
