import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import validate_skills as v  # noqa: E402

GOOD = """---
name: demo-skill
description: "Use when testing the validator. Check it."
version: 0.1.0
author: Justin Brock (jbrck)
license: MIT
metadata:
  provenance:
    - {repo: "example/upstream", path: "skills/x/SKILL.md", use: "section order"}
---

# Demo

Robots rules follow the standard [S:rfc9309].

## Sources
- [S:rfc9309]
"""


def make_repo(tmp_path, skill=GOOD, readme="| `demo-skill` | x |\n", notice="example/upstream (MIT)\n"):
    (tmp_path / "sources").mkdir()
    (tmp_path / "sources" / "registry.json").write_text(json.dumps(
        {"sources": [{"id": "rfc9309", "url": "https://www.rfc-editor.org/rfc/rfc9309"}]}))
    d = tmp_path / "skills" / "seo-aeo" / "demo-skill"
    d.mkdir(parents=True)
    (d / "SKILL.md").write_text(skill)
    (tmp_path / "README.md").write_text(readme)
    (tmp_path / "NOTICE.md").write_text(notice)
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
    s = repo / "skills" / "seo-aeo" / "demo-skill" / "scripts"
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
    assert "skills/seo-aeo/demo-skill/SKILL.md: em dash" in errs


def test_duplicate_registry_ids(tmp_path):
    repo = make_repo(tmp_path)
    (repo / "sources" / "registry.json").write_text(json.dumps(
        {"sources": [{"id": "rfc9309", "url": "u"}, {"id": "rfc9309", "url": "u2"}]}))
    assert "registry: duplicate id rfc9309" in v.validate(repo)[0]


def test_author_must_be_justin(tmp_path):
    errs, _ = v.validate(make_repo(tmp_path, skill=GOOD.replace("Justin Brock (jbrck)", "Hermes Agent")))
    assert "demo-skill: author must be 'Justin Brock (jbrck)'" in errs


def test_skills_in_every_category_folder(tmp_path):
    repo = make_repo(tmp_path, readme="| `demo-skill` | x |\n| `tool-skill` | y |\n")
    d = repo / "skills" / "seo-tools" / "tool-skill"
    d.mkdir(parents=True)
    (d / "SKILL.md").write_text(GOOD.replace("name: demo-skill", "name: tool-skill"))
    errs, n = v.validate(repo)
    assert errs == [] and n == 2
    (repo / "README.md").write_text("| `demo-skill` | x |\n")
    assert "README.md: skill `tool-skill` not listed" in v.validate(repo)[0]


def test_skill_names_unique_across_categories(tmp_path):
    repo = make_repo(tmp_path)
    d = repo / "skills" / "seo-tools" / "demo-skill"
    d.mkdir(parents=True)
    (d / "SKILL.md").write_text(GOOD)
    assert "duplicate skill name demo-skill" in v.validate(repo)[0]
