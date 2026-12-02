import io
import json
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import dfs_api as d  # noqa: E402

OK = {"status_code": 20000, "status_message": "Ok.", "cost": 0.03, "tasks": [
    {"id": "t1", "status_code": 20000, "status_message": "Ok.", "cost": 0.03, "result": [{
        "model_name": "gpt-4.1-mini-2025-04-14", "web_search": True, "items": [
            {"type": "reasoning", "sections": [{"type": "summary_text", "text": "thinking"}]},
            {"type": "message", "sections": [
                {"type": "text", "text": "Acme and Beta are good picks.",
                 "annotations": [{"title": "A", "url": "https://acme.example/pricing"},
                                 {"title": "B", "url": "https://beta.example/"},
                                 {"title": "A again", "url": "https://acme.example/pricing"}]},
                {"type": "text", "text": "Acme is cheaper.", "annotations": None}]}]}]}]}


def test_urls_and_auth():
    assert d.base_url(False) == "https://api.dataforseo.com/v3/"
    assert d.base_url(True) == "https://sandbox.dataforseo.com/v3/"
    assert d.auth_header("login", "password") == "Basic bG9naW46cGFzc3dvcmQ="
    assert d.llm_path("chatgpt") == "ai_optimization/chat_gpt/llm_responses/live"
    assert d.llm_path("perplexity", "models") == "ai_optimization/perplexity/llm_responses/models"
    with pytest.raises(ValueError):
        d.llm_path("bing")


def test_credentials_prefer_login_and_accept_username_alias(monkeypatch):
    monkeypatch.delenv("DATAFORSEO_USERNAME", raising=False)
    monkeypatch.setenv("DATAFORSEO_LOGIN", "login")
    monkeypatch.setenv("DATAFORSEO_PASSWORD", "password")
    assert d.credentials() == d.auth_header("login", "password")
    monkeypatch.setenv("DATAFORSEO_USERNAME", "other")
    assert d.credentials() == d.auth_header("login", "password")
    monkeypatch.delenv("DATAFORSEO_LOGIN")
    assert d.credentials() == d.auth_header("other", "password")
    monkeypatch.delenv("DATAFORSEO_USERNAME")
    with pytest.raises(SystemExit):
        d.credentials()


def test_check_accepts_ok_and_rejects_errors():
    assert d.check(OK) == OK["tasks"]
    with pytest.raises(d.DfsError, match="40100"):
        d.check({"status_code": 40100, "status_message": "You are not authorized", "tasks": []})
    bad_task = {"status_code": 20000, "tasks": [{"id": "t", "status_code": 40501, "status_message": "Invalid Field"}]}
    with pytest.raises(d.DfsError, match="40501"):
        d.check(bad_task)


def test_llm_task_validates_prompt():
    assert d.llm_task("What is Acme?", "gpt-4.1-mini", web_search=True, country="US") == {
        "user_prompt": "What is Acme?", "model_name": "gpt-4.1-mini", "web_search": True,
        "web_search_country_iso_code": "US"}
    assert d.llm_task("q", "m", web_search=False) == {"user_prompt": "q", "model_name": "m", "web_search": False}
    with pytest.raises(ValueError, match="500"):
        d.llm_task("x" * 501, "m")
    with pytest.raises(ValueError, match="placeholder"):
        d.llm_task("Best [category] tools?", "m")


def test_to_answer_extracts_text_and_dedupes_urls():
    raw = {"prompt_id": "cat-1", "run": 2, "engine": "chatgpt", "captured_on": "2026-11-28", "response": OK}
    assert d.to_answer(raw) == {
        "prompt_id": "cat-1", "engine": "chatgpt-api", "method": "api", "via": "dataforseo",
        "model": "gpt-4.1-mini-2025-04-14", "run": 2, "captured_on": "2026-11-28",
        "text": "Acme and Beta are good picks.\n\nAcme is cheaper.",
        "cited_urls": ["https://acme.example/pricing", "https://beta.example/"]}


