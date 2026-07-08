"""Aggregate analysis for score stability after a given minute."""

from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd

from config import DEFAULT_CHECK_MINUTE
from src.fetcher import load_cached_matches
from src.models import MatchSummary, parse_goal_events
from src.score import compare_at_minute, score_at_minute


@dataclass
class MatchAnalysisRow:
    fixture_id: int
    date: str
    home_team: str
    away_team: str
    season: int
    score_at_minute: str
    final_score: str
    changed: bool
    goals_after_minute: int
    total_goals: int
    match_state: str  # draw / home_lead / away_lead


@dataclass
class AnalysisReport:
    minute: int
    league_id: int
    seasons: list[int]
    total_in_cache: int
    analyzed: int
    pending: int
    unchanged: int
    changed: int
    unchanged_rate: float
    rows: list[MatchAnalysisRow] = field(default_factory=list)

    @property
    def coverage_rate(self) -> float:
        if self.total_in_cache == 0:
            return 0.0
        return self.analyzed / self.total_in_cache


def _match_state(home: int, away: int) -> str:
    if home == away:
        return "平局"
    if home > away:
        return "主队领先"
    return "客队领先"


def goals_after_minute(match: MatchSummary, minute: int) -> int:
    count = 0
    for event in match.events:
        if event.get("type") != "Goal":
            continue
        elapsed = (event.get("time") or {}).get("elapsed")
        if elapsed is not None and int(elapsed) > minute:
            count += 1
    return count


def analyze_match(match: MatchSummary, minute: int = DEFAULT_CHECK_MINUTE) -> MatchAnalysisRow:
    cmp = compare_at_minute(match, minute=minute)
    home_at, away_at = score_at_minute(
        match.events, minute, match.home_team_id, match.away_team_id
    )
    total_goals = len(parse_goal_events(match))

    return MatchAnalysisRow(
        fixture_id=match.fixture_id,
        date=match.date[:10],
        home_team=match.home_team,
        away_team=match.away_team,
        season=match.season,
        score_at_minute=cmp["score_at_minute"],
        final_score=cmp["final_score"],
        changed=cmp["changed"],
        goals_after_minute=goals_after_minute(match, minute),
        total_goals=total_goals,
        match_state=_match_state(home_at, away_at),
    )


def load_analyzable_matches(league_id: int, seasons: list[int]) -> tuple[list[MatchSummary], int]:
    all_matches: list[MatchSummary] = []
    total_in_cache = 0

    for season in seasons:
        season_matches = load_cached_matches(league_id, season)
        total_in_cache += len(season_matches)
        all_matches.extend(m for m in season_matches if m.events)

    return all_matches, total_in_cache


def run_analysis(
    league_id: int,
    seasons: list[int],
    minute: int = DEFAULT_CHECK_MINUTE,
) -> AnalysisReport:
    matches, total_in_cache = load_analyzable_matches(league_id, seasons)
    rows = [analyze_match(m, minute=minute) for m in matches]

    unchanged = sum(1 for r in rows if not r.changed)
    changed = len(rows) - unchanged

    return AnalysisReport(
        minute=minute,
        league_id=league_id,
        seasons=seasons,
        total_in_cache=total_in_cache,
        analyzed=len(rows),
        pending=total_in_cache - len(rows),
        unchanged=unchanged,
        changed=changed,
        unchanged_rate=unchanged / len(rows) if rows else 0.0,
        rows=rows,
    )


def report_to_dataframe(report: AnalysisReport) -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "日期": r.date,
                "主队": r.home_team,
                "客队": r.away_team,
                "赛季": r.season,
                f"{report.minute}分钟比分": r.score_at_minute,
                "终场比分": r.final_score,
                "是否变化": "是" if r.changed else "否",
                f"{report.minute}分钟后进球数": r.goals_after_minute,
                "全场进球": r.total_goals,
                "80分钟局势": r.match_state,
            }
            for r in report.rows
        ]
    )


def summary_by_score(report: AnalysisReport) -> pd.DataFrame:
    if not report.rows:
        return pd.DataFrame()

    df = report_to_dataframe(report)
    score_col = f"{report.minute}分钟比分"
    grouped = (
        df.groupby(score_col, as_index=False)
        .agg(
            场次=("是否变化", "count"),
            不变场次=("是否变化", lambda s: (s == "否").sum()),
            变化场次=("是否变化", lambda s: (s == "是").sum()),
        )
    )
    grouped["不变概率"] = (grouped["不变场次"] / grouped["场次"]).map(lambda x: f"{x:.1%}")
    grouped = grouped.sort_values("场次", ascending=False)
    return grouped


def summary_by_state(report: AnalysisReport) -> pd.DataFrame:
    if not report.rows:
        return pd.DataFrame()

    df = report_to_dataframe(report)
    grouped = (
        df.groupby("80分钟局势", as_index=False)
        .agg(
            场次=("是否变化", "count"),
            不变场次=("是否变化", lambda s: (s == "否").sum()),
        )
    )
    grouped["不变概率"] = (grouped["不变场次"] / grouped["场次"]).map(lambda x: f"{x:.1%}")
    return grouped


def late_goals_distribution(report: AnalysisReport) -> pd.DataFrame:
    if not report.rows:
        return pd.DataFrame()

    col = f"{report.minute}分钟后进球数"
    df = report_to_dataframe(report)
    dist = df[col].value_counts().sort_index().reset_index()
    dist.columns = ["进球数", "场次"]
    return dist


def format_summary_text(report: AnalysisReport) -> str:
    lines = [
        f"=== {report.minute} 分钟后比分不变概率分析 ===",
        f"联赛 ID: {report.league_id} | 赛季: {report.seasons}",
        f"缓存总场次: {report.total_in_cache} | 可分析: {report.analyzed} | 待补全 events: {report.pending}",
        f"数据覆盖率: {report.coverage_rate:.1%}",
        "",
        f"整体: {report.unchanged}/{report.analyzed} 场不变 → **{report.unchanged_rate:.1%}**",
        f"变化: {report.changed} 场 ({1 - report.unchanged_rate:.1%})",
    ]
    return "\n".join(lines)
