# job-hunter-skill

Claude Code skill for autonomous job hunting with self-learning site navigation.

## Behaviors

- **explore** — autonomously learns to navigate a job site
- **validate** — quality proof: agent runs a standard search and asks for human confirmation
- **hunt** — daily search with fit scoring and MD report generation
- **onboarding** — profile setup via CV upload or guided interview

## Installation
```bash
npx skills add <your-github-user>/job-hunter-skill --skill job-hunter
```

## Usage

In Claude Code:
- `explore o LinkedIn`
- `valide o LinkedIn`
- `busque vagas`
- `atualize meu perfil`

## Structure
```
skills/job-hunter/
├── SKILL.md
├── references/
├── scripts/
├── data/          # gitignored — personal data stays local
└── evals/
```
