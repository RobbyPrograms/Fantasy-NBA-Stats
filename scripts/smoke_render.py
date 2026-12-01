"""Render sample PNGs with fake data (no ESPN/SMTP). For local pipeline smoke tests."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from fantasy_recap.records import RecordBook, RecordEntry  # noqa: E402
from fantasy_recap.render import write_week_images  # noqa: E402
from fantasy_recap.standings import StandingRow  # noqa: E402
from fantasy_recap.weekly import CatHighlight, build_all_time_rows  # noqa: E402


def main() -> int:
    winners = [
        CatHighlight("FG%", ["Maxey Pad"], 0.5459, "0.5459", new_record=True),
        CatHighlight("FT%", ["Kessler and Co."], 0.884, "0.8840"),
        CatHighlight("3PM", ["Skinny Winkler", "Eight Legs, No Rings"], 120, "120", tied_record=True),
        CatHighlight("REB", ["Funky HeadHunters"], 354, "354"),
        CatHighlight("AST", ["Maxey Pad"], 270, "270"),
        CatHighlight("STL", ["Kessler and Co."], 73, "73"),
        CatHighlight("BLK", ["Jok-a-Cola"], 53, "53"),
        CatHighlight("TO", ["Send Da Video"], 42, "42"),
        CatHighlight("PTS", ["Skinny Winkler"], 914, "914"),
    ]
    losers = [
        CatHighlight(c, ["Example Low"], 0 if c in {"FG%", "FT%"} else 10, "0.0000" if c in {"FG%", "FT%"} else "10")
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
            "TO": RecordEntry(42, ["Send Da Video"]),
            "PTS": RecordEntry(914, ["Skinny Winkler"]),
        }
    )
    records = build_all_time_rows(
        book,
        {
            "FG%": {"new_record": True},
            "3PM": {"tied_record": True},
        },
    )
    standings = [
        StandingRow(1, "Kessler and Co.", 18, 9, 0, None),
        StandingRow(2, "Generator Baby", 16, 10, 1, 1),
        StandingRow(3, "Bouncing Balls on Faces", 14, 13, 0, -1),
        StandingRow(4, "Big Honey", 14, 13, 0, 0),
        StandingRow(5, "Maxey Pad", 14, 13, 0, 2),
        StandingRow(6, "Eight Legs, No Rings", 14, 13, 0, -2),
        StandingRow(7, "OG", 13, 14, 0, 0),
        StandingRow(8, "Funky HeadHunters", 12, 15, 0, 0),
        StandingRow(9, "Jok-a-Cola", 10, 17, 0, 0),
        StandingRow(10, "Skinny Winkler", 9, 17, 1, 0),
    ]
    out = ROOT / "out"
    r, s = write_week_images(3, winners, losers, records, standings, out)
    print(f"Wrote {r}")
    print(f"Wrote {s}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())