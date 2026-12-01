import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import validate_skills as v  # noqa: E402

GOOD = """---
name: demo-skill
description: "Use when testing the validator. Check it."
license: MIT
compatibility: "Python 3 standard library."
metadata:
  author: Justin Brock (jbrck)
  version: "0.1.0"
  provenance: "example/upstream:skills/x/SKILL.md (section order)"
---

# Demo

Robots rules follow the standard [S:rfc9309].

## Where the ideas came from

The [upstream](https://github.com/example/upstream) project gave me the idea for the section order.

## Sources
- [S:rfc9309]
"""


PLUGIN = {"$schema": "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json", "name": "demo-plugin",
          "version": "0.1.0", "description": "Demo.", "author": {"name": "Justin Brock", "url": "https://github.com/jbrck"},
          "license": "MIT"}


def write_plugin(root, plugin=None, claude=None):
    plugin = dict(PLUGIN) if plugin is None else plugin
    claude = {k: v for k, v in plugin.items() if k != "$schema"} if claude is None else claude
    (root / "plugin.json").write_text(json.dumps(plugin))
    (root / ".claude-plugin").mkdir(exist_ok=True)
    (root / ".claude-plugin" / "plugin.json").write_text(json.dumps(claude))


def make_repo(tmp_path, skill=GOOD, readme="| `demo-skill` | x |\n", notice="example/upstream (MIT)\n"):
    (tmp_path / "sources").mkdir()
    (tmp_path / "sources" / "registry.json").write_text(json.dumps(
        {"sources": [{"id": "rfc9309", "url": "https://www.rfc-editor.org/rfc/rfc9309"}]}))
    d = tmp_path / "skills" / "demo-skill"
    d.mkdir(parents=True)
    (d / "SKILL.md").write_text(skill)
    (tmp_path / "README.md").write_text(readme)
    (tmp_path / "NOTICE.md").write_text(notice)
    write_plugin(tmp_path)
    return tmp_path


def test_good_repo_passes(tmp_path):
    errs, n = v.validate(make_repo(tmp_path))
    assert errs == [] and n == 1


def test_frontmatter_rules(tmp_path):
    bad = GOOD.replace('"Use when testing the validator. Check it."',
                       '"Checks things for a very long time and then some more words here"')
    bad = bad.replace("name: demo-skill", "name: other").replace("license: MIT", "license: GPL")
    errs, _ = v.validate(make_repo(tmp_path, skill=bad))
    joined = "\n".join(errs)
    assert "!= folder" in joined and "description must" in joined and "license must be MIT" in joined


def test_unknown_citation_and_missing_sources(tmp_path):
    bad = GOOD.replace("[S:rfc9309].", "[S:made-up].").replace("## Sources\n- [S:rfc9309]\n", "")
    errs, _ = v.validate(make_repo(tmp_path, skill=bad))
    assert "demo-skill: unknown source id [S:made-up]" in errs
    assert "demo-skill: missing '## Sources' section" in errs


def test_provenance_must_be_credited(tmp_path):
    errs, _ = v.validate(make_repo(tmp_path, notice="nobody\n"))
    assert "demo-skill: provenance repo example/upstream not credited in NOTICE.md" in errs


def test_readme_must_list_skill(tmp_path):
    errs, _ = v.validate(make_repo(tmp_path, readme="nothing\n"))
    assert "README.md: skill `demo-skill` not listed" in errs


def test_scripts_need_tests(tmp_path):
    repo = make_repo(tmp_path)
    s = repo / "skills" / "demo-skill" / "scripts"
    s.mkdir()
    (s / "tool.py").write_text("print(1)\n")
    assert "demo-skill: scripts without tests" in v.validate(repo)[0]
    (s / "test_tool.py").write_text("def test_x():\n    pass\n")
    assert v.validate(repo)[0] == []


