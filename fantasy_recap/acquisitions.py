"""Matchup acquisition usage from ESPN transactions."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import Any

from fantasy_recap.display import lookup_owner, with_owner
from fantasy_recap.espn_client import EspnClient


@dataclass(frozen=True)
class AcquisitionRow:
    team: str
    owner: str
    label: str
    week_adds: int
    week_limit: int
    week_remaining: int
    season_adds: int
    adds: list[str]
    bar_pct: float
    over_limit: bool


@dataclass(frozen=True)
class AcquisitionsData:
    period: int
    week_limit: int
    rows: list[AcquisitionRow]


def _item_is_add(item: Any) -> bool:
    for attr in ("type", "action", "bid_type"):
        val = getattr(item, attr, None)
        if val is not None and "ADD" in str(val).upper():
            return True
    return "ADD" in str(item).upper()


def _item_player_name(item: Any) -> str:
    for attr in ("player_name", "name", "player"):
        val = getattr(item, attr, None)
        if val:
            return str(val)
    text = str(item)
    if text.upper().startswith("ADD "):
        return text[4:].strip()
    return text


def week_acquisition_counts(
    client: EspnClient, period: int
) -> dict[str, list[str]]:
    """Return team_name -> list of added player names for the matchup period."""
    scoring_ids = client.matchup_period_scoring_ids(period)
    adds: dict[str, list[str]] = defaultdict(list)
    seen_tx: set[str] = set()
    for sp in scoring_ids:
        try:
            txs = client.league.transactions(
                scoring_period=sp, types={"FREEAGENT", "WAIVER"}
            )
        except Exception:
            continue
        for tx in txs or []:
            tx_id = str(getattr(tx, "id", "") or "")
            # Dedup if ESPN returns the same tx across days.
            key = tx_id or f"{getattr(tx, 'date', '')}-{getattr(tx, 'team_id', '')}-{tx}"
            if key in seen_tx:
                continue
            seen_tx.add(key)
            team_obj = getattr(tx, "team", None)
            try:
                team = client.team_name(team_obj) if team_obj else str(getattr(tx, "team_id", "?"))
            except Exception:
                team = str(getattr(tx, "team_id", "?"))
            for item in getattr(tx, "items", None) or []:
                if _item_is_add(item):
                    adds[team].append(_item_player_name(item))
    return dict(adds)


def build_acquisitions(
    client: EspnClient,
    period: int,
    *,
    owner_map: dict[str, str] | None = None,
) -> AcquisitionsData:
    limit = int(getattr(client.league.settings, "matchup_acquisition_limit", 0) or 0)
    week_adds = week_acquisition_counts(client, period)
    rows: list[AcquisitionRow] = []
    for team in client.league.teams:
        name = client.team_name(team)
        owner = lookup_owner(name, owner_map=owner_map) or client.owner_name(team)
        added = week_adds.get(name, [])
        week_n = len(added)
        season_n = int(getattr(team, "acquisitions", 0) or 0)
        remaining = max(0, limit - week_n) if limit else 0
        rows.append(
            AcquisitionRow(
                team=name,
                owner=owner,
                label=with_owner(name, owner),
                week_adds=week_n,
                week_limit=limit,
                week_remaining=remaining,
                season_adds=season_n,
                adds=added,
                bar_pct=round(100.0 * week_n / limit, 2) if limit else 0.0,
                over_limit=bool(limit and week_n > limit),
            )
        )
    rows.sort(key=lambda r: (-r.week_adds, -r.season_adds, r.team.lower()))
    return AcquisitionsData(period=period, week_limit=limit, rows=rows)