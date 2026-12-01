"""Persist per-period team stats/results. Standings always recompute from this."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fantasy_recap.categories import (
    CategoryMismatchError,
    compute_matchup_results,
    tally_results,
)
from fantasy_recap.config import CATEGORIES, HISTORY_PATH
from fantasy_recap.espn_client import EspnClient


def load_history(path: Path = HISTORY_PATH) -> dict[str, Any]:
    if not path.exists():
        return {"periods": {}, "meta": {}}
    with path.open(encoding="utf-8") as f:
        data = json.load(f)
    data.setdefault("periods", {})
    data.setdefault("meta", {})
    return data


def save_history(data: dict[str, Any], path: Path = HISTORY_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, sort_keys=True)
        f.write("\n")


def period_key(period: int) -> str:
    return str(period)


def ingest_period(
    client: EspnClient,
    period: int,
    history: dict[str, Any],
    *,
    print_structure: bool = False,
) -> dict[str, Any]:
    """
    Pull box scores for a period and store per-team stats + category results.

    Idempotent: overwrites the period entry rather than appending, so reruns
    cannot double-count when standings are recomputed from history.
    """
    if print_structure:
        client.print_raw_stat_structure(period)

    boxes = client.box_scores_for_period(period)
    if not boxes:
        raise CategoryMismatchError(f"No box scores returned for period {period}.")

    teams: dict[str, Any] = {}
    matchups: list[dict[str, Any]] = []

    for box in boxes:
        home_name = client.team_name(box.home_team)
        away_name = client.team_name(box.away_team)
        home_stats_raw = getattr(box, "home_stats", {}) or {}
        away_stats_raw = getattr(box, "away_stats", {}) or {}

        home_res, away_res, home_vals, away_vals = compute_matchup_results(
            home_stats_raw,
            away_stats_raw,
            categories=CATEGORIES,
            cross_check_espn=True,
            home_team=home_name,
            away_team=away_name,
        )

        hw, hl, ht = tally_results(home_res)
        aw, al, at = tally_results(away_res)

        # Cross-check cumulative W/L/T counts when ESPN exposes them.
        _check_cum(
            home_name, hw, hl, ht,
            getattr(box, "home_wins", None),
            getattr(box, "home_losses", None),
            getattr(box, "home_ties", None),
        )
        _check_cum(
            away_name, aw, al, at,
            getattr(box, "away_wins", None),
            getattr(box, "away_losses", None),
            getattr(box, "away_ties", None),
        )

        teams[home_name] = {
            "stats": home_vals,
            "results": home_res,
            "opponent": away_name,
            "owner": client.owner_name(box.home_team),
            "category_record": {"w": hw, "l": hl, "t": ht},
        }
        teams[away_name] = {
            "stats": away_vals,
            "results": away_res,
            "opponent": home_name,
            "owner": client.owner_name(box.away_team),
            "category_record": {"w": aw, "l": al, "t": at},
        }
        matchups.append(
            {
                "home": home_name,
                "away": away_name,
                "winner": str(getattr(box, "winner", "")),
            }
        )

    if len(teams) != 10:
        raise CategoryMismatchError(
            f"Expected 10 teams in period {period}, found {len(teams)}: "
            f"{sorted(teams)}. Failing rather than publishing incomplete data."
        )

    history["periods"][period_key(period)] = {
        "period": period,
        "teams": teams,
        "matchups": matchups,
    }
    return history


def backfill_completed_periods(
    client: EspnClient,
    history: dict[str, Any],
    completed: list[int],
    *,
    print_structure_once: bool = True,
) -> dict[str, Any]:
    """Ingest every completed period from 1..N. Overwrites each period entry."""
    first = True
    for period in completed:
        print(f"[history] Ingesting matchup period {period}...")
        ingest_period(
            client,
            period,
            history,
            print_structure=print_structure_once and first,
        )
        first = False
    return history


def _check_cum(
    team: str,
    w: int,
    l: int,
    t: int,
    espn_w: Any,
    espn_l: Any,
    espn_t: Any,
) -> None:
    if espn_w is None or espn_l is None or espn_t is None:
        return
    if int(espn_w) != w or int(espn_l) != l or int(espn_t) != t:
        raise CategoryMismatchError(
            f"Cumulative category W/L/T mismatch for {team}: "
            f"we have {w}-{l}-{t}, ESPN has {espn_w}-{espn_l}-{espn_t}."
        )