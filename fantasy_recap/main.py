"""CLI entrypoint for weekly fantasy recap generation."""

from __future__ import annotations

import argparse
import sys
import traceback
from pathlib import Path

from fantasy_recap.categories import CategoryMismatchError
from fantasy_recap.config import (
    HISTORY_PATH,
    OUT_DIR,
    TIEBREAKER,
    load_settings,
)
from fantasy_recap.emailer import send_failure_email, send_recap_email
from fantasy_recap.espn_client import EspnClient
from fantasy_recap.history import (
    backfill_completed_periods,
    load_history,
    save_history,
)
from fantasy_recap.notify import send_ntfy
from fantasy_recap.period import (
    PeriodError,
    completed_periods_through,
    list_known_periods,
    resolve_target_period,
)
from fantasy_recap.records import (
    RecordsNotReadyError,
    apply_week_to_book,
    assert_seed_complete,
    load_seed,
    update_records_from_history,
    week_record_flags,
)
from fantasy_recap.acquisitions import build_acquisitions
from fantasy_recap.form_sos import build_form_sos
from fantasy_recap.heatmap import build_heatmap
from fantasy_recap.insights import build_insights
from fantasy_recap.playoffs import build_playoff_picture
from fantasy_recap.render import write_week_images
from fantasy_recap.swings import build_swings
from fantasy_recap.standings import build_standings, validate_through_week3
from fantasy_recap.weekly import (
    build_all_time_rows,
    build_winners_losers,
    plain_text_summary,
)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Generate ESPN fantasy basketball weekly recap images and email them."
    )
    p.add_argument(
        "--period",
        type=int,
        default=None,
        help="Manual matchup-period override (otherwise latest completed).",
    )
    p.add_argument(
        "--dry-run",
        action="store_true",
        help="Generate images only; do not send email. Still updates history.json.",
    )
    p.add_argument(
        "--through",
        type=int,
        default=None,
        metavar="N",
        help="Validation mode: ingest periods 1..N and print standings (no email/images).",
    )
    p.add_argument(
        "--no-commit-hint",
        action="store_true",
        help=argparse.SUPPRESS,
    )
    return p


def run_validation(client: EspnClient, through: int) -> int:
    print(f"[validate] Building history through period {through}...")
    print(f"[validate] Standings tiebreaker setting: {TIEBREAKER}")
    print(
        "[validate] CONFIRM: Is your league's actual tiebreaker "
        "'category wins, then fewer losses, then previous week's rank'? "
        "If not, change TIEBREAKER in fantasy_recap/config.py."
    )
    history = load_history()
    completed = completed_periods_through(client, through)
    if len(completed) < through:
        print(
            f"[validate] Only completed periods found: {completed}. "
            f"Need 1..{through} with final box scores."
        )
        return 2
    backfill_completed_periods(client, history, completed, print_structure_once=True)
    save_history(history)

    rows = build_standings(history, through)
    print(f"\n=== Computed standings through week {through} ===")
    for row in rows:
        print(f"  {row.rank:2d}. {row.team}: {row.wins}-{row.losses}-{row.ties}")

    if through >= 3:
        print("\n=== Cross-check vs posted week-3 ledger ===")
        mismatches = validate_through_week3(history)
        hard = [m for m in mismatches if not m.startswith("WARN:")]
        warns = [m for m in mismatches if m.startswith("WARN:")]
        for line in warns:
            print(f"  - {line}")
        if not hard:
            print("OK - computed W/L/T records match the posted week-3 table.")
            if warns:
                print(
                    "Tiebreaker/order still differs among equal records - "
                    "confirm TIEBREAKER in fantasy_recap/config.py."
                )
            return 0
        print("MISMATCH - refusing to paper over differences:")
        for line in hard:
            print(f"  - {line}")
        return 1
    return 0