def test_forbidden_generic_and_local(tmp_path):
    repo = make_repo(tmp_path)
    (repo / "notes.md").write_text("see " + "/ho" + "me/alice/x and 100." + "101.2.3\n")
    (repo / ".local").mkdir()
    (repo / ".local" / "forbidden.txt").write_text("# private\nacme holdings\n")
    (repo / "README.md").write_text("| `demo-skill` | x |\nBuilt by ACME Holdings\n")
    errs = "\n".join(v.validate(repo)[0])
    assert "notes.md: forbidden pattern '/home/" in errs
    assert errs.count("notes.md: forbidden pattern") == 2
    assert "README.md: forbidden pattern 'acme holdings'" in errs
    assert ".local" not in errs.replace(".local/forbidden.txt", "")


def test_em_dash_flagged_in_skill(tmp_path):
    errs, _ = v.validate(make_repo(tmp_path, skill=GOOD.replace("# Demo", "# Demo \u2014 x")))
    assert "skills/demo-skill/SKILL.md: em dash" in errs


def test_duplicate_registry_ids(tmp_path):
    repo = make_repo(tmp_path)
    (repo / "sources" / "registry.json").write_text(json.dumps(
        {"sources": [{"id": "rfc9309", "url": "u"}, {"id": "rfc9309", "url": "u2"}]}))
    assert "registry: duplicate id rfc9309" in v.validate(repo)[0]


def test_author_must_be_justin(tmp_path):
    errs, _ = v.validate(make_repo(tmp_path, skill=GOOD.replace("Justin Brock (jbrck)", "Hermes Agent")))
    assert "demo-skill: author must be 'Justin Brock (jbrck)'" in errs


def test_nested_skill_folders_rejected(tmp_path):
    repo = make_repo(tmp_path)
    d = repo / "skills" / "seo-tools" / "tool-skill"
    d.mkdir(parents=True)
    (d / "SKILL.md").write_text(GOOD.replace("name: demo-skill", "name: tool-skill"))
    errs, n = v.validate(repo)
    assert n == 1
    assert "skills/seo-tools/tool-skill: nested skill; plugin loaders read only skills/<name>/SKILL.md" in errs


def test_plugin_manifest_required(tmp_path):
    repo = make_repo(tmp_path)
    (repo / "plugin.json").unlink()
    assert "plugin.json: missing (Agent Plugins 1.0.0 manifest)" in v.validate(repo)[0]


def test_plugin_manifest_follows_agent_plugins_schema(tmp_path):
    repo = make_repo(tmp_path)
    bad = dict(PLUGIN, name="Demo_Plugin", skills="./skills", version="one", license="GPL",
               author={"name": "Someone", "role": "x"})
    bad["$schema"] = "https://example.com/schema.json"
    write_plugin(repo, plugin=bad, claude={k: v for k, v in bad.items() if k != "$schema"})
    errs = v.validate(repo)[0]
    assert "plugin.json: $schema must be https://agent-plugins.org/schemas/1.0.0/plugin.schema.json" in errs
    assert "plugin.json: name 'Demo_Plugin' is not a valid plugin name" in errs
    assert "plugin.json: unknown field 'skills'" in errs
    assert "plugin.json: version must be semver" in errs
    assert "plugin.json: license must be MIT" in errs
    assert "plugin.json: author may contain only name, email, url" in errs
    assert "plugin.json: author.name must be 'Justin Brock'" in errs


def test_claude_manifest_matches_plugin(tmp_path):
    repo = make_repo(tmp_path)
    write_plugin(repo, claude={"name": "demo-plugin", "version": "0.2.0", "description": "Demo."})
    assert ".claude-plugin/plugin.json: version differs from plugin.json" in v.validate(repo)[0]
    (repo / ".claude-plugin" / "plugin.json").unlink()
    assert ".claude-plugin/plugin.json: missing (Claude Code manifest)" in v.validate(repo)[0]


def test_top_level_fields_follow_agent_skills_spec(tmp_path):
    skill = GOOD.replace("license: MIT\n", "license: MIT\nplatforms: [linux]\nversion: 0.1.0\n")
    errs, _ = v.validate(make_repo(tmp_path, skill=skill))
    assert "demo-skill: top-level field 'platforms' is not in the Agent Skills spec; move it under metadata" in errs
    assert "demo-skill: top-level field 'version' is not in the Agent Skills spec; move it under metadata" in errs


