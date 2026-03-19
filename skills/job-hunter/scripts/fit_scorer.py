#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
fit_scorer.py — Score jobs against user_profile.json.

Two operating modes:

1. Agent-native (recommended for Cowork / Claude Code — no API key required):

   Step A — prepare the batch prompt:
     python fit_scorer.py --batch-prompt \\
       --jobs   data/raw_jobs.json \\
       --profile data/user_profile.json

   The agent reads stdout, evaluates ALL jobs at once, and writes a scores
   JSON file (see --apply-scores for the expected format).

   Step B — merge agent scores with job metadata:
     python fit_scorer.py --apply-scores /tmp/agent_scores.json \\
       --jobs   data/raw_jobs.json \\
       --output /tmp/scored.json

2. Standalone / headless (requires ANTHROPIC_API_KEY in environment):

     python fit_scorer.py \\
       --jobs   data/raw_jobs.json \\
       --profile data/user_profile.json \\
       --output /tmp/scored.json \\
       [--model claude-haiku-4-5]

   Calls the API once per job. Useful for cron / CI pipelines.

Output JSON schema is documented in references/fit_scoring_criteria.md.
"""

import argparse
import json
import sys
from pathlib import Path

DEFAULT_MODEL = "claude-haiku-4-5"

SCORE_LABELS = [
    (8.5, 10.0, "Strong fit"),
    (7.0,  8.4, "Moderate fit"),
    (5.0,  6.9, "Weak fit"),
    (0.0,  4.9, "Poor fit"),
]

# Scoring dimensions — shared by both modes
SCORING_DIMENSIONS = """\
Score each dimension from 0 to 10. Compute overall_score with the formula:
  overall_score = role_alignment*0.30 + seniority_match*0.20 + industry_fit*0.15
                + modality_match*0.15 + skills_overlap*0.10 + compensation_signal*0.10
Round to one decimal place.

| Dimension           | Weight | How to score |
|---------------------|--------|--------------|
| role_alignment      | 30%    | Do responsibilities and scope match the user's target roles and experience? Different function (Revenue, Cloud Infra, Sales) = 1-2. Adjacent = 3-4. Same broad function = 5-6. Direct match = 8-10. |
| seniority_match     | 20%    | Does required seniority align? Penalise both under- and over-levelling. |
| industry_fit        | 15%    | Is the company in a preferred industry? Instant 0 if in excluded_industries. |
| modality_match      | 15%    | Does work modality match any of modality_preference? |
| skills_overlap      | 10%    | Overlap between required hard skills and the user's declared skills. |
| compensation_signal | 10%    | If salary mentioned, does it meet minimum? If not mentioned, use 6 (neutral). |

Score caps by role_alignment — apply AFTER the formula:
- role_alignment 0-4 → cap overall_score at 4.0 (label: Poor fit)
- role_alignment 5-6 → cap overall_score at 6.5 (label: Weak fit at most)
- role_alignment 7+  → no cap

Labels (apply cap first, then map score):
- 8.5-10.0 → Strong fit  (requires role_alignment ≥ 8)
- 7.0-8.4  → Moderate fit (requires role_alignment ≥ 6)
- 5.0-6.9  → Weak fit
- 0.0-4.9  → Poor fit

