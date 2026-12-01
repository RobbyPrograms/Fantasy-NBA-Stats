"""Configuration loaded from environment variables and CLI."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
OUT_DIR = ROOT / "out"
TEMPLATES_DIR = ROOT / "templates"
HISTORY_PATH = DATA_DIR / "history.json"
RECORDS_SEED_PATH = DATA_DIR / "records_seed.json"

# Nine H2H categories in display order.
CATEGORIES: tuple[str, ...] = (
    "FG%",
    "FT%",
    "3PM",
    "REB",
    "AST",
    "STL",
    "BLK",
    "TO",
    "PTS",
)

PERCENT_CATEGORIES = frozenset({"FG%", "FT%"})
# Lower is better for turnovers.
INVERTED_CATEGORIES = frozenset({"TO"})

# ---------------------------------------------------------------------------
# Standings / seed order among equal W-L-T.
# League playoffSeedingRule is H2H_RECORD — head-to-head matchup winner ranks
# higher (e.g. Maxey Pad beat OG in week 5 → Maxey is the 6-seed).
# Options: "h2h_record" | "wins_losses_prev_rank" | "wins_losses_only"
# ---------------------------------------------------------------------------
TIEBREAKER: Literal[
    "h2h_record", "wins_losses_prev_rank", "wins_losses_only"
] = "h2h_record"

# Expected standings through week 3 (category W-L-T) for --through validation.
# Use current ESPN names. "Pee-yew!..." was formerly "Generator Baby".
VALIDATION_THROUGH_3: dict[str, tuple[int, int, int]] = {
    "Kessler and Co.": (18, 9, 0),
    "Pee-yew! whats that snell": (16, 10, 1),
    "Bouncing Balls on Faces": (14, 13, 0),
    "Big honey": (14, 13, 0),
    "Maxey Pad": (14, 13, 0),
    "Eight Legs, No Rings": (14, 13, 0),
    "OG": (13, 14, 0),
    "Funky HeadHunters": (12, 15, 0),
    "Jok-a-Cola": (10, 17, 0),
    "Skinny Winkler": (9, 17, 1),
}


@dataclass(frozen=True)
class Settings:
    league_id: int
    season_year: int
    espn_s2: str
    swid: str
    smtp_user: str
    smtp_pass: str
    email_to: str
    ntfy_topic: str | None = None
    smtp_host: str = "smtp.gmail.com"
    smtp_port: int = 587


def load_settings(*, require_email: bool = True) -> Settings:
    load_dotenv(ROOT / ".env")

    def require(name: str) -> str:
        value = os.environ.get(name, "").strip()
        if not value:
            raise SystemExit(
                f"Missing required environment variable: {name}. "
                "See README.md / .env.example."
            )
        return value

    league_id = int(require("LEAGUE_ID"))
    season_year = int(require("SEASON_YEAR"))
    espn_s2 = require("ESPN_S2")
    swid = require("SWID")

    if require_email:
        smtp_user = require("SMTP_USER")
        smtp_pass = require("SMTP_PASS")
        email_to = require("EMAIL_TO")
    else:
        smtp_user = os.environ.get("SMTP_USER", "").strip()
        smtp_pass = os.environ.get("SMTP_PASS", "").strip()
        email_to = os.environ.get("EMAIL_TO", "").strip()

    ntfy = os.environ.get("NTFY_TOPIC", "").strip() or None

    return Settings(
        league_id=league_id,
        season_year=season_year,
        espn_s2=espn_s2,
        swid=swid,
        smtp_user=smtp_user,
        smtp_pass=smtp_pass,
        email_to=email_to,
        ntfy_topic=ntfy,
    )