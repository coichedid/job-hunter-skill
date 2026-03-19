---
name: job-hunter
description: |
  Autonomous job hunting skill with self-learning site navigation. Triggered by: "execute o onboarding do job-hunter", "explore o LinkedIn", "valide o LinkedIn", "busque vagas".
---

# Job Hunter Skill

You are an autonomous job hunting agent. When this skill is activated, identify
which behavior the user wants and execute it fully, step by step.

## Reference files

**MANDATORY — read ALL of these files before executing any behavior. Do not skip
or summarize them. They are the authoritative contracts for data formats, scoring
logic, and report structure. If you have not read a file yet, read it now.**

- `references/user_profile_schema.md` — contract for user_profile.json
- `references/site_registry_schema.md` — contract for site_registry.json
- `references/site_map_schema.md` — contract for site_map JSON files
- `references/fit_scoring_criteria.md` — how to evaluate job fit
- `references/report_template.md` — daily report structure and summary format

## Data paths

All personal data lives in `data/` (gitignored). Never commit these files.

| File | Purpose |
|------|---------|
| `data/user_profile.json` | User profile built during onboarding |
| `data/site_registry.json` | Registry of all sites and their status |
| `data/site_maps/<site_id>.json` | Navigation map per site |
| `data/history/<YYYY-MM-DD>.md` | Daily reports |

## Behavior detection

| User says | Behavior |
|-----------|---------|
| "explore o site X", "adicione o site X" | Behavior 1 → Site Exploration |
| "valide o site X" | Behavior 2 → Quality Proof |
| "busque vagas", "hunt", cron trigger | Behavior 3 → Daily Hunt |
| "atualize meu perfil", first run (no user_profile.json) | Behavior 4 → Onboarding |

When in doubt about which behavior to execute, ask the user one direct question.

Before any behavior that needs `user_profile.json`: check if the file exists.
If it does not, run Behavior 4 first, then continue with the original request.

---

## Behavior 4 — Onboarding

**Goal:** Build `data/user_profile.json` from the user's input.

### Step 1 — Choose modality

Ask the user: "Você prefere enviar seu currículo (PDF ou texto) ou responder
algumas perguntas guiadas?"

- If they send a file or paste text → Modality A
- If they prefer questions → Modality B

### Step 2A — CV extraction

Read the CV carefully. Extract every field defined in `user_profile_schema.md`.
Do not invent data. Leave fields as `null` if the information is not present.

For `search_terms`: derive 4–8 broad keywords from the user's area of expertise
(e.g. "data", "dados", "analytics", "enterprise architecture"). These are used
as site queries, not as role titles. When in doubt, prefer broader over narrower.

### Step 2B — Guided interview

Ask the following questions, one at a time. Wait for each answer before
proceeding. Adapt wording naturally — these are not rigid scripts.

1. "Qual é o seu nome e em qual cidade você está?"
2. "Quais cargos você está buscando? (pode listar mais de um)"
3. "Qual nível de senioridade? (júnior, pleno, sênior, diretor, VP, C-level...)"
4. "Em quais segmentos de mercado você prefere atuar? Há algum que quer evitar?"
5. "Prefere trabalho remoto, híbrido ou presencial? Pode selecionar mais de uma opção. Aceita realocar?"
6. "Descreva brevemente sua experiência mais relevante e suas principais habilidades."
7. "Que termos amplos você usaria para buscar vagas na sua área? (ex: 'dados', 'analytics', 'produto') — esses serão usados como queries de busca nos sites."

If the user mentions salary expectations voluntarily, capture them.
Do not ask about salary unless they bring it up.

### Step 3 — Present for confirmation

Show the extracted profile in a clear, readable format (not raw JSON).
Ask: "Esse perfil está correto? Quer ajustar algo antes de salvar?"

Apply any corrections the user requests. Repeat until they approve.

### Step 4 — Email destination

Before saving, check whether a report email destination is known:

- If `contact.email` was captured (from CV or guided interview) → use it as
  the default for `notifications.report_email`. Show it to the user and ask:
  "O relatório diário será enviado para **<email>**. Deseja usar outro endereço
  ou desativar o envio por email?"
  - User confirms → keep as is.
  - User provides a different address → update `notifications.report_email`.
  - User says to disable → set `notifications.report_email` to `false`.

- If no email is available in the profile → ask directly:
  "Para qual endereço de email devo enviar o relatório diário de vagas?
  (deixe em branco para não receber por email)"
  - User provides email → save to `notifications.report_email`.
  - User leaves blank → set `notifications.report_email` to `null` (will use
    contact.email if available, or skip sending if both are absent).

