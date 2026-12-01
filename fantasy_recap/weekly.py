"""League-wide weekly winners / losers tables."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from fantasy_recap.categories import format_stat, is_better
from fantasy_recap.config import CATEGORIES, INVERTED_CATEGORIES
from fantasy_recap.display import lookup_owner, with_owner
from fantasy_recap.records import RecordBook, week_record_flags


@dataclass(frozen=True)
class CatHighlight:
    category: str
    teams: list[str]
    value: float
    display_value: str
    new_record: bool = False
    tied_record: bool = False
    display_teams: list[str] = field(default_factory=list)

    @property
    def teams_label(self) -> str:
        return ", ".join(self.display_teams or self.teams)


def _extrema(
    period_teams: dict[str, Any],
    category: str,
    *,
    want_best: bool,
) -> tuple[list[str], float]:
    best_teams: list[str] = []
    best_value: float | None = None
    for team, payload in period_teams.items():
        value = float(payload["stats"][category])
        if best_value is None:
            best_value = value
            best_teams = [team]
            continue
        if want_best:
            if is_better(category, value, best_value):
                best_value = value
                best_teams = [team]
            elif value == best_value:
                best_teams.append(team)
        else:
            # Worst = opposite of better (ties included).
            if is_better(category, best_value, value):
                best_value = value
                best_teams = [team]
            elif value == best_value:
                best_teams.append(team)
    assert best_value is not None
    return sorted(best_teams), best_value


def _label_teams(
    teams: list[str],
    period_teams: dict[str, Any],
    owner_map: dict[str, str] | None,
) -> list[str]:
    labels: list[str] = []
    for team in teams:
        stored = (period_teams.get(team) or {}).get("owner")
        owner = lookup_owner(team, owner_map=owner_map, stored_owner=stored)
        labels.append(with_owner(team, owner))
    return labels


def build_winners_losers(
    period_teams: dict[str, Any],
    record_book_before: RecordBook,
    *,
    owner_map: dict[str, str] | None = None,
) -> tuple[list[CatHighlight], list[CatHighlight], list[dict[str, Any]]]:
    """
    Build Winners, Losers, and all-time record rows for the results image.

    TO inverted: lowest is best (winner), highest is worst (loser).
    Ties list every tied team.
    """
    flags = week_record_flags(record_book_before, period_teams)

    winners: list[CatHighlight] = []
    losers: list[CatHighlight] = []
    for cat in CATEGORIES:
        w_teams, w_val = _extrema(period_teams, cat, want_best=True)
        l_teams, l_val = _extrema(period_teams, cat, want_best=False)
        flag = flags.get(cat, {})
        is_new = bool(flag.get("new_record"))
        is_tie = bool(flag.get("tied_record"))
        winners.append(
            CatHighlight(
                category=cat,
                teams=w_teams,
                value=w_val,
                display_value=format_stat(cat, w_val),
                new_record=is_new,
                tied_record=is_tie,
                display_teams=_label_teams(w_teams, period_teams, owner_map),
            )
        )
        losers.append(
            CatHighlight(
                category=cat,
                teams=l_teams,
                value=l_val,
                display_value=format_stat(cat, l_val),
                display_teams=_label_teams(l_teams, period_teams, owner_map),
            )
        )

    return winners, losers, []


def build_all_time_rows(
    book: RecordBook,
    week_flags: dict[str, dict[str, Any]] | None = None,
    *,
    owner_map: dict[str, str] | None = None,
) -> list[dict[str, Any]]:
    week_flags = week_flags or {}
    rows: list[dict[str, Any]] = []
    for cat in CATEGORIES:
        entry = book.records[cat]
        flag = week_flags.get(cat, {})
        label = ""
        if flag.get("new_record"):
            label = "NEW RECORD"
        elif flag.get("tied_record"):
            label = "TIED RECORD"
        holders = [
            with_owner(name, lookup_owner(name, owner_map=owner_map))
            for name in entry.holders
        ]
        rows.append(
            {
                "category": cat,
                "team": ", ".join(holders),
                "value": format_stat(cat, entry.value),
                "badge": label,
                "note": "lowest best" if cat in INVERTED_CATEGORIES else "",
            }
        )
    return rows


def plain_text_summary(
    period: int,
    winners: list[CatHighlight],
    losers: list[CatHighlight],
    standings_rows: list[Any],
) -> str:
    lines = [
        f"Week {period} Fantasy Recap",
        "",
        "WINNERS",
    ]
    for w in winners:
        teams = w.teams_label
        badge = " NEW RECORD" if w.new_record else (" TIED RECORD" if w.tied_record else "")
        lines.append(f"  {w.category}: {teams} ({w.display_value}){badge}")
    lines.append("")
    lines.append("LOSERS")
    for lo in losers:
        lines.append(f"  {lo.category}: {lo.teams_label} ({lo.display_value})")
    lines.append("")
    lines.append("STANDINGS")
    for row in standings_rows:
        mov = "-" if row.movement is None else (
            f"+{row.movement}" if row.movement > 0 else str(row.movement)
        )
        label = getattr(row, "display_team", None) or row.team
        lines.append(
            f"  {row.rank}. {label} {row.wins}-{row.losses}-{row.ties} ({mov})"
        )
    lines.append("")
    lines.append("Images attached. Numbers are category W/L/T cumulative records.")
    return "\n".join(lines)