Hard Disqualifiers — set overall_score to 0 and disqualified=true if ANY applies:
- Company is in the user's excluded_industries list.
- Role violates any item in exclusion_criteria.
- Job description is in a language the user does not speak.
- Salary is explicitly stated AND is below salary_expectation.min.\
"""


# ── Shared helpers ─────────────────────────────────────────────────────────────

def label_for_score(score: float, disqualified: bool) -> str:
    if disqualified:
        return "Disqualified"
    for lo, hi, lbl in SCORE_LABELS:
        if lo <= score <= hi:
            return lbl
    return "Poor fit"


def profile_to_summary(profile: dict) -> str:
    loc = profile.get("location", {})
    location_str = ", ".join(filter(None, [loc.get("city", ""), loc.get("country", "")]))

    seniority = profile.get("seniority", [])
    seniority_str = ", ".join(seniority) if isinstance(seniority, list) else str(seniority)

    modality = profile.get("modality_preference", [])
    modality_str = ", ".join(modality) if isinstance(modality, list) else str(modality)

    langs = [f"{l['language']} ({l['level']})" for l in profile.get("languages", [])]
    hard_skills = ", ".join(profile.get("skills", {}).get("hard", [])[:30])

    salary = profile.get("salary_expectation") or {}
    salary_line = ""
    if salary.get("min"):
        salary_line = f"Minimum salary: {salary['min']} {salary.get('currency', '')}".strip()

    excl_industries = ", ".join(profile.get("excluded_industries", [])) or "none"
    excl_criteria   = ", ".join(profile.get("exclusion_criteria", [])) or "none"

    lines = [
        f"Name: {profile.get('name', 'unknown')}",
        f"Location: {location_str}",
        f"Target roles: {', '.join(profile.get('target_roles', []))}",
        f"Seniority: {seniority_str}",
        f"Target industries: {', '.join(profile.get('target_industries', []))}",
        f"Excluded industries: {excl_industries}",
        f"Modality accepted: {modality_str}",
        f"Languages: {', '.join(langs)}",
        f"Hard skills: {hard_skills}",
        f"Exclusion criteria: {excl_criteria}",
    ]
    if salary_line:
        lines.append(salary_line)
    lines += ["", "Experience summary:", profile.get("experience_summary", "")]
    return "\n".join(lines)


def normalise_job(job: dict) -> dict:
    """Canonicalise field names across different source formats."""
    return {
        "job_title":   job.get("job_title")   or job.get("title")    or "",
        "company":     job.get("company")                             or "",
        "location":    job.get("location")                            or "",
        "job_url":     job.get("job_url")      or job.get("jobUrl")  or "",
        "description": job.get("description")                         or "",
        "date":        job.get("date")         or job.get("date_posted") or "N/A",
        "source":      job.get("source")       or job.get("site")    or "unknown",
        "snippet":     job.get("snippet")                             or "",
        "modality":    job.get("modality")                            or "",
        "search_term": job.get("search_term")                         or "",
    }


# ── Mode 1: Agent-native ───────────────────────────────────────────────────────

def build_batch_prompt(jobs: list, profile: dict) -> str:
    """
    Format all jobs and the user profile into a single batch scoring prompt.
    No API call — the calling agent evaluates and returns scores.
    """
    profile_summary = profile_to_summary(profile)
    n = len(jobs)

    job_blocks = []
    for i, job in enumerate(jobs):
        j = normalise_job(job)
        desc = (j["description"] or "(no description)")[:4000]
        block = (
            f"[{i}] {j['job_title']} @ {j['company']}\n"
            f"    URL: {j['job_url']}\n"
            f"    Location: {j['location']}\n"
            f"    Description:\n{desc}"
        )
        job_blocks.append(block)

    jobs_text = "\n\n---\n\n".join(job_blocks)

    output_example = json.dumps([
        {
            "index": 0,
            "job_url": "<url>",
            "overall_score": 0.0,
            "label": "Strong fit | Moderate fit | Weak fit | Poor fit | Disqualified",
            "disqualified": False,
            "disqualifier_reason": None,
            "dimensions": {
                "role_alignment": 0,
                "seniority_match": 0,
                "industry_fit": 0,
                "modality_match": 0,
                "skills_overlap": 0,
                "compensation_signal": 0,
            },
            "justification": "1-2 sentences: strongest positive signal AND biggest gap.",
        }
    ], ensure_ascii=False, indent=2)

    return (
        f"# Batch Job Fit Scoring — {n} jobs\n\n"
        f"## User Profile\n\n{profile_summary}\n\n"
        f"## Scoring Dimensions\n\n{SCORING_DIMENSIONS}\n\n"
        f"## Jobs to Score\n\n{jobs_text}\n\n"
        f"## Output Format\n\n"
        f"Return a JSON array with exactly {n} elements (one per job, in order).\n"
        f"Each element must follow this schema:\n\n"
        f"```json\n{output_example}\n```\n\n"
        f"Rules:\n"
        f"- index must match the job's [N] header above.\n"
        f"- justification: name the strongest positive AND the biggest gap.\n"
        f"- Return ONLY the JSON array — no markdown fences, no extra text.\n"
    )


def apply_agent_scores(jobs: list, scores: list) -> list:
    """
    Merge agent-provided scores with original job metadata to produce
    the canonical scored.json format consumed by deduplicator + report_generator.

    scores: list of dicts with keys index, overall_score, label, disqualified,
            disqualifier_reason, dimensions, justification (+ optionally job_url).
    """
    score_map = {int(s["index"]): s for s in scores}

    results = []
    for i, job in enumerate(jobs):
        j = normalise_job(job)
        sd = score_map.get(i)

        if sd is None or sd.get("overall_score") is None:
            results.append({
                "job_url":            j["job_url"],
                "job_title":          j["job_title"],
                "company":            j["company"],
                "location":           j["location"],
                "date":               j["date"],
                "site":               j["source"],
                "overall_score":      -1,
                "label":              "Scoring error",
                "disqualified":       False,
                "disqualifier_reason": f"No score provided for index {i}",
                "dimensions":         {},
                "justification":      "Scoring not completed.",
            })
            continue

        score = float(sd.get("overall_score", 0.0))
        disq  = bool(sd.get("disqualified", False))

        results.append({
            "job_url":            j["job_url"],
            "job_title":          j["job_title"],
            "company":            j["company"],
            "location":           j["location"],
            "date":               j["date"],
            "site":               j["source"],
            "overall_score":      score,
            "label":              label_for_score(score, disq),
            "disqualified":       disq,
            "disqualifier_reason": sd.get("disqualifier_reason"),
            "dimensions":         sd.get("dimensions", {}),
            "justification":      sd.get("justification", ""),
        })

    return results


# ── Mode 2: Standalone / headless API calling ──────────────────────────────────

_STANDALONE_PROMPT = """\
You are a job fit scorer. Read the job description below and score it against \
the user profile using the criteria provided.

