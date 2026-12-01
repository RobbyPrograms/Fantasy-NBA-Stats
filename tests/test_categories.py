"""Unit tests for category W/L/T logic (TO inversion, ties, ESPN cross-check)."""

import pytest

from fantasy_recap.categories import (
    CategoryMismatchError,
    compare_category,
    compute_matchup_results,
    format_stat,
    is_better,
    tally_results,
)


def test_to_inversion_lower_is_better():
    assert is_better("TO", 10, 15) is True
    assert is_better("TO", 15, 10) is False
    assert compare_category("TO", 10, 15) == "W"
    assert compare_category("TO", 15, 10) == "L"


def test_points_higher_is_better():
    assert compare_category("PTS", 900, 850) == "W"
    assert compare_category("PTS", 850, 900) == "L"


def test_equal_values_are_ties():
    assert compare_category("REB", 200, 200) == "T"
    assert compare_category("TO", 40, 40) == "T"
    assert compare_category("FG%", 0.5, 0.5) == "T"


def test_format_percent_four_decimals_and_ints():
    assert format_stat("FG%", 0.5459) == "0.5459"
    assert format_stat("FT%", 0.884) == "0.8840"
    assert format_stat("PTS", 914.0) == "914"
    assert format_stat("3PM", 120) == "120"


def test_compute_matchup_results_and_tally():
    home = {
        "FG%": {"value": 0.50, "result": "WIN"},
        "FT%": {"value": 0.80, "result": "LOSS"},
        "3PM": {"value": 50, "result": "TIE"},
        "REB": {"value": 200, "result": "WIN"},
        "AST": {"value": 100, "result": "LOSS"},
        "STL": {"value": 40, "result": "WIN"},
        "BLK": {"value": 20, "result": "LOSS"},
        "TO": {"value": 50, "result": "WIN"},  # lower TO wins
        "PTS": {"value": 800, "result": "TIE"},
    }
    away = {
        "FG%": {"value": 0.48, "result": "LOSS"},
        "FT%": {"value": 0.85, "result": "WIN"},
        "3PM": {"value": 50, "result": "TIE"},
        "REB": {"value": 190, "result": "LOSS"},
        "AST": {"value": 110, "result": "WIN"},
        "STL": {"value": 30, "result": "LOSS"},
        "BLK": {"value": 25, "result": "WIN"},
        "TO": {"value": 60, "result": "LOSS"},
        "PTS": {"value": 800, "result": "TIE"},
    }
    hr, ar, hv, av = compute_matchup_results(home, away)
    assert hr["TO"] == "W"
    assert ar["TO"] == "L"
    assert hr["3PM"] == "T"
    assert hr["PTS"] == "T"
    assert tally_results(hr) == (4, 3, 2)
    assert tally_results(ar) == (3, 4, 2)
    assert hv["FG%"] == 0.50
    assert av["FT%"] == 0.85


def test_espn_mismatch_fails_loudly():
    home = {
        "FG%": {"value": 0.50, "result": "LOSS"},  # wrong on purpose
        "FT%": {"value": 0.80, "result": "TIE"},
        "3PM": {"value": 1, "result": "TIE"},
        "REB": {"value": 1, "result": "TIE"},
        "AST": {"value": 1, "result": "TIE"},
        "STL": {"value": 1, "result": "TIE"},
        "BLK": {"value": 1, "result": "TIE"},
        "TO": {"value": 1, "result": "TIE"},
        "PTS": {"value": 1, "result": "TIE"},
    }
    away = {
        "FG%": {"value": 0.40, "result": "WIN"},
        "FT%": {"value": 0.80, "result": "TIE"},
        "3PM": {"value": 1, "result": "TIE"},
        "REB": {"value": 1, "result": "TIE"},
        "AST": {"value": 1, "result": "TIE"},
        "STL": {"value": 1, "result": "TIE"},
        "BLK": {"value": 1, "result": "TIE"},
        "TO": {"value": 1, "result": "TIE"},
        "PTS": {"value": 1, "result": "TIE"},
    }
    with pytest.raises(CategoryMismatchError) as exc:
        compute_matchup_results(home, away, home_team="A", away_team="B")
    assert "FG%" in str(exc.value)
    assert "A" in str(exc.value)


def test_alias_3ptm_normalized():
    home = {
        "FG%": {"value": 0.5, "result": "TIE"},
        "FT%": {"value": 0.8, "result": "TIE"},
        "3PTM": {"value": 60, "result": "WIN"},
        "REB": {"value": 1, "result": "TIE"},
        "AST": {"value": 1, "result": "TIE"},
        "STL": {"value": 1, "result": "TIE"},
        "BLK": {"value": 1, "result": "TIE"},
        "TO": {"value": 10, "result": "TIE"},
        "PTS": {"value": 100, "result": "TIE"},
    }
    away = {
        "FG%": {"value": 0.5, "result": "TIE"},
        "FT%": {"value": 0.8, "result": "TIE"},
        "3PTM": {"value": 40, "result": "LOSS"},
        "REB": {"value": 1, "result": "TIE"},
        "AST": {"value": 1, "result": "TIE"},
        "STL": {"value": 1, "result": "TIE"},
        "BLK": {"value": 1, "result": "TIE"},
        "TO": {"value": 10, "result": "TIE"},
        "PTS": {"value": 100, "result": "TIE"},
    }
    hr, _, hv, _ = compute_matchup_results(home, away)
    assert hr["3PM"] == "W"
    assert hv["3PM"] == 60