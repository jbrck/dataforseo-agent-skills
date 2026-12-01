#!/usr/bin/env python3
"""Check every source in sources/registry.json for changes since it was last read.

Usage:
  python3 tools/check_sources.py                 # report only
  python3 tools/check_sources.py --update        # report and store new dates/fingerprints
  python3 tools/check_sources.py --only g-ai-features oai-bots
Statuses: SAME, CHANGED (page date or text fingerprint moved), MOVED (redirects to a new URL),
NEW (never checked), ERROR (fetch failed; stored values are kept),
MANUAL ("auto_check": false; re-read it in a browser on the same schedule).
Exit code 1 when anything is CHANGED, MOVED or ERROR, so a scheduled run can flag review.
A CHANGED source means: re-read it, then update every skill that cites it (grep for [S:<id>]).
Requests are sequential with a 2 second gap.
"""
import argparse
import datetime
import hashlib
import html as htmllib
import json
import pathlib
import re
import sys
import time
import urllib.request
import zlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
REGISTRY = ROOT / "sources" / "registry.json"
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
MONTHS = {m: i for i, m in enumerate(
    ["january", "february", "march", "april", "may", "june", "july", "august", "september",
     "october", "november", "december"], start=1)}
DATE_PATTERNS = [
    re.compile(r"Last updated (\d{4}-\d{2}-\d{2}) UTC"),
    re.compile(r'\\?"dateModified\\?"\s*:\s*\\?"(\d{4}-\d{2}-\d{2})'),
    re.compile(r'article:modified_time"\s+content="(\d{4}-\d{2}-\d{2})'),
]
MONTH_PATTERN = re.compile(r"Last updated:?\s+([A-Z][a-z]+)\s+(\d{1,2}),\s+(\d{4})")


def _gunzip(data):
    """Some servers send gzip even when it wasn't requested; decode it (a truncated stream is fine)."""
    if data[:2] == b"\x1f\x8b":
        try:
            return zlib.decompressobj(16 + zlib.MAX_WBITS).decompress(data)
        except zlib.error:
            return data
    return data


def extract_last_updated(html):
    for pat in DATE_PATTERNS:
        m = pat.search(html)
        if m:
            return m.group(1)
    m = MONTH_PATTERN.search(html)
    if m and m.group(1).lower() in MONTHS:
        return f"{int(m.group(3)):04d}-{MONTHS[m.group(1).lower()]:02d}-{int(m.group(2)):02d}"
    return None


def visible_text(html):
    html = re.sub(r"(?is)<(script|style|noscript)\b.*?</\1>", " ", html)
    text = htmllib.unescape(re.sub(r"(?s)<[^>]+>", " ", html))
    return re.sub(r"\s+", " ", text).strip()


def fingerprint(html):
    # Long digit runs are per-request tokens (Google Help Center prints one in the page text), not content.
    text = re.sub(r"\d{15,}", "#", visible_text(html))
    return "sha256:" + hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def http_get(url, timeout=30):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.geturl(), _gunzip(resp.read()).decode("utf-8", errors="replace")


def compare(src, seen):
    if "last_updated" not in src and "fingerprint" not in src:
        return "NEW"
    if seen["final_url"] != src.get("final_url", src["url"]):
        return "MOVED"
    if src.get("last_updated") and seen["last_updated"]:
        return "SAME" if src["last_updated"] == seen["last_updated"] else "CHANGED"
    return "SAME" if src.get("fingerprint") == seen["fingerprint"] else "CHANGED"


def run(registry, fetch=http_get, today=None, update=False, only=None, delay=2.0):
    today = today or datetime.date.today().isoformat()
    rows = []
    targets = [s for s in registry["sources"] if not only or s["id"] in only]
    for i, src in enumerate(targets):
        if i and delay:
            time.sleep(delay)
        row = {"id": src["id"], "url": src["url"], "status": "ERROR", "detail": ""}
        if src.get("auto_check") is False:
            rows.append(dict(row, status="MANUAL", detail="read in a browser"))
            continue
        try:
            final_url, html = fetch(src["url"])
            seen = {"final_url": final_url, "last_updated": extract_last_updated(html),
                    "fingerprint": fingerprint(html)}
            row["status"] = compare(src, seen)
            row["detail"] = seen["last_updated"] or seen["fingerprint"]
            if row["status"] == "MOVED":
                row["detail"] = final_url
            if update:
                src.update(seen)
                src["checked_on"] = today
        except Exception as exc:  # report and keep stored values
            row["detail"] = str(exc)[:120]
        rows.append(row)
    return rows


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--registry", default=str(REGISTRY))
    ap.add_argument("--update", action="store_true")
    ap.add_argument("--only", nargs="*")
    a = ap.parse_args()
    path = pathlib.Path(a.registry)
    registry = json.loads(path.read_text(encoding="utf-8"))
    rows = run(registry, update=a.update, only=a.only)
    for r in rows:
        print(f'{r["status"]:<8} {r["id"]:<28} {r["detail"]}')
    if a.update:
        path.write_text(json.dumps(registry, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    flagged = [r for r in rows if r["status"] in ("CHANGED", "MOVED", "ERROR")]
    print(f"checked={len(rows)} flagged={len(flagged)}")
    sys.exit(1 if flagged else 0)


if __name__ == "__main__":
    main()
