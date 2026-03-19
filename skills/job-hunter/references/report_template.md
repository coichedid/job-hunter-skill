# Daily Report Template

File: `data/history/<YYYY-MM-DD>.md`

Generated at the end of Behavior 3 — Daily Hunt.
One file per day. If the hunt runs more than once in a day, append to the
existing file with a new timestamp header.

---

## Template

```markdown
# Job Hunt Report — <YYYY-MM-DD>

Run at: <HH:MM> | Sites searched: <N> | Total jobs found: <N> | After dedup: <N>
Search terms used: <term1>, <term2>, ...

---

## Strong fits (score ≥ 8.5)

### <Job Title> — <Company>
- **Score:** <X.X> / 10
- **Site:** <site name>
- **Location / Modality:** <city or Remote / Hybrid>
- **Posted:** <date or "N/A">
- **URL:** <job URL>
- **Why it fits:** <justification from fit scoring — 1-2 sentences>

---

## Moderate fits (score 7.0 – 8.4)

### <Job Title> — <Company>
- **Score:** <X.X> / 10
- **Site:** <site name>
- **Location / Modality:** <city or Remote / Hybrid>
- **Posted:** <date or "N/A">
- **URL:** <job URL>
- **Why it fits:** <justification>

---

## Weak fits (score 5.0 – 6.9)

List only — no detail block.

| Title | Company | Score | Site | URL |
|-------|---------|-------|------|-----|
| <title> | <company> | <score> | <site> | <url> |

---

## Disqualified

List only — reason included.

| Title | Company | Site | Reason |
|-------|---------|------|--------|
| <title> | <company> | <site> | <disqualifier_reason> |

---

## Descriptions unavailable

Jobs whose full description could not be collected (login wall, page error, or
content under 100 words). Not scored.

| Title | Company | Site | Reason |
|-------|---------|------|--------|
| <title> | <company> | <site> | <reason: login_wall | page_error | snippet_only> |

---

## Execution notes

- <Any site that failed, returned zero results, or was skipped>
- <Any CAPTCHAs or login walls encountered>
- <Sites flagged as potentially degraded>
```

---

## Formatting rules

- Sort entries within each section by score descending.
- Include at most 10 entries in the "Strong fits" section. If more were found,
  note "and N more — see full list below" and append them unstyled.
- Include at most 15 entries in the "Moderate fits" section.
- Always include the "Execution notes" section even if empty (write "None").
- Dates in the report header use ISO 8601 (YYYY-MM-DD). Times are local time.
- Job URLs must be the direct link to the job posting, not the search results page.
- Do not include company logos, images, or any binary content.

## Summary message to the user

After writing the report, present this compact summary in the chat:

```
Busca concluída — <YYYY-MM-DD>

✦ <N> vagas com forte aderência
◆ <N> vagas com aderência moderada
· <N> vagas fracas / desqualificadas

Top 3 destaques:
1. <Job Title> — <Company> (<score>/10) → <URL>
2. <Job Title> — <Company> (<score>/10) → <URL>
3. <Job Title> — <Company> (<score>/10) → <URL>

Relatório completo salvo em data/history/<YYYY-MM-DD>.md
```

If zero strong fits were found, say so clearly and suggest checking if the
search terms or filters are too restrictive.
