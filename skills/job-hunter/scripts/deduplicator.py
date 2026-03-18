#!/usr/bin/env python3
"""
deduplicator.py — Remove duplicate jobs from a list.

Two jobs are considered duplicates when their normalised (title, company) pair
matches.  When duplicates exist the entry with the most complete information is
kept, using this priority:

  1. Already-scored entry (has overall_score) beats unscored
  2. Longer description beats shorter
  3. Earlier index in the list wins as tie-breaker

Works on both raw (unscored) and scored job lists so it can be used before or
after fit_scorer.py.

Usage:
  python deduplicator.py --jobs jobs.json
  python deduplicator.py --jobs jobs.json --output deduped.json
  python deduplicator.py --jobs jobs.json --output deduped.json --verbose
"""

import argparse
import json
import re
import sys
from pathlib import Path


def _normalise(text: str) -> str:
    """Lowercase, strip accents-insensitive punctuation, collapse whitespace."""
    text = text.lower().strip()
    # remove common noise: "vaga verificada", "with verification", parenthetical suffixes
    text = re.sub(r'\(vaga verificada\)', '', text)
    text = re.sub(r'with verification', '', text)
    text = re.sub(r'\s+', ' ', text).strip()
    return text


def _dedup_key(job: dict) -> tuple:
    title_raw = job.get("job_title") or job.get("title") or ""
    # Some LinkedIn titles are duplicated in the string: "Title Title" → "Title"
    # Detect and collapse
    half = len(title_raw) // 2
    if title_raw[:half].strip() == title_raw[half:].strip():
        title_raw = title_raw[:half].strip()
    return (
        _normalise(title_raw),
        _normalise(job.get("company") or ""),
    )


def _completeness(job: dict) -> int:
    """Higher is better: scored > longer description."""
    score_bonus = 1000 if "overall_score" in job and job["overall_score"] >= 0 else 0
    desc_len = len(job.get("description") or "")
    return score_bonus + desc_len


def deduplicate(jobs: list, verbose: bool = False) -> tuple[list, list]:
    """
    Returns (deduped_jobs, removed_jobs).
    removed_jobs contains tuples of (kept_job, dropped_job) for logging.
    """
    seen: dict[tuple, dict] = {}
    removed = []

    for job in jobs:
        key = _dedup_key(job)
        if key not in seen:
            seen[key] = job
        else:
            existing = seen[key]
            if _completeness(job) > _completeness(existing):
                removed.append((job, existing))   # new wins, old dropped
                seen[key] = job
            else:
                removed.append((existing, job))   # existing wins, new dropped

    deduped = list(seen.values())

    if verbose:
        print(f"Deduplication: {len(jobs)} → {len(deduped)} "
              f"({len(removed)} duplicate(s) removed)", file=sys.stderr)
        for kept, dropped in removed:
            t1 = kept.get("job_title") or kept.get("title") or "?"
            c1 = kept.get("company") or "?"
            t2 = dropped.get("job_title") or dropped.get("title") or "?"
            print(f"  kept: {t1} @ {c1}  |  dropped: {t2} @ {c1}", file=sys.stderr)

    return deduped, removed


def main():
    parser = argparse.ArgumentParser(description="Deduplicate a list of job objects.")
    parser.add_argument("--jobs", required=True, metavar="FILE",
                        help="JSON file containing a list of jobs")
    parser.add_argument("--output", metavar="FILE",
                        help="Write deduplicated list to FILE instead of stdout")
    parser.add_argument("--verbose", action="store_true",
                        help="Print deduplication details to stderr")
    args = parser.parse_args()

    with open(args.jobs, encoding="utf-8") as f:
        data = json.load(f)
    jobs = data if isinstance(data, list) else [data]

    deduped, _ = deduplicate(jobs, verbose=args.verbose)

    output_json = json.dumps(deduped, ensure_ascii=False, indent=2)
    if args.output:
        Path(args.output).write_text(output_json, encoding="utf-8")
        if args.verbose:
            print(f"Wrote {len(deduped)} job(s) to {args.output}", file=sys.stderr)
    else:
        print(output_json)


if __name__ == "__main__":
    main()
