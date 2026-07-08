"""Data models for match and event parsing."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass
class GoalEvent:
    fixture_id: int
    minute: int
    extra: int | None
    team: str
    team_id: int
    player: str
    detail: str
    is_home: bool

    @property
    def display_minute(self) -> str:
        if self.extra:
            return f"{self.minute}+{self.extra}'"
        return f"{self.minute}'"


@dataclass
class MatchSummary:
    fixture_id: int
    league_id: int
    league_name: str
    season: int
    date: str
    status: str
    home_team: str
    away_team: str
    home_team_id: int
    away_team_id: int
    home_goals: int | None
    away_goals: int | None
    events: list[dict[str, Any]]
    raw: dict[str, Any]

    @property
    def final_score(self) -> str:
        if self.home_goals is None or self.away_goals is None:
            return "-"
        return f"{self.home_goals}:{self.away_goals}"

    @property
    def label(self) -> str:
        return f"{self.date[:10]} | {self.home_team} {self.final_score} {self.away_team}"


def parse_match_summary(item: dict[str, Any]) -> MatchSummary:
    fixture = item["fixture"]
    league = item["league"]
    teams = item["teams"]
    goals = item["goals"]

    return MatchSummary(
        fixture_id=fixture["id"],
        league_id=league["id"],
        league_name=league["name"],
        season=league["season"],
        date=fixture["date"],
        status=fixture["status"]["short"],
        home_team=teams["home"]["name"],
        away_team=teams["away"]["name"],
        home_team_id=teams["home"]["id"],
        away_team_id=teams["away"]["id"],
        home_goals=goals["home"],
        away_goals=goals["away"],
        events=item.get("events") or [],
        raw=item,
    )


def parse_goal_events(match: MatchSummary) -> list[GoalEvent]:
    goals: list[GoalEvent] = []
    for event in match.events:
        if event.get("type") != "Goal":
            continue

        team = event.get("team", {})
        time_info = event.get("time", {})
        team_id = team.get("id")
        goals.append(
            GoalEvent(
                fixture_id=match.fixture_id,
                minute=int(time_info.get("elapsed") or 0),
                extra=time_info.get("extra"),
                team=team.get("name", ""),
                team_id=team_id,
                player=(event.get("player") or {}).get("name", "Unknown"),
                detail=event.get("detail", ""),
                is_home=team_id == match.home_team_id,
            )
        )

    goals.sort(key=lambda g: (g.minute, g.extra or 0))
    return goals
