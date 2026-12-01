# Fantasy NBA Stats — Weekly Recap

Accuracy-first GitHub Actions pipeline that pulls your ESPN fantasy basketball H2H **category** league, builds Week N results + standings images, and emails them every Monday morning.

**Correct numbers beat clever features.** The job fails loudly (and emails you what broke) rather than sending a wrong recap.

## What you get

1. **Week N Results** PNG — Winners / Losers / All-time record holders  
2. **Week N Final Standings** PNG — cumulative category W/L/T + movement  
3. Email with both images (inline + attachments) and a plain-text body  
4. Optional [ntfy.sh](https://ntfy.sh) push if `NTFY_TOPIC` is set  
5. `data/history.json` committed back to the repo after each successful run  

Standings are **cumulative category records** (each week every team plays 9 categories, so after week 3: W+L+T = 27). TO is inverted (lowest wins).

## Quick start (local)

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
source .venv/bin/activate
pip install -r requirements.txt
python -m playwright install chromium
cp .env.example .env   # then fill in values
```

### All-time records seed (critical)

`data/records_seed.json` is the **league all-time** book across prior seasons
(not just this year). Wrong seed values cause false "NEW RECORD" banners.

Current verified priors include:
- `TO` — Send Da Video **46** (lowest wins)
- `PTS` — Skinny Winkler **1014**

This season only updates a record when it **beats** the seed (TO: lower than 46;
PTS: higher than 1014). Example: OG’s 49 TO in week 6 is strong but does **not**
beat 46, so it must not show NEW RECORD.

### Commands

```bash
# Unit tests (no ESPN credentials needed)
pytest -q

# Validate standings through week 3 against your posted ledger
python -m fantasy_recap.main --through 3

# Dry run for a specific week (images + history, no email)
python -m fantasy_recap.main --period 7 --dry-run

# Normal run (latest completed period + email)
python -m fantasy_recap.main
```

You’re a bit behind (week 7). First successful run **backfills periods 1..N** into `history.json`, then generates the target week’s images. Use `--period N` to catch up week-by-week if you want emails for older weeks too.

## ESPN cookies (`espn_s2` / `SWID`)

Private leagues need auth cookies from a logged-in ESPN session:

1. Log into [fantasy.espn.com](https://fantasy.espn.com) in Chrome/Edge.  
2. Open DevTools → **Application** (Chrome) or **Storage** (Firefox) → **Cookies** → `https://fantasy.espn.com`.  
3. Copy:
   - `espn_s2` (long string)
   - `SWID` (looks like `{XXXXXXXX-XXXX-XXXX-XXXX-XXXXXXXXXXXX}`)  
4. Put them in `.env` locally and in GitHub Actions secrets.  
5. Cookies expire — if the job starts failing with 401/auth errors, refresh them.

`SEASON_YEAR` is the season **end** year (`2026-27` → `2027`).

## Gmail app password

1. Turn on 2-Step Verification for the Gmail account.  
2. Visit [App Passwords](https://myaccount.google.com/apppasswords).  
3. Create a mail app password; use it as `SMTP_PASS` (not your normal password).  
4. `SMTP_USER` / `EMAIL_TO` are usually the same address.

## GitHub Actions secrets

Repo → **Settings** → **Secrets and variables** → **Actions**:

| Secret        | Required | Notes                          |
|---------------|----------|--------------------------------|
| `LEAGUE_ID`   | yes      | ESPN league id                 |
| `SEASON_YEAR` | yes      | e.g. `2027`                    |
| `ESPN_S2`     | yes      | cookie                         |
| `SWID`        | yes      | cookie (include `{}`)          |
| `SMTP_USER`   | yes      | Gmail address                  |
| `SMTP_PASS`   | yes      | Gmail app password             |
| `EMAIL_TO`    | yes      | recipient                      |
| `NTFY_TOPIC`  | no       | ntfy.sh topic for push alerts  |

### Workflow

- Cron: `0 13 * * 1` (13:00 UTC Monday ≈ 6 AM Mountain in winter / 7 AM during daylight time; GitHub may run a few minutes late).  
- **workflow_dispatch** inputs:
  - `period` — optional override  
  - `dry_run` — generate + upload PNG artifacts, skip email  
- On success: uploads `out/*.png` artifacts and commits updated `data/history.json`.  
- On failure: Python sends a **failure email** (what broke + how to fix). **No recap email** is sent.

### Dry run from GitHub

Actions → **Weekly Fantasy Recap** → **Run workflow** → set `dry_run = true` (optionally set `period`).

## Tiebreaker (please confirm)

Default rank order in `fantasy_recap/config.py`:

1. Category wins (desc)  
2. Fewer losses  
3. Previous week’s rank  

**Confirm whether that matches your league’s actual ESPN tiebreaker.** If not, change `TIEBREAKER` before trusting standings order among tied teams.

## Accuracy guarantees

- Category W/L/T computed from values (TO inverted; equals = tie), then **cross-checked** against ESPN’s per-category `result` when present. Mismatch → hard fail.  
- Standings **always recomputed** from full `history.json` (never incremental).  
- Target period = latest matchup period with **final** box scores and end date before today (not blind `currentMatchupPeriod`). Multi-week periods (e.g. All-Star) use ESPN’s scoring-period date range — no 7-day assumption.  
- `--through 3` prints computed standings and reports mismatches vs your posted week-3 table.

## Project layout

```
fantasy_recap/          # Python package
templates/              # Jinja2 HTML → Playwright PNG
data/history.json       # Persisted per-period stats/results
data/records_seed.json  # All-time seed (fill TODOs)
tests/                  # pytest suite
.github/workflows/weekly.yml
```

## License

Private use for your league.