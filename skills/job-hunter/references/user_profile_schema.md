# User Profile Schema

File: `data/user_profile.json`

This file is the source of truth for who the user is and what they are
looking for. It is used in Behavior 3 (fit scoring and query building)
and Behavior 4 (onboarding output).

## JSON structure

```json
{
  "name": "string — full name",
  "location": {
    "city": "string — current city",
    "country": "string — current country (ISO 3166-1 alpha-2, e.g. BR)",
    "willing_to_relocate": "boolean"
  },
  "contact": {
    "email": "string | null",
    "linkedin": "string | null — profile URL"
  },
  "search_terms": [
    "string — broad keywords used as queries in job site searches (e.g. 'data', 'dados', 'analytics'). These are intentionally generic to maximize recall. The agent filters by fit scoring afterwards."
  ],
  "target_roles": [
    "string — specific job titles the user accepts, used only for fit scoring (not for querying). e.g. 'Head of Data', 'Gerente de Dados'"
  ],
  "seniority": "string | array — accepted seniority levels. Allowed values: junior | pleno | senior | lead | manager | senior manager | director | executive | vp | c-level. Can be a single string or an array when the user accepts multiple levels.",
  "target_industries": [
    "string — industry segments the user prefers, e.g. 'fintechs', 'SaaS B2B'"
  ],
  "excluded_industries": [
    "string — segments the user explicitly wants to avoid"
  ],
  "modality_preference": "string | array — accepted modalities. Allowed values: remote | hybrid | onsite | any. Can be a single string or an array when the user accepts multiple modalities.",
  "salary_expectation": {
    "currency": "string | null — ISO 4217, e.g. BRL",
    "min": "number | null — minimum acceptable gross monthly salary",
    "note": "string | null — any free-text note (e.g. 'equity preferred over base')"
  },
  "languages": [
    {
      "language": "string — e.g. Portuguese",
      "level": "string — one of: native | fluent | advanced | intermediate | basic"
    }
  ],
  "skills": {
    "hard": ["string — technical skills, tools, methodologies"],
    "soft": ["string — interpersonal and leadership skills"]
  },
  "experience_summary": "string — 3-5 sentence prose summary of the user's career arc, most recent role, and key achievements. Used verbatim as context for LLM fit scoring.",
  "exclusion_criteria": [
    "string — any hard disqualifiers beyond industry, e.g. 'no companies with fewer than 50 employees', 'no roles requiring travel > 25%'"
  ],
  "notifications": {
    "report_email": "string | null — email address that receives the daily HTML report. If null, defaults to contact.email. Set to false (boolean) to disable email entirely."
  },
  "last_updated": "string — ISO 8601 date, e.g. 2026-03-18"
}
```

## Validation rules

- `search_terms` must have at least one entry — these drive the actual site queries.
- `target_roles` must have at least one entry — used only for scoring, not querying.
- `seniority` must be one of the allowed values, or an array of allowed values.
- `modality_preference` must be one of the allowed values, or an array of allowed values.
- `experience_summary` must be non-empty — it is the most important field
  for LLM-based fit scoring.
- `salary_expectation` and `contact` fields may be null — never prompt
  the user again for these if they chose not to provide them.
- `notifications.report_email` defaults to `contact.email` when null.
  Set to `false` to disable email sending entirely.

## Example

```json
{
  "name": "Ana Souza",
  "location": {
    "city": "São Paulo",
    "country": "BR",
    "willing_to_relocate": false
  },
  "contact": {
    "email": null,
    "linkedin": "https://linkedin.com/in/anasouza"
  },
  "search_terms": ["produto", "product", "product management"],
  "target_roles": ["Head of Product", "VP of Product", "CPO", "Diretora de Produto"],
  "seniority": ["senior manager", "director", "executive"],
  "target_industries": ["fintechs", "SaaS B2B", "healthtech"],
  "excluded_industries": ["betting", "tobacco"],
  "modality_preference": ["remote", "hybrid"],
  "salary_expectation": {
    "currency": "BRL",
    "min": 35000,
    "note": null
  },
  "languages": [
    { "language": "Portuguese", "level": "native" },
    { "language": "English", "level": "fluent" }
  ],
  "skills": {
    "hard": ["product discovery", "OKRs", "data-driven roadmap", "SQL basics", "Figma"],
    "soft": ["stakeholder alignment", "cross-functional leadership", "executive communication"]
  },
  "experience_summary": "Ana tem 12 anos de experiência em produto digital, com foco em fintechs e SaaS B2B. Atualmente é Head of Product em uma scale-up de pagamentos, liderando um time de 8 PMs. Já liderou o lançamento de 3 produtos do zero, todos atingindo breakeven antes de 18 meses. Sua maior fortaleza é traduzir estratégia de negócio em roadmap executável.",
  "exclusion_criteria": [
    "empresas com menos de 30 funcionários",
    "cargos individuais sem gestão de time"
  ],
  "notifications": {
    "report_email": "ana.souza@gmail.com"
  },
  "last_updated": "2026-03-18"
}
```
