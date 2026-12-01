"""Form guide + strength of schedule calculations."""

from fantasy_recap.form_sos import build_form_sos


def _team(owner: str, opponent: str, w: int, l: int, t: int = 0) -> dict:
    return {
        "owner": owner,
        "opponent": opponent,
        "category_record": {"w": w, "l": l, "t": t},
        "results": {},
        "stats": {},
    }


def test_form_window_and_sos_ordering():
    history = {
        "periods": {
            "1": {
                "teams": {
                    "Alpha": _team("A", "Beta", 8, 1),
                    "Beta": _team("B", "Alpha", 1, 8),
                }
            },
            "2": {
                "teams": {
                    "Alpha": _team("A", "Beta", 3, 6),
                    "Beta": _team("B", "Alpha", 6, 3),
                }
            },
            "3": {
                "teams": {
                    "Alpha": _team("A", "Beta", 7, 2),
                    "Beta": _team("B", "Alpha", 2, 7),
                }
            },
        }
    }
    data = build_form_sos(history, 3, form_window=3)
    assert data.form_weeks == [1, 2, 3]
    alpha = next(r for r in data.rows if r.team == "Alpha")
    beta = next(r for r in data.rows if r.team == "Beta")
    assert alpha.form_totals == "18-9-0"
    assert beta.form_totals == "9-18-0"
    assert alpha.trend == "up"  # 3 -> 7
    # Alpha faced weak Beta often, so Alpha SOS should be lower (easier) than Beta's.
    assert alpha.sos < beta.sos
    assert beta.sos_rank == 1  # hardest
