"""Form guide (last 3 weeks) + strength of schedule."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from fantasy_recap.display import lookup_owner, with_owner
from fantasy_recap.standings import recompute_records_through


@dataclass(frozen=True)
class WeekChip:
    week: int
    record: str  # e.g. 7-2-0
    wins: int
    css: str  # hot / warm / cold


@dataclass(frozen=True)
class FormSosRow:
    team: str
    owner: str
    label: str
    season_record: str
    season_rank: int
    form_chips: list[WeekChip]
    form_totals: str
    form_wins: int
    trend: str  # up / down / flat
    trend_label: str
    sos: float  # 0-1 opponent win pct average
    sos_pct: str
    sos_rank: int  # 1 = hardest schedule
    sos_bar_pct: float
    opponents_note: str


@dataclass(frozen=True)
class FormSosData:
    period: int
    form_weeks: list[int]
    rows: list[FormSosRow]


def _week_record(payload: dict[str, Any]) -> tuple[int, int, int]:
    cr = payload.get("category_record") or {}
    return int(cr.get("w", 0)), int(cr.get("l", 0)), int(cr.get("t", 0))


def _win_pct(w: int, l: int, t: int) -> float:
    games = w + l + t
    if games <= 0:
        return 0.0
    # Standard: ties count as half win
    return (w + 0.5 * t) / games


def _chip_css(wins: int) -> str:
    if wins >= 6:
        return "hot"
    if wins >= 4:
        return "warm"
    return "cold"


def build_form_sos(
    history: dict[str, Any],
    period: int,
    *,
    owner_map: dict[str, str] | None = None,
    form_window: int = 3,
) -> FormSosData:
    form_start = max(1, period - form_window + 1)
    form_weeks = list(range(form_start, period + 1))

    season_records = recompute_records_through(history, period)
    # Rank by season wins (competition style not required for SOS helper).
    ranked = sorted(
        season_records.keys(),
        key=lambda t: (-season_records[t]["w"], season_records[t]["l"], t.lower()),
    )
    season_rank = {t: i + 1 for i, t in enumerate(ranked)}

    # Precompute standings records after each week for opponent strength.
    records_by_week = {
        week: recompute_records_through(history, week) for week in range(1, period + 1)
    }

    rows_raw: list[FormSosRow] = []
    sos_values: dict[str, float] = {}

    for team in ranked:
        period_teams = history["periods"][str(period)]["teams"]
        payload = period_teams[team]
        owner = lookup_owner(
            team, owner_map=owner_map, stored_owner=payload.get("owner")
        )

        chips: list[WeekChip] = []
        fw = fl = ft = 0
        week_wins: list[int] = []
        for week in form_weeks:
            wp = history["periods"][str(week)]["teams"][team]
            w, l, t = _week_record(wp)
            fw += w
            fl += l
            ft += t
            week_wins.append(w)
            chips.append(
                WeekChip(
                    week=week,
                    record=f"{w}-{l}-{t}",
                    wins=w,
                    css=_chip_css(w),
                )
            )

        # Trend: compare this week vs prior week in the window (or flat if only 1).
        if len(week_wins) >= 2:
            delta = week_wins[-1] - week_wins[-2]
            if delta >= 2:
                trend, trend_label = "up", f"+{delta} vs prior week"
            elif delta <= -2:
                trend, trend_label = "down", f"{delta} vs prior week"
            else:
                trend, trend_label = "flat", f"{delta:+d} vs prior week"
        else:
            trend, trend_label = "flat", "—"

        # SOS: average opponent season-to-date win% through each week faced.
        opp_pcts: list[float] = []
        opp_names: list[str] = []
        for week in range(1, period + 1):
            wp = history["periods"][str(week)]["teams"][team]
            opponent = wp.get("opponent")
            if not opponent:
                continue
            opp_names.append(str(opponent))
            orec = records_by_week[week][str(opponent)]
            opp_pcts.append(_win_pct(orec["w"], orec["l"], orec["t"]))
        sos = sum(opp_pcts) / len(opp_pcts) if opp_pcts else 0.0
        sos_values[team] = sos

        sw, sl, st = (
            season_records[team]["w"],
            season_records[team]["l"],
            season_records[team]["t"],
        )
        # Unique opponents note (most recent first-ish)
        uniq = []
        for name in reversed(opp_names):
            if name not in uniq:
                uniq.append(name)
        note = ", ".join(uniq[:4])
        if len(uniq) > 4:
            note += f" +{len(uniq) - 4}"

        rows_raw.append(
            FormSosRow(
                team=team,
                owner=owner,
                label=with_owner(team, owner),
                season_record=f"{sw}-{sl}-{st}",
                season_rank=season_rank[team],
                form_chips=chips,
                form_totals=f"{fw}-{fl}-{ft}",
                form_wins=fw,
                trend=trend,
                trend_label=trend_label,
                sos=sos,
                sos_pct=f"{sos * 100:.1f}%",
                sos_rank=0,  # fill below
                sos_bar_pct=0.0,
                opponents_note=note,
            )
        )

    # Hardest schedule = highest opponent win% => sos_rank 1
    by_sos = sorted(rows_raw, key=lambda r: (-r.sos, r.team.lower()))
    sos_rank = {r.team: i + 1 for i, r in enumerate(by_sos)}
    max_sos = max((r.sos for r in rows_raw), default=1.0) or 1.0

    rows: list[FormSosRow] = []
    for r in rows_raw:
        rows.append(
            FormSosRow(
                team=r.team,
                owner=r.owner,
                label=r.label,
                season_record=r.season_record,
                season_rank=r.season_rank,
                form_chips=r.form_chips,
                form_totals=r.form_totals,
                form_wins=r.form_wins,
                trend=r.trend,
                trend_label=r.trend_label,
                sos=r.sos,
                sos_pct=r.sos_pct,
                sos_rank=sos_rank[r.team],
                sos_bar_pct=round(100.0 * r.sos / max_sos, 2),
                opponents_note=r.opponents_note,
            )
        )

    # Display order: best form first, then season rank.
    rows.sort(key=lambda r: (-r.form_wins, r.season_rank, r.team.lower()))

    return FormSosData(period=period, form_weeks=form_weeks, rows=rows)