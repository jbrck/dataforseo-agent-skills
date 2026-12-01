import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import check_sources as c  # noqa: E402


def test_last_updated_google_style():
    html = "<p>Last updated 2025-12-10 UTC.</p>"
    assert c.extract_last_updated(html) == "2025-12-10"


def test_last_updated_json_ld_date_modified():
    html = '<script>{"@type":"Article","dateModified":"2026-11-04T22:38:08Z"}</script>'
    assert c.extract_last_updated(html) == "2026-11-04"


def test_last_updated_escaped_json():
    html = r'{\"dateModified\":\"2026-11-12T20:36:51.843Z\"}'
    assert c.extract_last_updated(html) == "2026-11-12"


def test_last_updated_month_name_style():
    assert c.extract_last_updated("<div>Last updated: November 24, 2026</div>") == "2026-11-24"


def test_last_updated_meta_modified_time():
    html = '<meta property="article:modified_time" content="2026-10-01T08:00:00+00:00">'
    assert c.extract_last_updated(html) == "2026-10-01"


def test_last_updated_missing():
    assert c.extract_last_updated("<p>Updated over 3 weeks ago</p>") is None


def test_visible_text_drops_scripts_and_tags():
    html = "<html><head><style>p{}</style><script>var x=1</script></head><body><p>Hello</p>  <b>world</b></body></html>"
    assert c.visible_text(html) == "Hello world"


def test_fingerprint_ignores_whitespace_changes():
    assert c.fingerprint("<p>a  b</p>") == c.fingerprint("<p>a b</p>\n")


def test_compare_statuses():
    src = {"url": "https://x/a", "last_updated": "2026-01-01", "fingerprint": "sha256:1"}
    assert c.compare(src, {"final_url": "https://x/a", "last_updated": "2026-01-01", "fingerprint": "sha256:2"}) == "SAME"
    assert c.compare(src, {"final_url": "https://x/a", "last_updated": "2026-02-01", "fingerprint": "sha256:1"}) == "CHANGED"
    assert c.compare(src, {"final_url": "https://x/b", "last_updated": "2026-01-01", "fingerprint": "sha256:1"}) == "MOVED"
    nodate = {"url": "https://x/a", "last_updated": None, "fingerprint": "sha256:1"}
    assert c.compare(nodate, {"final_url": "https://x/a", "last_updated": None, "fingerprint": "sha256:1"}) == "SAME"
    assert c.compare(nodate, {"final_url": "https://x/a", "last_updated": None, "fingerprint": "sha256:9"}) == "CHANGED"
    assert c.compare({"url": "https://x/a"}, {"final_url": "https://x/a", "last_updated": None,
                                               "fingerprint": "sha256:9"}) == "NEW"


def test_run_updates_registry_and_reports(tmp_path):
    reg = {"sources": [
        {"id": "a", "url": "https://x/a", "last_updated": "2026-01-01", "fingerprint": "sha256:old"},
        {"id": "b", "url": "https://x/b"},
        {"id": "c", "url": "https://x/c"},
    ]}
    pages = {"https://x/a": ("https://x/a", "<p>Last updated 2026-03-01 UTC.</p>"),
             "https://x/b": ("https://x/b", "<p>hello</p>")}

    def fetch(url):
        if url not in pages:
            raise OSError("HTTP Error 403: Forbidden")
        return pages[url]

    rows = c.run(reg, fetch=fetch, today="2026-11-28", update=True, delay=0)
    assert [(r["id"], r["status"]) for r in rows] == [("a", "CHANGED"), ("b", "NEW"), ("c", "ERROR")]
    a = reg["sources"][0]
    assert a["last_updated"] == "2026-03-01" and a["checked_on"] == "2026-11-28"
    assert "checked_on" not in reg["sources"][2]  # errors never overwrite stored values
    json.dumps(reg)  # still serializable


def test_run_without_update_leaves_registry(tmp_path):
    reg = {"sources": [{"id": "a", "url": "https://x/a", "last_updated": "2026-01-01"}]}
    c.run(reg, fetch=lambda u: (u, "<p>Last updated 2026-03-01 UTC.</p>"), today="2026-11-28",
          update=False, delay=0)
    assert reg["sources"][0]["last_updated"] == "2026-01-01"


def test_manual_sources_are_not_fetched():
    reg = {"sources": [{"id": "m", "url": "https://x/m", "auto_check": False}]}

    def fetch(url):
        raise AssertionError("must not fetch")
    rows = c.run(reg, fetch=fetch, today="2026-11-28", update=True, delay=0)
    assert rows == [{"id": "m", "url": "https://x/m", "status": "MANUAL", "detail": "read in a browser"}]


def test_fingerprint_ignores_per_request_tokens():
    a = "<p>Main menu 12740747372219290804 true</p><p>Limit 2026 is 25000 rows</p>"
    b = "<p>Main menu 17224596710045412765 true</p><p>Limit 2026 is 25000 rows</p>"
    assert c.fingerprint(a) == c.fingerprint(b)
    assert c.fingerprint(a) != c.fingerprint(a.replace("25000", "50000"))


def test_unrequested_gzip_is_decoded():
    import gzip
    page = "<p>Release 30.1</p>".encode()
    assert c._gunzip(gzip.compress(page)) == page
    assert c._gunzip(gzip.compress(page * 500)[:200]).startswith(b"<p>Release 30.1</p>")
    assert c._gunzip(page) == page
