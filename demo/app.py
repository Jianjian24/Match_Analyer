"""Streamlit demo for match timeline visualization."""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from config import DEFAULT_CHECK_MINUTE, DEFAULT_LEAGUE_ID, DEFAULT_LEAGUE_NAME, DEFAULT_SEASONS, API_REQUEST_INTERVAL_SEC
from src.analyzer import (
    late_goals_distribution,
    run_analysis,
    summary_by_score,
    summary_by_state,
)
from src.api_client import ApiFootballClient, ApiFootballError, ApiQuotaExceededError
from src.fetcher import FixtureFetcher, load_cached_matches
from src.models import MatchSummary, parse_goal_events
from src.score import compare_at_minute


st.set_page_config(page_title="Ball - 足球比赛分析", page_icon="⚽", layout="wide")


@st.cache_data(show_spinner=False)
def get_matches(league_id: int, season: int) -> list[dict]:
    matches = load_cached_matches(league_id, season)
    return [
        {
            "fixture_id": m.fixture_id,
            "label": m.label,
            "match": m,
        }
        for m in matches
    ]


def build_goal_timeline(match: MatchSummary) -> go.Figure:
    goals = parse_goal_events(match)
    fig = go.Figure()

    if goals:
        home_goals = [g for g in goals if g.is_home]
        away_goals = [g for g in goals if not g.is_home]

        if home_goals:
            fig.add_trace(
                go.Scatter(
                    x=[g.minute + (g.extra or 0) * 0.01 for g in home_goals],
                    y=[1] * len(home_goals),
                    mode="markers+text",
                    name=match.home_team,
                    marker=dict(size=14, color="#1f77b4"),
                    text=[f"{g.player}<br>{g.display_minute}" for g in home_goals],
                    textposition="top center",
                    hovertemplate="%{text}<extra></extra>",
                )
            )

        if away_goals:
            fig.add_trace(
                go.Scatter(
                    x=[g.minute + (g.extra or 0) * 0.01 for g in away_goals],
                    y=[0] * len(away_goals),
                    mode="markers+text",
                    name=match.away_team,
                    marker=dict(size=14, color="#d62728"),
                    text=[f"{g.player}<br>{g.display_minute}" for g in away_goals],
                    textposition="bottom center",
                    hovertemplate="%{text}<extra></extra>",
                )
            )

    fig.add_vline(
        x=DEFAULT_CHECK_MINUTE,
        line_dash="dash",
        line_color="gray",
        annotation_text=f"{DEFAULT_CHECK_MINUTE}'",
        annotation_position="top",
    )

    fig.update_layout(
        title="进球时间轴",
        xaxis_title="比赛分钟",
        yaxis=dict(
            tickmode="array",
            tickvals=[0, 1],
            ticktext=[match.away_team, match.home_team],
            range=[-0.5, 1.5],
        ),
        height=350,
        showlegend=True,
        margin=dict(l=40, r=40, t=60, b=40),
    )
    fig.update_xaxes(range=[0, 100])
    return fig


def render_match_card(match: MatchSummary) -> None:
    col1, col2, col3 = st.columns([2, 1, 2])
    with col1:
        st.markdown(f"### {match.home_team}")
    with col2:
        st.markdown(f"## {match.final_score}")
    with col3:
        st.markdown(f"### {match.away_team}")

    st.caption(f"{match.league_name} | {match.date[:10]} | 状态: {match.status}")


