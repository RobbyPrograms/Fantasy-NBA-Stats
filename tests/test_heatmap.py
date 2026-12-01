"""Category heatmap uses per-category W/L/T from history."""

from fantasy_recap.heatmap import build_heatmap


def test_heatmap_cells_match_results():
    history = {
        "periods": {
            "1": {
                "teams": {
                    "Alpha": {
                        "owner": "A Owner",
                        "opponent": "Beta",
                        "category_record": {"w": 2, "l": 1, "t": 0},
                        "results": {
                            "FG%": "W",
                            "FT%": "L",
                            "3PM": "W",
                            "REB": "T",
                            "AST": "L",
                            "STL": "W",
                            "BLK": "L",
                            "TO": "W",
                            "PTS": "L",
                        },
                        "stats": {
                            "FG%": 0.5,
                            "FT%": 0.7,
                            "3PM": 10,
                            "REB": 100,
                            "AST": 50,
                            "STL": 20,
                            "BLK": 5,
                            "TO": 40,
                            "PTS": 200,
                        },
                    },
                    "Beta": {
                        "owner": "B Owner",
                        "opponent": "Alpha",
                        "category_record": {"w": 1, "l": 2, "t": 0},
                        "results": {
                            "FG%": "L",
                            "FT%": "W",
                            "3PM": "L",
                            "REB": "T",
                            "AST": "W",
                            "STL": "L",
                            "BLK": "W",
                            "TO": "L",
                            "PTS": "W",
                        },
                        "stats": {
                            "FG%": 0.4,
                            "FT%": 0.8,
                            "3PM": 8,
                            "REB": 100,
                            "AST": 60,
                            "STL": 10,
                            "BLK": 8,
                            "TO": 50,
                            "PTS": 250,
                        },
                    },
                }
            }
        }
    }
    data = build_heatmap(history, 1)
    assert data.categories[0] == "FG%"
    alpha = next(r for r in data.rows if r.team == "Alpha")
    assert [c.result for c in alpha.cells] == [
        "W",
        "L",
        "W",
        "T",
        "L",
        "W",
        "L",
        "W",
        "L",
    ]
    assert alpha.cells[0].css == "win"
    assert alpha.cells[1].css == "loss"
    assert alpha.cells[3].css == "tie"
    assert alpha.week_record == "2-1-0"