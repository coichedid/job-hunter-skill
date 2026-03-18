# Roadmap — job-hunter-skill

## Phase 1 — Core
Onboarding, exploration, quality proof and LinkedIn support.

- [x] SKILL.md — main skill document
- [x] user_profile_schema.md — profile contract
- [x] site_registry_schema.md — site registry contract
- [x] site_map_schema.md — navigation map contract
- [x] fit_scoring_criteria.md — fit evaluation criteria
- [x] report_template.md — daily report template
- [~] onboarding.py — superseded: agent handles onboarding conversationally via SKILL.md (no script needed)
- [x] Behavior 1: Site Exploration (LinkedIn)
- [x] Behavior 2: Quality Proof with human validation
- [x] Behavior 4: User Onboarding

## Phase 2 — Daily Hunt
Full loop with fit scoring and MD report.

- [x] fit_scorer.py — job × profile scoring
- [x] deduplicator.py — cross-site deduplication
- [x] report_generator.py — MD report generation
- [x] Behavior 3: Daily Hunt with fit scoring (manual execution via SKILL.md — 2026-03-18)
- [x] evals/evals.json — validation test cases (8 cases)

## Phase 3 — Email Report
Send the daily report by email in HTML format.

- [x] email_notifier.py — convert MD report to HTML and send by email (Gmail SMTP)
- [x] Add `notifications.report_email` field to user_profile_schema
- [x] Behavior 4: ask for report_email during onboarding if not present in profile
- [x] Behavior 3: call email_notifier.py after report is generated (Step 8)
- [x] Degraded site_map detection and auto re-exploration (check_degradation.py + Behavior 3 Step 3B)

## Phase 4 — Multi-site (current)
New sites added via exploration, no new code required.

- [x] Validate exploration behavior on a second site (Gupy — 2026-03-18)
- [x] Cross-site deduplication in practice (validated — LinkedIn × Gupy run 2026-03-18, 10 jobs, 0 duplicates as expected)
- [x] site_map versioning and diff on re-exploration (compare_sitemaps.py + Behavior 1 Step 1 & 3)

## Phase 5 — Evals & Pipeline (current)
Automated quality gate for fit scoring and a scripts-only processing pipeline.

- [x] eval_runner.py — runs all evals.json cases against fit_scorer.py; reports pass/fail per case
- [x] process.py — orchestrates score → dedup → report → email from a raw jobs.json (no browser needed)
- [x] fit_scorer.py agent-native batch mode — `--batch-prompt` (zero API calls, agent evaluates inline) + `--apply-scores` (merge); `--scored` flag added to process.py to skip standalone API step

## Decisions Log

| Date | Decision | Rationale |
|------|----------|-----------|
| 2026-03-17 | Start with Cowork + Claude in Chrome | Eliminates browser infra, focus on agent behavior |
| 2026-03-17 | Self-learning navigation maps | Avoids hardcoded UX patterns per site |
| 2026-03-17 | Human quality proof before validation | Closes the learning loop with human confirmation |
| 2026-03-17 | user_profile.json gitignored | Personal data stays local, skill is generic |
| 2026-03-18 | Email via MCP Gmail (draft) preferred over SMTP | No credentials needed in Cowork; SMTP kept as headless fallback |
| 2026-03-18 | Agent-native batch scoring replaces subprocess API calls | Claude Code's auth is not exposed to subprocess env; batch prompt scores all N jobs in one agent reasoning step — zero external API calls, no ANTHROPIC_API_KEY required in Cowork |
