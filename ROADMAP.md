# Roadmap — job-hunter-skill

## Phase 1 — Core (current)
Onboarding, exploration, quality proof and LinkedIn support.

- [ ] SKILL.md — main skill document
- [ ] user_profile_schema.md — profile contract
- [ ] site_registry_schema.md — site registry contract
- [ ] site_map_schema.md — navigation map contract
- [ ] fit_scoring_criteria.md — fit evaluation criteria
- [ ] report_template.md — daily report template
- [ ] onboarding.py — CV or interview → user_profile.json
- [ ] Behavior 1: Site Exploration (LinkedIn)
- [ ] Behavior 2: Quality Proof with human validation
- [ ] Behavior 4: User Onboarding

## Phase 2 — Daily Hunt
Full loop with fit scoring and MD report.

- [ ] fit_scorer.py — job × profile scoring
- [ ] deduplicator.py — cross-site deduplication
- [ ] report_generator.py — MD report generation
- [ ] Behavior 3: Daily Hunt with fit scoring
- [ ] evals/evals.json — validation test cases

## Phase 3 — Automation + Telegram
Scheduled execution, no human interaction required.

- [ ] telegram_notifier.py — send daily summary
- [ ] Claude Code headless execution via --print flag
- [ ] cron job setup documentation
- [ ] Degraded site_map detection and auto re-exploration

## Phase 4 — Multi-site
New sites added via exploration, no new code required.

- [ ] Validate exploration behavior on a second site
- [ ] Cross-site deduplication in practice
- [ ] site_map versioning and diff on re-exploration

## Decisions Log

| Date | Decision | Rationale |
|------|----------|-----------|
| 2026-03-17 | Start with Cowork + Claude in Chrome | Eliminates browser infra, focus on agent behavior |
| 2026-03-17 | Self-learning navigation maps | Avoids hardcoded UX patterns per site |
| 2026-03-17 | Human quality proof before validation | Closes the learning loop with human confirmation |
| 2026-03-17 | user_profile.json gitignored | Personal data stays local, skill is generic |
