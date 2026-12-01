"""Playoff picture from ESPN league settings + current category standings."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from fantasy_recap.display import lookup_owner, with_owner
from fantasy_recap.standings import build_standings


@dataclass(frozen=True)
class PlayoffSettings:
    reg_season_weeks: int
    playoff_teams: int
    playoff_matchup_length: int
    playoff_seed_tie_rule: str
    reseed: bool
    current_week: int
    weeks_remaining: int
    playoffs_started: bool
    format_blurb: str


@dataclass(frozen=True)
class PlayoffRow:
    seed: int | None  # projected seed if in; None if out
    status: str  # IN / BUBBLE / OUT
    status_css: str
    rank: int
    team: str
    owner: str
    label: str
    record: str
    wins: int
    losses: int
    ties: int
    win_pct: float
    vs_cutoff: int  # category wins relative to last playoff spot (positive = above)
    vs_first: int  # category wins behind/ahead of 1st (usually <= 0)
    movement: int | None
    note: str


@dataclass(frozen=True)
class PlayoffData:
    settings: PlayoffSettings
    cutoff_wins: int
    cutoff_team: str
    rows: list[PlayoffRow]
    bracket_lines: list[str]


def load_playoff_settings(league: Any, current_week: int) -> PlayoffSettings:
    settings = league.settings
    reg = int(getattr(settings, "reg_season_count", 0) or 0)
    playoff_teams = int(getattr(settings, "playoff_team_count", 0) or 0)
    length = int(getattr(settings, "playoff_matchup_period_length", 1) or 1)
    seed_rule = str(getattr(settings, "playoff_seed_tie_rule", "") or "UNKNOWN")
    raw = getattr(settings, "_raw_schedule_settings", {}) or {}
    reseed = bool(raw.get("playoffReseed", False))
    weeks_remaining = max(0, reg - current_week)
    started = current_week > reg if reg else False

    if playoff_teams == 6:
        bracket = (
            f"Top {playoff_teams} make it after Week {reg}. "
            f"Seeds 1–2 get a first-round bye; 3-vs-6 and 4-vs-5 in Week {reg + 1}; "
            f"semis Week {reg + 2}; finals Week {reg + 3}. "
            f"Playoff matchups are {length}-week; seeding tiebreaker: {seed_rule}"
            f"{'; reseed enabled' if reseed else '; no reseed'}."
        )
    elif playoff_teams == 4:
        bracket = (
            f"Top {playoff_teams} make it after Week {reg}. "
            f"Semis Week {reg + 1}, finals Week {reg + 2}. "
            f"Playoff matchups are {length}-week; seeding tiebreaker: {seed_rule}."
        )
    else:
        bracket = (
            f"Top {playoff_teams} of {getattr(settings, 'team_count', '?')} make playoffs "
            f"after Week {reg}. Playoff matchups are {length}-week; "
            f"seeding tiebreaker: {seed_rule}."
        )

    return PlayoffSettings(
        reg_season_weeks=reg,
        playoff_teams=playoff_teams,
        playoff_matchup_length=length,
        playoff_seed_tie_rule=seed_rule,
        reseed=reseed,
        current_week=current_week,
        weeks_remaining=weeks_remaining,
        playoffs_started=started,
        format_blurb=bracket,
    )


def _win_pct(w: int, l: int, t: int) -> float:
    games = w + l + t
    if games <= 0:
        return 0.0
    return (w + 0.5 * t) / games


def build_playoff_picture(
    history: dict[str, Any],
    period: int,
    *,
    league: Any,
    owner_map: dict[str, str] | None = None,
) -> PlayoffData:
    settings = load_playoff_settings(league, period)
    standings = build_standings(history, period, owner_map=owner_map)
    if not standings:
        raise ValueError("No standings available for playoff picture.")

    playoff_n = settings.playoff_teams
    # Cutoff = last playoff spot by current ranking order.
    cutoff_row = standings[min(playoff_n, len(standings)) - 1]
    cutoff_wins = cutoff_row.wins
    cutoff_team = cutoff_row.team
    first_wins = standings[0].wins

    bracket_lines: list[str] = []
    if playoff_n == 6 and not settings.playoffs_started:
        seeds = standings[:6]
        bracket_lines = [
            f"Projected bracket (if playoffs started today):",
            f"  Bye: (1) {seeds[0].display_team}  |  (2) {seeds[1].display_team}",
            f"  {settings.reg_season_weeks + 1}: (3) {seeds[2].display_team} vs (6) {seeds[5].display_team}",
            f"  {settings.reg_season_weeks + 1}: (4) {seeds[3].display_team} vs (5) {seeds[4].display_team}",
        ]
    elif playoff_n >= 1:
        bracket_lines = [
            "Projected seeds (if playoffs started today):",
            *[
                f"  ({i}) {row.display_team} — {row.wins}-{row.losses}-{row.ties}"
                for i, row in enumerate(standings[:playoff_n], start=1)
            ],
        ]

    rows: list[PlayoffRow] = []
    for idx, row in enumerate(standings):
        place = idx + 1  # display order position (not competition rank)
        seed: int | None
        if place <= playoff_n:
            seed = place
            # Last two playoff spots are the bubble for 6-team fields.
            if playoff_n >= 6 and place >= playoff_n - 1:
                status, status_css = "IN / BUBBLE", "bubble"
            else:
                status, status_css = "IN", "in"
        elif place == playoff_n + 1:
            seed = None
            status, status_css = "OUT / BUBBLE", "bubble"
        else:
            seed = None
            status, status_css = "OUT", "out"

        vs_cutoff = row.wins - cutoff_wins
        vs_first = row.wins - first_wins
        if vs_cutoff > 0:
            note = f"+{vs_cutoff} cat wins above cutoff"
        elif vs_cutoff == 0 and place <= playoff_n:
            note = "On the playoff line"
        elif vs_cutoff == 0:
            note = "Tied with cutoff on wins — seed/tiebreaker matters"
        else:
            note = f"{vs_cutoff} cat wins below cutoff"

        if settings.weeks_remaining == 0 and not settings.playoffs_started:
            note = "Regular season complete — seeds locked pending ESPN finalization"
        if settings.playoffs_started:
            note = "Playoffs in progress"

        owner = row.owner or lookup_owner(row.team, owner_map=owner_map)
        rows.append(
            PlayoffRow(
                seed=seed,
                status=status,
                status_css=status_css,
                rank=row.rank,
                team=row.team,
                owner=owner,
                label=row.display_team or with_owner(row.team, owner),
                record=f"{row.wins}-{row.losses}-{row.ties}",
                wins=row.wins,
                losses=row.losses,
                ties=row.ties,
                win_pct=_win_pct(row.wins, row.losses, row.ties),
                vs_cutoff=vs_cutoff,
                vs_first=vs_first,
                movement=row.movement,
                note=note,
            )
        )

    return PlayoffData(
        settings=settings,
        cutoff_wins=cutoff_wins,
        cutoff_team=cutoff_team,
        rows=rows,
        bracket_lines=bracket_lines,
    )