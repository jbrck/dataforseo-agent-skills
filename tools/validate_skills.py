#!/usr/bin/env python3
"""Validate every skill in skills/<category>/ before a commit.

Usage:
  python3 tools/validate_skills.py            # from the repo root; exit 1 on any error
Checks:
  - frontmatter: name == folder, description starts "Use when", ends ".", <= 60 chars,
    semver version, author 'Justin Brock (jbrck)', license MIT
  - body has a "## Sources" heading and at least one [S:<id>] citation; every id exists in
    sources/registry.json
  - metadata.provenance entries ({repo, path, use}) name a repo that NOTICE.md credits
  - a skill with scripts/*.py has at least one scripts/test_*.py
  - README.md lists every skill as `name`; skill names are unique across categories
  - no em dashes in SKILL.md, README.md, NOTICE.md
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
AUTHOR = "Justin Brock (jbrck)"
GENERIC_FORBIDDEN = [
    r"/home/[a-z0-9_-]+/",
    r"/mnt/[a-z]",
    r"\b100\.(6[4-9]|[7-9]\d|1[01]\d|12[0-7])\.\d{1,3}\.\d{1,3}\b",
    r"\b(sk-|ghp_|gho_|AIza)[A-Za-z0-9_-]{16,}",
]
SKIP_PARTS = {".git", ".local", "__pycache__", ".pytest_cache"}
TEXT_SUFFIXES = {".md", ".py", ".json", ".jsonl", ".txt", ".yml", ".yaml", ".csv", ""}
EM_DASH = "\u2014"


def frontmatter(text):
    if not text.startswith("---\n"):
        raise ValueError("no frontmatter")
    end = text.index("\n---\n", 4)
    return yaml.safe_load(text[4:end]) or {}, text[end + 5:]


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
    if not SEMVER.match(str(fm.get("version", ""))):
        errs.append(f"{name}: version must be semver")
    if fm.get("author") != AUTHOR:
        errs.append(f"{name}: author must be {AUTHOR!r}")
    if fm.get("license") != "MIT":
        errs.append(f"{name}: license must be MIT")
    if "\n## Sources" not in "\n" + body:
        errs.append(f"{name}: missing '## Sources' section")
    cited = set(CITE.findall(body))
    if not cited:
        errs.append(f"{name}: no [S:<id>] citations")
    for cid in sorted(cited - ids):
        errs.append(f"{name}: unknown source id [S:{cid}]")
    for p in ((fm.get("metadata") or {}).get("provenance") or []):
        if not isinstance(p, dict) or not {"repo", "path", "use"} <= set(p):
            errs.append(f"{name}: provenance entries need repo, path, use")
        elif p["repo"] not in notice:
            errs.append(f"{name}: provenance repo {p['repo']} not credited in NOTICE.md")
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
    skills = sorted((root / "skills").glob("*/*/SKILL.md"))
    if not skills:
        errs.append("no skills found under skills/")
    names = [s.parent.name for s in skills]
    errs += [f"duplicate skill name {n}" for n in sorted({n for n in names if names.count(n) > 1})]
    for s in skills:
        errs += check_skill(s, ids, notice)
        if f"`{s.parent.name}`" not in readme:
            errs.append(f"README.md: skill `{s.parent.name}` not listed")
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
