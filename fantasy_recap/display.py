"""Display helpers: keep ESPN team names as keys, show owner beside them."""

from __future__ import annotations


def with_owner(team: str, owner: str | None) -> str:
    team = (team or "").strip()
    owner = (owner or "").strip()
    if owner:
        return f"{team} ({owner})"
    return team


def lookup_owner(
    team: str,
    *,
    owner_map: dict[str, str] | None = None,
    stored_owner: str | None = None,
) -> str:
    if stored_owner and stored_owner.strip():
        return stored_owner.strip()
    if owner_map:
        if team in owner_map:
            return owner_map[team]
        # Tolerate minor whitespace drift.
        stripped = team.strip()
        for key, value in owner_map.items():
            if key.strip() == stripped:
                return value
    return ""