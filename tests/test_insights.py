"""Pulse chart data: weekly bars + cumulative trajectory."""

from fantasy_recap.insights import build_insights


def _period(teams_wl: dict[str, tuple[int, int, int]], period: int) -> dict:
    teams = {}
    for name, (w, l, t) in teams_wl.items():
        teams[name] = {
            "stats": {},
            "results": {},
            "opponent": "x",
            "owner": f"{name} Owner",
            "category_record": {"w": w, "l": l, "t": t},
        }
    return {"period": period, "teams": teams, "matchups": []}


def test_insights_bars_and_trajectory():
    history = {
        "periods": {
            "1": _period({"Alpha": (7, 2, 0), "Beta": (2, 7, 0)}, 1),
            "2": _period({"Alpha": (5, 4, 0), "Beta": (6, 3, 0)}, 2),
        }
    }
    data = build_insights(history, 2)
    assert data.period == 2
    assert data.bars[0].team == "Beta" or data.bars[0].wins >= data.bars[1].wins
    # After 2 weeks Alpha=12, Beta=8
    by_team = {s.team: s for s in data.series}
    assert by_team["Alpha"].end_wins == 12
    assert by_team["Beta"].end_wins == 8
    assert len(by_team["Alpha"].points) == 2
    assert data.bars[0].width_pct <= 100.0