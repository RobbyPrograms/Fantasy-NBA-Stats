"""Playoff picture cutoff / status labels."""

from types import SimpleNamespace

from fantasy_recap.playoffs import build_playoff_picture, load_playoff_settings


def _team(owner: str, opponent: str, w: int, l: int, t: int = 0) -> dict:
    return {
        "owner": owner,
        "opponent": opponent,
        "category_record": {"w": w, "l": l, "t": t},
        "results": {},
        "stats": {},
    }


def test_six_team_cutoff_and_settings_blurb():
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
    settings = load_playoff_settings(league, current_week=6)
    assert settings.reg_season_weeks == 18
    assert settings.playoff_teams == 6
    assert settings.weeks_remaining == 12
    assert "Top 6" in settings.format_blurb
    assert "bye" in settings.format_blurb.lower()

    # One period standings shaped so ranks are unique by wins.
    history = {
        "periods": {
            "1": {
                "teams": {
                    f"T{i}": _team(f"O{i}", f"T{(i % 10) + 1}", 10 - i, i, 0)
                    for i in range(10)
                }
            }
        }
    }
    # Fix opponents to valid names
    teams = history["periods"]["1"]["teams"]
    names = list(teams.keys())
    for i, name in enumerate(names):
        teams[name]["opponent"] = names[(i + 1) % 10]

    data = build_playoff_picture(history, 1, league=league)
    assert data.cutoff_wins == teams["T5"]["category_record"]["w"]
    statuses = [r.status for r in data.rows]
    assert statuses[0] == "IN"
    assert "BUBBLE" in statuses[5]
    assert "BUBBLE" in statuses[6]
    assert statuses[7] == "OUT"