## User Profile

{profile_summary}

## Job

Title: {title}
Company: {company}
Location: {location}
URL: {url}

Description:
{description}

## Scoring Dimensions

{dimensions}

## Response Format

Respond ONLY with a valid JSON object (no markdown fences, no extra text):

{{
  "job_url": "string",
  "job_title": "string",
  "company": "string",
  "overall_score": 0.0,
  "label": "Strong fit | Moderate fit | Weak fit | Poor fit | Disqualified",
  "disqualified": false,
  "disqualifier_reason": null,
  "dimensions": {{
    "role_alignment": 0,
    "seniority_match": 0,
    "industry_fit": 0,
    "modality_match": 0,
    "skills_overlap": 0,
    "compensation_signal": 0
  }},
  "justification": "1-2 sentences. Name the strongest positive signal AND the biggest gap."
}}
"""


def _score_one_api(client, job: dict, profile_summary: str, model: str) -> dict:
    """Score a single job via API (standalone mode)."""
    j = normalise_job(job)
    prompt = _STANDALONE_PROMPT.format(
        profile_summary=profile_summary,
        title=j["job_title"],
        company=j["company"],
        location=j["location"],
        url=j["job_url"],
        description=j["description"][:6000],
        dimensions=SCORING_DIMENSIONS,
    )
    message = client.messages.create(
        model=model,
        max_tokens=1024,
        messages=[{"role": "user", "content": prompt}],
    )
    raw = message.content[0].text.strip()
    if raw.startswith("```"):
        raw = "\n".join(raw.split("\n")[1:]).rsplit("```", 1)[0].strip()

    result = json.loads(raw)
    result["label"] = label_for_score(
        result.get("overall_score", 0.0),
        result.get("disqualified", False),
    )
    result.setdefault("job_url",   j["job_url"])
    result.setdefault("job_title", j["job_title"])
    result.setdefault("company",   j["company"])
    result["location"] = j["location"]
    result["date"]     = j["date"]
    result["site"]     = j["source"]
    return result


def score_batch(jobs: list, profile: dict, model: str = DEFAULT_MODEL) -> list:
    """
    Score all jobs via direct API calls (standalone mode).
    Requires ANTHROPIC_API_KEY environment variable.
    Called by eval_runner.py and process.py in headless mode.
    """
    try:
        import anthropic
    except ImportError:
        print("ERROR: anthropic package not installed. Run: pip install anthropic",
              file=sys.stderr)
        sys.exit(1)

    client = anthropic.Anthropic()
    profile_summary = profile_to_summary(profile)
    results = []
    total = len(jobs)

    for i, job in enumerate(jobs, 1):
        j = normalise_job(job)
        title   = j["job_title"] or "unknown"
        company = j["company"]   or "unknown"
        print(f"  Scoring [{i}/{total}]: {title} @ {company} ...", file=sys.stderr, end=" ")
        try:
            result = _score_one_api(client, job, profile_summary, model)
            print(f"-> {result.get('overall_score')} ({result.get('label')})",
                  file=sys.stderr)
            results.append(result)
        except Exception as exc:
            print(f"-> ERROR: {exc}", file=sys.stderr)
            results.append({
                "job_url":            j["job_url"],
                "job_title":          title,
                "company":            company,
                "location":           j["location"],
                "date":               j["date"],
                "site":               j["source"],
                "overall_score":      -1,
                "label":              "Scoring error",
                "disqualified":       False,
                "disqualifier_reason": str(exc),
                "dimensions":         {},
                "justification":      f"Scoring failed: {exc}",
            })

    return results


# ── CLI ───────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description=(
            "Score jobs against user_profile.json. "
            "Two modes: agent-native (--batch-prompt / --apply-scores) "
            "or standalone API (--jobs --profile [--model])."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    # Input source (required for all modes except --apply-scores-only)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--job",  metavar="FILE", help="Single job JSON file (standalone mode)")
    group.add_argument("--jobs", metavar="FILE", help="JSON array of jobs")

    parser.add_argument("--profile", metavar="FILE",
                        help="Path to user_profile.json")
    parser.add_argument("--output",  metavar="FILE",
                        help="Write scored output to FILE (default: stdout)")
    parser.add_argument("--model",   default=DEFAULT_MODEL, metavar="MODEL",
                        help=f"Model for standalone API mode (default: {DEFAULT_MODEL})")

    # Agent-native flags
    parser.add_argument("--batch-prompt", action="store_true",
                        help=(
                            "Agent-native: print a batch scoring prompt to stdout. "
                            "No API call. Requires --jobs and --profile."
                        ))
    parser.add_argument("--apply-scores", metavar="FILE",
                        help=(
                            "Agent-native: read agent scores from FILE and merge with "
                            "--jobs to produce scored.json. Requires --jobs and --output."
                        ))

    args = parser.parse_args()

    # ── --batch-prompt mode ────────────────────────────────────────────────────
    if args.batch_prompt:
        if not args.jobs:
            parser.error("--batch-prompt requires --jobs")
        if not args.profile:
            parser.error("--batch-prompt requires --profile")

        jobs    = json.loads(Path(args.jobs).read_text(encoding="utf-8"))
        profile = json.loads(Path(args.profile).read_text(encoding="utf-8"))
        if not isinstance(jobs, list):
            jobs = [jobs]

        prompt = build_batch_prompt(jobs, profile)

        if args.output:
            Path(args.output).write_text(prompt, encoding="utf-8")
            print(f"Batch prompt written to {args.output}", file=sys.stderr)
        else:
            print(prompt)
        sys.exit(0)

    # ── --apply-scores mode ────────────────────────────────────────────────────
    if args.apply_scores:
        if not args.jobs:
            parser.error("--apply-scores requires --jobs")
        if not args.output:
            parser.error("--apply-scores requires --output")

        jobs   = json.loads(Path(args.jobs).read_text(encoding="utf-8"))
        scores = json.loads(Path(args.apply_scores).read_text(encoding="utf-8"))
        if not isinstance(jobs,   list): jobs   = [jobs]
        if not isinstance(scores, list): scores = scores.get("scores", [])

        results = apply_agent_scores(jobs, scores)
        Path(args.output).write_text(
            json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        print(f"Merged {len(results)} scored job(s) → {args.output}", file=sys.stderr)
        sys.exit(0)

    # ── Standalone API mode ────────────────────────────────────────────────────
    if not args.profile:
        parser.error("Standalone mode requires --profile")
    if not args.jobs and not args.job:
        parser.error("Provide --jobs FILE or --job FILE")

    profile = json.loads(Path(args.profile).read_text(encoding="utf-8"))

    if args.job:
        jobs = [json.loads(Path(args.job).read_text(encoding="utf-8"))]
    else:
        data = json.loads(Path(args.jobs).read_text(encoding="utf-8"))
        jobs = data if isinstance(data, list) else [data]

    print(f"Scoring {len(jobs)} job(s) with model={args.model} ...", file=sys.stderr)
    results = score_batch(jobs, profile, model=args.model)

    output_json = json.dumps(results, ensure_ascii=False, indent=2)
    if args.output:
        Path(args.output).write_text(output_json, encoding="utf-8")
        print(f"\nWrote {len(results)} scored job(s) to {args.output}", file=sys.stderr)
    else:
        print(output_json)


if __name__ == "__main__":
    main()
