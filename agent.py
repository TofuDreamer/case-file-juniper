#!/usr/bin/env python3
"""Multi-step agent baseline: Savant with search tools instead of the whole archive.

This is the stronger baseline a skeptic would ask for. The model never sees the
archive at once; it can call tools as many times as it likes (up to --steps):

  search(query, limit)                    BM25 keyword search over all records
  read_day(date)                          every record on one day
  list_records(collection, start, end, contains)   filter by collection and dates

It must finish with the same JSON shape as ask.py, so grade.py scores it the
same way. Results go to results/<qid>.agent.json.

Usage: python3 agent.py --q Q1_sleep,Q5_drift --key-file ../.subq_key
"""
import argparse
import json
import math
import os
import re
import sys
import time
import urllib.error
import urllib.request
from collections import Counter, defaultdict

import ask

TOOLS = [
    {"type": "function", "function": {
        "name": "search", "description": "Keyword search (BM25) over every record. Returns the best matching lines.",
        "parameters": {"type": "object", "properties": {
            "query": {"type": "string"}, "limit": {"type": "integer", "description": "max lines, up to 40"}},
            "required": ["query"]}}},
    {"type": "function", "function": {
        "name": "read_day", "description": "Return every record on one date (YYYY-MM-DD).",
        "parameters": {"type": "object", "properties": {"date": {"type": "string"}}, "required": ["date"]}}},
    {"type": "function", "function": {
        "name": "list_records",
        "description": "List records of one collection (messages, journal, money, calendar, health, decisions, ai, location, search, screen) "
                       "between two dates, optionally only lines containing a substring. Up to 200 lines.",
        "parameters": {"type": "object", "properties": {
            "collection": {"type": "string"}, "start": {"type": "string"}, "end": {"type": "string"},
            "contains": {"type": "string"},
            "newest_first": {"type": "boolean", "description": "return the most recent matches first"}},
            "required": ["collection"]}}},
]

SYSTEM = """You are the memory of one person. Their personal archive has about 107,000 records \
(messages, journal, money, calendar, health, decisions, location, search, screen, and conversations with AI assistants in the ai collection) from 2019-01-01 to 2026-12-14, \
one per line: UID | when | collection | who | said. You cannot see it directly; use the tools. \
You may call tools many times before answering."""


class Index:
    def __init__(self, lines):
        self.lines = lines
        self.by_day = defaultdict(list)
        for l in lines:
            self.by_day[l.split(" | ")[1][:10]].append(l)
        self.docs = [Counter(ask.TOKEN_RE.findall(l.split(" | ", 2)[-1].lower())) for l in lines]
        self.lens = [sum(d.values()) for d in self.docs]
        self.avg = sum(self.lens) / len(self.lens)
        self.df = Counter()
        for d in self.docs:
            self.df.update(d.keys())

    def search(self, query, limit=20, k1=1.5, b=0.75):
        q = ask.TOKEN_RE.findall(query.lower())
        n = len(self.docs)
        idf = {t: math.log(1 + (n - self.df[t] + 0.5) / (self.df[t] + 0.5)) for t in set(q)}
        scored = []
        for i, d in enumerate(self.docs):
            s = 0.0
            for t in q:
                tf = d.get(t)
                if tf:
                    s += idf[t] * tf * (k1 + 1) / (tf + k1 * (1 - b + b * self.lens[i] / self.avg))
            if s:
                scored.append((s, i))
        scored.sort(reverse=True)
        return [self.lines[i] for _, i in scored[:max(1, min(int(limit or 20), 40))]]

    def read_day(self, date):
        return self.by_day.get(date, [])[:200]

    def list_records(self, collection, start=None, end=None, contains=None, newest_first=False):
        out = []
        for l in (reversed(self.lines) if newest_first else self.lines):
            parts = l.split(" | ")
            if parts[2] != collection:
                continue
            day = parts[1][:10]
            if start and day < start:
                continue
            if end and day > end:
                continue
            if contains and contains.lower() not in l.lower():
                continue
            out.append(l)
            if len(out) >= 200:
                break
        return out