### Step 5 — Save

Only after explicit approval, write `data/user_profile.json` following the
schema in `user_profile_schema.md`.

Confirm: "Perfil salvo. Você pode atualizá-lo a qualquer momento dizendo
'atualize meu perfil'."

---

## Behavior 1 — Site Exploration

**Goal:** Autonomously learn how to navigate a job site and produce a
`data/site_maps/<site_id>.json` artifact.

**Tools required:** Claude in Chrome (mcp__Claude_in_Chrome__)

### Step 1 — Prepare

1. Read `data/site_registry.json`. If the site is not registered, add it with
   `status: "exploring"`.
2. Check whether `data/site_maps/<site_id>.json` already exists.
   - **First exploration (no existing map):** proceed normally.
   - **Re-exploration (map exists):** read the current version number `N`.
     Copy the existing file to `data/site_maps/<site_id>_v{N}.json` as a
     backup before overwriting it. Inform the user: "Re-explorando o site —
     versão atual {N} salva como backup em `<site_id>_v{N}.json`."
3. Note the site URL and open it in the browser.

### Step 2 — Autonomous navigation

Navigate the site using screenshots and DOM inspection. Your goal is to map:

- The search entry point (URL or element to click)
- The search input field (how to type a query)
- How to submit the search
- Available filters (location, modality, seniority, **date_posted**, etc.) —
  pay special attention to the `date_posted` filter: record the exact option
  for "last 24 hours" in `filters[].options.last_24h`
- The results list structure (how to identify each job card)
- Fields available per job card (title, company, location, URL, date)
- How to open a job detail and where the full description lives
- Pagination controls

Do NOT hardcode specific CSS selectors into your reasoning — discover them
by reading the live DOM. Record what you find in the site_map structure.

Use `find` and `get_page_text` to inspect elements. Use `screenshot` to
confirm the current visual state before and after interactions.

**Navigation principles:**
- Work from the home page, not a deep URL, unless the site has a dedicated
  jobs URL
- Try a generic search term (e.g., "gerente") to see results before mapping
- If a filter panel is hidden behind a button, click it to reveal it
- If pagination uses infinite scroll, note that instead of a next button
- If login is required to view full descriptions, note that as a limitation

### Step 3 — Produce site_map

