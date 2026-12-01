"""League-wide weekly winners / losers tables."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from fantasy_recap.categories import format_stat, is_better
from fantasy_recap.config import CATEGORIES, INVERTED_CATEGORIES
from fantasy_recap.records import RecordBook, week_record_flags


@dataclass(frozen=True)
class CatHighlight:
    category: str
    teams: list[str]
    value: float
    display_value: str
    new_record: bool = False
    tied_record: bool = False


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


def build_winners_losers(
    period_teams: dict[str, Any],
    record_book_before: RecordBook,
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
        # NEW RECORD only if this week's best beats the prior all-time mark.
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
            )
        )
        losers.append(
            CatHighlight(
                category=cat,
                teams=l_teams,
                value=l_val,
                display_value=format_stat(cat, l_val),
            )
        )

    # All-time table: seed + history already merged into book_before for display
    # of holders going into the week; caller merges after for persistence display.
    # For the image we show the updated book (after applying this week) so a
    # NEW RECORD appears with the new holder. Caller passes updated book separately.
    return winners, losers, []


def build_all_time_rows(
    book: RecordBook,
    week_flags: dict[str, dict[str, Any]] | None = None,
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
        rows.append(
            {
                "category": cat,
                "team": ", ".join(entry.holders),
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
        teams = ", ".join(w.teams)
        badge = " NEW RECORD" if w.new_record else (" TIED RECORD" if w.tied_record else "")
        lines.append(f"  {w.category}: {teams} ({w.display_value}){badge}")
    lines.append("")
    lines.append("LOSERS")
    for lo in losers:
        teams = ", ".join(lo.teams)
        lines.append(f"  {lo.category}: {teams} ({lo.display_value})")
    lines.append("")
    lines.append("STANDINGS")
    for row in standings_rows:
        mov = "—" if row.movement is None else (
            f"+{row.movement}" if row.movement > 0 else str(row.movement)
        )
        lines.append(
            f"  {row.rank}. {row.team} {row.wins}-{row.losses}-{row.ties} ({mov})"
        )
    lines.append("")
    lines.append("Images attached. Numbers are category W/L/T cumulative records.")
    return "\n".join(lines)