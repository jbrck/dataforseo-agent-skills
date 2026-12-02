# Changelog

## 0.4.9 - 2026-12-01
- Re-read the DataForSEO MCP README and user data docs. The official v3 server now reads `DATAFORSEO_LOGIN`, so the script reads it first and still accepts `DATAFORSEO_USERNAME`. The skill gives the v3 `npx dataforseo-mcp-server@latest` command and notes that the v2 server is deprecated.
## 0.4.8 - 2026-12-01
- Removed the "What this does, in plain English" heading from the top of the README; the intro now sits right under the title.
- Validator matches ai-seo 0.3.4: it flags headings that describe themselves instead of naming the content.

## 0.4.7 - 2026-12-01
- Validator matches ai-seo 0.3.2: a skill that credits another project must link it in a "Where the ideas came from" section.
- README section renamed "How I built these skills" and rewritten in active voice.

## 0.4.6 - 2026-12-01
- The validator now flags stock AI phrases in markdown, matching ai-seo.
- README wording made plainer: the repeated "In short:" label at the top of each section is gone, and the sentence stays.

## 0.4.5 - 2026-12-01
- The core repo and its marketplace are now `ai-seo` (formerly `aeo-seo`); links and install commands updated. Install with `/plugin marketplace add jbrck/ai-seo` then `/plugin install dataforseo-agent-skills@ai-seo`.

## 0.4.4 - 2026-11-30
- `dataforseo` 0.2.3: `answers` keeps each response's `fan_out_queries` (the searches the engine ran), deduplicated, on the answer line.

## 0.4.3 - 2026-11-30
- `tools/check_sources.py`: decodes gzip a server sends without being asked, and ignores digit runs of 15 or more in fingerprints (per-request tokens). Both made unchanged pages show as CHANGED.
- `sources/registry.json`: baseline re-recorded on 2026-11-30 with the new fingerprint method.

## 0.4.2 - 2026-11-30
- `dataforseo` 0.2.2: `--country` is recorded on raw lines and converted answers; a `prompt_matrix.py` prompts file supplies its own country; `--country` is refused for Gemini (no country setting on its endpoint) and when web search is off. Documented which engines and models support it.

## 0.4.1 - 2026-11-30
- README opens with a plain-English section: what the project does, who it is for, what you need, and what each skill does in everyday words. Each technical section starts with a one-line summary. Every `SKILL.md` has an "In plain terms" line under its title.

## 0.4.0 - 2026-11-28
- Repo and plugin renamed from `dataforseo` to `dataforseo-agent-skills`, so the name cannot be mistaken for the vendor's own. GitHub redirects the old URLs; reinstall the plugin under the new name. The skill is still named `dataforseo`.

## 0.3.0 - 2026-11-28
- Repo and plugin renamed from `aeo-seo-dataforseo` to `dataforseo`. GitHub redirects the old URL; reinstall the plugin under the new name.
- README states the skill is unofficial and not made by the vendor.

## 0.2.0 - 2026-11-28
- Packaged as a portable plugin: root `plugin.json` (Agent Plugins 1.0.0) for Hermes Agent, Cursor, and other Agent Plugins clients, plus `.claude-plugin/plugin.json` for Claude Code.
- Skills moved to `skills/<name>/`, because plugin loaders read only immediate children of `skills/`.
- Frontmatter follows the Agent Skills spec: `author` and `version` moved under `metadata`, `compatibility` added, block-style YAML only, and `metadata` values are plain strings (tags, related skills, and provenance included), so strict loaders such as `skills-ref` and Hermes Agent's plugin loader accept every skill.
- Skill text no longer names one agent's tools; it describes the action (run in a shell, read in a real browser).
- Validator checks the plugin manifests, flat skill layout, spec fields, and agent-specific tool names.
- Install docs cover Claude Code, Codex, Cursor, Hermes Agent, and any agent that reads `SKILL.md`.

## 0.1.0 - 2026-11-28
- First release: `dataforseo` skill with script and offline tests, 14 DataForSEO documentation sources, source checker, validator.
- Sources checked 2026-11-28.