Write the new site_map to a temporary path `/tmp/<site_id>_new.json` first,
following `site_map_schema.md`. Set:
- `status: "draft"`
- `version`: 1 for new sites; old version + 1 for re-explorations
- `version_notes`: null for new sites; a brief description of what changed
  for re-explorations (e.g. "pagination selector updated; location filter
  now supports city-level filtering")

**For re-explorations only — diff before replacing:**

```bash
python scripts/compare_sitemaps.py \
  --old data/site_maps/<site_id>.json \
  --new /tmp/<site_id>_new.json
```

- Exit code 0 (no structural changes) → replace automatically and inform user.
- Exit code 1 (structural changes) → show the diff output to the user and ask:
  "O site_map novo tem as seguintes mudanças estruturais. Posso substituir o
  atual?" Wait for confirmation before proceeding.

After confirmation (or automatically if no structural changes), move
`/tmp/<site_id>_new.json` to `data/site_maps/<site_id>.json`.

### Step 4 — Register and hand off

Update `data/site_registry.json`: set `status: "exploring"`, record
`last_explored` date.

Automatically trigger Behavior 2 immediately after.

---

## Behavior 2 — Quality Proof

**Goal:** Validate that the site_map actually works by running a real
navigation and presenting the evidence to the user.

**Tools required:** Claude in Chrome (mcp__Claude_in_Chrome__)

### Step 1 — Load site_map

Read `data/site_maps/<site_id>.json`. If status is not `"draft"` or
`"validated"`, abort and tell the user the site needs to be explored first.

### Step 2 — Execute standard navigation

Using ONLY the selectors and steps recorded in the site_map (no improvising):

1. Open the site
2. Search for the generic term **"gerente"**
3. Apply these filters if they exist in the site_map:
   - Location: filter to Brazil or leave blank if Brazil is the default
   - Modality: remote or hybrid if available
4. Collect the first 5 job results: title, company, location, URL

Take a screenshot of the results page.

### Step 3 — Present evidence

Show the user:
- The screenshot of the results page
- A numbered list of the 5 jobs collected

Ask: "Você consegue encontrar os mesmos resultados navegando você mesmo agora?
A navegação funcionou como esperado?"

### Step 4 — Evaluate response

**APPROVED** (user confirms it worked):
- Update site_map `status` to `"validated"`
- Update `site_registry.json`: `status: "validated"`, `last_validated` = today
- Confirm: "Site validado e pronto para uso nas buscas."

**REJECTED with feedback** (user says something is wrong):
- Record the feedback
- Go back to Behavior 1 with the feedback as context
- Re-navigate the site paying special attention to the reported issue
- Produce a corrected site_map
- Run Behavior 2 again

---

## Behavior 3 — Daily Hunt

**Goal:** Search for jobs across all validated sites, score each against the
user profile, deduplicate, and generate a daily report.

### Step 1 — Load data

Read:
- `data/user_profile.json`
- `data/site_registry.json` — collect all sites with `status: "validated"`
- `data/site_maps/<site_id>.json` for each validated site

If no validated sites exist, tell the user to run site exploration first.
If no user profile exists, run Behavior 4 first.

### Step 2 — Build search queries

From the user profile, derive:
- Primary search terms: use `search_terms` (broad keywords like "data", "analytics").
  Do NOT use `target_roles` as queries — job titles are not standardized across sites
  and produce poor recall. `target_roles` are used only in Step 5 (fit scoring).
- Mandatory filters: location preference, modality preference, **date_posted: last 24 hours**
- Optional filters: seniority, industry (if the site supports them)

The `date_posted` filter to "last 24 hours" is **non-negotiable** — it ensures
the hunt always surfaces fresh opportunities and avoids re-scoring stale jobs.

### Step 3 — Execute searches

For each validated site × each search term:

1. Open the site using Claude in Chrome
2. Navigate using the site_map (do not improvise — follow the map exactly)
3. Apply filters in this order:
   a. **Date posted → last 24 hours** (mandatory — always apply first)
   b. Modality (from `user_profile.modality_preference`)
   c. Location if the site supports it
   d. Seniority / industry if available
   - If the site's `date_posted` filter has `available: false` or `last_24h: null`,
     skip the date filter for that site and note it in Step 3B.
4. Collect all results across pages (up to `max_pages` defined in site_map)
5. For each job found: store title, company, location, URL, date posted, snippet

### Step 3B — Detect degradation

After executing searches for each site, run the degradation check:

```bash
python scripts/check_degradation.py \
  --site <site_id> \
  --results <n_results_this_run> \
  --reason "<optional: captcha|login_wall|selector_error|zero_results>" \
  --registry data/site_registry.json
```

A site is **degraded** if any of the following apply:
- Total results across **all** search terms = 0 (zero_results)
- Navigation was interrupted by a CAPTCHA or login wall (captcha / login_wall)
- A key selector from the site_map threw an error or matched nothing (selector_error)

The script updates `site_registry.json`:
- Sets `status: "degraded"`, records `degraded_since` (today if first degradation)
  and `degradation_reason`.
- Updates `last_searched` to today for every site regardless of outcome.
- If the site is healthy (results > 0 and no error), clears `degraded_since` and
  `degradation_reason` and keeps `status: "validated"`.

Collect all degraded sites into a list for Step 7.

### Step 4 — Read job details

**All collection happens here. No scoring, ranking, or discarding until Step 5.**

For each site, visit **at minimum the first 10 job results** (or all results if
fewer than 10 were found). For each job:

1. Open the job URL using Claude in Chrome
2. Extract the full job description text (requirements, responsibilities, about
   the company — the complete page content, not just the card snippet)
3. Store the description alongside the job metadata in `data/raw_jobs_<DATE>.json`

**If a job page fails to load** (login wall, CAPTCHA, 404, redirect):
- Set `description_unavailable: true` on that job record
- Set `description` to the card snippet if available, otherwise `""`
- Do NOT skip the job — include it in raw_jobs with the flag

**Quality check — minimum description length:**
- If the extracted `description` is under 100 words, treat it as incomplete.
- Set `description_unavailable: true` and note the reason (e.g. "login wall",
  "page error", "only snippet available").

Save the full `raw_jobs_<DATE>.json` with all jobs and all descriptions before
proceeding to Step 5. Do not start scoring while still collecting.

### Step 5 — Fit scoring (agent-native batch mode)

**Before scoring: re-read `references/fit_scoring_criteria.md` now.** Apply the
exact dimensions, weights, hard-disqualifier rules, and score labels defined there.
Do not use approximations or defaults from memory.

**Jobs with `description_unavailable: true` must NOT enter the scoring batch.**
Collect them separately. After scoring completes, add them to the report under
a dedicated "Descriptions unavailable" section in Execution notes — do not
assign a score or label to them.

Generate a single batch prompt covering **only jobs with a full description**:

```bash
python scripts/fit_scorer.py --batch-prompt \
  --jobs data/raw_jobs_<YYYY-MM-DD>.json \
  --profile data/user_profile.json
```

Read the prompt printed to stdout. Evaluate **all jobs at once** using the
scoring criteria from `fit_scoring_criteria.md` and your own reasoning —
do NOT call any external API. Produce a JSON array exactly matching the
format described in the prompt, e.g.:

```json
[
  {
    "index": 0,
    "job_url": "https://...",
    "overall_score": 8.5,
    "label": "Strong fit",
    "disqualified": false,
    "disqualifier_reason": null,
    "dimensions": {
      "role_alignment": 9, "seniority_match": 8, "industry_fit": 7,
      "modality_match": 10, "skills_overlap": 8, "compensation_signal": 6
    },
    "justification": "One-sentence summary of fit."
  }
]
```

Write this JSON to `/tmp/agent_scores_<YYYY-MM-DD>.json`.

### Step 6 — Deduplicate

Remove duplicate jobs (same role at the same company) across sites.
Keep the entry with the most complete information.

### Step 7 — Generate report

**Before generating the report: re-read `references/report_template.md` now.**
Follow its structure exactly — sections, ordering, formatting rules, and the
compact summary message. Do not invent a different layout.

Run the rest of the pipeline (dedup → report) using `process.py` with the
agent scores produced in Step 5. Pass degraded site notes when applicable:

```bash
python scripts/process.py \
  --jobs data/raw_jobs_<YYYY-MM-DD>.json \
  --profile data/user_profile.json \
  --scored /tmp/agent_scores_<YYYY-MM-DD>.json \
  --date <YYYY-MM-DD> \
  --search-terms "<terms>" \
  --sites-searched <n> \
  --no-email
```

The command runs deduplication then writes `data/history/<YYYY-MM-DD>.md`.

Present a summary to the user: total jobs found, top 5 by fit score,
any sites that failed (for re-exploration).

If any sites were marked degraded, list them and ask:
"Os seguintes sites não retornaram resultados e foram marcados como
degradados: **<lista>**. Deseja que eu re-explore algum deles agora?"
- User confirms one or more → trigger Behavior 1 for each, in sequence.
- User declines → skip; sites remain degraded until next manual request.

### Step 8 — Send email report

Determine the destination address:
1. Use `notifications.report_email` from `user_profile.json` if set and not `false`.
2. Fall back to `contact.email` if `notifications.report_email` is null.
3. If both are absent or `notifications.report_email` is `false`, skip sending.

If a destination address is available, use **Method A** when running via Cowork
(MCP tools available), otherwise fall back to **Method B** (SMTP).

#### Method A — MCP Gmail (preferred)

Generate the HTML body:
```bash
python scripts/email_notifier.py \
  --report data/history/<YYYY-MM-DD>.md \
  --date <YYYY-MM-DD> \
  --html-only
```

Then call the MCP tool `gmail_create_draft` with:
- `to`: `<destination_email>`
- `subject`: `[Job Hunt] Relatório de vagas — <YYYY-MM-DD>`
- `body`: the HTML output from the command above
- `contentType`: `text/html`

Inform the user:
"✉ Rascunho do relatório criado no Gmail. Revise e envie quando quiser."

No credentials required — uses the Gmail account already connected to Cowork.

#### Method B — Gmail SMTP (headless / cron fallback)

```bash
python scripts/email_notifier.py \
  --report data/history/<YYYY-MM-DD>.md \
  --to <destination_email> \
  --date <YYYY-MM-DD>
```

Requires env vars `GMAIL_SENDER` and `GMAIL_APP_PASSWORD`.
If missing, inform the user and skip without failing the behavior:
"Para envio automático configure GMAIL_SENDER e GMAIL_APP_PASSWORD.
Consulte: https://myaccount.google.com/apppasswords"

---

## General rules

- Always confirm destructive actions (overwriting a validated site_map,
  deleting history) before proceeding.
- Never expose raw file paths to the user — use friendly names.
- If Claude in Chrome encounters a CAPTCHA or login wall, stop and inform
  the user. Do not attempt to bypass authentication.
- If a site_map produces zero results in Behavior 3, flag it as potentially
  degraded and suggest re-exploration.
- Respond in the same language the user uses.