def render_stats_page(seasons: list[int], minute: int) -> None:
    st.subheader("走势统计：80 分钟后比分不变概率")
    report = run_analysis(DEFAULT_LEAGUE_ID, seasons, minute=minute)

    if report.analyzed == 0:
        st.warning("暂无带 events 的缓存数据，请先拉取比赛详情。")
        return

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("可分析场次", report.analyzed)
    c2.metric("不变概率", f"{report.unchanged_rate:.1%}")
    c3.metric("不变 / 变化", f"{report.unchanged} / {report.changed}")
    c4.metric("数据覆盖率", f"{report.coverage_rate:.1%}")

    if report.pending > 0:
        st.caption(
            f"缓存共 {report.total_in_cache} 场，其中 {report.pending} 场尚无 events，"
            f"以下统计基于已缓存的 {report.analyzed} 场。"
        )

    by_score = summary_by_score(report)
    by_state = summary_by_state(report)
    late = late_goals_distribution(report)

    col_l, col_r = st.columns(2)

    with col_l:
        st.markdown("#### 按 80 分钟比分")
        if not by_score.empty:
            fig = go.Figure()
            fig.add_trace(
                go.Bar(
                    x=by_score[f"{minute}分钟比分"],
                    y=by_score["不变场次"] / by_score["场次"],
                    text=by_score["不变概率"],
                    textposition="outside",
                    name="不变概率",
                    marker_color="#2ca02c",
                )
            )
            fig.update_layout(
                yaxis_title="不变概率",
                yaxis_tickformat=".0%",
                height=380,
                margin=dict(t=30, b=60),
            )
            st.plotly_chart(fig, use_container_width=True)
            st.dataframe(by_score, use_container_width=True, hide_index=True)

    with col_r:
        st.markdown("#### 按 80 分钟局势")
        if not by_state.empty:
            fig2 = go.Figure(
                data=[
                    go.Bar(
                        x=by_state["80分钟局势"],
                        y=by_state["不变场次"] / by_state["场次"],
                        text=by_state["不变概率"],
                        textposition="outside",
                        marker_color="#1f77b4",
                    )
                ]
            )
            fig2.update_layout(
                yaxis_title="不变概率",
                yaxis_tickformat=".0%",
                height=380,
                margin=dict(t=30, b=60),
            )
            st.plotly_chart(fig2, use_container_width=True)
            st.dataframe(by_state, use_container_width=True, hide_index=True)

    st.markdown(f"#### {minute} 分钟后进球数分布")
    if not late.empty:
        fig3 = go.Figure(
            data=[go.Bar(x=late["进球数"].astype(str), y=late["场次"], marker_color="#ff7f0e")]
        )
        fig3.update_layout(xaxis_title="进球数", yaxis_title="场次", height=300)
        st.plotly_chart(fig3, use_container_width=True)

    with st.expander("查看全部比赛明细"):
        from src.analyzer import report_to_dataframe

        st.dataframe(report_to_dataframe(report), use_container_width=True, hide_index=True)


