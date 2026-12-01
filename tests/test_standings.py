"""Standings recompute, movement, and idempotency tests."""

from fantasy_recap.standings import (
    build_standings,
    format_movement,
    recompute_records_through,
)


def _period(teams_wl: dict[str, tuple[int, int, int]], period: int) -> dict:
    teams = {}
    for name, (w, l, t) in teams_wl.items():
        teams[name] = {
            "stats": {},
            "results": {},
            "opponent": "x",
            "category_record": {"w": w, "l": l, "t": t},
        }
    return {"period": period, "teams": teams, "matchups": []}


def test_idempotent_standings_recompute():
    history = {
        "periods": {
            "1": _period(
                {
                    "Alpha": (6, 3, 0),
                    "Beta": (3, 6, 0),
                },
                1,
            ),
            "2": _period(
                {
                    "Alpha": (5, 4, 0),
                    "Beta": (4, 5, 0),
                },
                2,
            ),
        }
    }
    once = recompute_records_through(history, 2)
    twice = recompute_records_through(history, 2)
    assert once == twice
    assert once["Alpha"] == {"w": 11, "l": 7, "t": 0}
    assert once["Beta"] == {"w": 7, "l": 11, "t": 0}

    # Overwriting period 2 with the same data must not change totals.
    history["periods"]["2"] = _period(
        {"Alpha": (5, 4, 0), "Beta": (4, 5, 0)}, 2
    )
    again = recompute_records_through(history, 2)
    assert again == once


def test_rank_movement_week1_dash_then_changes():
    history = {
        "periods": {
            "1": _period(
                {
                    "A": (7, 2, 0),
                    "B": (5, 4, 0),
                    "C": (3, 6, 0),
                },
                1,
            ),
            "2": _period(
                {
                    "A": (2, 7, 0),
                    "B": (7, 2, 0),
                    "C": (5, 4, 0),
                },
                2,
            ),
        }
    }
    week1 = build_standings(history, 1)
    assert [r.team for r in week1] == ["A", "B", "C"]
    assert all(r.movement is None for r in week1)
    assert format_movement(None) == "—"

    week2 = build_standings(history, 2)
    # After week 2: B=12-6, A=9-9, C=8-10
    assert [r.team for r in week2] == ["B", "A", "C"]
    by_team = {r.team: r for r in week2}
    assert by_team["B"].movement == 1  # was 2, now 1 => +1
    assert by_team["A"].movement == -1  # was 1, now 2 => -1
    assert by_team["C"].movement == 0
    assert format_movement(1) == "+1"
    assert format_movement(-1) == "-1"
    assert format_movement(0) == "0"


def test_tiebreaker_fewer_losses_then_prev_rank():
    history = {
        "periods": {
            "1": _period(
                {
                    "X": (5, 4, 0),
                    "Y": (5, 3, 1),  # same wins-ish later; setup ranks
                    "Z": (4, 5, 0),
                },
                1,
            ),
            "2": _period(
                {
                    "X": (4, 5, 0),
                    "Y": (4, 5, 0),
                    "Z": (5, 4, 0),
                },
                2,
            ),
        }
    }
    # Through week 2: X 9-9-0, Y 9-8-1, Z 9-9-0 -> Y first (fewer losses).
    rows = build_standings(history, 2)
    assert rows[0].team == "Y"
    assert rows[0].wins == 9 and rows[0].losses == 8


def test_identical_records_share_competition_rank():
    """Same W-L-T => shared rank (tied for 3rd), next team skips to 5th."""
    history = {
        "periods": {
            "1": _period(
                {
                    "A": (9, 0, 0),
                    "B": (8, 1, 0),
                    "C": (4, 5, 0),
                    "D": (4, 5, 0),
                    "E": (2, 7, 0),
                },
                1,
            )
        }
    }
    rows = build_standings(history, 1)
    by = {r.team: r for r in rows}
    assert by["A"].rank == 1
    assert by["B"].rank == 2
    assert by["C"].rank == 3
    assert by["D"].rank == 3
    assert by["E"].rank == 5