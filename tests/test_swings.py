"""Difference-maker math: remove player stats and rebuild percentages."""

from fantasy_recap.swings import _cats_from_parts, _without_player


class FakePlayer:
    def __init__(self, breakdown):
        self.points_breakdown = breakdown
        self.name = "Test"


def test_without_player_rebuilds_percentages():
    parts = {
        "PTS": 100.0,
        "REB": 40.0,
        "AST": 20.0,
        "STL": 5.0,
        "BLK": 5.0,
        "TO": 10.0,
        "3PM": 10.0,
        "FGM": 40.0,
        "FGA": 80.0,
        "FTM": 20.0,
        "FTA": 25.0,
    }
    player = FakePlayer(
        {
            "PTS": 20.0,
            "REB": 5.0,
            "AST": 2.0,
            "STL": 1.0,
            "BLK": 0.0,
            "TO": 2.0,
            "3PM": 1.0,
            "FGM": 8.0,
            "FGA": 10.0,
            "FTM": 4.0,
            "FTA": 5.0,
        }
    )
    remaining = _without_player(parts, player)
    cats = _cats_from_parts(remaining)
    assert remaining["PTS"] == 80.0
    assert cats["FG%"] == 32.0 / 70.0
    assert cats["FT%"] == 16.0 / 20.0
