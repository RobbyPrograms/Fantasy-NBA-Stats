"""Thin wrapper around espn_api.basketball.League."""

from __future__ import annotations

import json
from datetime import date, datetime, timezone
from typing import Any

from espn_api.basketball import League

from fantasy_recap.config import Settings


class EspnClient:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.league = League(
            league_id=settings.league_id,
            year=settings.season_year,
            espn_s2=settings.espn_s2,
            swid=settings.swid,
        )

    def team_name(self, team: Any) -> str:
        """Use ESPN team names exactly as returned by the API."""
        return self._resolve_team(team).team_name.strip()

    def owner_name(self, team: Any) -> str:
        """Manager real name from ESPN owners list (stable when team names change)."""
        resolved = self._resolve_team(team)
        owners = getattr(resolved, "owners", None) or []
        if not owners:
            return ""
        owner = owners[0] or {}
        first = str(owner.get("firstName") or "").strip()
        last = str(owner.get("lastName") or "").strip()
        full = " ".join(p for p in (first, last) if p)
        return full

    def display_name(self, team: Any) -> str:
        """Team name with owner, e.g. 'Maxey Pad (Jacob Rolison)'."""
        name = self.team_name(team)
        owner = self.owner_name(team)
        return f"{name} ({owner})" if owner else name

    def owner_map(self) -> dict[str, str]:
        """Map current ESPN team_name -> owner full name."""
        mapping: dict[str, str] = {}
        for team in self.league.teams:
            mapping[self.team_name(team)] = self.owner_name(team)
        return mapping

    def _resolve_team(self, team: Any) -> Any:
        if team is None or team == 0:
            raise ValueError("Missing team on box score (bye?).")
        if isinstance(team, int):
            resolved = self.league.get_team_data(team)
            if resolved is None:
                raise ValueError(f"Unknown team_id={team}")
            return resolved
        name = getattr(team, "team_name", None)
        if not name:
            raise ValueError(f"Team object missing team_name: {team!r}")
        return team

    def matchup_period_scoring_ids(self, period: int) -> list[int]:
        """Return scoring-period IDs for a matchup period from ESPN mappings."""
        # Prefer schedule-derived matchup_ids: for basketball these are the
        # actual daily scoring periods in the matchup. settings.matchup_periods
        # is often a useless identity map like {1:[1], 2:[2], ...}.
        mid = getattr(self.league, "matchup_ids", None) or {}
        if period in mid:
            return sorted(int(x) for x in mid[period])
        if str(period) in mid:
            return sorted(int(x) for x in mid[str(period)])

        settings = self.league.settings
        mp = getattr(settings, "matchup_periods", None) or getattr(
            settings, "matchupPeriods", None
        )
        if isinstance(mp, dict) and (str(period) in mp or period in mp):
            raw = mp.get(str(period), mp.get(period))
            return sorted(int(x) for x in raw)
        return []

    def box_scores_for_period(self, period: int) -> list[Any]:
        scoring_ids = self.matchup_period_scoring_ids(period)
        kwargs: dict[str, Any] = {"matchup_period": period, "matchup_total": True}
        if scoring_ids:
            # Category leagues need an explicit scoring_period; use the last
            # day of the matchup so totals cover the full period.
            kwargs["scoring_period"] = max(scoring_ids)
        boxes = self.league.box_scores(**kwargs)
        return boxes

    def print_raw_stat_structure(self, period: int) -> None:
        """First-run diagnostic: print raw stat keys/structure from the API."""
        boxes = self.box_scores_for_period(period)
        if not boxes:
            print(f"[diag] No box scores for period {period}")
            return
        box = boxes[0]
        print("=" * 72)
        print(f"RAW BOX SCORE STRUCTURE (period {period}, first matchup)")
        print(f"  type={type(box).__name__}")
        print(f"  winner={getattr(box, 'winner', None)!r}")
        print(f"  home_team={self._safe_name(getattr(box, 'home_team', None))}")
        print(f"  away_team={self._safe_name(getattr(box, 'away_team', None))}")
        home_stats = getattr(box, "home_stats", None)
        away_stats = getattr(box, "away_stats", None)
        print(f"  home_stats keys={list(home_stats.keys()) if home_stats else None}")
        print(f"  away_stats keys={list(away_stats.keys()) if away_stats else None}")
        sample = {}
        if home_stats:
            for k, v in list(home_stats.items())[:3]:
                sample[k] = v
        print("  sample home_stats entries:")
        print(json.dumps(sample, indent=2, default=str))
        print(
            f"  home_wins/ties/losses="
            f"{getattr(box, 'home_wins', None)}/"
            f"{getattr(box, 'home_ties', None)}/"
            f"{getattr(box, 'home_losses', None)}"
        )
        print("=" * 72)

    def _safe_name(self, team: Any) -> str:
        try:
            return self.team_name(team)
        except Exception as exc:  # noqa: BLE001 — diagnostic only
            return f"<unresolved {team!r}: {exc}>"

    def period_date_range(self, period: int) -> tuple[date | None, date | None]:
        """
        Resolve the calendar start/end of a matchup period from ESPN data.

        Uses scoring-period IDs mapped through the pro schedule when possible.
        Does NOT assume a 7-day week (All-Star / multi-week periods vary).
        """
        scoring_ids = self.matchup_period_scoring_ids(period)
        if not scoring_ids:
            return None, None

        dates: list[date] = []
        pro = getattr(self.league, "pro_schedule", None) or {}
        # espn_api basketball pro_schedule is {proTeamId: {scoringPeriodId: [games]}}.
        # Do NOT index it by scoring period at the top level — that hits a team id
        # and incorrectly spans the whole season.
        wanted = {int(sid) for sid in scoring_ids}
        if isinstance(pro, dict):
            for team_entry in pro.values():
                if not isinstance(team_entry, dict):
                    continue
                for sp_key, games in team_entry.items():
                    try:
                        sp_int = int(sp_key)
                    except (TypeError, ValueError):
                        continue
                    if sp_int not in wanted:
                        continue
                    dates.extend(_dates_from_pro_entry(games))

        if dates:
            return min(dates), max(dates)

        # Fallback: ESPN scoring periods are daily indices from season start.
        # Without a calendar map we cannot invent dates — caller must handle None.
        return None, None

    def is_multi_week_period(self, period: int) -> bool:
        scoring_ids = self.matchup_period_scoring_ids(period)
        if len(scoring_ids) > 7:
            return True
        start, end = self.period_date_range(period)
        if start and end and (end - start).days > 8:
            return True
        return False