def run_recap(
    *,
    period_override: int | None,
    dry_run: bool,
) -> int:
    # Refuse to run until seed TODOs are filled — accuracy over cleverness.
    # Checked before ESPN/SMTP so the fix message is unambiguous.
    seed = load_seed()
    assert_seed_complete(seed)

    settings = load_settings(require_email=not dry_run)
    client = EspnClient(settings)

    target = resolve_target_period(client, override=period_override)
    period = target.period
    print(
        f"[period] Target matchup period={period} "
        f"(start={target.start}, end={target.end}, "
        f"scoring_ids={target.scoring_ids}, multi_week={target.multi_week})"
    )

    history = load_history()
    # Backfill every completed period through the target so standings are whole.
    known = list_known_periods(client)
    completed = completed_periods_through(client, max(period, max(known) if known else period))
    # Ensure target itself is included when manually overridden.
    if period not in completed:
        completed = sorted(set(completed) | {period})
    # Only keep periods <= target for this recap's standings baseline.
    completed = [p for p in completed if p <= period]
    if not completed or completed[-1] != period:
        # Force include 1..period if finals available via override path.
        completed = list(range(1, period + 1))

    print(f"[history] Backfilling/refreshing periods: {completed}")
    first_run = not history.get("periods")
    backfill_completed_periods(
        client,
        history,
        completed,
        print_structure_once=first_run or True,  # always print once for visibility
    )
    history["meta"] = {
        "league_id": settings.league_id,
        "season_year": settings.season_year,
        "last_updated_period": period,
    }
    save_history(history)
    print(f"[history] Wrote {HISTORY_PATH}")

    # Records: seed → update from full history up to prior week, flag this week, then merge.
    book = load_seed()
    assert_seed_complete(book)
    prior = {
        "periods": {
            k: v
            for k, v in history["periods"].items()
            if int(k) < period
        }
    }
    update_records_from_history(book, prior)
    period_teams = history["periods"][str(period)]["teams"]
    flags = week_record_flags(book, period_teams)
    owners = client.owner_map()
    winners, losers, _ = build_winners_losers(
        period_teams, book, owner_map=owners
    )
    book_after = apply_week_to_book(book, period_teams)
    records_rows = build_all_time_rows(book_after, flags, owner_map=owners)

    standings = build_standings(history, period, owner_map=owners)
    print("\n=== Standings ===")
    for row in standings:
        mov = "-" if row.movement is None else (
            f"+{row.movement}" if row.movement > 0 else str(row.movement)
        )
        print(
            f"  {row.rank:2d}. {row.display_team}: "
            f"{row.wins}-{row.losses}-{row.ties} ({mov})"
        )

    insights = build_insights(history, period, owner_map=owners)
    heatmap = build_heatmap(history, period, owner_map=owners)
    form_sos = build_form_sos(history, period, owner_map=owners)
    playoffs = build_playoff_picture(
        history, period, league=client.league, owner_map=owners
    )
    acquisitions = build_acquisitions(client, period, owner_map=owners)
    swings = build_swings(client, period, owner_map=owners)
    (
        results_png,
        standings_png,
        pulse_png,
        heatmap_png,
        form_sos_png,
        playoffs_png,
        impact_png,
    ) = write_week_images(
        period,
        winners,
        losers,
        records_rows,
        standings,
        insights,
        heatmap,
        form_sos,
        playoffs,
        acquisitions,
        swings,
        OUT_DIR,
    )
    print(f"[render] {results_png}")
    print(f"[render] {standings_png}")
    print(f"[render] {pulse_png}")
    print(f"[render] {heatmap_png}")
    print(f"[render] {form_sos_png}")
    print(f"[render] {playoffs_png}")
    print(f"[render] {impact_png}")

    body = plain_text_summary(period, winners, losers, standings)
    print("\n" + body)
    print("\n=== Playoff format (from ESPN) ===")
    _safe_print(playoffs.settings.format_blurb)
    for line in playoffs.bracket_lines:
        _safe_print(line)
    print("\n=== Difference makers ===")
    for event in swings.events:
        _safe_print(f"  {event.headline} [{', '.join(event.flips)}]")

    if dry_run:
        print("[dry-run] Skipping email/ntfy. Images + history written.")
        return 0

    send_recap_email(
        settings,
        period=period,
        body_text=body,
        image_paths=[
            results_png,
            standings_png,
            pulse_png,
            heatmap_png,
            form_sos_png,
            playoffs_png,
            impact_png,
        ],
    )
    print(f"[email] Sent Week {period} Fantasy Recap to {settings.email_to}")
    send_ntfy(
        settings.ntfy_topic,
        title=f"Week {period} Fantasy Recap",
        message=f"Recap emailed. Top team: {standings[0].team} "
        f"({standings[0].wins}-{standings[0].losses}-{standings[0].ties})",
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.through is not None:
            settings = load_settings(require_email=False)
            client = EspnClient(settings)
            return run_validation(client, args.through)
        return run_recap(period_override=args.period, dry_run=args.dry_run)
    except RecordsNotReadyError as exc:
        print(f"FATAL: {exc}", file=sys.stderr)
        _try_failure_mail(
            f"Fantasy recap blocked: records seed incomplete",
            str(exc),
            dry_run=args.dry_run,
        )
        return 2
    except PeriodError as exc:
        print(f"FATAL: {exc}", file=sys.stderr)
        _try_failure_mail(
            "Fantasy recap failed: period selection",
            str(exc),
            dry_run=args.dry_run,
        )
        return 2
    except CategoryMismatchError as exc:
        print(f"FATAL (accuracy): {exc}", file=sys.stderr)
        _try_failure_mail(
            "Fantasy recap failed: category mismatch",
            f"{exc}\n\nNo recap was sent. Fix the disagreement before rerunning.",
            dry_run=args.dry_run,
        )
        return 1
    except SystemExit:
        raise
    except Exception as exc:  # noqa: BLE001 — fail loudly, notify
        tb = traceback.format_exc()
        print(tb, file=sys.stderr)
        howto = _howto_for_exception(exc)
        _try_failure_mail(
            "Fantasy recap failed",
            f"{exc}\n\n{howto}\n\nTraceback:\n{tb}",
            dry_run=getattr(args, "dry_run", False),
        )
        return 1


def _try_failure_mail(subject: str, body: str, *, dry_run: bool) -> None:
    if dry_run:
        print("[dry-run] Skipping failure email.")
        return
    try:
        settings = load_settings(require_email=True)
    except SystemExit:
        print("[email] No SMTP settings; printing failure body only:")
        print(body)
        return
    send_failure_email(settings, subject=subject, body=body)
    send_ntfy(settings.ntfy_topic, title=subject, message=body[:500])


def _safe_print(text: str) -> None:
    """Print without crashing on Windows consoles that can't encode Unicode."""
    try:
        print(text)
    except UnicodeEncodeError:
        encoding = getattr(sys.stdout, "encoding", None) or "utf-8"
        print(text.encode(encoding, errors="replace").decode(encoding, errors="replace"))


def _howto_for_exception(exc: Exception) -> str:
    text = str(exc).lower()
    if (
        "401" in text
        or "403" in text
        or "unauthorized" in text
        or ("espn" in text and "cookie" in text)
    ):
        return (
            "HOW TO FIX: ESPN cookies likely expired. Log into ESPN Fantasy in a "
            "browser, copy fresh espn_s2 and SWID cookie values, update GitHub "
            "secrets ESPN_S2 and SWID, then re-run the workflow."
        )
    if "smtp" in text or "authentication" in text:
        return (
            "HOW TO FIX: Check Gmail app password (SMTP_PASS) and that 2FA is on. "
            "Regenerate an app password at https://myaccount.google.com/apppasswords"
        )
    return (
        "HOW TO FIX: Check the traceback above. Common causes: expired ESPN cookies, "
        "incomplete matchup period (wait until Monday after Sunday games finish), "
        "or unfinished records_seed.json TODO values."
    )


if __name__ == "__main__":
    raise SystemExit(main())