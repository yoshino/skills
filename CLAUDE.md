Skills live in bucket folders under `skills/`. `engineering/` holds skills for daily code work. Add a bucket only when a skill fits none.

Each skill is listed in the top-level `README.md` and in its bucket's `README.md`, its name linked to its `SKILL.md`, with a one-line description. Both group the entries into **User-invoked** and **Model-invoked**.

Every `SKILL.md` is user-invoked or model-invoked. A user-invoked skill sets `disable-model-invocation: true`, and its `description` is one line for a person browsing slash commands, with no trigger list. A model-invoked skill leaves that out and keeps trigger phrasing ("Use when the user …") so the agent can reach for it.

Each skill has a docs page at `docs/<bucket>/<skill-name>.md`. When you add, rename, or change the behaviour of a skill, create or re-sync its page following [.agents/writing-docs.md](./.agents/writing-docs.md).

A skill folder holds `SKILL.md`, its reference files beside it (`FIGURES.md`), its templates, and `scripts/`. A skill with a script carries `tests/`. After touching such a skill, run `python3 -I -m unittest discover -s skills/<bucket>/<skill-name>/tests` and keep it green.

`SKILL.md`, its reference files and the files under `.agents/` are in English. The `README.md`s, the docs pages, `GLOSSARY.md` and the ADRs are in Japanese.

Terms go in [GLOSSARY.md](./GLOSSARY.md). A decision a future reader would otherwise undo goes in `.agents/adr/`.

Text or code taken from elsewhere is recorded in the skill's `CREDITS.md` (the top-level `CREDITS.md` for files outside the skills): the source, its commit, and the notice its license requires.

The repository loads as the plugin `yoshino`, so every skill runs as `/yoshino:<skill-name>`. Each skill is listed under `skills` in [.claude-plugin/plugin.json](./.claude-plugin/plugin.json); add, remove, or rename its entry with the skill. `scripts/link-skills.sh` links the repository into `~/.claude/skills/yoshino`, once per machine. Why there is a `plugin.json` but no marketplace: [ADR 0004](./.agents/adr/0004-plugin-json-only-for-the-namespace.md).

No em-dashes in prose or code comments. Where a sentence reaches for one, rewrite it with a comma, colon, period, or parentheses.

This repository is public. Leave out private repository names, people, and anything else from the projects the skills were tried on, tests and examples included.

## Agent skills

### Issue tracker

Issues and specs live in this repository's GitHub Issues, used through `gh`. See [.agents/issue-tracker.md](./.agents/issue-tracker.md).

### Triage labels

The five default triage labels, each named after its role. See [.agents/triage-labels.md](./.agents/triage-labels.md).

### Domain docs

Single-context: one `GLOSSARY.md` at the root, ADRs in `.agents/adr/`. See [.agents/domain.md](./.agents/domain.md).
