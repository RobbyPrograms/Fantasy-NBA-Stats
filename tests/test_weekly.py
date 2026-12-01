"""Weekly winners/losers extrema including ties and TO inversion."""

from fantasy_recap.records import RecordBook, RecordEntry
from fantasy_recap.weekly import build_winners_losers


def _team(stats: dict) -> dict:
    return {"stats": stats, "results": {}, "opponent": "x", "category_record": {}}


def test_winners_losers_to_and_ties():
    book = RecordBook(
        records={
            cat: RecordEntry(value=0.0, holders=["Seed"])
            for cat in ["FG%", "FT%", "3PM", "REB", "AST", "STL", "BLK", "TO", "PTS"]
        }
    )
    book.records["TO"].value = 20.0
    book.records["PTS"].value = 1000.0
    book.records["FG%"].value = 0.6
    book.records["FT%"].value = 0.9
    book.records["3PM"].value = 100.0
    book.records["REB"].value = 400.0
    book.records["AST"].value = 300.0
    book.records["STL"].value = 80.0
    book.records["BLK"].value = 60.0

    base = {
        "FG%": 0.4,
        "FT%": 0.7,
        "3PM": 40,
        "REB": 200,
        "AST": 100,
        "STL": 30,
        "BLK": 20,
        "TO": 55,
        "PTS": 700,
    }
    teams = {
        "LowTO_A": _team({**base, "TO": 40}),
        "LowTO_B": _team({**base, "TO": 40}),
        "HighTO": _team({**base, "TO": 70}),
        "HighPTS": _team({**base, "PTS": 950}),
        "LowPTS": _team({**base, "PTS": 500}),
    }
    # pad to not matter
    for name in ["E", "F", "G", "H", "I"]:
        teams[name] = _team(base)

    winners, losers, _ = build_winners_losers(teams, book)
    to_win = next(w for w in winners if w.category == "TO")
    to_lose = next(w for w in losers if w.category == "TO")
    assert set(to_win.teams) == {"LowTO_A", "LowTO_B"}
    assert to_win.display_value == "40"
    assert set(to_lose.teams) == {"HighTO"}

    pts_win = next(w for w in winners if w.category == "PTS")
    pts_lose = next(w for w in losers if w.category == "PTS")
    assert pts_win.teams == ["HighPTS"]
    assert pts_lose.teams == ["LowPTS"]