def test_author_and_version_live_in_metadata(tmp_path):
    skill = GOOD.replace('  version: "0.1.0"\n', '  version: "one"\n')
    errs, _ = v.validate(make_repo(tmp_path, skill=skill))
    assert "demo-skill: metadata.version must be semver" in errs


def test_compatibility_max_500_chars(tmp_path):
    skill = GOOD.replace('compatibility: "Python 3 standard library."', "compatibility: " + "x" * 501)
    errs, _ = v.validate(make_repo(tmp_path, skill=skill))
    assert "demo-skill: compatibility must be 1 to 500 characters" in errs


def test_no_agent_specific_tool_names(tmp_path):
    skill = GOOD.replace("Robots rules follow", "Run `terminal(command=\"ls\")` and `skill_view`. Robots rules follow")
    errs, _ = v.validate(make_repo(tmp_path, skill=skill))
    assert "demo-skill: agent-specific tool name 'terminal(' in body; describe the action instead" in errs
    assert "demo-skill: agent-specific tool name 'skill_view' in body; describe the action instead" in errs


def test_frontmatter_block_style_only(tmp_path):
    skill = GOOD.replace("  author: Justin Brock (jbrck)\n", "  author: Justin Brock (jbrck)\n  tags: [seo, aeo]\n")
    errs, _ = v.validate(make_repo(tmp_path, skill=skill))
    assert "demo-skill: frontmatter uses flow style ([...] or {...}); strict Agent Skills parsers reject it" in errs


def test_metadata_values_are_strings(tmp_path):
    skill = GOOD.replace('  version: "0.1.0"\n', '  version: "0.1.0"\n  hermes:\n    tags: seo\n')
    errs, _ = v.validate(make_repo(tmp_path, skill=skill))
    assert "demo-skill: metadata must map string keys to string values (Agent Skills spec)" in errs


def test_provenance_string_format(tmp_path):
    skill = GOOD.replace('"example/upstream:skills/x/SKILL.md (section order)"', '"example/upstream section order"')
    errs, _ = v.validate(make_repo(tmp_path, skill=skill))
    assert "demo-skill: provenance entries must read 'owner/repo:path (idea used)', separated by '; '" in errs


def test_stock_ai_phrases_flagged_in_markdown(tmp_path):
    repo = make_repo(tmp_path)
    (repo / "reference").mkdir()
    (repo / "reference" / "README.md").write_text("A comprehensive list that helps you leverage skills.\n")
    (repo / "notes.py").write_text("# comprehensive docstring is code, not prose\n")
    errs = v.validate(repo)[0]
    assert "reference/README.md: stock AI phrase 'comprehensive'; say it plainly" in errs
    assert "reference/README.md: stock AI phrase 'leverage'; say it plainly" in errs
    assert not any(e.startswith("notes.py") for e in errs)


def test_self_describing_headings_flagged(tmp_path):
    repo = make_repo(tmp_path)
    (repo / "guide.md").write_text("# Guide\n\n## What this is, in plain English\n\nText.\n\n## What this does\n\nMore.\n\n## Crawl settings\n")
    errs = v.validate(repo)[0]
    assert "guide.md: heading 'What this is, in plain English' describes itself; say what the content is, or drop the heading" in errs
    assert "guide.md: heading 'What this does' describes itself; say what the content is, or drop the heading" in errs
    assert not any("Crawl settings" in e for e in errs)


def test_plain_words_not_flagged(tmp_path):
    repo = make_repo(tmp_path)
    (repo / "guide.md").write_text("Robots rules, a licence unlocks saved crawls, publish the harness.\n")
    assert v.validate(repo)[0] == []


def test_credited_projects_named_in_ideas_section(tmp_path):
    skill = GOOD.replace("(https://github.com/example/upstream)", "(https://example.com)")
    errs, _ = v.validate(make_repo(tmp_path, skill=skill))
    assert "demo-skill: provenance repo example/upstream not linked in '## Where the ideas came from'" in errs


def test_ideas_section_required_when_provenance(tmp_path):
    skill = GOOD.replace("## Where the ideas came from\n", "## Other\n")
    errs, _ = v.validate(make_repo(tmp_path, skill=skill))
    assert "demo-skill: has provenance but no '## Where the ideas came from' section" in errs
