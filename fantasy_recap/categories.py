"""Category comparison logic. Accuracy-critical: compute W/L/T ourselves."""

from __future__ import annotations

from typing import Any, Literal

from fantasy_recap.config import CATEGORIES, INVERTED_CATEGORIES, PERCENT_CATEGORIES

Result = Literal["W", "L", "T"]
EspnResult = Literal["WIN", "LOSS", "TIE"]

ESPN_TO_OURS: dict[str, Result] = {"WIN": "W", "LOSS": "L", "TIE": "T"}
OURS_TO_ESPN: dict[Result, EspnResult] = {"W": "WIN", "L": "LOSS", "T": "TIE"}


class CategoryMismatchError(Exception):
    """Raised when our computed category result disagrees with ESPN."""


def is_better(category: str, a: float, b: float) -> bool:
    """Return True if value a beats value b for the given category."""
    if category in INVERTED_CATEGORIES:
        return a < b
    return a > b


def compare_category(category: str, mine: float, theirs: float) -> Result:
    """Compare one category between two teams. Equal values are a tie."""
    if mine == theirs:
        return "T"
    if is_better(category, mine, theirs):
        return "W"
    return "L"


def opposite(result: Result) -> Result:
    if result == "W":
        return "L"
    if result == "L":
        return "W"
    return "T"


def format_stat(category: str, value: float | int | None) -> str:
    if value is None:
        return "—"
    if category in PERCENT_CATEGORIES:
        return f"{float(value):.4f}"
    return str(int(round(float(value))))


def normalize_stat_key(key: str) -> str:
    """Map alternate ESPN key spellings onto our canonical category names."""
    aliases = {
        "3PTM": "3PM",
        "3PT": "3PM",
        "FG_PCT": "FG%",
        "FT_PCT": "FT%",
        "FGPCT": "FG%",
        "FTPCT": "FT%",
        "TURNOVERS": "TO",
        "TOV": "TO",
    }
    return aliases.get(key, key)


def extract_stat_value(stat_entry: Any) -> float:
    """Pull numeric value from espn_api home_stats/away_stats entry."""
    if isinstance(stat_entry, dict):
        if "value" in stat_entry:
            return float(stat_entry["value"])
        if "score" in stat_entry:
            return float(stat_entry["score"])
        raise KeyError(f"Stat entry has no value/score: {stat_entry!r}")
    return float(stat_entry)


def extract_espn_result(stat_entry: Any) -> str | None:
    if not isinstance(stat_entry, dict):
        return None
    result = stat_entry.get("result")
    if result is None:
        return None
    return str(result).upper()


def compute_matchup_results(
    home_stats: dict[str, Any],
    away_stats: dict[str, Any],
    *,
    categories: tuple[str, ...] = CATEGORIES,
    cross_check_espn: bool = True,
    home_team: str = "HOME",
    away_team: str = "AWAY",
) -> tuple[dict[str, Result], dict[str, Result], dict[str, float], dict[str, float]]:
    """
    Compute per-category W/L/T for both teams from raw box-score stats.

    Returns (home_results, away_results, home_values, away_values).
    Raises CategoryMismatchError if ESPN's result disagrees with ours.
    """
    # Normalize keys once.
    home_raw = {normalize_stat_key(k): v for k, v in home_stats.items()}
    away_raw = {normalize_stat_key(k): v for k, v in away_stats.items()}

    home_values: dict[str, float] = {}
    away_values: dict[str, float] = {}
    home_results: dict[str, Result] = {}
    away_results: dict[str, Result] = {}

    missing = [c for c in categories if c not in home_raw or c not in away_raw]
    if missing:
        available = sorted(set(home_raw) | set(away_raw))
        raise CategoryMismatchError(
            f"Missing required categories {missing}. Available keys: {available}"
        )

    for cat in categories:
        hv = extract_stat_value(home_raw[cat])
        av = extract_stat_value(away_raw[cat])
        home_values[cat] = hv
        away_values[cat] = av

        hr = compare_category(cat, hv, av)
        ar = opposite(hr)
        home_results[cat] = hr
        away_results[cat] = ar

        if cross_check_espn:
            espn_h = extract_espn_result(home_raw[cat])
            espn_a = extract_espn_result(away_raw[cat])
            expected_h = OURS_TO_ESPN[hr]
            expected_a = OURS_TO_ESPN[ar]
            # ESPN sometimes leaves result None while games are live; for
            # completed matchups it should be present. If present, must match.
            if espn_h is not None and espn_h != expected_h:
                raise CategoryMismatchError(
                    f"Category result mismatch for {home_team} vs {away_team} "
                    f"on {cat}: we computed {expected_h} for home "
                    f"(values home={hv}, away={av}) but ESPN says {espn_h}."
                )
            if espn_a is not None and espn_a != expected_a:
                raise CategoryMismatchError(
                    f"Category result mismatch for {away_team} vs {home_team} "
                    f"on {cat}: we computed {expected_a} for away "
                    f"(values home={hv}, away={av}) but ESPN says {espn_a}."
                )

    return home_results, away_results, home_values, away_values


def tally_results(results: dict[str, Result]) -> tuple[int, int, int]:
    w = sum(1 for r in results.values() if r == "W")
    l = sum(1 for r in results.values() if r == "L")
    t = sum(1 for r in results.values() if r == "T")
    return w, l, t