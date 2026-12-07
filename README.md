<div align="center">

# 🏀 Fantasy NBA Stats — Weekly Recap

**An accuracy-first, automated ESPN fantasy basketball recap.**

Pulls a private ESPN head-to-head (H2H) category league, rebuilds the numbers from scratch every week, renders seven publication-ready graphics, and emails them to the league every Monday morning — no spreadsheets, no screenshots, no manual tallying.

[![Weekly Fantasy Recap](https://github.com/RobbyPrograms/Fantasy-NBA-Stats/actions/workflows/weekly.yml/badge.svg)](https://github.com/RobbyPrograms/Fantasy-NBA-Stats/actions/workflows/weekly.yml)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Format](https://img.shields.io/badge/Format-H2H%20Categories%20%C2%B7%209%20CAT-orange)](#league-format)
[![Tests](https://img.shields.io/badge/Tests-pytest-brightgreen)](tests/)

</div>

> **Design principle: correct numbers beat clever features.**
> If anything disagrees with ESPN, the pipeline fails loudly and sends a failure notice — never a wrong recap.

---

## Table of contents

- [Sample output](#sample-output)
- [What the pipeline produces](#what-the-pipeline-produces)
- [How it works](#how-it-works)
- [Accuracy & tiebreakers](#accuracy--tiebreakers)
- [Quick start](#quick-start)
- [Configuration](#configuration)
- [Usage](#usage)
- [GitHub Actions automation](#github-actions-automation)
- [All-time records](#all-time-records)
- [Project layout](#project-layout)
- [Development](#development)
- [Troubleshooting](#troubleshooting)
- [License & disclaimer](#license--disclaimer)

---

## Sample output

Real output from **Week 6** of the 2026–27 season. Every graphic is rendered automatically from ESPN data — team names are paired with manager names, and standings match ESPN's seeding (see [Accuracy & tiebreakers](#accuracy--tiebreakers)).

<table>
  <tr>
    <td width="50%">
      <a href="docs/images/week-6-results.png"><img src="docs/images/week-6-results.png" alt="Week 6 Results — category winners, losers, and all-time record holders" /></a>
      <br /><sub><b>Week 6 Results</b> — category winners &amp; losers, plus the all-time record book.</sub>
    </td>
    <td width="50%">
      <a href="docs/images/week-6-standings.png"><img src="docs/images/week-6-standings.png" alt="Week 6 Final Standings — cumulative category wins, losses, ties, and movement" /></a>
      <br /><sub><b>Week 6 Final Standings</b> — cumulative category W/L/T with week-over-week movement.</sub>
    </td>
  </tr>
  <tr>
    <td width="50%">
      <a href="docs/images/week-6-pulse.png"><img src="docs/images/week-6-pulse.png" alt="Week 6 Pulse — category wins this week and cumulative season trajectory" /></a>
      <br /><sub><b>Week 6 Pulse</b> — who won the week, and how the season race has unfolded so far.</sub>
    </td>
    <td width="50%">
      <a href="docs/images/week-6-heatmap.png"><img src="docs/images/week-6-heatmap.png" alt="Week 6 Category Heatmap — each team's win, loss, or tie in all nine categories" /></a>
      <br /><sub><b>Week 6 Category Heatmap</b> — every team's W/L/T in all nine categories, with the weekly totals.</sub>
    </td>
  </tr>
  <tr>
    <td width="50%">
      <a href="docs/images/week-6-form-sos.png"><img src="docs/images/week-6-form-sos.png" alt="Week 6 Form and Strength of Schedule — recent form over the last three weeks" /></a>
      <br /><sub><b>Week 6 Form &amp; SOS</b> — last-three-weeks form, trend, and strength of schedule.</sub>
    </td>
    <td width="50%">
      <a href="docs/images/week-6-playoffs.png"><img src="docs/images/week-6-playoffs.png" alt="Week 6 Playoff Picture — projected seeds, cutoff, and bracket" /></a>
      <br /><sub><b>Week 6 Playoff Picture</b> — projected seeds, distance from the cutoff, and the bracket if the season ended today.</sub>
    </td>
  </tr>
  <tr>
    <td colspan="2">
      <a href="docs/images/week-6-impact.png"><img src="docs/images/week-6-impact.png" alt="Week 6 Impact — matchup acquisitions used and difference-maker players" /></a>
      <br /><sub><b>Week 6 Impact</b> — streaming activity against the weekly acquisition limit, and the players who single-handedly swung categories or entire matchups.</sub>
    </td>
  </tr>
</table>

---

## What the pipeline produces

Each run generates **seven PNGs** (rendered at 2× scale, so they stay crisp in email and group chats) and sends them inline *and* as attachments, alongside a plain-text summary:

| # | Graphic | File pattern | What it answers |
|---|---------|--------------|-----------------|
| 1 | **Results** | `week_N_results.png` | Who won/lost every category this week? Who holds the all-time records? |
| 2 | **Standings** | `week_N_standings.png` | What is the cumulative category W/L/T table, and who is climbing? |
| 3 | **Pulse** | `week_N_pulse.png` | Who won this week, and how have cumulative wins trended all season? |
| 4 | **Category Heatmap** | `week_N_heatmap.png` | Category-by-category, who is actually strong and weak where? |
| 5 | **Form & SOS** | `week_N_form_sos.png` | Who is hot over the last three weeks — and who just had an easy slate? |
| 6 | **Playoff Picture** | `week_N_playoffs.png` | If the season ended today, who is in, who is on the bubble, and what is the bracket? |
| 7 | **Impact** | `week_N_impact.png` | Who streamed hardest, and which players flipped categories or matchups? |

Playoff format (field size, bye structure, seeding rule) is **read from ESPN league settings at runtime**, not hard-coded — if the commissioner changes it, the graphic follows.

---

## How it works

```mermaid
flowchart LR
    A[ESPN Fantasy API<br/>private league cookies] --> B[Backfill completed<br/>matchup periods]
    B --> C[(data/history.json<br/>per-week stats, results,<br/>matchups, managers)]
    C --> D[Recompute everything<br/>standings · records · form<br/>playoffs · impact]
    D --> E[Jinja2 HTML →<br/>Playwright Chromium PNGs]
    E --> F[Gmail SMTP<br/>inline + attachments]
    E --> G[GitHub Actions<br/>artifacts + history commit]
    D -. mismatch / failure .-> H[Failure email<br/>no recap sent]
```

1. **Fetch** — authenticates to the private ESPN league and loads every completed matchup period (multi-week periods such as All-Star week use ESPN's real date range, not an assumed 7 days).
2. **Persist** — stores per-team category stats, W/L/T results, matchup winners, and manager names in `data/history.json`. Re-running a week overwrites that week instead of double-counting it.
3. **Recompute** — standings, records, form, playoff race, and impact are rebuilt from the *full* history on every run — never incrementally.
4. **Render** — Jinja2 templates are rendered to PNG via headless Chromium (Playwright).
5. **Deliver** — emailed via Gmail SMTP with an optional [ntfy.sh](https://ntfy.sh) push; GitHub Actions also uploads the PNGs as artifacts and commits the updated `history.json`.

---

## Accuracy & tiebreakers

This is the part the project refuses to be casual about:

- **Nine categories** in league order: `FG%`, `FT%`, `3PM`, `REB`, `AST`, `STL`, `BLK`, `TO`, `PTS`.
- **Turnovers are inverted** — lowest TO wins the category. Equal values are ties.
- Every category result computed from the raw values is **cross-checked against ESPN's own per-category result**. Any disagreement is a hard failure.
- Standings are **cumulative category records** (9 categories per week, so after Week 6 every team's W+L+T = 54), always recomputed from scratch.
- **Identical W/L/T records share a competition rank** (e.g. two teams tied at 24-29-1 are both "6th").
- **Seed order inside a tie uses the league's ESPN seeding rule, `H2H_RECORD`**: the team that won the head-to-head matchup ranks higher, then previous-week rank, then name. Example from Week 6: Maxey Pad and OG both finished 24-29-1, but Maxey Pad won their Week 5 matchup — so Maxey Pad holds the 6-seed and the final playoff spot, exactly as shown on ESPN.
- **All-time records are seeded across prior seasons** (see [All-time records](#all-time-records)), so a strong week is never falsely bannered as a "NEW RECORD".
- On any failure — expired cookies, an unfinished period, a category mismatch — **no recap is sent**; the owner gets a failure email explaining what broke and how to fix it.

### League format

| Setting | Value |
|---------|-------|
| Teams | 10 |
| Scoring | H2H categories (9 CAT), one matchup per week |
| Regular season | 18 weeks |
| Playoffs | Top 6 — seeds 1–2 receive a first-round bye; 1-week rounds; no reseeding |
| Playoff seeding tiebreaker | Head-to-head record (`H2H_RECORD`, read live from ESPN settings) |

---

## Quick start

### Prerequisites

- Python **3.11+**
- A (private) ESPN fantasy basketball league
- A Gmail account with 2-Step Verification enabled (for the app password)

### Install

```bash
git clone https://github.com/RobbyPrograms/Fantasy-NBA-Stats.git
cd Fantasy-NBA-Stats

python -m venv .venv
# Windows (PowerShell):  .venv\Scripts\Activate.ps1
source .venv/bin/activate

pip install -r requirements.txt
python -m playwright install chromium

cp .env.example .env   # then fill in the values below
```

### Run it

```bash
# Unit tests — no ESPN credentials needed
pytest -q

# Dry run for one week: images + history.json, no email
python -m fantasy_recap.main --period 6 --dry-run

# Normal run: latest completed week + email
python -m fantasy_recap.main
```

---

## Configuration

All configuration is via environment variables (`.env` locally, GitHub secrets in automation). See [`.env.example`](.env.example).

| Variable | Required | Description |
|----------|----------|-------------|
| `LEAGUE_ID` | Yes | ESPN league ID (from the league URL) |
| `SEASON_YEAR` | Yes | Season **ending** year — the 2026–27 season is `2027` |
| `ESPN_S2` | Yes* | ESPN auth cookie (private leagues) |
| `SWID` | Yes* | ESPN auth cookie, including the `{braces}` |
| `SMTP_USER` | Yes | Gmail address used to send |
| `SMTP_PASS` | Yes | Gmail **app password** (not your account password) |
| `EMAIL_TO` | Yes | Recipient address |
| `NTFY_TOPIC` | No | [ntfy.sh](https://ntfy.sh) topic for optional push notifications |

### Getting the ESPN cookies

1. Log in at [fantasy.espn.com](https://fantasy.espn.com).
2. Open DevTools → **Application** (Chrome/Edge) or **Storage** (Firefox) → **Cookies** → `https://fantasy.espn.com`.
3. Copy `espn_s2` and `SWID` into `.env` (and into GitHub secrets).
4. Cookies expire periodically — a run failing with `401`/auth errors almost always means it's time to refresh them. Never commit `.env`.

### Gmail app password

1. Enable 2-Step Verification on the Google account.
2. Create an app password at [myaccount.google.com/apppasswords](https://myaccount.google.com/apppasswords).
3. Use it as `SMTP_PASS`. Spaces in the displayed password are fine to paste; Gmail ignores them.

---

## Usage

| Command | Description |
|---------|-------------|
| `python -m fantasy_recap.main` | Recap the latest completed week and email it |
| `python -m fantasy_recap.main --period N` | Recap a specific week (e.g. catching up) |
| `python -m fantasy_recap.main --period N --dry-run` | Generate images + history only, no email |
| `python -m fantasy_recap.main --through 3` | Validation mode: rebuild history through Week 3 and compare against the league's posted ledger |
| `python scripts/catchup_dry_run.py --through 6` | Dry-run every completed week 1–6 in sequence |
| `python scripts/smoke_render.py` | Render sample graphics from fake data (no ESPN or SMTP needed) |
| `pytest -q` | Run the test suite (21 tests) |

New runs **backfill all completed periods** into `data/history.json` first, so a late start or a missed Monday never leaves a hole in the standings.

---

## GitHub Actions automation

The workflow in [`.github/workflows/weekly.yml`](.github/workflows/weekly.yml) runs the whole pipeline unattended:

- **Schedule:** Mondays at `13:17 UTC` (≈ 6:17 AM Mountain in winter / 7:17 AM in daylight time). Manual **Run workflow** only exercises `workflow_dispatch` — it does not prove the cron is firing. Look for Event = `schedule` in the Actions list.
- **Manual runs:** Actions → **Weekly Fantasy Recap** → **Run workflow**, with optional `period` override and a `dry_run` toggle (images + artifacts, no email).
- **On success:** the seven PNGs are uploaded as build artifacts and the updated `data/history.json` is committed back to the repo.
- **On failure:** the recap is *not* sent; a failure email describes the error and the likely fix.

### Secrets

Repo → **Settings → Secrets and variables → Actions** — add the same variables as the [configuration table](#configuration) (`LEAGUE_ID`, `SEASON_YEAR`, `ESPN_S2`, `SWID`, `SMTP_USER`, `SMTP_PASS`, `EMAIL_TO`, optional `NTFY_TOPIC`).

---

## All-time records

`data/records_seed.json` is the league's **all-time single-week record book across prior seasons** — not just the current year. A week-1 performance that merely leads this season must not be labelled an all-time record, so the book starts from the seed and only improves:

- A performance that **beats** the standing record becomes the new record (and is bannered in that week's Results graphic).
- A performance that **equals** it is flagged as a tied record and joins the holders.
- Otherwise the seed holder stands. For example, the seeded marks include **46 TO by Send Da Video** (low wins) and **1,014 PTS by Skinny Winkler** — so a 49-TO week, however good, is *not* a new record.

The pipeline refuses to run while any seed value is missing; guessing a record book would guarantee false banners.

---

## Project layout

```text
.
├── fantasy_recap/            # Python package
│   ├── main.py               # CLI entry point and run orchestration
│   ├── espn_client.py        # ESPN API access and team/manager lookups
│   ├── period.py             # Completed-period detection (incl. multi-week periods)
│   ├── history.py            # history.json ingest (idempotent per week)
│   ├── categories.py         # Category comparison (TO inverted, ties, ESPN cross-check)
│   ├── standings.py          # Cumulative standings, competition ranks, H2H tiebreak
│   ├── records.py            # All-time record book
│   ├── weekly.py             # Weekly winners/losers and text summary
│   ├── insights.py           # Pulse: weekly wins + season trajectory
│   ├── heatmap.py            # Category W/L/T heatmap
│   ├── form_sos.py           # Recent form and strength of schedule
│   ├── playoffs.py           # Playoff picture from live ESPN settings
│   ├── acquisitions.py       # Weekly adds vs. the acquisition limit
│   ├── swings.py             # "Without this player…" difference makers
│   ├── render.py             # Jinja2 → Playwright PNG rendering
│   ├── emailer.py / notify.py# SMTP delivery and optional ntfy push
│   └── config.py             # Settings, categories, tiebreaker
├── templates/                # Jinja2 HTML templates (one per graphic)
├── data/
│   ├── history.json          # Persisted per-week stats/results/matchups
│   └── records_seed.json     # All-time record seed (prior seasons)
├── docs/images/              # Sample graphics embedded in this README
├── scripts/                  # Catch-up and smoke-render helpers
├── tests/                    # pytest suite
├── out/                      # Generated PNGs (git-ignored)
└── .github/workflows/        # Monday automation
```

---

## Development

```bash
pytest -q                        # 21 tests: categories, standings/tiebreaks,
                                 # records, heatmap, form/SOS, playoffs, swings…
python scripts/smoke_render.py   # render every graphic from fake data
```

Contributions of new graphics follow the same pattern: compute from `history.json` (or a clearly-scoped live ESPN query), add a template, wire it into `write_week_images`, and cover the math with tests before it goes near the email.

---

## Troubleshooting

| Symptom | Likely cause & fix |
|---------|--------------------|
| `401` / unauthorized from ESPN | Cookies expired. Re-copy `espn_s2` / `SWID` from a logged-in browser session and update `.env` / GitHub secrets. |
| SMTP authentication error | `SMTP_PASS` must be a Gmail **app password** with 2-Step Verification enabled — not the account password. |
| "Period not complete" / missing box scores | The matchup week hasn't finished (or Sunday's games just ended). Wait until Monday and re-run. |
| Records seed incomplete | A value in `data/records_seed.json` is still `null`. Fill in the verified all-time mark; the run intentionally blocks until then. |
| Category mismatch (hard fail) | ESPN's per-category result disagrees with the values. Don't override — investigate; the fail-loud behaviour is doing its job. |
| Wrong team above a tied rival | Check the head-to-head result between the tied teams; seed order follows `H2H_RECORD`, not last week's rank. |
| A Monday email is missing entirely | Check the Actions run and your inbox for a **failure** email — on failure the recap is deliberately withheld. |

---

## License & disclaimer

Private project for a single fantasy league; released for league use. Not affiliated with or endorsed by ESPN. ESPN data is accessed via the unofficial `espn_api` client using the league owner's own credentials.
