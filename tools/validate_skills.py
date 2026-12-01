#!/usr/bin/env python3
"""Validate every skill in skills/<name>/ and the plugin manifests before a commit.

Usage:
  python3 tools/validate_skills.py            # from the repo root; exit 1 on any error
Checks:
  - frontmatter uses only Agent Skills spec top-level fields (name, description, license,
    compatibility, metadata, allowed-tools); name == folder; description starts "Use when",
    ends ".", <= 60 chars; license MIT; compatibility 1 to 500 chars when present;
    metadata.author 'Justin Brock (jbrck)'; metadata.version semver; block style only (strict
    YAML parsers such as the spec's skills-ref reject [...] and {...})
  - skills sit directly in skills/<name>/ (Agent Plugins loaders do not search deeper)
  - plugin.json follows Agent Plugins 1.0.0; .claude-plugin/plugin.json matches it
  - no agent-specific tool names (skill_view, browser_exec, terminal(, ...) in the body, so the
    skill works in any agent
  - body has a "## Sources" heading and at least one [S:<id>] citation; every id exists in
    sources/registry.json
  - metadata maps string keys to string values (Agent Skills spec)
  - metadata.provenance reads 'owner/repo:path (idea used)'; entries separated by '; '; each repo
    is credited in NOTICE.md
  - a skill with scripts/*.py has at least one scripts/test_*.py
  - README.md lists every skill as `name`; skill names are unique across categories
  - no em dashes in SKILL.md, README.md, NOTICE.md
  - markdown avoids stock AI phrases (AI_PHRASES); say the plain thing instead
  - no headings that describe themselves ("What this is, in plain English"); say what the content is
  - a skill with provenance has a '## Where the ideas came from' section linking each credited repo
  - no machine paths, private-range IPs or key-shaped strings anywhere; extra private patterns
    (one regex per line) come from the untracked file .local/forbidden.txt
Needs PyYAML (requirements-dev.txt).
"""
import json
import pathlib
import re
import sys

import yaml

ROOT = pathlib.Path(__file__).resolve().parent.parent
CITE = re.compile(r"\[S:([a-z0-9][a-z0-9-]*)\]")
SEMVER = re.compile(r"^\d+\.\d+\.\d+$")
PROVENANCE = re.compile(r"^([\w.-]+/[\w.-]+):(\S+) \((.+)\)$")
AUTHOR = "Justin Brock (jbrck)"
PLUGIN_SCHEMA = "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json"
PLUGIN_FIELDS = {"$schema", "name", "version", "description", "author", "homepage", "repository", "license",
                 "keywords", "extensions"}
PLUGIN_NAME = re.compile(r"^(?!.*(?:--|\.\.))[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?$")
SPEC_FIELDS = {"name", "description", "license", "compatibility", "metadata", "allowed-tools"}
AGENT_TOOLS = ["skill_view", "skills_list", "browser_exec", "web_extract", "vision_analyze", "delegate_task",
               "cronjob_manage", "execute_code", "terminal(", "clarify("]
GENERIC_FORBIDDEN = [
    r"/home/[a-z0-9_-]+/",
    r"/mnt/[a-z]",
    r"\b100\.(6[4-9]|[7-9]\d|1[01]\d|12[0-7])\.\d{1,3}\.\d{1,3}\b",
    r"\b(sk-|ghp_|gho_|AIza)[A-Za-z0-9_-]{16,}",
]
SKIP_PARTS = {".git", ".local", "__pycache__", ".pytest_cache"}
TEXT_SUFFIXES = {".md", ".py", ".json", ".jsonl", ".txt", ".yml", ".yaml", ".csv", ""}
IDEAS_SECTION = re.compile(r"^## Where the ideas came from\n(.*?)(?=^## |\Z)", re.M | re.S)
SELF_HEADING = re.compile(r"^#{1,6} ((?:What this (?:is|does)\b|.*\bin plain English\b).*)$", re.M | re.I)
AI_PHRASES = re.compile(
    r"\b(?:delv(?:e|es|ing)|leverag(?:e|es|ed|ing)|seamless(?:ly)?|robust|comprehensive|cutting[- ]edge"
    r"|game[- ]changer|empower(?:s|ed|ing)?|supercharg(?:e|es|ed|ing)|effortless(?:ly)?|elevat(?:e|es|ed|ing)"
    r"|testament|landscape|showcas(?:e|es|ed|ing)|pivotal|crucial|utiliz(?:e|es|ed|ing)|streamlin(?:e|es|ed|ing)"
    r"|in today's|whether you're|look no further|serves as|stands as|it's worth noting|in conclusion|let's dive)\b",
    re.IGNORECASE,
)
EM_DASH = "\u2014"