def post(key, body, timeout=900, retries=4):
    data = json.dumps(body).encode()
    for attempt in range(retries):
        req = urllib.request.Request(ask.API, data=data, method="POST", headers={
            "Authorization": "Bearer " + key, "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            print(f"  HTTP {e.code}: {e.read().decode(errors='replace')[:300]}", file=sys.stderr)
            if e.code in (429, 500, 502, 503, 504) and attempt < retries - 1:
                time.sleep(15 * (attempt + 1))
                continue
            raise
        except Exception as e:  # network resets
            print(f"  network error: {e}", file=sys.stderr)
            if attempt < retries - 1:
                time.sleep(15 * (attempt + 1))
                continue
            raise


def run(idx, key, qid, question, steps, effort):
    msgs = [{"role": "system", "content": SYSTEM},
            {"role": "user", "content": ask.RULES + question}]
    usage = Counter()
    calls = []
    t0 = time.time()
    final = None
    for step in range(steps + 1):
        body = {"model": ask.MODEL, "messages": msgs, "reasoning_effort": effort, "max_tokens": 32000}
        if step < steps:
            body["tools"] = TOOLS
        else:
            body["tool_choice"] = "none"
            msgs.append({"role": "user", "content": "Tool budget used up. Answer now in the required JSON."})
        resp = post(key, body)
        u = resp.get("usage") or {}
        usage["prompt_tokens"] += u.get("prompt_tokens", 0)
        usage["completion_tokens"] += u.get("completion_tokens", 0)
        m = resp["choices"][0]["message"]
        tcs = m.get("tool_calls") or []
        if not tcs:
            final = m.get("content")
            break
        msgs.append({"role": "assistant", "content": m.get("content"), "tool_calls": tcs})
        for tc in tcs:
            name = tc["function"]["name"]
            try:
                args = json.loads(tc["function"].get("arguments") or "{}")
            except Exception:
                args = {}
            if name == "search":
                out = idx.search(args.get("query", ""), args.get("limit", 20))
            elif name == "read_day":
                out = idx.read_day(args.get("date", ""))
            elif name == "list_records":
                out = idx.list_records(args.get("collection", ""), args.get("start"), args.get("end"),
                                       args.get("contains"), bool(args.get("newest_first")))
            else:
                out = ["unknown tool"]
            calls.append({"step": step, "tool": name, "args": args, "lines": len(out)})
            print(f"  step {step}: {name} {json.dumps(args)[:90]} -> {len(out)} lines")
            msgs.append({"role": "tool", "tool_call_id": tc["id"], "content": "\n".join(out) or "(no results)"})
    return {"qid": qid, "mode": "agent", "question": question, "effort": effort,
            "records_in_context": sum(c["lines"] for c in calls), "context_chars": None,
            "usage": dict(usage), "seconds": round(time.time() - t0, 1), "tool_calls": calls,
            "parsed": ask.parse_json(final), "raw": final}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--q", default="Q1_sleep,Q5_drift")
    ap.add_argument("--data", default="data")
    ap.add_argument("--out", default="results")
    ap.add_argument("--steps", type=int, default=15)
    ap.add_argument("--effort", default="high")
    ap.add_argument("--key-file", default=None)
    a = ap.parse_args()
    key = os.environ.get("SUBQ_API_KEY") or open(os.path.expanduser(a.key_file)).read().strip()
    idx = Index(ask.load_lines(os.path.join(a.data, "corpus.txt")))
    questions = json.load(open("questions.json"))
    for qid in a.q.split(","):
        print(f"[agent] {qid}")
        res = run(idx, key, qid, questions[qid]["question"], a.steps, a.effort)
        path = os.path.join(a.out, f"{qid}.agent.json")
        json.dump(res, open(path, "w"), indent=1, ensure_ascii=False)
        print(f"  -> {path} tool calls={len(res['tool_calls'])} usage={res['usage']} {res['seconds']}s")


if __name__ == "__main__":
    main()
