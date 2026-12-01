"""Weekly category W/L/T heatmap — teams × 9 categories."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from fantasy_recap.config import CATEGORIES
from fantasy_recap.display import lookup_owner, with_owner
from fantasy_recap.standings import recompute_records_through


@dataclass(frozen=True)
class HeatCell:
    result: str  # W / L / T
    css: str
    value: str  # formatted stat for tooltip/label


@dataclass(frozen=True)
class HeatRow:
    team: str
    owner: str
    label: str
    opponent: str
    week_record: str
    cells: list[HeatCell]


@dataclass(frozen=True)
class HeatmapData:
    period: int
    categories: list[str]
    rows: list[HeatRow]


def build_heatmap(
    history: dict[str, Any],
    period: int,
    *,
    owner_map: dict[str, str] | None = None,
) -> HeatmapData:
    period_teams = history["periods"][str(period)]["teams"]
    # Order rows by current cumulative standings (best first), then name.
    standings_records = recompute_records_through(history, period)
    ordered = sorted(
        period_teams.keys(),
        key=lambda t: (
            -standings_records[t]["w"],
            standings_records[t]["l"],
            t.lower(),
        ),
    )

    rows: list[HeatRow] = []
    for team in ordered:
        payload = period_teams[team]
        owner = lookup_owner(
            team,
            owner_map=owner_map,
            stored_owner=payload.get("owner"),
        )
        results = payload.get("results") or {}
        stats = payload.get("stats") or {}
        cr = payload.get("category_record") or {}
        week_record = f"{cr.get('w', 0)}-{cr.get('l', 0)}-{cr.get('t', 0)}"
        cells: list[HeatCell] = []
        for cat in CATEGORIES:
            result = str(results.get(cat, "")).upper()
            if result not in {"W", "L", "T"}:
                result = "?"
            css = {"W": "win", "L": "loss", "T": "tie"}.get(result, "unknown")
            raw = stats.get(cat)
            if cat in {"FG%", "FT%"} and raw is not None:
                value = f"{float(raw):.4f}"
            elif raw is not None:
                value = str(int(round(float(raw))))
            else:
                value = ""
            cells.append(HeatCell(result=result, css=css, value=value))
        rows.append(
            HeatRow(
                team=team,
                owner=owner,
                label=with_owner(team, owner),
                opponent=str(payload.get("opponent") or ""),
                week_record=week_record,
                cells=cells,
            )
        )

    return HeatmapData(
        period=period,
        categories=list(CATEGORIES),
        rows=rows,
    )