#!/usr/bin/env python3
"""Call DataForSEO API v3, track spend, and turn LLM responses into ai-answer-audit lines. Stdlib only.

Usage:
  python3 dfs_api.py balance [--sandbox]
  python3 dfs_api.py post serp/google/organic/live/advanced \
      --task '{"keyword": "crm for nonprofits", "location_code": 2840, "language_code": "en"}' [--sandbox]
  python3 dfs_api.py models --engine chatgpt
  python3 dfs_api.py llm --engine chatgpt --model gpt-4.1-mini --prompts aeo/prompts.json --runs 3 \
      --budget 2.00 --out aeo/dfs/chatgpt-raw.jsonl [--no-web-search] [--country US] [--sandbox]
  python3 dfs_api.py answers --raw aeo/dfs/chatgpt-raw.jsonl >> aeo/answers.jsonl
Auth: HTTP Basic with the API login and API password from the dashboard's API Access tab, read
from DATAFORSEO_LOGIN and DATAFORSEO_PASSWORD, the names the official MCP server reads.
DATAFORSEO_USERNAME still works as an alias for DATAFORSEO_LOGIN.
--sandbox sends to sandbox.dataforseo.com: free, same response structure, dummy data. Live
endpoints take one task per call. Success is status_code 20000 at the top level and per task.
"llm" waits 2 s between calls and stops before a call once spend reaches --budget (USD).
"""
import argparse
import base64
import datetime
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request

ENGINES = {"chatgpt": "chat_gpt", "claude": "claude", "gemini": "gemini", "perplexity": "perplexity"}
OK_CODE = 20000
MAX_PROMPT = 500
COUNTRY_ENGINES = {"chatgpt", "claude", "perplexity"}  # Gemini's endpoint documents no web search country
PLACEHOLDER = re.compile(r"\[[^\]]+\]")


class DfsError(RuntimeError):
    pass


def base_url(sandbox):
    return "https://sandbox.dataforseo.com/v3/" if sandbox else "https://api.dataforseo.com/v3/"


def auth_header(login, password):
    return "Basic " + base64.b64encode(f"{login}:{password}".encode()).decode()


def llm_path(engine, kind="live"):
    if engine not in ENGINES:
        raise ValueError(f"engine must be one of {', '.join(ENGINES)}")
    return f"ai_optimization/{ENGINES[engine]}/llm_responses/{kind}"


def check(resp):
    if resp.get("status_code") != OK_CODE:
        raise DfsError(f"{resp.get('status_code')} {resp.get('status_message')}")
    for t in resp.get("tasks") or []:
        if t.get("status_code") != OK_CODE:
            raise DfsError(f"task {t.get('id')}: {t.get('status_code')} {t.get('status_message')}")
    return resp.get("tasks") or []


def llm_task(prompt, model, web_search=True, country=None):
    if len(prompt) > MAX_PROMPT:
        raise ValueError(f"prompt is over {MAX_PROMPT} characters")
    if PLACEHOLDER.search(prompt):
        raise ValueError(f"prompt still has a [placeholder]: {prompt!r}")
    task = {"user_prompt": prompt, "model_name": model, "web_search": bool(web_search)}
    if web_search and country:
        task["web_search_country_iso_code"] = country
    return task


def call(path, auth, task=None, sandbox=False, opener=urllib.request.urlopen, timeout=300):
    data = json.dumps([task]).encode() if task is not None else None
    req = urllib.request.Request(base_url(sandbox) + path.strip("/"), data=data, method="POST" if data else "GET",
                                 headers={"Authorization": auth, "Content-Type": "application/json"})
    try:
        with opener(req, timeout=timeout) as resp:
            return json.loads(resp.read())
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", "replace")
        try:
            return json.loads(raw)
        except ValueError:
            raise DfsError(f"HTTP {exc.code}: {raw[:300]}") from None


def balance(resp):
    result = check(resp)[0]["result"][0]
    money = result.get("money") or {}
    return {"login": result.get("login"), "balance": money.get("balance"), "total": money.get("total")}


def to_answer(raw):
    result = (check(raw["response"])[0].get("result") or [{}])[0]
    texts, urls = [], []
    for item in result.get("items") or []:
        if item.get("type") != "message":
            continue
        for sec in item.get("sections") or []:
            if sec.get("type") == "text" and sec.get("text"):
                texts.append(sec["text"].strip())
            for ann in sec.get("annotations") or []:
                if ann.get("url") and ann["url"] not in urls:
                    urls.append(ann["url"])
    if not texts:
        return None
    fan_out = []
    for q in result.get("fan_out_queries") or []:
        if isinstance(q, str) and q.strip() and q.strip() not in fan_out:
            fan_out.append(q.strip())
    extra = ({"country": raw["country"]} if raw.get("country") else {}) | ({"fan_out_queries": fan_out} if fan_out else {})
    return {"prompt_id": raw["prompt_id"], "engine": raw["engine"] + "-api", "method": "api", "via": "dataforseo",
            "model": result.get("model_name"), "run": raw["run"], "captured_on": raw["captured_on"],
            "text": "\n\n".join(texts), "cited_urls": urls} | extra


