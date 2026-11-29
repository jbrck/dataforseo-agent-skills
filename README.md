# dataforseo-agent-skills

An unofficial agent skill (`SKILL.md`) for DataForSEO, for any AI agent that reads `SKILL.md` files or Agent Plugins packages: Claude Code, Codex, Cursor, Hermes Agent, and others. It is the `dataforseo` tool skill for [aeo-seo](https://github.com/jbrck/aeo-seo): it pulls DataForSEO data into files the aeo-seo skills read. It works on its own too. Every claim about how DataForSEO behaves cites DataForSEO's own documentation, and a checker flags when those pages change.

## Skill

| Skill | Use it when |
|---|---|
| [`dataforseo`](skills/dataforseo/SKILL.md) | Pulling DataForSEO SERPs, keyword data, or LLM answers within a budget |

You need your own DataForSEO account or licence. The script reads credentials from environment variables and never stores them. It is Python 3 standard library only, with offline tests next to it.

## How these skills are built

- Every claim about how a search engine, AI system, or vendor behaves cites the page it came from: `[S:<id>]` in the skill, resolved in `sources/registry.json` with the date the page was last checked.
- `tools/check_sources.py` re-fetches every source and flags pages that changed or moved, so the skills are re-read when the documentation they rest on changes.
- Facts about the tool come from the vendor's own documentation, summarized rather than copied.
- The script is Python 3 standard library only, reads credentials from environment variables and never stores them, and has offline tests next to it. CI runs the validator (`tools/validate_skills.py`) and the tests on every push.
- The skill and script were written for this repository; see [NOTICE.md](NOTICE.md).

## Install

The skills follow the open [Agent Skills](https://agentskills.io/specification) format, one `skills/<name>/SKILL.md` folder each, and the repo root is an [Agent Plugins](https://agent-plugins.org/) 1.0.0 package (`plugin.json`), so any agent that reads either format can use them. Nothing here is tied to one agent.

### As a plugin

Claude Code, from the `aeo-seo` marketplace:

```
/plugin marketplace add jbrck/aeo-seo
/plugin install dataforseo-agent-skills@aeo-seo
```

Hermes Agent:

```bash
hermes plugins install jbrck/dataforseo-agent-skills --no-enable
hermes plugins enable dataforseo-agent-skills
```

Cursor loads Agent Plugins packages. Install from the Customize page, or clone the repo into `~/.cursor/plugins/local/dataforseo-agent-skills` to load it locally.

Plugin loaders may prefix skill names with the plugin name (for example `dataforseo-agent-skills:dataforseo`). Cross-references in `related_skills` use the bare skill name.

### As plain skills

For any agent that reads `SKILL.md` folders. Symlinks keep the skills current with `git pull`:

```bash
git clone https://github.com/jbrck/dataforseo-agent-skills.git ~/dataforseo-agent-skills
mkdir -p ~/.agents/skills
ln -s ~/dataforseo-agent-skills/skills/* ~/.agents/skills/
```

| Agent | Skills folder |
|---|---|
| Codex | `~/.agents/skills/` |
| Cursor | `~/.agents/skills/`, `~/.cursor/skills/`, or `~/.claude/skills/` |
| Claude Code | `~/.claude/skills/` |
| Hermes Agent | add `~/dataforseo-agent-skills/skills` to `skills.external_dirs` |
| Anything else | whatever folder it reads skills from, or point it at `skills/` |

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

Rules the validator enforces: `name` matches the folder; `description` starts with "Use when", ends with a period, and is 60 characters or fewer; only Agent Skills spec fields sit at the top level, in block-style YAML; `metadata.author` is `Justin Brock (jbrck)`; `metadata.version` is semver; `license` is MIT; skills sit directly in `skills/<name>/`; `plugin.json` follows Agent Plugins 1.0.0 and `.claude-plugin/plugin.json` matches it; skill text names no agent-specific tools; every skill has a `## Sources` section and only cites ids that exist in `sources/registry.json`; scripts have tests; no machine paths or key-shaped strings. Private strings that must never be published go one regex per line in `.local/forbidden.txt`, which git ignores.

## License

MIT. See `LICENSE`. Sources and trademarks are covered in `NOTICE.md`.
