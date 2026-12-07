"""Difference-maker analysis: without Player X, would the matchup flip?"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from fantasy_recap.categories import compare_category, tally_results
from fantasy_recap.config import CATEGORIES
from fantasy_recap.display import lookup_owner, with_owner
from fantasy_recap.espn_client import EspnClient

PART_KEYS = ("PTS", "REB", "AST", "STL", "BLK", "TO", "3PM", "FGM", "FGA", "FTM", "FTA")


@dataclass(frozen=True)
class SwingEvent:
    team: str
    owner: str
    label: str
    opponent: str
    player: str
    before: str  # e.g. 6-3-0
    after: str
    before_wins: int
    after_wins: int
    flips: list[str]
    matchup_flip: bool
    player_pts: float
    headline: str


@dataclass(frozen=True)
class SwingsData:
    period: int
    events: list[SwingEvent]


def _parts_from_lineup(lineup: list[Any]) -> dict[str, float]:
    parts = {k: 0.0 for k in PART_KEYS}
    for player in lineup or []:
        bd = getattr(player, "points_breakdown", None) or {}
        for key in PART_KEYS:
            parts[key] += float(bd.get(key, 0) or 0)
    return parts


def _cats_from_parts(parts: dict[str, float]) -> dict[str, float]:
    fg = parts["FGM"] / parts["FGA"] if parts["FGA"] else 0.0
    ft = parts["FTM"] / parts["FTA"] if parts["FTA"] else 0.0
    return {
        "FG%": fg,
        "FT%": ft,
        "3PM": parts["3PM"],
        "REB": parts["REB"],
        "AST": parts["AST"],
        "STL": parts["STL"],
        "BLK": parts["BLK"],
        "TO": parts["TO"],
        "PTS": parts["PTS"],
    }


def _without_player(parts: dict[str, float], player: Any) -> dict[str, float]:
    bd = getattr(player, "points_breakdown", None) or {}
    out = dict(parts)
    for key in PART_KEYS:
        out[key] -= float(bd.get(key, 0) or 0)
    return out


def _results(mine: dict[str, float], theirs: dict[str, float]) -> dict[str, str]:
    return {cat: compare_category(cat, mine[cat], theirs[cat]) for cat in CATEGORIES}


def _record_str(results: dict[str, str]) -> str:
    w, l, t = tally_results(results)  # type: ignore[arg-type]
    return f"{w}-{l}-{t}"


def _won(results: dict[str, str]) -> bool:
    w, l, _t = tally_results(results)  # type: ignore[arg-type]
    return w > l


def _player_meaningful(player: Any) -> bool:
    bd = getattr(player, "points_breakdown", None) or {}
    return any(float(bd.get(k, 0) or 0) != 0 for k in ("PTS", "FGA", "FTA", "REB", "AST", "MIN"))


def build_swings(
    client: EspnClient,
    period: int,
    *,
    owner_map: dict[str, str] | None = None,
    max_events: int = 10,
) -> SwingsData:
    boxes = client.box_scores_for_period(period)
    candidates: list[SwingEvent] = []

    for box in boxes:
        for side, opp_side in (("home", "away"), ("away", "home")):
            team_obj = getattr(box, f"{side}_team")
            opp_obj = getattr(box, f"{opp_side}_team")
            team = client.team_name(team_obj)
            opponent = client.team_name(opp_obj)
            owner = lookup_owner(team, owner_map=owner_map) or client.owner_name(team_obj)
            lineup = getattr(box, f"{side}_lineup") or []
            opp_stats_raw = getattr(box, f"{opp_side}_stats") or {}
            opp_cats = {cat: float(opp_stats_raw[cat]["value"]) for cat in CATEGORIES}

            parts = _parts_from_lineup(lineup)
            base_cats = _cats_from_parts(parts)
            base_res = _results(base_cats, opp_cats)
            if not _won(base_res):
                # Only highlight players who saved a win (accuracy-first story).
                continue
            base_w, _, _ = tally_results(base_res)  # type: ignore[arg-type]

            for player in lineup:
                if not _player_meaningful(player):
                    continue
                alt_cats = _cats_from_parts(_without_player(parts, player))
                # Guard divide-by-zero already handled; skip absurd negatives.
                if alt_cats["PTS"] < -0.1:
                    continue
                alt_res = _results(alt_cats, opp_cats)
                alt_w, _, _ = tally_results(alt_res)  # type: ignore[arg-type]
                flips = [cat for cat in CATEGORIES if base_res[cat] != alt_res[cat]]
                if not flips:
                    continue
                matchup_flip = not _won(alt_res)
                # Keep meaningful swings only.
                if not matchup_flip and (base_w - alt_w) < 2:
                    continue
                bd = getattr(player, "points_breakdown", None) or {}
                before = _record_str(base_res)
                after = _record_str(alt_res)
                if matchup_flip:
                    headline = (
                        f"Without {player.name}, {team} loses the matchup "
                        f"({before} -> {after})"
                    )
                else:
                    headline = (
                        f"Without {player.name}, {team} drops from {before} to {after}"
                    )
                candidates.append(
                    SwingEvent(
                        team=team,
                        owner=owner,
                        label=with_owner(team, owner),
                        opponent=opponent,
                        player=str(player.name),
                        before=before,
                        after=after,
                        before_wins=base_w,
                        after_wins=alt_w,
                        flips=flips,
                        matchup_flip=matchup_flip,
                        player_pts=float(bd.get("PTS", 0) or 0),
                        headline=headline,
                    )
                )

    # One headline per team: matchup flip > category-win delta > pts.
    candidates.sort(
        key=lambda e: (
            e.matchup_flip,
            e.before_wins - e.after_wins,
            len(e.flips),
            e.player_pts,
        ),
        reverse=True,
    )
    chosen: list[SwingEvent] = []
    seen_teams: set[str] = set()
    for event in candidates:
        if event.team in seen_teams:
            continue
        chosen.append(event)
        seen_teams.add(event.team)
        if len(chosen) >= max_events:
            break

    return SwingsData(period=period, events=chosen)