def test_to_answer_skips_empty_text():
    resp = json.loads(json.dumps(OK))
    resp["tasks"][0]["result"][0]["items"][1]["sections"] = [{"type": "text", "text": None, "annotations": []}]
    assert d.to_answer({"prompt_id": "p", "run": 1, "engine": "perplexity", "captured_on": "x",
                        "response": resp}) is None


def test_run_llm_loops_and_stops_at_budget():
    prompts = [{"id": "a", "prompt": "What is Acme?"}, {"id": "b", "prompt": "Acme pricing?"}]
    calls = []

    def post(path, task):
        calls.append((path, task["user_prompt"]))
        return OK
    lines, spent = d.run_llm(post, prompts, "chatgpt", "gpt-4.1-mini", runs=2, budget=1.0, gap=0,
                             captured_on="2026-11-28")
    assert len(lines) == 4 and [(x["prompt_id"], x["run"]) for x in lines] == [("a", 1), ("a", 2), ("b", 1), ("b", 2)]
    assert round(spent, 2) == 0.12 and calls[0][0] == "ai_optimization/chat_gpt/llm_responses/live"
    lines, spent = d.run_llm(post, prompts, "chatgpt", "m", runs=2, budget=0.05, gap=0, captured_on="x")
    assert len(lines) == 2 and round(spent, 2) == 0.06


def test_balance_from_user_data():
    resp = {"status_code": 20000, "tasks": [{"status_code": 20000, "result": [
        {"login": "me", "money": {"total": 50.0, "balance": 12.5}}]}]}
    assert d.balance(resp) == {"login": "me", "balance": 12.5, "total": 50.0}


class FakeResp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def test_call_posts_task_array_with_basic_auth():
    seen = {}

    def opener(req, timeout):
        seen.update(auth=req.get_header("Authorization"), url=req.full_url, data=json.loads(req.data))
        return FakeResp(json.dumps(OK).encode())
    out = d.call("serp/google/organic/live/advanced", "Basic X", task={"keyword": "acme"}, sandbox=True,
                 opener=opener)
    assert out == OK
    assert seen == {"auth": "Basic X", "url": "https://sandbox.dataforseo.com/v3/serp/google/organic/live/advanced",
                    "data": [{"keyword": "acme"}]}


def test_country_is_recorded_on_raw_lines_and_answers():
    lines, _ = d.run_llm(lambda path, task: OK, [{"id": "a", "prompt": "Best CRM?"}], "chatgpt", "m", runs=1,
                         budget=1.0, country="GB", gap=0, captured_on="x")
    assert lines[0]["country"] == "GB"
    assert d.to_answer(lines[0])["country"] == "GB"
    lines, _ = d.run_llm(lambda path, task: OK, [{"id": "a", "prompt": "Best CRM?"}], "chatgpt", "m", runs=1,
                         budget=1.0, gap=0, captured_on="x")
    assert "country" not in lines[0] and "country" not in d.to_answer(lines[0])


def test_country_refused_where_it_would_not_apply():
    import pytest
    with pytest.raises(ValueError, match="no web search country"):
        d.run_llm(lambda path, task: OK, [{"id": "a", "prompt": "x"}], "gemini", "m", country="GB", gap=0)
    with pytest.raises(ValueError, match="needs web search"):
        d.run_llm(lambda path, task: OK, [{"id": "a", "prompt": "x"}], "chatgpt", "m", web_search=False,
                  country="GB", gap=0)


def test_to_answer_keeps_fan_out_queries():
    resp = json.loads(json.dumps(OK))
    resp["tasks"][0]["result"][0]["fan_out_queries"] = ["best crm for agencies 2026", " best crm for agencies 2026 ",
                                                        "acme vs beta pricing", "", None]
    ans = d.to_answer({"prompt_id": "p", "run": 1, "engine": "chatgpt", "captured_on": "x", "response": resp})
    assert ans["fan_out_queries"] == ["best crm for agencies 2026", "acme vs beta pricing"]
    resp["tasks"][0]["result"][0]["fan_out_queries"] = None
    assert "fan_out_queries" not in d.to_answer({"prompt_id": "p", "run": 1, "engine": "chatgpt", "captured_on": "x",
                                                 "response": resp})
