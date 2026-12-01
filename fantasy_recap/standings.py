"""Cumulative category standings — always recomputed from full history."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal

from fantasy_recap.config import TIEBREAKER, VALIDATION_THROUGH_3
from fantasy_recap.display import lookup_owner, with_owner

Tiebreaker = Literal["h2h_record", "wins_losses_prev_rank", "wins_losses_only"]


@dataclass(frozen=True)
class StandingRow:
    rank: int
    team: str
    wins: int
    losses: int
    ties: int
    movement: int | None  # None => week 1 / no previous (show dash)
    previous_rank: int | None = None
    owner: str = ""
    display_team: str = ""


def recompute_records_through(
    history: dict[str, Any], through_period: int
) -> dict[str, dict[str, int]]:
    """
    Sum category W/L/T for every team across periods 1..through_period.

    Always starts from zero — never incremental — so reruns cannot double count.
    """
    records: dict[str, dict[str, int]] = {}
    periods = history.get("periods", {})
    for period in range(1, through_period + 1):
        entry = periods.get(str(period))
        if entry is None:
            raise ValueError(
                f"history.json is missing period {period}; cannot recompute standings."
            )
        for team, payload in entry["teams"].items():
            rec = records.setdefault(team, {"w": 0, "l": 0, "t": 0})
            cr = payload["category_record"]
            rec["w"] += int(cr["w"])
            rec["l"] += int(cr["l"])
            rec["t"] += int(cr["t"])
    return records


def h2h_records_through(
    history: dict[str, Any], through_period: int
) -> dict[str, dict[str, int]]:
    """
    Head-to-head matchup wins/losses through ``through_period``.

    Uses stored matchup winners (HOME/AWAY). Unresolved matchups are ignored.
    """
    h2h: dict[str, dict[str, int]] = {}
    periods = history.get("periods", {})
    for period in range(1, through_period + 1):
        entry = periods.get(str(period))
        if entry is None:
            continue
        for matchup in entry.get("matchups") or []:
            home = matchup.get("home")
            away = matchup.get("away")
            winner = str(matchup.get("winner") or "").upper()
            if not home or not away:
                continue
            h2h.setdefault(home, {"w": 0, "l": 0})
            h2h.setdefault(away, {"w": 0, "l": 0})
            if winner == "HOME":
                h2h[home]["w"] += 1
                h2h[away]["l"] += 1
            elif winner == "AWAY":
                h2h[away]["w"] += 1
                h2h[home]["l"] += 1
    return h2h


def h2h_among(
    history: dict[str, Any],
    through_period: int,
    teams: set[str],
) -> dict[str, dict[str, int]]:
    """H2H W/L counting only matchups where both sides are in ``teams``."""
    h2h: dict[str, dict[str, int]] = {t: {"w": 0, "l": 0} for t in teams}
    periods = history.get("periods", {})
    for period in range(1, through_period + 1):
        entry = periods.get(str(period))
        if entry is None:
            continue
        for matchup in entry.get("matchups") or []:
            home = matchup.get("home")
            away = matchup.get("away")
            if home not in teams or away not in teams:
                continue
            winner = str(matchup.get("winner") or "").upper()
            if winner == "HOME":
                h2h[home]["w"] += 1
                h2h[away]["l"] += 1
            elif winner == "AWAY":
                h2h[away]["w"] += 1
                h2h[home]["l"] += 1
    return h2h


def rank_teams(
    records: dict[str, dict[str, int]],
    *,
    previous_ranks: dict[str, int] | None = None,
    history: dict[str, Any] | None = None,
    through_period: int | None = None,
    tiebreaker: Tiebreaker = TIEBREAKER,
) -> list[str]:
    """
    Return team names sorted best → worst.

    Tie order:
      1) more category wins
      2) fewer category losses
      3) h2h_record: better head-to-head among equal W-L-T (league seed rule)
         wins_losses_prev_rank: better previous week's rank
      4) name
    """
    previous_ranks = previous_ranks or {}

    def base_key(team: str) -> tuple[int, int]:
        r = records[team]
        return (-r["w"], r["l"])

    if tiebreaker != "h2h_record" or history is None or through_period is None:
        def sort_key(team: str) -> tuple:
            wins_key = base_key(team)
            if tiebreaker == "wins_losses_prev_rank":
                prev = previous_ranks.get(team, 10**6)
                return (*wins_key, prev, team.lower())
            return (*wins_key, team.lower())

        return sorted(records.keys(), key=sort_key)

    # Group equal W-L-T, break each group with intra-group H2H, then prev rank.
    groups: dict[tuple[int, int, int], list[str]] = {}
    for team, rec in records.items():
        key = (rec["w"], rec["l"], rec["t"])
        groups.setdefault(key, []).append(team)

    ordered: list[str] = []
    for key in sorted(groups.keys(), key=lambda k: (-k[0], k[1], -k[2])):
        group = groups[key]
        if len(group) == 1:
            ordered.append(group[0])
            continue
        intra = h2h_among(history, through_period, set(group))

        def group_key(team: str) -> tuple:
            h = intra.get(team, {"w": 0, "l": 0})
            prev = previous_ranks.get(team, 10**6)
            return (-h["w"], h["l"], prev, team.lower())

        ordered.extend(sorted(group, key=group_key))
    return ordered


def competition_ranks(
    ordered: list[str], records: dict[str, dict[str, int]]
) -> dict[str, int]:
    """
    Competition ranking: identical W-L-T share the same rank.

    Example: records 38-16, 32-21-1, 24-29-1, 24-29-1, 23-30-1
    => ranks 1, 2, 6, 6, 8  (Maxey + OG both 6th — not 6 and 7).
    """
    ranks: dict[str, int] = {}
    i = 0
    while i < len(ordered):
        key = (
            records[ordered[i]]["w"],
            records[ordered[i]]["l"],
            records[ordered[i]]["t"],
        )
        j = i + 1
        while j < len(ordered):
            other = (
                records[ordered[j]]["w"],
                records[ordered[j]]["l"],
                records[ordered[j]]["t"],
            )
            if other != key:
                break
            j += 1
        shared_rank = i + 1
        for team in ordered[i:j]:
            ranks[team] = shared_rank
        i = j
    return ranks


def build_standings(
    history: dict[str, Any],
    period: int,
    *,
    tiebreaker: Tiebreaker = TIEBREAKER,
    owner_map: dict[str, str] | None = None,
) -> list[StandingRow]:
    records = recompute_records_through(history, period)
    previous_ranks: dict[str, int] = {}
    if period > 1:
        prev_rows = build_standings(
            history,
            period - 1,
            tiebreaker=tiebreaker,
            owner_map=owner_map,
        )
        previous_ranks = {row.team: row.rank for row in prev_rows}

    # Prefer owner stored on this period's history entry.
    period_teams = (history.get("periods", {}).get(str(period), {}) or {}).get(
        "teams", {}
    )

    ordered = rank_teams(
        records,
        previous_ranks=previous_ranks,
        history=history,
        through_period=period,
        tiebreaker=tiebreaker,
    )
    ranks = competition_ranks(ordered, records)
    rows: list[StandingRow] = []
    for team in ordered:
        rank = ranks[team]
        prev = previous_ranks.get(team)
        movement: int | None
        if period == 1 or prev is None:
            movement = None
        else:
            # Positive = moved up (previous rank 5 -> current 3 => +2).
            movement = prev - rank
        r = records[team]
        stored = (period_teams.get(team) or {}).get("owner")
        owner = lookup_owner(team, owner_map=owner_map, stored_owner=stored)
        rows.append(
            StandingRow(
                rank=rank,
                team=team,
                wins=r["w"],
                losses=r["l"],
                ties=r["t"],
                movement=movement,
                previous_rank=prev,
                owner=owner,
                display_team=with_owner(team, owner),
            )
        )
    return rows


def validate_through_week3(history: dict[str, Any]) -> list[str]:
    """
    Compare recomputed standings through week 3 against the posted ledger.

    Returns hard mismatch lines (empty = W/L/T records match).
    Rank-order differences among equal records are reported as warnings via
    a leading 'WARN:' prefix so we don't fail accuracy checks on tiebreakers.
    """
    rows = build_standings(history, 3)
    mismatches: list[str] = []

    computed = {_norm(r.team): (r.wins, r.losses, r.ties, r.team) for r in rows}
    expected = {_norm(name): vals for name, vals in VALIDATION_THROUGH_3.items()}

    if len(computed) != len(expected):
        mismatches.append(
            f"Team count mismatch: computed {len(computed)} vs expected {len(expected)}."
        )

    for key, exp in expected.items():
        if key not in computed:
            mismatches.append(
                f"Missing expected team (normalized={key!r}). "
                f"Computed teams: {[v[3] for v in computed.values()]}"
            )
            continue
        w, l, t, real_name = computed[key]
        if (w, l, t) != exp:
            mismatches.append(
                f"{real_name}: computed {w}-{l}-{t}, expected {exp[0]}-{exp[1]}-{exp[2]}"
            )

    for key, (_w, _l, _t, real_name) in computed.items():
        if key not in expected:
            mismatches.append(f"Unexpected team in computed standings: {real_name}")

    # Rank order among equal W-L-T is tiebreaker-dependent — warn, don't fail.
    expected_order = [_norm(n) for n in VALIDATION_THROUGH_3]
    computed_order = [_norm(r.team) for r in rows]
    if computed_order != expected_order:
        mismatches.append(
            "WARN: Rank order differs from posted week-3 table "
            "(usually a tiebreaker difference among equal W-L-T records).\n"
            f"  computed: {[r.team for r in rows]}\n"
            f"  expected: {list(VALIDATION_THROUGH_3)}"
        )

    return mismatches


def _norm(name: str) -> str:
    cleaned = name.lower().replace(",", "").replace("&", " ")
    return " ".join(cleaned.split())


def format_movement(movement: int | None) -> str:
    if movement is None:
        return "—"
    if movement > 0:
        return f"+{movement}"
    if movement < 0:
        return str(movement)
    return "0"