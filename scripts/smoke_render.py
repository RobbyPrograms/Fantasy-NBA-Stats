"""Render sample PNGs with fake data (no ESPN/SMTP). For local pipeline smoke tests."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from types import SimpleNamespace  # noqa: E402

from fantasy_recap.acquisitions import AcquisitionRow, AcquisitionsData  # noqa: E402
from fantasy_recap.form_sos import build_form_sos  # noqa: E402
from fantasy_recap.heatmap import build_heatmap  # noqa: E402
from fantasy_recap.insights import build_insights  # noqa: E402
from fantasy_recap.playoffs import build_playoff_picture  # noqa: E402
from fantasy_recap.records import RecordBook, RecordEntry  # noqa: E402
from fantasy_recap.render import write_week_images  # noqa: E402
from fantasy_recap.standings import StandingRow  # noqa: E402
from fantasy_recap.swings import SwingEvent, SwingsData  # noqa: E402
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
    cats = ["FG%", "FT%", "3PM", "REB", "AST", "STL", "BLK", "TO", "PTS"]

    def team_payload(owner: str, opponent: str, wlt: tuple[int, int, int], pattern: str) -> dict:
        results = {cat: pattern[i] for i, cat in enumerate(cats)}
        stats = {
            "FG%": 0.45,
            "FT%": 0.8,
            "3PM": 50,
            "REB": 200,
            "AST": 100,
            "STL": 30,
            "BLK": 20,
            "TO": 60,
            "PTS": 600,
        }
        return {
            "owner": owner,
            "opponent": opponent,
            "category_record": {"w": wlt[0], "l": wlt[1], "t": wlt[2]},
            "results": results,
            "stats": stats,
        }

    history = {
        "periods": {
            "1": {
                "teams": {
                    "Kessler and Co.": team_payload("Doug Snell", "Generator Baby", (7, 2, 0), "WWLWWLWLW"),
                    "Generator Baby": team_payload("Marcus", "Kessler and Co.", (2, 7, 0), "LLWLLWLWL"),
                }
            },
            "2": {
                "teams": {
                    "Kessler and Co.": team_payload("Doug Snell", "Generator Baby", (6, 3, 0), "WLWWLWLWW"),
                    "Generator Baby": team_payload("Marcus", "Kessler and Co.", (6, 2, 1), "LWLWLWTLW"),
                }
            },
            "3": {
                "teams": {
                    "Kessler and Co.": team_payload("Doug Snell", "Generator Baby", (5, 4, 0), "WWLLWLWLW"),
                    "Generator Baby": team_payload("Marcus", "Kessler and Co.", (5, 4, 0), "LLWWLWLWL"),
                }
            },
        }
    }
    insights = build_insights(history, 3)
    heatmap = build_heatmap(history, 3)
    form_sos = build_form_sos(history, 3)
    league = SimpleNamespace(
        settings=SimpleNamespace(
            reg_season_count=18,
            playoff_team_count=6,
            playoff_matchup_period_length=1,
            playoff_seed_tie_rule="H2H_RECORD",
            team_count=10,
            _raw_schedule_settings={"playoffReseed": False},
        )
    )
    playoffs = build_playoff_picture(history, 3, league=league)
    acquisitions = AcquisitionsData(
        period=3,
        week_limit=7,
        rows=[
            AcquisitionRow(
                team="Kessler and Co.",
                owner="Doug Snell",
                label="Kessler and Co. (Doug Snell)",
                week_adds=3,
                week_limit=7,
                week_remaining=4,
                season_adds=26,
                adds=["Player A", "Player B", "Player C"],
                bar_pct=42.86,
                over_limit=False,
            )
        ],
    )
    swings = SwingsData(
        period=3,
        events=[
            SwingEvent(
                team="Kessler and Co.",
                owner="Doug Snell",
                label="Kessler and Co. (Doug Snell)",
                opponent="Generator Baby",
                player="Nikola Jokic",
                before="6-3-0",
                after="3-6-0",
                before_wins=6,
                after_wins=3,
                flips=["REB", "AST", "PTS"],
                matchup_flip=True,
                player_pts=80.0,
                headline="Without Nikola Jokic, Kessler and Co. loses the matchup (6-3-0 → 3-6-0)",
            )
        ],
    )
    out = ROOT / "out"
    paths = write_week_images(
        3,
        winners,
        losers,
        records,
        standings,
        insights,
        heatmap,
        form_sos,
        playoffs,
        acquisitions,
        swings,
        out,
    )
    for path in paths:
        print(f"Wrote {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
