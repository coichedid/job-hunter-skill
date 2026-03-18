#!/usr/bin/env python3
"""
process.py — Scripts-only processing pipeline: score → dedup → report → email.

Runs the full post-collection pipeline from a raw jobs.json file.
Does NOT require the browser or Claude in Chrome — it is safe to run
standalone, in CI, or as a cron step after the collection phase.

Usage (agent-native scoring — preferred in Cowork):
  # Step A: agent evaluates this prompt inline, writes /tmp/agent_scores.json
  python scripts/fit_scorer.py --batch-prompt \
    --jobs /path/to/raw_jobs.json \
    --profile data/user_profile.json

  # Step B: merge agent scores and run the rest of the pipeline
  python scripts/process.py \
    --jobs /path/to/raw_jobs.json \
    --profile data/user_profile.json \
    --scored /tmp/agent_scores.json \
    [--date YYYY-MM-DD] \
    [--search-terms "data,dados,analytics"] \
    [--sites-searched 2] \
    [--no-email]

Usage (standalone API mode — headless/cron, requires ANTHROPIC_API_KEY):
  python scripts/process.py \
    --jobs /path/to/raw_jobs.json \
    --profile data/user_profile.json \
    [--date YYYY-MM-DD] \
    [--model claude-haiku-4-5] \
    [--search-terms "data,dados,analytics"] \
    [--sites-searched 2] \
    [--no-email] \
    [--dry-run]

Steps:
  1. Score   — fit_scorer.py        → scored.json  (skipped if --scored is given)
  2. Dedup   — deduplicator.py      → deduped.json
  3. Report  — report_generator.py  → data/history/<date>.md
  4. Email   — email_notifier.py    → sends report by email (optional)

Required environment variables for email step:
  GMAIL_SENDER        Gmail address to send from
  GMAIL_APP_PASSWORD  Gmail App Password (not your regular password)

If those vars are absent and --no-email is not set, the email step is
skipped with a warning (the report is still generated).
"""

import argparse
import json
import os
import subprocess
import sys
import tempfile
from datetime import date
from pathlib import Path

# ── Paths relative to the script location ─────────────────────────────────────
SCRIPT_DIR = Path(__file__).parent
SKILL_DIR  = SCRIPT_DIR.parent         # skills/job-hunter/


def _run(cmd: list[str], step: str, dry_run: bool) -> int:
    """Run a subprocess command and return its exit code."""
    cmd_str = " ".join(str(c) for c in cmd)
    if dry_run:
        print(f"[dry-run] {step}: {cmd_str}")
        return 0
    print(f"[{step}] {cmd_str}", file=sys.stderr)
    result = subprocess.run(cmd, cwd=SKILL_DIR)
    return result.returncode


def _python() -> str:
    """Return the current Python interpreter path."""
    return sys.executable


# ── Steps ─────────────────────────────────────────────────────────────────────

def step_score(raw_jobs: Path, profile: Path, model: str,
               output: Path, dry_run: bool) -> bool:
    """Step 1 — Score jobs against the user profile (standalone API mode)."""
    code = _run(
        [_python(), "scripts/fit_scorer.py",
         "--jobs",    str(raw_jobs),
         "--profile", str(profile),
         "--output",  str(output),
         "--model",   model],
        step="score",
        dry_run=dry_run,
    )
    if code != 0:
        print(f"ERROR: fit_scorer exited with code {code}", file=sys.stderr)
        return False
    return True


def step_apply_scores(raw_jobs: Path, agent_scores: Path,
                      output: Path, dry_run: bool) -> bool:
    """Step 1 (agent-native) — Merge agent-provided scores with raw job metadata."""
    code = _run(
        [_python(), "scripts/fit_scorer.py",
         "--apply-scores", str(agent_scores),
         "--jobs",         str(raw_jobs),
         "--output",       str(output)],
        step="apply-scores",
        dry_run=dry_run,
    )
    if code != 0:
        print(f"ERROR: fit_scorer --apply-scores exited with code {code}", file=sys.stderr)
        return False
    return True


