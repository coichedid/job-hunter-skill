# Claude Code — Project Guide

## What this project is

A Claude Code skill for autonomous job hunting. The skill learns to navigate
job sites by itself (no hardcoded UX patterns), validates its learning with
the user, and runs daily searches with LLM-based fit scoring against a
user profile.

Read ROADMAP.md for the full plan and current phase.

## Project structure

~~~
job-hunter-skill/
├── CLAUDE.md                        # this file
├── ROADMAP.md                       # phases and decisions log
├── README.md                        # public documentation
├── skills/
│   ├── job-hunter.skill             # installable package
│   └── job-hunter/
│       ├── SKILL.md                 # main skill document (instructions to Claude)
│       ├── references/              # supporting documents loaded by SKILL.md
│       │   ├── user_profile_schema.md
│       │   ├── site_registry_schema.md
│       │   ├── site_map_schema.md
│       │   ├── fit_scoring_criteria.md
│       │   └── report_template.md
│       ├── scripts/                 # python helpers called by the skill
│       │   ├── onboarding.py
│       │   ├── fit_scorer.py
│       │   ├── deduplicator.py
│       │   ├── report_generator.py
│       │   └── telegram_notifier.py
│       ├── data/                    # gitignored — personal data, never commit
│       │   ├── user_profile.json
│       │   ├── site_registry.json
│       │   ├── site_maps/
│       │   └── history/
│       └── evals/
│           └── evals.json
~~~

## How the skill works

The skill has four explicit behaviors. Always implement and test them in order.

### Behavior 1 — Site Exploration
Triggered by: "explore o site X" or "adicione o site X"
- Agent navigates autonomously using Claude in Chrome
- Takes screenshots, infers UX structure, maps selectors
- Generates site_map JSON artifact
- Automatically triggers Behavior 2 when done

### Behavior 2 — Quality Proof
Triggered by: end of exploration, or "valide o site X"
- Agent runs a standard navigation using the generated site_map
- Searches for a generic term, applies basic filters, collects 5 results
- Presents screenshot + results list to the user
- Asks: "does navigating yourself lead to the same results?"
- APPROVED → site_map saved with status: validated
- REJECTED + feedback → agent re-explores with feedback as context

### Behavior 3 — Daily Hunt
Triggered by: "busque vagas" or cron job
- Loads all validated site_maps from site_registry.json
- For each site: searches with user profile terms + deterministic filters
- For each job found: reads full description, runs fit scoring
- Deduplicates across sites
- Generates daily MD report
- Optionally sends Telegram summary

### Behavior 4 — Onboarding
Triggered by: first run, or "atualize meu perfil"
- Modalidade A: user uploads CV → agent extracts profile
- Modalidade B: guided interview (5-6 questions)
- Agent presents extracted profile for user confirmation
- Saves to data/user_profile.json only after approval

## Development rules

- Never hardcode UX selectors in SKILL.md — they belong in site_maps only
- Never commit data/ directory contents — personal data stays local
- site_map files are generated artifacts, not hand-written
- Always update ROADMAP.md checkboxes as items are completed
- When adding a new reference file, register it in SKILL.md's loading section
- Scripts in scripts/ are helpers — the reasoning lives in SKILL.md

## Packaging the skill

The installable `job-hunter.skill` file must be regenerated before every
commit to main and every push to GitHub. It is a ZIP archive of the
`skills/job-hunter/` folder, excluding `data/` (personal data never ships).

Run from the repository root:

~~~bash
# remove arquivos .skill anteriores
rm -f job-hunter.skill skills/job-hunter/job-hunter.skill

# gera na raiz
cd skills
zip -r ../job-hunter.skill job-hunter/ --exclude "job-hunter/data/*"
cd ..

# copia também para dentro de skills/job-hunter/
cp job-hunter.skill skills/job-hunter/job-hunter.skill
~~~

O arquivo `.skill` deve existir em dois lugares: na raiz do projeto e em
`skills/job-hunter/`. Sempre remova os arquivos anteriores antes de gerar.
Os usuários instalam via `npx skills add coichedid/job-hunter-skill --skill job-hunter`.

**Packaging checklist (before commit/push to main):**

1. Make sure all changes to `skills/job-hunter/` are saved and tested.
2. Run the `zip` command above to regenerate `job-hunter.skill`.
3. Stage both the changed source files and the updated `.skill` file.
4. Commit and push.

Never push to main without regenerating the `.skill` file — the
installable package and the source must always be in sync.

## Implementation order

Follow the phases in ROADMAP.md strictly. Do not start Phase 2 before
Phase 1 behaviors are working and validated.

Current phase: 3

Start here: skills/job-hunter/SKILL.md

## Key design decisions

**Self-learning navigation** — the agent generates its own navigation maps.
There are no hardcoded CSS selectors or step-by-step scripts per site.
The site_map is an artifact produced by Behavior 1 and consumed by Behavior 3.

**Human-in-the-loop validation** — no site_map reaches status: validated
without explicit user approval in Behavior 2. This is non-negotiable.

**Generic skill** — user_profile.json is never part of the skill itself.
The skill works for any user with any profile. Personal data is always local.

**Fit scoring is LLM-based** — no keyword matching. The agent reads the
full job description and reasons about fit against the user profile summary.
