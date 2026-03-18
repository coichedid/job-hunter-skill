#!/usr/bin/env python3
"""
report_generator.py — Generate the daily Markdown job hunt report.

Reads scored (and optionally deduped) job objects and produces a Markdown file
following references/report_template.md.

Usage:
  python report_generator.py \\
    --jobs scored.json \\
    --profile data/user_profile.json \\
    [--date YYYY-MM-DD] \\
    [--output data/history/YYYY-MM-DD.md] \\
    [--search-terms "data,dados,analytics"] \\
    [--sites-searched 1] \\
    [--total-found 31]

If --output is omitted the report is written to stdout.
If --date is omitted today's date is used (local time).
"""

import argparse
import json
import sys
from datetime import date, datetime
from pathlib import Path


# ── Score thresholds ─────────────────────────────────────────────────────────

STRONG_MIN   = 8.0
MODERATE_MIN = 6.0
WEAK_MIN     = 4.0

MAX_STRONG   = 10
MAX_MODERATE = 15


# ── Helpers ───────────────────────────────────────────────────────────────────

def _score(job: dict) -> float:
    s = job.get("overall_score", -1)
    return float(s) if s is not None else -1.0


def _sort_by_score(jobs: list) -> list:
    return sorted(jobs, key=_score, reverse=True)


def _job_url(job: dict) -> str:
    return job.get("job_url") or job.get("jobUrl") or "#"


def _title(job: dict) -> str:
    return job.get("job_title") or job.get("title") or "Untitled"


def _site(job: dict) -> str:
    return job.get("site") or "LinkedIn"


def _location(job: dict) -> str:
    return job.get("location") or "N/A"


def _date_posted(job: dict) -> str:
    return job.get("date") or job.get("date_posted") or "N/A"


def _justification(job: dict) -> str:
    return job.get("justification") or ""


def _disqualifier(job: dict) -> str:
    return job.get("disqualifier_reason") or "see justification"


# ── Section builders ──────────────────────────────────────────────────────────

def _detail_block(job: dict) -> str:
    lines = [
        f"### {_title(job)} — {job.get('company', '?')}",
        f"- **Score:** {_score(job):.1f} / 10",
        f"- **Site:** {_site(job)}",
        f"- **Location / Modality:** {_location(job)}",
        f"- **Posted:** {_date_posted(job)}",
        f"- **URL:** {_job_url(job)}",
        f"- **Why it fits:** {_justification(job)}",
        "",
        "---",
        "",
    ]
    return "\n".join(lines)


def _build_strong(jobs: list) -> str:
    if not jobs:
        return "*Nenhuma vaga com forte aderência neste ciclo.*\n\n---\n"

    displayed = jobs[:MAX_STRONG]
    overflow  = jobs[MAX_STRONG:]

    blocks = "".join(_detail_block(j) for j in displayed)

    if overflow:
        titles = ", ".join(
            f"{_title(j)} ({_score(j):.1f})" for j in overflow
        )
        blocks += f"*E mais {len(overflow)}: {titles}*\n\n---\n"

    return blocks


def _build_moderate(jobs: list) -> str:
    if not jobs:
        return "*Nenhuma vaga com aderência moderada neste ciclo.*\n\n---\n"

    displayed = jobs[:MAX_MODERATE]
    overflow  = jobs[MAX_MODERATE:]

    blocks = "".join(_detail_block(j) for j in displayed)

    if overflow:
        titles = ", ".join(
            f"{_title(j)} ({_score(j):.1f})" for j in overflow
        )
        blocks += f"*E mais {len(overflow)}: {titles}*\n\n---\n"

    return blocks


def _build_weak_table(jobs: list) -> str:
    if not jobs:
        return "*Nenhuma.*\n\n---\n"
    rows = ["| Title | Company | Score | Site | URL |",
            "|-------|---------|-------|------|-----|"]
    for j in _sort_by_score(jobs):
        rows.append(
            f"| {_title(j)} | {j.get('company','?')} "
            f"| {_score(j):.1f} | {_site(j)} | {_job_url(j)} |"
        )
    return "\n".join(rows) + "\n\n---\n"


def _build_disq_table(jobs: list) -> str:
    if not jobs:
        return "*Nenhuma.*\n\n---\n"
    rows = ["| Title | Company | Site | Reason |",
            "|-------|---------|------|--------|"]
    for j in jobs:
        rows.append(
            f"| {_title(j)} | {j.get('company','?')} "
            f"| {_site(j)} | {_disqualifier(j)} |"
        )
    return "\n".join(rows) + "\n\n---\n"


# ── Main report builder ───────────────────────────────────────────────────────

