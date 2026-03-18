#!/usr/bin/env python3
"""
eval_runner.py — Automated evaluation runner for the fit_scorer.

Reads every case in evals/evals.json, calls fit_scorer.py (or the
score_batch() function directly), and asserts the result against the
expected constraints defined in each case.

Usage:
  python scripts/eval_runner.py \
    --evals evals/evals.json \
    --profile data/user_profile.json \
    [--model claude-haiku-4-5] \
    [--tolerance 0.5] \
    [--verbose]

Exit codes:
  0 — all cases passed
  1 — one or more cases failed
  2 — setup / IO error

Tolerance:
  Score threshold comparisons allow ±tolerance (default 0.5) to account
  for LLM non-determinism.
"""

import argparse
import json
import sys
import textwrap
from pathlib import Path

# Allow running from any working directory by adjusting the import path
sys.path.insert(0, str(Path(__file__).parent))

try:
    from fit_scorer import score_batch, profile_to_summary
except ImportError as exc:
    print(f"ERROR: Cannot import fit_scorer: {exc}", file=sys.stderr)
    print("Make sure you are running from the skill root directory.", file=sys.stderr)
    sys.exit(2)


# ── Assertion helpers ─────────────────────────────────────────────────────────

def _check_case(result: dict, expected: dict, tolerance: float) -> list[str]:
    """
    Return a list of failure messages for this case.
    Empty list = all assertions passed.
    """
    failures = []
    score = result.get("overall_score", -1)
    if score is None:
        score = -1.0
    score = float(score)

    label = result.get("label", "")
    disqualified = result.get("disqualified", False)

    # overall_score_min
    if "overall_score_min" in expected:
        threshold = float(expected["overall_score_min"]) - tolerance
        if score < threshold:
            failures.append(
                f"score {score:.1f} < expected_min "
                f"{expected['overall_score_min']} (tolerance ±{tolerance})"
            )

    # overall_score_max
    if "overall_score_max" in expected:
        threshold = float(expected["overall_score_max"]) + tolerance
        if score > threshold:
            failures.append(
                f"score {score:.1f} > expected_max "
                f"{expected['overall_score_max']} (tolerance ±{tolerance})"
            )

    # label (exact match)
    if "label" in expected:
        if label != expected["label"]:
            failures.append(
                f"label '{label}' != expected '{expected['label']}'"
            )

    # label_not (must NOT equal)
    if "label_not" in expected:
        if label == expected["label_not"]:
            failures.append(
                f"label '{label}' should NOT be '{expected['label_not']}'"
            )

    # disqualified
    if "disqualified" in expected:
        if disqualified != expected["disqualified"]:
            failures.append(
                f"disqualified={disqualified} != expected {expected['disqualified']}"
            )

    return failures


# ── Formatting ────────────────────────────────────────────────────────────────

PASS = "✅ PASS"
FAIL = "❌ FAIL"
SKIP = "⚠️  SKIP"


