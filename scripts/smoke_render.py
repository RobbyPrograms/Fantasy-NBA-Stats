"""Render sample PNGs with fake data (no ESPN/SMTP). For local pipeline smoke tests."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from fantasy_recap.insights import build_insights  # noqa: E402
from fantasy_recap.records import RecordBook, RecordEntry  # noqa: E402
from fantasy_recap.render import write_week_images  # noqa: E402
from fantasy_recap.standings import StandingRow  # noqa: E402
from fantasy_recap.weekly import CatHighlight, build_all_time_rows  # noqa: E402


def main() -> int:
    winners = [
        CatHighlight("FG%", ["Maxey Pad"], 0.5459, "0.5459", new_record=True, display_teams=["Maxey Pad (Jacob)"]),
        CatHighlight("FT%", ["Kessler and Co."], 0.884, "0.8840", display_teams=["Kessler and Co. (Doug)"]),
        CatHighlight("3PM", ["Skinny Winkler", "Eight Legs, No Rings"], 120, "120", tied_record=True, display_teams=["Skinny Winkler (Tom)", "Eight Legs, No Rings (Ashley)"]),
        CatHighlight("REB", ["Funky HeadHunters"], 354, "354", display_teams=["Funky HeadHunters (Jared)"]),
        CatHighlight("AST", ["Maxey Pad"], 270, "270", display_teams=["Maxey Pad (Jacob)"]),
        CatHighlight("STL", ["Kessler and Co."], 73, "73", display_teams=["Kessler and Co. (Doug)"]),
        CatHighlight("BLK", ["Jok-a-Cola"], 53, "53", display_teams=["Jok-a-Cola (Robert)"]),
        CatHighlight("TO", ["Send Da Video"], 42, "42", display_teams=["Send Da Video"]),
        CatHighlight("PTS", ["Skinny Winkler"], 1014, "1014", display_teams=["Skinny Winkler (Tom)"]),
    ]
    losers = [
        CatHighlight(
            c,
            ["Example Low"],
            0 if c in {"FG%", "FT%"} else 10,
            "0.0000" if c in {"FG%", "FT%"} else "10",
            display_teams=["Example Low"],
        )
        for c in ["FG%", "FT%", "3PM", "REB", "AST", "STL", "BLK", "TO", "PTS"]
    ]
    book = RecordBook(
        records={
            "FG%": RecordEntry(0.5459, ["Maxey Pad"]),
            "FT%": RecordEntry(0.884, ["Kessler and Co."]),
            "3PM": RecordEntry(120, ["Skinny Winkler", "Eight Legs, No Rings"]),
            "REB": RecordEntry(354, ["Funky HeadHunters"]),
            "AST": RecordEntry(270, ["Maxey Pad"]),
            "STL": RecordEntry(73, ["Kessler and Co."]),
            "BLK": RecordEntry(53, ["Jok-a-Cola"]),
            "TO": RecordEntry(46, ["Send Da Video"]),
            "PTS": RecordEntry(1014, ["Skinny Winkler"]),
        }
    )
    records = build_all_time_rows(book, {"FG%": {"new_record": True}, "3PM": {"tied_record": True}})
    standings = [
        StandingRow(1, "Kessler and Co.", 18, 9, 0, None, owner="Doug Snell", display_team="Kessler and Co. (Doug Snell)"),
        StandingRow(2, "Generator Baby", 16, 10, 1, 1, owner="Marcus", display_team="Generator Baby (Marcus)"),
    ]
    history = {
        "periods": {
            "1": {
                "teams": {
                    "Kessler and Co.": {"category_record": {"w": 7, "l": 2, "t": 0}, "owner": "Doug Snell", "stats": {}},
                    "Generator Baby": {"category_record": {"w": 5, "l": 4, "t": 0}, "owner": "Marcus", "stats": {}},
                }
            },
            "2": {
                "teams": {
                    "Kessler and Co.": {"category_record": {"w": 6, "l": 3, "t": 0}, "owner": "Doug Snell", "stats": {}},
                    "Generator Baby": {"category_record": {"w": 6, "l": 2, "t": 1}, "owner": "Marcus", "stats": {}},
                }
            },
            "3": {
                "teams": {
                    "Kessler and Co.": {"category_record": {"w": 5, "l": 4, "t": 0}, "owner": "Doug Snell", "stats": {}},
                    "Generator Baby": {"category_record": {"w": 5, "l": 4, "t": 0}, "owner": "Marcus", "stats": {}},
                }
            },
        }
    }
    insights = build_insights(history, 3)
    out = ROOT / "out"
    r, s, p = write_week_images(3, winners, losers, records, standings, insights, out)
    print(f"Wrote {r}")
    print(f"Wrote {s}")
    print(f"Wrote {p}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