def step_dedup(scored: Path, output: Path, dry_run: bool) -> bool:
    """Step 2 — Deduplicate jobs across sites."""
    code = _run(
        [_python(), "scripts/deduplicator.py",
         "--jobs",   str(scored),
         "--output", str(output),
         "--verbose"],
        step="dedup",
        dry_run=dry_run,
    )
    if code != 0:
        print(f"ERROR: deduplicator exited with code {code}", file=sys.stderr)
        return False
    return True


def step_report(deduped: Path, profile: Path, run_date: str,
                output: Path, search_terms: str,
                sites_searched: int, total_found: int,
                dry_run: bool) -> bool:
    """Step 3 — Generate the Markdown report."""
    cmd = [
        _python(), "scripts/report_generator.py",
        "--jobs",            str(deduped),
        "--profile",         str(profile),
        "--date",            run_date,
        "--output",          str(output),
        "--search-terms",    search_terms,
        "--sites-searched",  str(sites_searched),
        "--total-found",     str(total_found),
    ]
    code = _run(cmd, step="report", dry_run=dry_run)
    if code != 0:
        print(f"ERROR: report_generator exited with code {code}", file=sys.stderr)
        return False
    return True


def step_email(report: Path, recipient: str, run_date: str,
               dry_run: bool) -> bool:
    """Step 4 — Send the HTML email report."""
    sender     = os.environ.get("GMAIL_SENDER", "").strip()
    app_passwd = os.environ.get("GMAIL_APP_PASSWORD", "").strip()

    if not sender or not app_passwd:
        print(
            "WARNING: GMAIL_SENDER and/or GMAIL_APP_PASSWORD not set — "
            "skipping email step.\n"
            "  Set them or generate an App Password at: "
            "https://myaccount.google.com/apppasswords",
            file=sys.stderr,
        )
        return True   # not a fatal error

    code = _run(
        [_python(), "scripts/email_notifier.py",
         "--report", str(report),
         "--to",     recipient,
         "--date",   run_date],
        step="email",
        dry_run=dry_run,
    )
    if code != 0:
        print(f"ERROR: email_notifier exited with code {code}", file=sys.stderr)
        return False
    return True