def _fmt_case(case: dict, result: dict | None, failures: list[str], verbose: bool) -> str:
    cid = case["id"]
    desc = case["description"]
    expected = case.get("expected", {})

    if result is None:
        header = f"{SKIP} [{cid}] {desc}"
        return header

    score = result.get("overall_score", "N/A")
    label = result.get("label", "N/A")
    disq = result.get("disqualified", False)
    just = result.get("justification", "")

    status = PASS if not failures else FAIL
    header = f"{status} [{cid}] {desc}"
    lines = [header]

    if verbose or failures:
        lines.append(f"         score={score}  label={label!r}  disqualified={disq}")
        if just and verbose:
            lines.append(
                "         justification: "
                + textwrap.shorten(just, width=120, placeholder="…")
            )
        if expected.get("note"):
            lines.append(f"         note: {expected['note']}")

    for f in failures:
        lines.append(f"         ✗ {f}")

    return "\n".join(lines)


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="Run fit_scorer evals and report pass/fail per case."
    )
    parser.add_argument(
        "--evals", default="evals/evals.json", metavar="FILE",
        help="Path to evals.json (default: evals/evals.json)"
    )
    parser.add_argument(
        "--profile", default="data/user_profile.json", metavar="FILE",
        help="Path to user_profile.json (default: data/user_profile.json)"
    )
    parser.add_argument(
        "--model", default=None, metavar="MODEL",
        help="Claude model to use for scoring (default: fit_scorer.DEFAULT_MODEL)"
    )
    parser.add_argument(
        "--tolerance", type=float, default=0.5, metavar="N",
        help="Score threshold tolerance ±N (default: 0.5)"
    )
    parser.add_argument(
        "--verbose", "-v", action="store_true",
        help="Print justification and notes for every case, not just failures"
    )
    parser.add_argument(
        "--case", metavar="ID", action="append", default=[],
        help="Run only this case ID (can repeat). Default: run all."
    )
    args = parser.parse_args()

    # ── Load evals ────────────────────────────────────────────────────────────
    evals_path = Path(args.evals)
    if not evals_path.exists():
        print(f"ERROR: Evals file not found: {evals_path}", file=sys.stderr)
        sys.exit(2)
    evals_data = json.loads(evals_path.read_text(encoding="utf-8"))
    cases = evals_data.get("cases", [])

    if args.case:
        cases = [c for c in cases if c["id"] in args.case]
        if not cases:
            print(f"ERROR: No cases found matching: {args.case}", file=sys.stderr)
            sys.exit(2)

    # ── Load profile ──────────────────────────────────────────────────────────
    profile_path = Path(args.profile)
    if not profile_path.exists():
        print(f"ERROR: Profile file not found: {profile_path}", file=sys.stderr)
        sys.exit(2)
    profile = json.loads(profile_path.read_text(encoding="utf-8"))

    # ── Determine model ───────────────────────────────────────────────────────
    from fit_scorer import DEFAULT_MODEL
    model = args.model or DEFAULT_MODEL

    print(f"\nJob-Hunter Eval Runner")
    print(f"Profile : {profile_path}")
    print(f"Model   : {model}")
    print(f"Cases   : {len(cases)}")
    print(f"Tolerance: ±{args.tolerance}")
    print("─" * 60)

    # ── Score all jobs ────────────────────────────────────────────────────────
    jobs = [c["job"] for c in cases]

    print(f"Scoring {len(jobs)} job(s)…", flush=True)
    try:
        results = score_batch(jobs, profile, model=model)
    except Exception as exc:
        print(f"\nERROR during scoring: {exc}", file=sys.stderr)
        sys.exit(2)

    # Build a results map keyed by job_url for reliable lookup
    results_by_url = {r.get("job_url"): r for r in results}

    # ── Assert ────────────────────────────────────────────────────────────────
    print()
    passed = 0
    failed = 0
    skipped = 0
    failure_ids = []

    for case in cases:
        url = case["job"].get("job_url")
        result = results_by_url.get(url)
        expected = case.get("expected", {})

        if result is None or result.get("overall_score", -1) == -1:
            print(_fmt_case(case, result, [], args.verbose))
            skipped += 1
            continue

        failures = _check_case(result, expected, args.tolerance)
        print(_fmt_case(case, result, failures, args.verbose))

        if failures:
            failed += 1
            failure_ids.append(case["id"])
        else:
            passed += 1

    # ── Summary ───────────────────────────────────────────────────────────────
    print()
    print("─" * 60)
    total = passed + failed + skipped
    print(
        f"Results: {passed}/{total} passed"
        + (f", {failed} failed" if failed else "")
        + (f", {skipped} skipped" if skipped else "")
    )

    if failure_ids:
        print(f"Failed cases: {', '.join(failure_ids)}")
        sys.exit(1)
    elif skipped and not passed:
        print("All cases were skipped (scoring errors). Check ANTHROPIC_API_KEY.")
        sys.exit(1)
    else:
        print("All assertions passed ✅")
        sys.exit(0)


if __name__ == "__main__":
    main()