def build_report(
    jobs: list,
    profile: dict,
    run_date: str,
    search_terms: list,
    sites_searched: int,
    total_found: int,
    execution_notes: list,
) -> str:
    now_str = datetime.now().strftime("%H:%M")

    after_dedup = len(jobs)
    terms_str = ", ".join(search_terms) if search_terms else "N/A"

    # Partition jobs by category
    strong   = []
    moderate = []
    weak     = []
    disq     = []
    errors   = []

    for j in jobs:
        s = _score(j)
        if j.get("disqualified"):
            disq.append(j)
        elif s < 0:
            errors.append(j)   # scoring errors — omit from main sections
        elif s >= STRONG_MIN:
            strong.append(j)
        elif s >= MODERATE_MIN:
            moderate.append(j)
        elif s >= WEAK_MIN:
            weak.append(j)
        else:
            disq.append(j)     # poor fit treated same as disqualified in table

    strong   = _sort_by_score(strong)
    moderate = _sort_by_score(moderate)
    weak     = _sort_by_score(weak)

    if errors:
        execution_notes.append(
            f"{len(errors)} job(s) failed scoring and were omitted from results."
        )

    notes_str = "\n".join(f"- {n}" for n in execution_notes) if execution_notes else "- None"

    report = f"""# Job Hunt Report — {run_date}

Run at: {now_str} | Sites searched: {sites_searched} | Total jobs found: {total_found} | After dedup: {after_dedup}
Search terms used: {terms_str}

---

## Strong fits (score ≥ 8.0)

{_build_strong(strong)}
## Moderate fits (score 6.0 – 7.9)

{_build_moderate(moderate)}
## Weak fits (score 4.0 – 5.9)

{_build_weak_table(weak)}
## Disqualified

{_build_disq_table(disq)}
## Execution notes

{notes_str}
"""
    return report.rstrip() + "\n"


def _console_summary(strong, moderate, weak, disq, run_date):
    """Print the compact chat summary defined in report_template.md."""
    n_strong   = len(strong)
    n_moderate = len(moderate)
    n_weak_disq = len(weak) + len(disq)

    all_top = _sort_by_score(strong + moderate)[:3]
    top_lines = "\n".join(
        f"{i}. {_title(j)} — {j.get('company','?')} "
        f"({_score(j):.1f}/10) → {_job_url(j)}"
        for i, j in enumerate(all_top, 1)
    )

    strong_icon = "✦" if n_strong else "◆"
    print(f"""
Busca concluída — {run_date}

{strong_icon} {n_strong} vagas com forte aderência
◆ {n_moderate} vagas com aderência moderada
· {n_weak_disq} vagas fracas / desqualificadas

Top 3 destaques:
{top_lines}

Relatório completo salvo em data/history/{run_date}.md
""".strip())

    if n_strong == 0:
        print(
            "\nNenhuma vaga atingiu forte aderência (≥ 8.0). "
            "Considere ampliar os search_terms ou revisar os filtros de senioridade.",
            file=sys.stderr,
        )


# ── CLI ───────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="Generate daily Markdown job hunt report.")
    parser.add_argument("--jobs",    required=True, metavar="FILE",
                        help="JSON file with scored job objects")
    parser.add_argument("--profile", required=True, metavar="FILE",
                        help="Path to user_profile.json")
    parser.add_argument("--date",    default=date.today().isoformat(),
                        help="Report date YYYY-MM-DD (default: today)")
    parser.add_argument("--output",  metavar="FILE",
                        help="Write report to FILE (default: stdout)")
    parser.add_argument("--search-terms", default="",
                        help="Comma-separated search terms used this run")
    parser.add_argument("--sites-searched", type=int, default=1,
                        help="Number of sites searched (default: 1)")
    parser.add_argument("--total-found", type=int, default=0,
                        help="Total job cards found before dedup")
    parser.add_argument("--notes", action="append", default=[],
                        help="Execution note (can repeat for multiple notes)")
    args = parser.parse_args()

    with open(args.jobs,    encoding="utf-8") as f:
        data = json.load(f)
    jobs = data if isinstance(data, list) else [data]

    with open(args.profile, encoding="utf-8") as f:
        profile = json.load(f)

    search_terms = [t.strip() for t in args.search_terms.split(",") if t.strip()]
    total_found  = args.total_found or len(jobs)

    report = build_report(
        jobs=jobs,
        profile=profile,
        run_date=args.date,
        search_terms=search_terms,
        sites_searched=args.sites_searched,
        total_found=total_found,
        execution_notes=list(args.notes),
    )

    if args.output:
        out_path = Path(args.output)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(report, encoding="utf-8")
        print(f"Report written to {args.output}", file=sys.stderr)
    else:
        print(report)

    # Always print chat summary to stderr so it shows in the agent session
    # Recompute partition for summary (mirrors build_report logic)
    strong = [j for j in jobs if not j.get("disqualified") and _score(j) >= STRONG_MIN]
    moderate = [j for j in jobs if not j.get("disqualified") and MODERATE_MIN <= _score(j) < STRONG_MIN]
    weak = [j for j in jobs if not j.get("disqualified") and WEAK_MIN <= _score(j) < MODERATE_MIN]
    disq = [j for j in jobs if j.get("disqualified") or (0 <= _score(j) < WEAK_MIN)]
    _console_summary(strong, moderate, weak, disq, args.date)


if __name__ == "__main__":
    main()
