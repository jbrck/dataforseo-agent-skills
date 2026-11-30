# dataforseo-agent-skills

## What this does, in plain English

DataForSEO is a pay-per-use data service. Each request costs a small fee and returns live Google results, how many people search for a phrase, which sites link to a website, and the answers ChatGPT, Claude, Gemini, and Perplexity give to a question.

This skill teaches an AI assistant that can work on your computer, such as Claude Code, Cursor, Codex, or Hermes Agent, how to use DataForSEO for you. It pulls that data for you, keeps a running total of what you have spent, and stops before it goes over the budget you set. You need your own DataForSEO account. DataForSEO charges per request, from money you load into the account.

It is an add-on for [aeo-seo](https://github.com/jbrck/aeo-seo), a collection of skills for getting a business found in Google and in AI answers, but it also works on its own. It is not made or endorsed by the company behind DataForSEO.

## What the skill does

| Skill | What it does |
|---|---|
| [`dataforseo`](skills/dataforseo/SKILL.md) | Pulls Google results, search volumes, and AI assistant answers from DataForSEO, a pay-per-use data service, and stops before it spends more than the budget you set. |

Your DataForSEO API login and password are read from settings on your own computer (environment variables called `DATAFORSEO_USERNAME` and `DATAFORSEO_PASSWORD`) and are never saved in a file. The script needs only Python 3 and has its own tests.

## How these skills are built

In short: every fact about Google, AI companies, or a vendor links to the official page it came from, and the repo re-checks those pages so the skills get fixed when the facts change.

- Every claim about how a search engine, AI system, or vendor behaves cites the page it came from: `[S:<id>]` in the skill, resolved in `sources/registry.json` with the date the page was last checked.
- `tools/check_sources.py` re-fetches every source and flags pages that changed or moved, so the skills are re-read when the documentation they rest on changes.
- Facts about the tool come from the vendor's own documentation, summarized rather than copied.
- The script is Python 3 standard library only, reads credentials from environment variables and never stores them, and has offline tests next to it. CI runs the validator (`tools/validate_skills.py`) and the tests on every push.
- The skill and script were written for this repository; see [NOTICE.md](NOTICE.md).

## Install

In short: one command adds it to Claude Code or Hermes Agent. For other AI assistants, copy or link the `skills` folder to wherever that assistant looks for skills.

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

In short: these commands re-check the official pages the skills rely on and run the tests. Run them before using the skills for client work.

```bash
python3 tools/check_sources.py
python3 tools/check_sources.py --update
python3 tools/validate_skills.py
pytest -q
```

`check_sources.py` prints SAME, CHANGED, MOVED, NEW, ERROR, or MANUAL per source and exits 1 when anything needs a look. For each CHANGED source, re-read the page, fix what the skill no longer gets right, and note it in `CHANGELOG.md`.

## Development

In short: for people changing the skills. These commands install the test tools and check every skill against the repo's rules.

```bash
python3 -m pip install -r requirements-dev.txt
pytest -q
python3 tools/validate_skills.py
```

Rules the validator enforces: `name` matches the folder; `description` starts with "Use when", ends with a period, and is 60 characters or fewer; only Agent Skills spec fields sit at the top level, in block-style YAML; `metadata.author` is `Justin Brock (jbrck)`; `metadata.version` is semver; `license` is MIT; skills sit directly in `skills/<name>/`; `plugin.json` follows Agent Plugins 1.0.0 and `.claude-plugin/plugin.json` matches it; skill text names no agent-specific tools; every skill has a `## Sources` section and only cites ids that exist in `sources/registry.json`; scripts have tests; no machine paths or key-shaped strings. Private strings that must never be published go one regex per line in `.local/forbidden.txt`, which git ignores.

## License

MIT. See `LICENSE`. Sources and trademarks are covered in `NOTICE.md`.