def _dates_from_pro_entry(entry: Any) -> list[date]:
    found: list[date] = []
    if isinstance(entry, dict):
        for v in entry.values():
            found.extend(_dates_from_pro_entry(v))
        for key in ("date", "gameDate", "startDate"):
            if key in entry:
                found.extend(_coerce_date(entry[key]))
    elif isinstance(entry, (list, tuple, set)):
        for item in entry:
            found.extend(_dates_from_pro_entry(item))
    else:
        found.extend(_coerce_date(entry))
    return found


def _coerce_date(value: Any) -> list[date]:
    if value is None:
        return []
    if isinstance(value, datetime):
        return [value.date()]
    if isinstance(value, date):
        return [value]
    if isinstance(value, (int, float)):
        # ESPN often uses epoch millis.
        ts = float(value)
        if ts > 1e12:
            ts /= 1000.0
        if ts > 1e9:
            return [datetime.fromtimestamp(ts, tz=timezone.utc).date()]
        return []
    if isinstance(value, str):
        for fmt in ("%Y-%m-%d", "%Y-%m-%dT%H:%M:%S.%fZ", "%Y-%m-%dT%H:%M:%SZ"):
            try:
                return [datetime.strptime(value[:26], fmt[: len(value) + 2]).date()]
            except ValueError:
                continue
        try:
            return [datetime.fromisoformat(value.replace("Z", "+00:00")).date()]
        except ValueError:
            return []
    return []