# ── CLI ───────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="Post-collection pipeline: score → dedup → report → email."
    )
    parser.add_argument(
        "--jobs", required=True, metavar="FILE",
        help="Raw jobs JSON file (output of the collection phase)"
    )
    parser.add_argument(
        "--scored", default=None, metavar="FILE",
        help=(
            "Agent-provided scores JSON file (output of fit_scorer --batch-prompt "
            "evaluated by the Claude agent). When set, skips the standalone API "
            "scoring step and uses --apply-scores instead. "
            "Incompatible with --model."
        )
    )
    parser.add_argument(
        "--profile", default="data/user_profile.json", metavar="FILE",
        help="Path to user_profile.json (default: data/user_profile.json)"
    )
    parser.add_argument(
        "--date", default=date.today().isoformat(), metavar="YYYY-MM-DD",
        help="Report date (default: today)"
    )
    parser.add_argument(
        "--model", default="claude-haiku-4-5", metavar="MODEL",
        help="Claude model for fit scoring (default: claude-haiku-4-5)"
    )
    parser.add_argument(
        "--search-terms", default="", metavar="TERMS",
        help="Comma-separated search terms used during collection"
    )
    parser.add_argument(
        "--sites-searched", type=int, default=1, metavar="N",
        help="Number of sites searched (default: 1)"
    )
    parser.add_argument(
        "--total-found", type=int, default=0, metavar="N",
        help="Total jobs found before dedup (default: len(jobs))"
    )
    parser.add_argument(
        "--no-email", action="store_true",
        help="Skip the email step even if credentials are present"
    )
    parser.add_argument(
        "--html-only", action="store_true",
        help=(
            "After generating the report, print the HTML body to stdout "
            "for use with MCP Gmail (gmail_create_draft). Skips SMTP sending."
        )
    )
    parser.add_argument(
        "--dry-run", action="store_true",
        help="Print commands without executing them"
    )
    args = parser.parse_args()

    raw_jobs = Path(args.jobs)
    if not raw_jobs.exists() and not args.dry_run:
        print(f"ERROR: Jobs file not found: {raw_jobs}", file=sys.stderr)
        sys.exit(2)

    agent_scores = Path(args.scored) if args.scored else None
    if agent_scores and not agent_scores.exists() and not args.dry_run:
        print(f"ERROR: Scores file not found: {agent_scores}", file=sys.stderr)
        sys.exit(2)

    profile = Path(args.profile)
    if not profile.exists() and not args.dry_run:
        print(f"ERROR: Profile file not found: {profile}", file=sys.stderr)
        sys.exit(2)

    # Count raw jobs for --total-found default
    total_found = args.total_found
    if total_found == 0 and raw_jobs.exists():
        try:
            data = json.loads(raw_jobs.read_text(encoding="utf-8"))
            total_found = len(data) if isinstance(data, list) else 1
        except Exception:
            total_found = 0

    run_date = args.date

    # ── Temp files for intermediate results ───────────────────────────────────
    history_dir = SKILL_DIR / "data" / "history"
    history_dir.mkdir(parents=True, exist_ok=True)
    report_path = history_dir / f"{run_date}.md"

    with tempfile.TemporaryDirectory(prefix="job-hunter-") as tmpdir:
        scored_path = Path(tmpdir) / "scored.json"
        deduped_path = Path(tmpdir) / "deduped.json"

        scoring_mode = f"agent-native ({agent_scores})" if agent_scores else f"API ({args.model})"
        print(f"\n{'='*60}")
        print(f"Job-Hunter Process Pipeline — {run_date}")
        print(f"Input   : {raw_jobs} ({total_found} raw jobs)")
        print(f"Profile : {profile}")
        print(f"Scoring : {scoring_mode}")
        print(f"Output  : {report_path}")
        print(f"{'='*60}\n")

        # Step 1 — Score
        if agent_scores:
            ok = step_apply_scores(raw_jobs, agent_scores, scored_path, args.dry_run)
        else:
            ok = step_score(raw_jobs, profile, args.model, scored_path, args.dry_run)
        if not ok:
            sys.exit(1)

        # Step 2 — Dedup
        ok = step_dedup(scored_path, deduped_path, args.dry_run)
        if not ok:
            sys.exit(1)

        # Step 3 — Report
        ok = step_report(
            deduped=deduped_path,
            profile=profile,
            run_date=run_date,
            output=report_path,
            search_terms=args.search_terms,
            sites_searched=args.sites_searched,
            total_found=total_found,
            dry_run=args.dry_run,
        )
        if not ok:
            sys.exit(1)

        # Step 4 — Email (optional)
        # --html-only: emit HTML to stdout so the agent can pass it to gmail_create_draft
        if not args.no_email and args.html_only:
            _run(
                [_python(), "scripts/email_notifier.py",
                 "--report", str(report_path),
                 "--date",   run_date,
                 "--html-only"],
                step="html-export",
                dry_run=args.dry_run,
            )
            print(f"\nDone. Report: {report_path}")
            return

        if not args.no_email:
            # Determine recipient from profile
            recipient = None
            if not args.dry_run and profile.exists():
                try:
                    p = json.loads(profile.read_text(encoding="utf-8"))
                    recipient = (
                        p.get("notifications", {}).get("report_email")
                        or p.get("contact", {}).get("email")
                    )
                    if recipient is False:
                        recipient = None
                except Exception:
                    pass

            if recipient:
                ok = step_email(report_path, recipient, run_date, args.dry_run)
                if not ok:
                    print("WARNING: Email step failed but report was saved.", file=sys.stderr)
            else:
                print(
                    "[email] No recipient configured — "
                    "set notifications.report_email in user_profile.json to enable.",
                    file=sys.stderr,
                )

    print(f"\nDone. Report: {report_path}")


if __name__ == "__main__":
    main()