def frontmatter(text):
    if not text.startswith("---\n"):
        raise ValueError("no frontmatter")
    end = text.index("\n---\n", 4)
    return yaml.safe_load(text[4:end]) or {}, text[end + 5:]


def uses_flow_style(text):
    stack = [yaml.compose(text[4:text.index("\n---\n", 4)])]
    while stack:
        node = stack.pop()
        if node is None:
            continue
        if getattr(node, "flow_style", False):
            return True
        if isinstance(node, yaml.MappingNode):
            stack += [n for pair in node.value for n in pair]
        elif isinstance(node, yaml.SequenceNode):
            stack += node.value
    return False


def load_forbidden(root):
    pats = list(GENERIC_FORBIDDEN)
    local = root / ".local" / "forbidden.txt"
    if local.exists():
        pats += [ln.strip() for ln in local.read_text(encoding="utf-8").splitlines()
                 if ln.strip() and not ln.startswith("#")]
    return [re.compile(p, re.I) for p in pats]


def check_skill(skill_md, ids, notice):
    errs, name = [], skill_md.parent.name
    try:
        fm, body = frontmatter(skill_md.read_text(encoding="utf-8"))
    except ValueError as exc:
        return [f"{name}: {exc}"]
    desc = str(fm.get("description", ""))
    if fm.get("name") != name:
        errs.append(f"{name}: frontmatter name {fm.get('name')!r} != folder")
    if not (desc.startswith("Use when") and desc.endswith(".") and len(desc) <= 60):
        errs.append(f"{name}: description must start 'Use when', end '.', be <= 60 chars ({len(desc)})")
    meta = fm.get("metadata") if isinstance(fm.get("metadata"), dict) else {}
    if uses_flow_style(skill_md.read_text(encoding="utf-8")):
        errs.append(f"{name}: frontmatter uses flow style ([...] or {{...}}); strict Agent Skills parsers reject it")
    for field in sorted(set(fm) - SPEC_FIELDS):
        errs.append(f"{name}: top-level field {field!r} is not in the Agent Skills spec; move it under metadata")
    if not SEMVER.match(str(meta.get("version", ""))):
        errs.append(f"{name}: metadata.version must be semver")
    if meta.get("author") != AUTHOR:
        errs.append(f"{name}: author must be {AUTHOR!r}")
    if "compatibility" in fm and not 1 <= len(str(fm["compatibility"])) <= 500:
        errs.append(f"{name}: compatibility must be 1 to 500 characters")
    for tool in AGENT_TOOLS:
        if tool in body:
            errs.append(f"{name}: agent-specific tool name {tool!r} in body; describe the action instead")
    if fm.get("license") != "MIT":
        errs.append(f"{name}: license must be MIT")
    if "\n## Sources" not in "\n" + body:
        errs.append(f"{name}: missing '## Sources' section")
    cited = set(CITE.findall(body))
    if not cited:
        errs.append(f"{name}: no [S:<id>] citations")
    for cid in sorted(cited - ids):
        errs.append(f"{name}: unknown source id [S:{cid}]")
    if not all(isinstance(k, str) and isinstance(val, str) for k, val in meta.items()):
        errs.append(f"{name}: metadata must map string keys to string values (Agent Skills spec)")
    entries = [e for e in str(meta.get("provenance") or "").split("; ") if e]
    ideas = IDEAS_SECTION.search(body)
    if entries and not ideas:
        errs.append(f"{name}: has provenance but no '## Where the ideas came from' section")
    for entry in entries:
        m = PROVENANCE.match(entry)
        if not m:
            errs.append(f"{name}: provenance entries must read 'owner/repo:path (idea used)', separated by '; '")
            continue
        if m.group(1) not in notice:
            errs.append(f"{name}: provenance repo {m.group(1)} not credited in NOTICE.md")
        if ideas and f"https://github.com/{m.group(1)}" not in ideas.group(1):
            msg = f"{name}: provenance repo {m.group(1)} not linked in '## Where the ideas came from'"
            if msg not in errs:
                errs.append(msg)
    scripts = skill_md.parent / "scripts"
    if scripts.is_dir():
        code = [f for f in scripts.glob("*.py") if not f.name.startswith("test_")]
        if code and not list(scripts.glob("test_*.py")):
            errs.append(f"{name}: scripts without tests")
    return errs


