"""Period completion: Monday cron must not stick on the prior week."""

from __future__ import annotations

from datetime import date
from types import SimpleNamespace

from fantasy_recap.period import (
    box_scores_are_final,
    is_period_complete,
    period_has_ended,
)


class _FakeClient:
    def __init__(
        self,
        *,
        scoring_ids: dict[int, list[int]],
        date_ranges: dict[int, tuple[date | None, date | None]],
        scoring_period_id: int,
        current_matchup_period: int,
        boxes: dict[int, list],
    ):
        self._scoring_ids = scoring_ids
        self._date_ranges = date_ranges
        self._boxes = boxes
        self.league = SimpleNamespace(
            scoringPeriodId=scoring_period_id,
            currentMatchupPeriod=current_matchup_period,
        )

    def matchup_period_scoring_ids(self, period: int) -> list[int]:
        return list(self._scoring_ids.get(period, []))

    def period_date_range(self, period: int) -> tuple[date | None, date | None]:
        return self._date_ranges.get(period, (None, None))

    def box_scores_for_period(self, period: int) -> list:
        return list(self._boxes.get(period, []))


def _final_box() -> SimpleNamespace:
    return SimpleNamespace(
        winner="HOME",
        home_team=1,
        away_team=2,
        home_stats={"PTS": 100},
        away_stats={"PTS": 90},
    )


def _undecided_box() -> SimpleNamespace:
    return SimpleNamespace(
        winner="UNDECIDED",
        home_team=1,
        away_team=2,
        home_stats={"PTS": 10},
        away_stats={"PTS": 8},
    )


def test_box_scores_are_final_requires_winner_and_stats():
    assert box_scores_are_final([_final_box()])
    assert not box_scores_are_final([])
    assert not box_scores_are_final([_undecided_box()])


def test_monday_recap_when_end_date_is_today_but_espn_advanced():
    """
    Week 7 ends calendar-wise on Monday (UTC / late games), box scores are
    final, and ESPN has already opened scoring period 49 / matchup 8.
    """
    today = date(2026, 12, 7)
    client = _FakeClient(
        scoring_ids={
            6: [35, 36, 37, 38, 39, 40, 41],
            7: [42, 43, 44, 45, 46, 47, 48],
            8: [49],
        },
        date_ranges={
            6: (date(2026, 11, 24), date(2026, 11, 30)),
            7: (date(2026, 12, 1), date(2026, 12, 7)),  # ends TODAY
            8: (date(2026, 12, 8), date(2026, 12, 8)),
        },
        scoring_period_id=49,
        current_matchup_period=8,
        boxes={
            6: [_final_box()],
            7: [_final_box()],
            8: [_undecided_box()],
        },
    )
    assert period_has_ended(client, 7, today=today)
    assert is_period_complete(client, 7, today=today)
    assert not is_period_complete(client, 8, today=today)


def test_midweek_not_complete_even_if_current_matchup_equals_period():
    today = date(2026, 12, 4)  # Thursday during week 7
    client = _FakeClient(
        scoring_ids={7: [42, 43, 44, 45, 46, 47, 48]},
        date_ranges={7: (date(2026, 12, 1), date(2026, 12, 7))},
        scoring_period_id=45,
        current_matchup_period=7,
        boxes={7: [_undecided_box()]},
    )
    assert not period_has_ended(client, 7, today=today)
    assert not is_period_complete(client, 7, today=today)


def test_ended_by_calendar_when_espn_ids_unavailable():
    today = date(2026, 12, 1)
    client = _FakeClient(
        scoring_ids={6: []},
        date_ranges={6: (date(2026, 11, 24), date(2026, 11, 30))},
        scoring_period_id=0,
        current_matchup_period=0,
        boxes={6: [_final_box()]},
    )
    assert period_has_ended(client, 6, today=today)
    assert is_period_complete(client, 6, today=today)