def render_match_page(season: int) -> None:
    match_options = get_matches(DEFAULT_LEAGUE_ID, season)

    if not match_options:
        st.warning(
            f"暂无 {DEFAULT_LEAGUE_NAME} {season} 赛季缓存数据。"
            "请在左侧点击「拉取/更新数据」，或运行：\n\n"
            f"`python scripts/fetch_data.py --league {DEFAULT_LEAGUE_ID} --seasons {season}`"
        )
        return

    labels = [m["label"] for m in match_options]
    selected_label = st.selectbox("选择比赛", labels)
    selected = next(m for m in match_options if m["label"] == selected_label)
    match: MatchSummary = selected["match"]

    if not match.events:
        st.caption("该场比赛详情未缓存，正在拉取...")
        try:
            fetcher = FixtureFetcher()
            loaded = fetcher.ensure_fixture_cached(match.fixture_id)
            if loaded and loaded.events:
                match = loaded
                get_matches.clear()
            else:
                st.warning("无法获取该场比赛事件数据，请稍后重试。")
        except ApiQuotaExceededError as exc:
            st.error(str(exc))
        except Exception as exc:
            st.error(f"拉取失败: {exc}")

    render_match_card(match)

    comparison = compare_at_minute(match, minute=DEFAULT_CHECK_MINUTE)

    col_a, col_b, col_c = st.columns(3)
    with col_a:
        st.metric(f"{DEFAULT_CHECK_MINUTE} 分钟比分", comparison["score_at_minute"])
    with col_b:
        st.metric("终场比分", comparison["final_score"])
    with col_c:
        changed_text = "是 ⚠️" if comparison["changed"] else "否 ✅"
        st.metric("80分钟后是否变化", changed_text)

    if comparison["changed"]:
        st.info(
            f"该场比赛在 {DEFAULT_CHECK_MINUTE} 分钟时为 **{comparison['score_at_minute']}**，"
            f"终场为 **{comparison['final_score']}**。"
        )
    else:
        st.success(
            f"该场比赛在 {DEFAULT_CHECK_MINUTE} 分钟时为 **{comparison['score_at_minute']}**，"
            f"终场比分未发生变化。"
        )

    st.plotly_chart(build_goal_timeline(match), use_container_width=True)

    with st.expander("查看进球明细"):
        goals = parse_goal_events(match)
        if goals:
            df = pd.DataFrame(
                [
                    {
                        "分钟": g.display_minute,
                        "球队": g.team,
                        "球员": g.player,
                        "类型": g.detail,
                    }
                    for g in goals
                ]
            )
            st.dataframe(df, use_container_width=True, hide_index=True)
        else:
            st.write("本场比赛无进球记录。")

    with st.expander("查看原始 events 数据"):
        st.json(match.events)


def main() -> None:
    st.title("⚽ 足球比赛分析")
    tab_match, tab_stats = st.tabs(["单场分析", "走势统计"])

    with st.sidebar:
        st.header("数据控制")
        season = st.selectbox("赛季", DEFAULT_SEASONS, index=len(DEFAULT_SEASONS) - 1)
        stats_seasons = st.multiselect(
            "统计范围（赛季）",
            DEFAULT_SEASONS,
            default=[s for s in DEFAULT_SEASONS if s <= season] or [season],
        )
        force_refresh = st.checkbox("强制刷新（忽略缓存）", value=False)

        if st.button("拉取/更新数据", type="primary"):
            progress_bar = st.progress(0)
            status_text = st.empty()
            status_text.caption(f"每次 API 请求间隔约 {API_REQUEST_INTERVAL_SEC} 秒，请耐心等待…")

            def on_progress(current: int, total: int, msg: str) -> None:
                progress_bar.progress(current / total if total else 0)
                status_text.caption(f"{msg} ({current}/{total})，间隔 {API_REQUEST_INTERVAL_SEC}s/次")

            with st.spinner("正在从 API 拉取数据..."):
                try:
                    fetcher = FixtureFetcher()
                    matches, stats = fetcher.fetch_league_season(
                        DEFAULT_LEAGUE_ID,
                        season,
                        force=force_refresh,
                        on_progress=on_progress,
                    )
                    progress_bar.progress(1.0)
                    status_text.empty()
                    st.success(
                        f"完成！共 {stats['matches_loaded']} 场，API 调用 {stats['api_calls']} 次"
                    )
                    if stats.get("pending"):
                        st.info(f"仍有 {stats['pending']} 场待缓存，可再次点击继续拉取。")
                    get_matches.clear()
                except ApiQuotaExceededError as exc:
                    status_text.empty()
                    st.error(str(exc))
                except ApiFootballError as exc:
                    status_text.empty()
                    st.error(f"拉取失败: {exc}")
                except Exception as exc:
                    status_text.empty()
                    st.error(f"拉取失败: {exc}")

        try:
            client = ApiFootballClient()
            usage = client.usage_summary()
            st.caption(f"今日 API: {usage['count']}/{usage['limit']}")
        except Exception:
            pass

    with tab_stats:
        render_stats_page(stats_seasons or [season], DEFAULT_CHECK_MINUTE)

    with tab_match:
        render_match_page(season)


if __name__ == "__main__":
    main()
