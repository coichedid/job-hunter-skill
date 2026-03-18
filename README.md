# job-hunter-skill

Claude Code skill for autonomous job hunting with self-learning site navigation.

## Behaviors

- **explore** — autonomously learns to navigate a job site
- **validate** — quality proof: agent runs a standard search and asks for human confirmation
- **hunt** — daily search with fit scoring and MD report generation
- **onboarding** — profile setup via CV upload or guided interview

## Inspiration

This project was inspired by [assistente-compras-ifood](https://github.com/fabianocruz/assistente-compras-ifood)
by [@fabianocruz](https://github.com/fabianocruz), a Claude Code skill that automates grocery shopping
via browser. The core idea of using a skill to drive browser navigation as a personal assistant
was borrowed from that work. job-hunter-skill extends the concept with self-learning site navigation —
the agent generates its own navigation maps instead of relying on hardcoded UX patterns.

## Installation

~~~bash
npx skills add <your-github-user>/job-hunter-skill --skill job-hunter
~~~

## Usage

In Claude Code:
- "explore o LinkedIn"
- "valide o LinkedIn"
- "busque vagas"
- "atualize meu perfil"

## Structure

~~~
skills/job-hunter/
├── SKILL.md
├── references/
├── scripts/
├── data/          # gitignored — personal data stays local
└── evals/
~~~

## License

MIT
