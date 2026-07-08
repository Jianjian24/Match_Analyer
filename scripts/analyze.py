#!/usr/bin/env python3
"""CLI: analyze score stability after 80 minutes using cached data."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from config import DEFAULT_CHECK_MINUTE, DEFAULT_LEAGUE_ID, DEFAULT_SEASONS
from src.analyzer import (
    format_summary_text,
    late_goals_distribution,
    run_analysis,
    summary_by_score,
    summary_by_state,
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Analyze score stability after N minutes")
    parser.add_argument("--league", type=int, default=DEFAULT_LEAGUE_ID)
    parser.add_argument("--seasons", type=str, default=",".join(str(s) for s in DEFAULT_SEASONS))
    parser.add_argument("--minute", type=int, default=DEFAULT_CHECK_MINUTE)
    parser.add_argument("--export", type=str, default=None, help="Export detail CSV path")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    seasons = [int(s.strip()) for s in args.seasons.split(",") if s.strip()]

    report = run_analysis(args.league, seasons, minute=args.minute)
    print(format_summary_text(report))
    print()

    if report.analyzed == 0:
        print("无可分析数据。请先运行 fetch_data.py 拉取比赛 events。")
        return 1

    if report.pending > 0:
        print(f"注意: {report.pending} 场比赛尚无 events 缓存，统计基于已缓存的 {report.analyzed} 场。")
        print("继续运行 fetch_data.py 可扩大样本。\n")

    print(f"--- 按 {args.minute} 分钟比分分组 ---")
    by_score = summary_by_score(report)
    print(by_score.to_string(index=False))
    print()

    print("--- 按 80 分钟局势分组 ---")
    by_state = summary_by_state(report)
    print(by_state.to_string(index=False))
    print()

    print(f"--- {args.minute} 分钟后进球数分布 ---")
    late = late_goals_distribution(report)
    print(late.to_string(index=False))

    if args.export:
        from src.analyzer import report_to_dataframe

        df = report_to_dataframe(report)
        out = Path(args.export)
        out.parent.mkdir(parents=True, exist_ok=True)
        df.to_csv(out, index=False, encoding="utf-8-sig")
        print(f"\n明细已导出: {out}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
