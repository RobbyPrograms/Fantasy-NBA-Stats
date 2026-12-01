"""Generate dry-run PNGs for every completed week through --through (default 6).

Usage (after .env is filled):
  .\\.venv\\Scripts\\python.exe scripts\\catchup_dry_run.py
  .\\.venv\\Scripts\\python.exe scripts\\catchup_dry_run.py --through 6
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--through",
        type=int,
        default=6,
        help="Last completed matchup period to generate (default 6; skip in-progress week 7).",
    )
    args = parser.parse_args()

    py = ROOT / ".venv" / "Scripts" / "python.exe"
    if not py.exists():
        py = Path(sys.executable)

    # Validate standings through week 3 first when catching up past it.
    if args.through >= 3:
        print("=== Validating standings through week 3 ===")
        rc = subprocess.call(
            [str(py), "-m", "fantasy_recap.main", "--through", "3"],
            cwd=ROOT,
        )
        if rc != 0:
            print("Validation failed - fix mismatches before generating later weeks.")
            return rc

    for period in range(1, args.through + 1):
        print(f"\n=== Dry-run week {period} ===")
        rc = subprocess.call(
            [str(py), "-m", "fantasy_recap.main", "--period", str(period), "--dry-run"],
            cwd=ROOT,
        )
        if rc != 0:
            print(f"Week {period} failed with exit {rc}")
            return rc
        print(f"Wrote out/week_{period}_results.png and out/week_{period}_standings.png")

    print(f"\nCatch-up complete through week {args.through}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())