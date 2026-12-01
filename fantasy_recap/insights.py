"""Week pulse charts: category-win bars + season cumulative-wins trajectory."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from fantasy_recap.display import lookup_owner, with_owner
from fantasy_recap.standings import recompute_records_through

# Stable, high-contrast palette (not purple-default AI sludge).
TEAM_COLORS = [
    "#0d9488",  # teal
    "#c2410c",  # burnt orange
    "#1d4ed8",  # blue
    "#b45309",  # amber
    "#be123c",  # rose
    "#365314",  # olive
    "#0369a1",  # sky
    "#7c2d12",  # brown
    "#4b5563",  # slate
    "#0f766e",  # deep teal
]


@dataclass(frozen=True)
class WeekBar:
    team: str
    owner: str
    label: str
    wins: int
    losses: int
    ties: int
    color: str
    width_pct: float


@dataclass(frozen=True)
class TrajectorySeries:
    team: str
    label: str
    color: str
    points: list[tuple[int, int]]  # (week, cumulative_wins)
    polyline: str
    end_x: float
    end_y: float
    end_wins: int


@dataclass(frozen=True)
class InsightsData:
    period: int
    bars: list[WeekBar]
    series: list[TrajectorySeries]
    chart_width: int
    chart_height: int
    max_cum_wins: int
    weeks: list[int]
    x_ticks: list[dict[str, Any]]
    y_ticks: list[dict[str, Any]]


def build_insights(
    history: dict[str, Any],
    period: int,
    *,
    owner_map: dict[str, str] | None = None,
) -> InsightsData:
    period_entry = history["periods"][str(period)]["teams"]
    # Color by alphabetical team for stability across weeks.
    color_by_team = {
        team: TEAM_COLORS[i % len(TEAM_COLORS)]
        for i, team in enumerate(sorted(period_entry.keys(), key=str.lower))
    }

    bars: list[WeekBar] = []
    for team, payload in period_entry.items():
        cr = payload["category_record"]
        w, l, t = int(cr["w"]), int(cr["l"]), int(cr["t"])
        owner = lookup_owner(
            team,
            owner_map=owner_map,
            stored_owner=payload.get("owner"),
        )
        bars.append(
            WeekBar(
                team=team,
                owner=owner,
                label=with_owner(team, owner),
                wins=w,
                losses=l,
                ties=t,
                color=color_by_team[team],
                width_pct=0.0,
            )
        )
    bars.sort(key=lambda b: (-b.wins, b.losses, b.team.lower()))
    # Scale bars to 9 categories max.
    bars = [
        WeekBar(
            team=b.team,
            owner=b.owner,
            label=b.label,
            wins=b.wins,
            losses=b.losses,
            ties=b.ties,
            color=b.color,
            width_pct=round(100.0 * b.wins / 9.0, 2),
        )
        for b in bars
    ]

    weeks = list(range(1, period + 1))
    cum_by_team: dict[str, list[tuple[int, int]]] = {t: [] for t in period_entry}
    max_cum = 0
    for week in weeks:
        records = recompute_records_through(history, week)
        for team in cum_by_team:
            wins = int(records[team]["w"])
            cum_by_team[team].append((week, wins))
            max_cum = max(max_cum, wins)
    max_cum = max(max_cum, 1)

    # SVG layout
    left, right, top, bottom = 48, 860, 24, 220
    chart_width, chart_height = 920, 260
    plot_w = right - left
    plot_h = bottom - top

    def x_for(week: int) -> float:
        if len(weeks) == 1:
            return left + plot_w / 2
        return left + plot_w * (week - 1) / (len(weeks) - 1)

    def y_for(wins: int) -> float:
        return bottom - plot_h * (wins / max_cum)

    series: list[TrajectorySeries] = []
    # Draw in reverse standings-ish order so leaders sit on top visually:
    # sort by final cumulative wins ascending so highest paints last.
    ordered_teams = sorted(
        cum_by_team.keys(),
        key=lambda t: (cum_by_team[t][-1][1], t.lower()),
    )
    for team in ordered_teams:
        pts = cum_by_team[team]
        coords = [(x_for(w), y_for(v)) for w, v in pts]
        poly = " ".join(f"{x:.1f},{y:.1f}" for x, y in coords)
        owner = lookup_owner(
            team,
            owner_map=owner_map,
            stored_owner=(period_entry.get(team) or {}).get("owner"),
        )
        series.append(
            TrajectorySeries(
                team=team,
                label=with_owner(team, owner),
                color=color_by_team[team],
                points=pts,
                polyline=poly,
                end_x=coords[-1][0],
                end_y=coords[-1][1],
                end_wins=pts[-1][1],
            )
        )

    x_ticks = [{"week": w, "x": x_for(w)} for w in weeks]
    # ~5 y ticks
    step = max(1, max_cum // 4)
    y_vals = list(range(0, max_cum + 1, step))
    if y_vals[-1] != max_cum:
        y_vals.append(max_cum)
    y_ticks = [{"wins": v, "y": y_for(v)} for v in y_vals]

    return InsightsData(
        period=period,
        bars=bars,
        series=series,
        chart_width=chart_width,
        chart_height=chart_height,
        max_cum_wins=max_cum,
        weeks=weeks,
        x_ticks=x_ticks,
        y_ticks=y_ticks,
    )