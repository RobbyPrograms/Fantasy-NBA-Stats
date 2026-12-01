"""Record-book updates and NEW RECORD detection."""

import json
from pathlib import Path

import pytest

from fantasy_recap.records import (
    RecordBook,
    RecordEntry,
    RecordsNotReadyError,
    apply_week_to_book,
    assert_seed_complete,
    load_seed,
    update_records_from_history,
    week_record_flags,
)


def test_seed_refuses_null_todos(tmp_path: Path):
    seed = {
        "FG%": {"value": 0.5, "holders": ["A"]},
        "FT%": {"value": 0.8, "holders": ["A"]},
        "3PM": {"value": 1, "holders": ["A"]},
        "REB": {"value": 1, "holders": ["A"]},
        "AST": {"value": 1, "holders": ["A"]},
        "STL": {"value": 1, "holders": ["A"]},
        "BLK": {"value": 1, "holders": ["A"]},
        "TO": {"value": None, "holders": ["Send Da Video"]},
        "PTS": {"value": None, "holders": ["Skinny Winkler"]},
    }
    path = tmp_path / "records_seed.json"
    path.write_text(json.dumps(seed), encoding="utf-8")
    book = load_seed(path)
    with pytest.raises(RecordsNotReadyError) as exc:
        assert_seed_complete(book)
    msg = str(exc.value)
    assert "TO" in msg and "PTS" in msg


def test_new_record_and_tie_for_to_lowest():
    book = RecordBook(
        records={
            "TO": RecordEntry(value=40.0, holders=["Old"]),
            "PTS": RecordEntry(value=900.0, holders=["Scorer"]),
            "FG%": RecordEntry(value=0.5, holders=["A"]),
            "FT%": RecordEntry(value=0.8, holders=["A"]),
            "3PM": RecordEntry(value=50.0, holders=["A"]),
            "REB": RecordEntry(value=200.0, holders=["A"]),
            "AST": RecordEntry(value=100.0, holders=["A"]),
            "STL": RecordEntry(value=40.0, holders=["A"]),
            "BLK": RecordEntry(value=20.0, holders=["A"]),
        }
    )
    period_teams = {
        "LowTO": {
            "stats": {
                "TO": 35.0,
                "PTS": 800.0,
                "FG%": 0.4,
                "FT%": 0.7,
                "3PM": 10,
                "REB": 100,
                "AST": 50,
                "STL": 10,
                "BLK": 5,
            }
        },
        "TieTO": {
            "stats": {
                "TO": 35.0,
                "PTS": 900.0,  # ties PTS record
                "FG%": 0.4,
                "FT%": 0.7,
                "3PM": 10,
                "REB": 100,
                "AST": 50,
                "STL": 10,
                "BLK": 5,
            }
        },
    }
    flags = week_record_flags(book, period_teams)
    assert flags["TO"]["new_record"] is True
    assert set(flags["TO"]["teams"]) == {"LowTO", "TieTO"}
    assert flags["PTS"]["tied_record"] is True
    assert flags["PTS"]["new_record"] is False

    updated = apply_week_to_book(book, period_teams)
    assert updated.records["TO"].value == 35.0
    assert set(updated.records["TO"].holders) == {"LowTO", "TieTO"}
    assert set(updated.records["PTS"].holders) == {"Scorer", "TieTO"}


def test_update_from_history_does_not_double_count():
    book = RecordBook(
        records={
            cat: RecordEntry(value=10.0 if cat != "TO" else 100.0, holders=["Seed"])
            for cat in [
                "FG%",
                "FT%",
                "3PM",
                "REB",
                "AST",
                "STL",
                "BLK",
                "TO",
                "PTS",
            ]
        }
    )
    # Percents need float-ish seeds
    book.records["FG%"].value = 0.4
    book.records["FT%"].value = 0.7

    history = {
        "periods": {
            "1": {
                "teams": {
                    "A": {
                        "stats": {
                            "FG%": 0.45,
                            "FT%": 0.75,
                            "3PM": 20,
                            "REB": 50,
                            "AST": 40,
                            "STL": 15,
                            "BLK": 12,
                            "TO": 30,
                            "PTS": 500,
                        }
                    }
                }
            }
        }
    }
    update_records_from_history(book, history)
    update_records_from_history(book, history)  # second pass identical
    assert book.records["PTS"].holders == ["A"]
    assert book.records["PTS"].value == 500
    assert book.records["TO"].value == 30