# aeo-seo-dataforseo

An agent skill (`SKILL.md`) for DataForSEO, for Hermes Agent, Claude Code, Grok, Cursor, and other agents that read skill files. It is the `dataforseo` tool skill for [aeo-seo](https://github.com/jbrck/aeo-seo): it pulls DataForSEO data into files the aeo-seo skills read. It works on its own too. Every claim about how DataForSEO behaves cites DataForSEO's own documentation, and a checker flags when those pages change.

## Skill

| Skill | Use it when |
|---|---|
| `dataforseo` | Pulling DataForSEO SERPs, keyword data, or LLM answers within a budget |

You need your own DataForSEO account or licence. The script reads credentials from environment variables and never stores them. It is Python 3 standard library only, with offline tests next to it.

## Quick start

Hermes Agent, linked so `git pull` updates the skill:

```bash
git clone git@github.com:jbrck/aeo-seo-dataforseo.git ~/aeo-seo-dataforseo
hermes config set skills.external_dirs '["~/aeo-seo/skills", "~/aeo-seo-dataforseo/skills"]'
hermes skills list
```

Drop `~/aeo-seo/skills` from that list if you only want this skill. Other agents, copied:

```bash
cp -r skills/seo-tools/dataforseo ~/.claude/skills/
```

## Keeping it current

```bash
python3 tools/check_sources.py
python3 tools/check_sources.py --update
python3 tools/validate_skills.py
pytest -q
```

`check_sources.py` prints SAME, CHANGED, MOVED, NEW, ERROR, or MANUAL per source and exits 1 when anything needs a look. For each CHANGED source, re-read the page, fix what the skill no longer gets right, and note it in `CHANGELOG.md`.

## Development

```bash
python3 -m pip install -r requirements-dev.txt
pytest -q
python3 tools/validate_skills.py
```

Rules the validator enforces: `name` matches the folder; `description` starts with "Use when", ends with a period, and is 60 characters or fewer; `author` is `Justin Brock (jbrck)`; `license` is MIT; every skill has a `## Sources` section and only cites ids that exist in `sources/registry.json`; scripts have tests; no machine paths or key-shaped strings. Private strings that must never be published go one regex per line in `.local/forbidden.txt`, which git ignores.

## License

MIT. See `LICENSE`. Sources and trademarks are covered in `NOTICE.md`.