def scan_files(root, forbidden):
    errs = []
    for f in sorted(root.rglob("*")):
        if not f.is_file() or SKIP_PARTS & set(f.relative_to(root).parts) or f.suffix not in TEXT_SUFFIXES:
            continue
        text = f.read_text(encoding="utf-8", errors="replace")
        rel = f.relative_to(root)
        for pat in forbidden:
            if pat.search(text):
                errs.append(f"{rel}: forbidden pattern {pat.pattern!r}")
        if f.name in ("SKILL.md", "README.md", "NOTICE.md") and EM_DASH in text:
            errs.append(f"{rel}: em dash")
        if f.suffix == ".md":
            for m in AI_PHRASES.finditer(text):
                errs.append(f"{rel}: stock AI phrase {m.group(0).lower()!r}; say it plainly")
            for m in SELF_HEADING.finditer(text):
                errs.append(f"{rel}: heading {m.group(1).strip()!r} describes itself; say what the content is, or drop the heading")
    return errs


def check_plugin(root):
    errs = []
    path = root / "plugin.json"
    if not path.is_file():
        return ["plugin.json: missing (Agent Plugins 1.0.0 manifest)"]
    plugin = json.loads(path.read_text(encoding="utf-8"))
    if plugin.get("$schema") != PLUGIN_SCHEMA:
        errs.append(f"plugin.json: $schema must be {PLUGIN_SCHEMA}")
    name = plugin.get("name", "")
    if not (isinstance(name, str) and 1 <= len(name) <= 64 and PLUGIN_NAME.match(name)):
        errs.append(f"plugin.json: name {name!r} is not a valid plugin name")
    errs += [f"plugin.json: unknown field {k!r}" for k in sorted(set(plugin) - PLUGIN_FIELDS)]
    if not SEMVER.match(str(plugin.get("version", ""))):
        errs.append("plugin.json: version must be semver")
    if plugin.get("license") != "MIT":
        errs.append("plugin.json: license must be MIT")
    author = plugin.get("author") if isinstance(plugin.get("author"), dict) else {}
    if set(author) - {"name", "email", "url"}:
        errs.append("plugin.json: author may contain only name, email, url")
    if author.get("name") != "Justin Brock":
        errs.append("plugin.json: author.name must be 'Justin Brock'")
    claude_path = root / ".claude-plugin" / "plugin.json"
    if not claude_path.is_file():
        return errs + [".claude-plugin/plugin.json: missing (Claude Code manifest)"]
    claude = json.loads(claude_path.read_text(encoding="utf-8"))
    for key in ("name", "version", "description"):
        if claude.get(key) != plugin.get(key):
            errs.append(f".claude-plugin/plugin.json: {key} differs from plugin.json")
    return errs


def validate(root=ROOT):
    root = pathlib.Path(root)
    errs = []
    reg = json.loads((root / "sources" / "registry.json").read_text(encoding="utf-8"))
    id_list = [s["id"] for s in reg["sources"]]
    errs += [f"registry: duplicate id {i}" for i in sorted({i for i in id_list if id_list.count(i) > 1})]
    ids = set(id_list)
    notice = (root / "NOTICE.md").read_text(encoding="utf-8")
    readme = (root / "README.md").read_text(encoding="utf-8")
    skills = sorted((root / "skills").glob("*/SKILL.md"))
    for nested in sorted((root / "skills").glob("*/*/SKILL.md")):
        rel = nested.parent.relative_to(root).as_posix()
        errs.append(f"{rel}: nested skill; plugin loaders read only skills/<name>/SKILL.md")
    if not skills:
        errs.append("no skills found under skills/")
    for s in skills:
        errs += check_skill(s, ids, notice)
        if f"`{s.parent.name}`" not in readme:
            errs.append(f"README.md: skill `{s.parent.name}` not listed")
    errs += check_plugin(root)
    errs += scan_files(root, load_forbidden(root))
    return errs, len(skills)


def main():
    errs, n = validate()
    for e in errs:
        print("ERROR", e)
    print(f"skills={n} errors={len(errs)}")
    sys.exit(1 if errs else 0)


if __name__ == "__main__":
    main()
