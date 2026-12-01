"""All-time single-week record holders per category."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from fantasy_recap.categories import is_better
from fantasy_recap.config import CATEGORIES, RECORDS_SEED_PATH


class RecordsNotReadyError(Exception):
    """Seed still has null TODO values — refuse to run."""


@dataclass
class RecordEntry:
    value: float | None
    holders: list[str] = field(default_factory=list)


@dataclass
class RecordBook:
    records: dict[str, RecordEntry]

    def as_dict(self) -> dict[str, Any]:
        return {
            cat: {"value": entry.value, "holders": list(entry.holders)}
            for cat, entry in self.records.items()
        }


def load_seed(path: Path = RECORDS_SEED_PATH) -> RecordBook:
    with path.open(encoding="utf-8") as f:
        raw = json.load(f)
    records: dict[str, RecordEntry] = {}
    for cat in CATEGORIES:
        if cat not in raw:
            raise RecordsNotReadyError(
                f"records_seed.json missing category {cat}. Fill it before running."
            )
        entry = raw[cat]
        records[cat] = RecordEntry(
            value=entry.get("value"),
            holders=list(entry.get("holders") or []),
        )
    return RecordBook(records=records)


def assert_seed_complete(book: RecordBook) -> None:
    missing = [
        cat
        for cat, entry in book.records.items()
        if entry.value is None or not entry.holders
    ]
    if missing:
        raise RecordsNotReadyError(
            "records_seed.json still has unfinished TODO values for: "
            + ", ".join(missing)
            + ". Open data/records_seed.json, fill in the null values "
            "(TO for Send Da Video; PTS for Skinny Winkler - ends in 14), "
            "then rerun. Refusing to generate a recap until seed is complete."
        )


def update_records_from_history(
    book: RecordBook, history: dict[str, Any]
) -> dict[str, set[str]]:
    """
    Update record book from all periods in history.

    Returns mapping of category → set of teams that tied/set a NEW record
    in the most recently processed sense is handled by caller per-week;
    this function just merges absolute bests into the book.
    """
    for _period_key, period_data in sorted(
        history.get("periods", {}).items(), key=lambda kv: int(kv[0])
    ):
        for team, payload in period_data["teams"].items():
            stats = payload["stats"]
            for cat in CATEGORIES:
                if cat not in stats:
                    continue
                value = float(stats[cat])
                _consider(book, cat, value, team)
    return {}


def week_record_flags(
    book_before: RecordBook,
    period_teams: dict[str, Any],
) -> dict[str, dict[str, Any]]:
    """
    For one week, determine which category performances are NEW RECORD / ties.

    Returns {category: {"new_record": bool, "tied_record": bool,
                        "teams": [...], "value": float}}
    """
    flags: dict[str, dict[str, Any]] = {}
    for cat in CATEGORIES:
        current = book_before.records[cat]
        if current.value is None:
            continue
        best_teams: list[str] = []
        best_value: float | None = None
        for team, payload in period_teams.items():
            value = float(payload["stats"][cat])
            if best_value is None or is_better(cat, value, best_value):
                best_value = value
                best_teams = [team]
            elif value == best_value:
                best_teams.append(team)

        assert best_value is not None
        new_record = is_better(cat, best_value, float(current.value))
        tied_record = best_value == float(current.value) and not new_record
        # Also treat equaling the record (including same holder repeating) as tie.
        flags[cat] = {
            "new_record": new_record,
            "tied_record": tied_record,
            "teams": best_teams,
            "value": best_value,
        }
    return flags


def apply_week_to_book(
    book: RecordBook, period_teams: dict[str, Any]
) -> RecordBook:
    """Return a new book with this week's values merged in."""
    # Deep-ish copy
    updated = RecordBook(
        records={
            cat: RecordEntry(value=e.value, holders=list(e.holders))
            for cat, e in book.records.items()
        }
    )
    for team, payload in period_teams.items():
        for cat, value in payload["stats"].items():
            if cat in updated.records:
                _consider(updated, cat, float(value), team)
    return updated


def _consider(book: RecordBook, cat: str, value: float, team: str) -> None:
    entry = book.records[cat]
    if entry.value is None:
        entry.value = value
        entry.holders = [team]
        return
    if is_better(cat, value, float(entry.value)):
        entry.value = value
        entry.holders = [team]
    elif value == float(entry.value):
        if team not in entry.holders:
            entry.holders.append(team)