def run_llm(post, prompts, engine, model, runs=3, budget=1.0, web_search=True, country=None, gap=2.0,
            captured_on=None):
    path, lines, spent = llm_path(engine), [], 0.0
    if country and engine not in COUNTRY_ENGINES:
        raise ValueError(f"{engine} has no web search country setting; run it without --country")
    if country and not web_search:
        raise ValueError("--country needs web search on")
    tasks = [(p["id"], llm_task(p["prompt"], model, web_search, country)) for p in prompts]
    for pid, task in tasks:
        for run in range(1, runs + 1):
            if spent >= budget:
                return lines, spent
            resp = post(path, task)
            check(resp)
            spent += float(resp.get("cost") or 0)
            line = {"prompt_id": pid, "run": run, "engine": engine, "model": model,
                    "captured_on": captured_on, "response": resp}
            if country and web_search:
                line["country"] = country
            lines.append(line)
            time.sleep(gap)
    return lines, spent


def credentials():
    login = os.environ.get("DATAFORSEO_LOGIN") or os.environ.get("DATAFORSEO_USERNAME")
    password = os.environ.get("DATAFORSEO_PASSWORD")
    if not (login and password):
        sys.exit("DATAFORSEO_LOGIN and DATAFORSEO_PASSWORD must be set")
    return auth_header(login, password)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("balance")
    p = sub.add_parser("post")
    p.add_argument("path")
    p.add_argument("--task", required=True)
    m = sub.add_parser("models")
    m.add_argument("--engine", required=True, choices=list(ENGINES))
    lm = sub.add_parser("llm")
    lm.add_argument("--engine", required=True, choices=list(ENGINES))
    lm.add_argument("--model", required=True)
    lm.add_argument("--prompts", required=True)
    lm.add_argument("--runs", type=int, default=3)
    lm.add_argument("--budget", type=float, required=True)
    lm.add_argument("--out", required=True)
    lm.add_argument("--no-web-search", action="store_true")
    lm.add_argument("--country")
    an = sub.add_parser("answers")
    an.add_argument("--raw", required=True)
    for sp in (b, p, m, lm):
        sp.add_argument("--sandbox", action="store_true")
    a = ap.parse_args()
    try:
        if a.cmd == "answers":
            kept = skipped = 0
            with open(a.raw, encoding="utf-8") as f:
                for line in f:
                    ans = to_answer(json.loads(line)) if line.strip() else None
                    if ans:
                        print(json.dumps(ans, ensure_ascii=False))
                        kept += 1
                    elif line.strip():
                        skipped += 1
            print(f"answers={kept} skipped_empty={skipped}", file=sys.stderr)
            return
        auth = credentials()
        if a.cmd == "balance":
            print(json.dumps(balance(call("appendix/user_data", auth, sandbox=a.sandbox))))
        elif a.cmd == "post":
            resp = call(a.path, auth, task=json.loads(a.task), sandbox=a.sandbox)
            check(resp)
            print(json.dumps(resp, indent=2))
            print(f"cost_usd={resp.get('cost')}", file=sys.stderr)
        elif a.cmd == "models":
            print(json.dumps(call(llm_path(a.engine, "models"), auth, sandbox=a.sandbox), indent=2))
        else:
            with open(a.prompts, encoding="utf-8") as f:
                doc = json.load(f)
            prompts = doc["prompts"]
            country = a.country or doc.get("country")  # prompt_matrix.py files carry their country
            today = datetime.date.today().isoformat()
            lines, spent = run_llm(lambda path, task: call(path, auth, task=task, sandbox=a.sandbox), prompts,
                                   a.engine, a.model, a.runs, a.budget, not a.no_web_search, country,
                                   captured_on=today)
            with open(a.out, "a", encoding="utf-8") as f:
                for line in lines:
                    f.write(json.dumps(line, ensure_ascii=False) + "\n")
            planned = len(prompts) * a.runs
            print(f"calls={len(lines)} planned={planned} spent_usd={spent:.4f}", file=sys.stderr)
            if len(lines) < planned:
                sys.exit(f"stopped at budget {a.budget}; {planned - len(lines)} calls not made")
    except (DfsError, ValueError) as exc:
        sys.exit(str(exc))


if __name__ == "__main__":
    main()
