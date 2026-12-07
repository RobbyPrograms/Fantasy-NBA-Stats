"""Matchup-period selection: prefer completed periods, never guess blindly."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any

from fantasy_recap.espn_client import EspnClient


class PeriodError(Exception):
    """Raised when we cannot safely determine a target matchup period."""


@dataclass(frozen=True)
class PeriodInfo:
    period: int
    start: date | None
    end: date | None
    scoring_ids: list[int]
    multi_week: bool


def season_has_started(client: EspnClient, today: date | None = None) -> bool:
    today = today or date.today()
    league = client.league
    # scoringPeriodId == 0 / pre-season: no real matchups yet.
    if getattr(league, "scoringPeriodId", 0) <= 0:
        return False
    if getattr(league, "currentMatchupPeriod", 0) <= 0:
        return False
    # If period 1 has no schedule mapping and no boxes, season hasn't started.
    scoring = client.matchup_period_scoring_ids(1)
    if not scoring and getattr(league, "currentMatchupPeriod", 0) == 1:
        boxes = client.box_scores_for_period(1)
        if not boxes:
            return False
    start, _ = client.period_date_range(1)
    if start and today < start:
        return False
    return True


def box_scores_are_final(boxes: list[Any]) -> bool:
    if not boxes:
        return False
    for box in boxes:
        winner = str(getattr(box, "winner", "UNDECIDED") or "UNDECIDED").upper()
        if winner in {"UNDECIDED", "UNDECIDEDD", ""}:
            return False
        # Require both sides present (no unresolved byes mid-season).
        home = getattr(box, "home_team", None)
        away = getattr(box, "away_team", None)
        if not home or not away or home == 0 or away == 0:
            return False
        home_stats = getattr(box, "home_stats", None) or {}
        away_stats = getattr(box, "away_stats", None) or {}
        if not home_stats or not away_stats:
            return False
    return True


def period_has_ended(
    client: EspnClient, period: int, today: date | None = None
) -> bool:
    """
    True when this matchup period is over and safe to recap.

    Prefer ESPN advancement signals over calendar end dates. Fantasy weeks often
    derive an end date that lands on Monday (UTC / late Sunday games), so a
    strict ``end < today`` check would skip the Monday morning cron and keep
    reporting the previous week.
    """
    today = today or date.today()
    scoring_ids = client.matchup_period_scoring_ids(period)
    current_sp = int(getattr(client.league, "scoringPeriodId", 0) or 0)
    current_mp = int(getattr(client.league, "currentMatchupPeriod", 0) or 0)

    # Strongest signal: ESPN has moved past this matchup's scoring days / week.
    if scoring_ids and current_sp > max(scoring_ids):
        return True
    if current_mp > period:
        return True

    _, end = client.period_date_range(period)
    if end is not None:
        return end < today

    return False


# Backwards-compatible alias used by older call sites / docs.
period_end_before_today = period_has_ended


def is_period_complete(
    client: EspnClient, period: int, today: date | None = None
) -> bool:
    today = today or date.today()
    if not period_has_ended(client, period, today=today):
        return False
    boxes = client.box_scores_for_period(period)
    return box_scores_are_final(boxes)


def list_known_periods(client: EspnClient) -> list[int]:
    periods: set[int] = set()
    settings = client.league.settings
    mp = getattr(settings, "matchup_periods", None) or {}
    for key in mp:
        try:
            periods.add(int(key))
        except (TypeError, ValueError):
            continue
    for key in getattr(client.league, "matchup_ids", {}) or {}:
        try:
            periods.add(int(key))
        except (TypeError, ValueError):
            continue
    # Always include 1..currentMatchupPeriod as candidates.
    current = int(getattr(client.league, "currentMatchupPeriod", 0) or 0)
    for p in range(1, current + 1):
        periods.add(p)
    return sorted(periods)


def get_period_info(client: EspnClient, period: int) -> PeriodInfo:
    start, end = client.period_date_range(period)
    scoring = client.matchup_period_scoring_ids(period)
    multi = client.is_multi_week_period(period)
    return PeriodInfo(
        period=period,
        start=start,
        end=end,
        scoring_ids=scoring,
        multi_week=multi,
    )


def find_latest_completed_period(
    client: EspnClient, today: date | None = None
) -> PeriodInfo:
    today = today or date.today()
    if not season_has_started(client, today=today):
        raise PeriodError(
            "Season has not started yet (no completed matchup periods). Exiting."
        )

    candidates = list_known_periods(client)
    completed: list[int] = []
    for period in candidates:
        info = get_period_info(client, period)
        if info.multi_week:
            # Still process multi-week periods, but never assume 7 days —
            # completeness uses ESPN's scoring-period / date range.
            print(
                f"[period] Matchup period {period} spans multiple weeks "
                f"(scoring_ids={info.scoring_ids}, start={info.start}, end={info.end}). "
                "Using ESPN date range, not a 7-day assumption."
            )
        if is_period_complete(client, period, today=today):
            completed.append(period)

    if not completed:
        raise PeriodError(
            "No completed matchup periods found yet. "
            "Sunday night games may still be settling, or ESPN cookies/data failed. "
            "Exiting without sending a recap."
        )

    latest = max(completed)
    return get_period_info(client, latest)


def resolve_target_period(
    client: EspnClient,
    override: int | None = None,
    today: date | None = None,
) -> PeriodInfo:
    today = today or date.today()
    if override is not None:
        if override < 1:
            raise PeriodError(f"Invalid --period {override}; must be >= 1.")
        info = get_period_info(client, override)
        if info.multi_week:
            print(
                f"[period] Override period {override} is multi-week "
                f"(scoring_ids={info.scoring_ids}, {info.start} -> {info.end})."
            )
        if not is_period_complete(client, override, today=today):
            # Manual override still requires final box scores so we never
            # email partial/wrong data. Date check can be skipped only if
            # boxes are final AND override was explicit — still require finals.
            boxes = client.box_scores_for_period(override)
            if not box_scores_are_final(boxes):
                raise PeriodError(
                    f"Period {override} is not complete (undecided/missing box "
                    "scores). Refusing to generate a recap with incomplete data."
                )
            print(
                f"[period] WARNING: period {override} end date may not be before "
                f"today ({today}), but box scores are final and --period was set."
            )
        return info
    return find_latest_completed_period(client, today=today)


def completed_periods_through(
    client: EspnClient, through: int, today: date | None = None
) -> list[int]:
    """Return periods 1..through that have final box scores (for backfill / validation)."""
    today = today or date.today()
    out: list[int] = []
    for period in range(1, through + 1):
        if is_period_complete(client, period, today=today):
            out.append(period)
            continue
        # Historical catch-up: accept periods whose box scores are final even
        # if date heuristics are fuzzy (common when espn_api lacks a calendar).
        boxes = client.box_scores_for_period(period)
        if box_scores_are_final(boxes):
            out.append(period)
        else:
            # Stop at the first non-final week so we never skip a hole.
            break
    return out


def monday_after(end: date | None) -> date | None:
    if end is None:
        return None
    # Recap goes out Monday morning after Sunday end.
    days_ahead = (7 - end.weekday()) % 7  # Monday=0
    if days_ahead == 0:
        days_ahead = 7
    # If end is Sunday (6), next day is Monday.
    if end.weekday() == 6:
        return end + timedelta(days=1)
    return end + timedelta(days=days_ahead)