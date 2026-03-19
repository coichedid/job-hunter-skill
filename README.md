# job-hunter-skill

Claude Code skill for autonomous job hunting with self-learning site navigation.

## Behaviors

- **explore** — autonomously learns to navigate a job site
- **validate** — quality proof: agent runs a standard search and asks for human confirmation
- **hunt** — daily search with fit scoring and MD report generation
- **onboarding** — profile setup via CV upload or guided interview

## Requirements

This skill runs inside **Claude Cowork** (not the regular Claude Code terminal).

You also need two MCP integrations active in your Cowork session:

| Integration | Purpose |
|---|---|
| **Claude in Chrome** | Browser automation — exploring and searching job sites |
| **Gmail MCP** | Delivering the daily digest as a draft email |

## Workspace setup

Create a local folder to serve as the skill's execution workspace. The skill
will create and manage a `data/` directory there:

```bash
mkdir ~/job-hunt
```

```
~/job-hunt/
└── data/                      ← created automatically by the skill
    ├── user_profile.json      ← your profile (onboarding output)
    ├── site_registry.json     ← registered sites and their status
    ├── site_maps/             ← auto-generated navigation maps
    └── history/               ← daily hunt reports
```

Point Cowork to this folder as your workspace before running any behavior.

## Installation

### Via npx

```bash
npx skills add coichedid/job-hunter-skill --skill job-hunter
```

### Global install

```bash
npx skills add coichedid/job-hunter-skill --skill job-hunter -g
```

### Manual (clone + copy)

```bash
git clone https://github.com/coichedid/job-hunter-skill
cp -r job-hunter-skill/skills/job-hunter ~/.claude/skills/
```

### Import the skill file in Cowork

1. Download `job-hunter.skill` from the [releases page](https://github.com/coichedid/job-hunter-skill/raw/main/job-hunter.skill)
2. In Cowork, open **Settings → Skills → Import skill file**
3. Select the downloaded `job-hunter.skill`

## Inspiration

This project was inspired by [assistente-compras-ifood](https://github.com/fabianocruz/assistente-compras-ifood)
by [@fabianocruz](https://github.com/fabianocruz), a Claude Code skill that automates grocery shopping
via browser. The core idea of using a skill to drive browser navigation as a personal assistant
was borrowed from that work. job-hunter-skill extends the concept with self-learning site navigation —
the agent generates its own navigation maps instead of relying on hardcoded UX patterns.

## License

MIT
