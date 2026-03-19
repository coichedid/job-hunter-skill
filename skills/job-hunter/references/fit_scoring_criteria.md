# Fit Scoring Criteria

Used in Behavior 3 — Daily Hunt, Step 5.

Fit scoring is **LLM-based, not keyword-based**. The agent reads the full
job description and reasons about fit against the user profile summary.
No exact match counting. No keyword lists. Judgment only.

## Pre-condition: description required

**Do NOT score a job if its `description_unavailable` flag is `true` or if the
`description` field contains fewer than 100 words.** A title alone is not enough
to score. Jobs without a full description are listed separately in the report's
"Descriptions unavailable" section. Never assign a label to them.

## Input

- Full job description text (extracted from the job detail page)
- `data/user_profile.json` (especially `experience_summary`, `target_roles`,
  `seniority`, `target_industries`, `exclusion_criteria`, `modality_preference`,
  `salary_expectation`)

Note: `search_terms` is NOT used in scoring — it is the query sent to the site.
Scoring uses `target_roles` and `experience_summary` to evaluate fit after retrieval.

## Scoring dimensions

Score each dimension from 0 to 10. Then compute a weighted overall score.

| Dimension | Weight | What to evaluate |
|-----------|--------|-----------------|
| **Role alignment** | 30% | Does the role title and set of responsibilities match what the user is looking for? Is the scope of the job consistent with their target roles? |
| **Seniority match** | 20% | Does the expected seniority align with the user's level? Penalize both under-leveling (user is overqualified) and over-leveling (user is underqualified) |
| **Industry fit** | 15% | Is the company in a preferred industry? Is it in an excluded industry (instant disqualifier)? |
| **Modality match** | 15% | Does the work modality (remote/hybrid/onsite) match any of the user's accepted modalities? |
| **Skills overlap** | 10% | How much of the required skill set overlaps with the user's declared skills? |
| **Compensation signal** | 10% | If salary is mentioned, does it meet the user's minimum expectation? If not mentioned, do not penalize. |

**Overall score** = Σ (dimension_score × weight), rounded to one decimal place.

## Hard disqualifiers

If ANY of the following are true, set overall score to **0** regardless of
other dimensions. Add a disqualifier flag in the output.

- The company is in the user's `excluded_industries` list.
- The role violates any item in the user's `exclusion_criteria`.
- The job description is in a language the user does not speak (per their
  `languages` list).
- The salary listed is below the user's `salary_expectation.min` (only when
  salary is explicitly stated).

## Score interpretation

| Score | Label | Meaning |
|-------|-------|---------|
| 8.5 – 10.0 | Strong fit | Actively pursue. Role, seniority, and modality all aligned. |
| 7.0 – 8.4 | Moderate fit | Worth reviewing. One dimension misaligned but core function matches. |
| 5.0 – 6.9 | Weak fit | Marginal. Function or seniority off. Review only if pipeline is thin. |
| 0.0 – 4.9 | Poor fit | Not recommended. Include only in report, never in summary. |
| 0.0 (disqualified) | Disqualified | Hard disqualifier triggered. |

## Score caps by role_alignment

These caps apply **after** the weighted formula, overriding the computed score
if the cap is lower:

| role_alignment score | Maximum overall_score allowed |
|----------------------|-------------------------------|
| 0 – 4 | 4.0 — role function is misaligned; other dimensions irrelevant |
| 5 – 6 | 6.5 — partial alignment; cannot reach "Strong fit" |
| 7+ | no cap — full formula applies |

**A job can never be "Strong fit" if role_alignment < 8.**
**A job can never be "Moderate fit" if role_alignment < 6.**

## Output format (per job)

```json
{
  "job_url": "string",
  "job_title": "string",
  "company": "string",
  "overall_score": 7.2,
  "label": "Moderate fit",
  "disqualified": false,
  "disqualifier_reason": null,
  "dimensions": {
    "role_alignment": 8,
    "seniority_match": 7,
    "industry_fit": 9,
    "modality_match": 5,
    "skills_overlap": 7,
    "compensation_signal": 6
  },
  "justification": "string — one to two sentences explaining the overall score. Must mention the strongest positive signal and the biggest gap."
}
```

## Scoring guidelines

**Role alignment — calibration table:**

| Situation | Score |
|-----------|-------|
| Different function entirely (e.g. Revenue, Cloud Infra, Sales for a Data profile) | 1 – 2 |
| Adjacent function (e.g. Product Analytics for a pure Data Engineering profile) | 3 – 4 |
| Same broad function but different domain or scope | 5 – 6 |
| Same function, some title/scope divergence | 7 |
| Direct match on title, responsibilities, and decision scope | 8 – 10 |

Role alignment is the **anchor dimension**. When in doubt, score it low — a
generous role_alignment inflates the overall score for unsuitable jobs.

**Seniority — how to read signals:**
- Years of experience required
- Explicit level in the title (Head, VP, Director, Manager, etc.)
- Whether the role reports to C-suite or to a mid-level manager
- Budget or team ownership described in the JD

**Skills overlap — how to reason:**
- Read the "requirements" and "nice-to-have" sections
- Compare to the user's `skills.hard` list
- Weight mandatory requirements more heavily than nice-to-haves
- A 60%+ overlap on mandatory skills = score 7+

**When salary is not mentioned:**
- Set `compensation_signal` to 6 (neutral, not penalized)
- Note "salary not disclosed" in justification only if it's relevant

**Justification discipline:**
- Always name the biggest strength ("the Director-level scope aligns well...")
- Always name the main gap ("...but the on-site requirement conflicts with
  the user's hybrid preference")
- If role_alignment was the binding cap, say so explicitly: "role function
  (Cloud Infrastructure) does not match the user's Data/Analytics profile"
- Do not repeat raw numbers — interpret them
