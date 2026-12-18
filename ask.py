#!/usr/bin/env python3
"""Ask questions over the whole archive with SubQ Savant.

Two modes, same model, same questions:
  full  - the entire archive goes into one request (millions of tokens).
  rag   - a classic retrieval baseline: BM25 picks the most relevant lines
          until a small budget is filled, and only those are sent.

Answers come back as JSON with verbatim quotes and record UIDs, which
grade.py checks against the archive and the planted ground truth.

Usage:
  python3 ask.py --mode full --q all
  python3 ask.py --mode rag --q Q1_sleep
Needs SUBQ_API_KEY in the environment, or a key file via --key-file.
Standard library only.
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
from collections import Counter

API = "https://api.subq.ai/v1/chat/completions"
MODEL = "subq-savant-1.4"

SYSTEM = """You are the memory of one person. Below is their personal archive \
({kinds}), from {first} to {last}. Each line is one record:

UID | when | collection | who | said

=== ARCHIVE START ===
{archive}
=== ARCHIVE END ==="""

# --style facts: the archive is the person's own record and the answer only lays it out.
FACTS = """- Show, do not judge. The "answer" states only what the records show, with dates and numbers, \
in the second person ("Your records show ..."). Do not evaluate the person, do not diagnose, \
do not interpret health readings medically, do not give advice or tell them what to do, \
and do not guess at feelings or motives. Put records side by side and let the person draw \
the conclusion. If something is absent from the records (for example, no message telling \
anyone), you may say that it is absent.
"""

# Rules go after the archive, in the user turn, so the archive stays an identical
# prefix across questions and is served from the prompt cache.
RULES = """Rules:
- Answer only from the archive. If the archive does not support something, say so.
- Look across every kind of record and the whole time span. The important evidence is often in a different \
collection than the obvious one, and the person rarely names the cause of their own problems.
- Every finding must cite at least one record in its own "citations" list, even if the same records also appear in "links". For each citation give the UID and a short quote copied \
character for character from that record's "said" text. Never paraphrase inside a quote. \
Copy the UID exactly as it appears at the start of that same line; never work a UID out from a \
date or a neighbouring record.
- Relations between records are almost never written down. Find them. In "links", connect \
records that belong to the same story even when they sit years apart in different collections: \
a payment and the fight it caused, a promise and the event that ended it, a stated reason and \
the evidence that proved it wrong. Each link names two UIDs and one relation from: \
caused, led_to, outcome_of, contradicts, reverses, repeats, same_story. Give 4-12 links per answer, \
favouring the ones that span the longest time and cross collections.
- Reply with JSON only, in this shape:
{"answer": "plain-language answer, 3-8 sentences, with dates and numbers",
  "findings": [{"claim": "one specific claim", "citations": [{"uid": "...", "quote": "..."}]}],
  "links": [{"from_uid": "...", "to_uid": "...", "relation": "led_to", "why": "one short sentence"}]}

Question: """

RESPONSE_FORMAT = {
    "type": "json_schema",
    "json_schema": {
        "name": "grounded_answer",
        "schema": {
            "type": "object",
            "properties": {
                "answer": {"type": "string"},
                "findings": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "claim": {"type": "string"},
                            "citations": {
                                "type": "array",
                                "items": {
                                    "type": "object",
                                    "properties": {"uid": {"type": "string"}, "quote": {"type": "string"}},
                                    "required": ["uid", "quote"],
                                },
                            },
                        },
                        "required": ["claim", "citations"],
                    },
                },
            },
            "required": ["answer", "findings"],
        },
    },
}


_SCHEMA = RESPONSE_FORMAT["json_schema"]["schema"]
_SCHEMA["properties"]["links"] = {
    "type": "array",
    "items": {
        "type": "object",
        "properties": {"from_uid": {"type": "string"}, "to_uid": {"type": "string"},
                       "relation": {"type": "string"}, "why": {"type": "string"}},
        "required": ["from_uid", "to_uid", "relation", "why"],
    },
}
_SCHEMA["required"] = ["answer", "findings", "links"]


def load_lines(path):
    with open(path) as f:
        return [l.rstrip("\n") for l in f if l.strip()]


TOKEN_RE = re.compile(r"[a-z0-9]+")


def bm25_select(lines, query, budget_chars, k1=1.5, b=0.75):
    docs = [TOKEN_RE.findall(l.split(" | ", 2)[-1].lower()) for l in lines]
    q = TOKEN_RE.findall(query.lower())
    df = Counter()
    for d in docs:
        for t in set(d):
            df[t] += 1
    n = len(docs)
    avg = sum(len(d) for d in docs) / n
    idf = {t: math.log(1 + (n - df[t] + 0.5) / (df[t] + 0.5)) for t in set(q)}
    scores = []
    for i, d in enumerate(docs):
        tf = Counter(d)
        s = 0.0
        for t in q:
            if tf[t]:
                s += idf[t] * tf[t] * (k1 + 1) / (tf[t] + k1 * (1 - b + b * len(d) / avg))
        if s > 0:
            scores.append((s, i))
    scores.sort(reverse=True)
    picked, used = [], 0
    for s, i in scores:
        if used + len(lines[i]) + 1 > budget_chars:
            break
        picked.append(i)
        used += len(lines[i]) + 1
    return [lines[i] for i in sorted(picked)]


def call(key, messages, effort, cache_key, timeout=1800, retries=4):
    body = {"model": MODEL, "messages": messages, "reasoning_effort": effort,
            "max_tokens": 64000, "response_format": RESPONSE_FORMAT,
            "prompt_cache_key": cache_key}
    data = json.dumps(body).encode()
    for attempt in range(retries):
        req = urllib.request.Request(API, data=data, method="POST", headers={
            "Authorization": "Bearer " + key, "Content-Type": "application/json"})
        t0 = time.time()
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                out = json.load(r)
            out["_seconds"] = round(time.time() - t0, 1)
            return out
        except urllib.error.HTTPError as e:
            msg = e.read().decode(errors="replace")[:500]
            print(f"  HTTP {e.code}: {msg}", file=sys.stderr)
            if e.code in (429, 500, 502, 503, 504) and attempt < retries - 1:
                time.sleep(20 * (attempt + 1))
                continue
            raise
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            print(f"  network error: {e}", file=sys.stderr)
            if attempt < retries - 1:
                time.sleep(20 * (attempt + 1))
                continue
            raise


def parse_json(text):
    if text is None:
        return None
    text = text.strip()
    m = re.search(r"\{.*\}", text, re.S)
    try:
        return json.loads(m.group(0) if m else text)
    except Exception:
        return None


def auto_questions(lines, kinds_count, bank_path=None):
    """Pick questions that fit what was imported: which kinds of record, and how long a span."""
    import datetime as _dt
    bank = json.load(open(bank_path or os.path.join(os.path.dirname(os.path.abspath(__file__)), "question_bank.json")))
    d0 = _dt.date.fromisoformat(lines[0].split(" | ")[1][:10])
    d1 = _dt.date.fromisoformat(lines[-1].split(" | ")[1][:10])
    days = (d1 - d0).days
    have = set(kinds_count)
    out = {}
    for qid, q in bank.items():
        if qid.startswith("_"):
            continue
        if days < q.get("min_days", 0):
            continue
        if "any" in q["needs"] or have & set(q["needs"]):
            out[qid] = {"question": q["question"]}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["full", "rag"], default="full")
    ap.add_argument("--q", default="all", help="question id from questions.json, or 'all'")
    ap.add_argument("--data", default="data")
    ap.add_argument("--out", default="results")
    ap.add_argument("--effort", default="high", choices=["low", "high", "max"])
    ap.add_argument("--rag-chars", type=int, default=120000, help="retrieval budget (~30k tokens)")
    ap.add_argument("--key-file", default=None)
    ap.add_argument("--dry-run", action="store_true", help="build prompts, print sizes, call nothing")
    ap.add_argument("--questions", default="questions.json", help="a questions file, or 'auto' to pick from question_bank.json by what the archive holds")
    ap.add_argument("--style", choices=["answer", "facts"], default="answer",
                    help="facts: only lay out what the records show, no judgment or advice")
    a = ap.parse_args()

    key = os.environ.get("SUBQ_API_KEY")
    if not key and a.key_file:
        key = open(os.path.expanduser(a.key_file)).read().strip()
    if not key and not a.dry_run:
        sys.exit("Set SUBQ_API_KEY or pass --key-file")

    lines = load_lines(os.path.join(a.data, "corpus.txt"))
    kinds_count = Counter(l.split(" | ")[2] for l in lines if l.count(" | ") >= 4)
    kinds = ", ".join(f"{k} {n:,}" for k, n in kinds_count.most_common())
    if a.questions == "auto":
        questions = auto_questions(lines, kinds_count)
        os.makedirs(a.out, exist_ok=True)
        with open(os.path.join(a.out, "questions.json"), "w") as f:
            json.dump(questions, f, indent=1, ensure_ascii=False)
        print("auto questions:", ", ".join(questions))
    else:
        questions = json.load(open(a.questions))
    ids = list(questions) if a.q == "all" else a.q.split(",")
    os.makedirs(a.out, exist_ok=True)
    first, last = lines[0].split(" | ")[1][:10], lines[-1].split(" | ")[1][:10]

    for qid in ids:
        question = questions[qid]["question"]
        if a.mode == "full":
            ctx = lines
        else:
            ctx = bm25_select(lines, question, a.rag_chars)
        system = SYSTEM.format(kinds=kinds, first=first, last=last, archive="\n".join(ctx))
        messages = [{"role": "system", "content": system}, {"role": "user", "content": (RULES.replace("Question: ", FACTS + "Question: ") if a.style == "facts" else RULES) + question}]
        print(f"[{a.mode}] {qid}: {len(ctx):,} records, {len(system):,} chars in context")
        if a.dry_run:
            continue
        base = os.path.basename(os.path.normpath(a.data))
        cache_key = f"archive-{base}" if a.mode == "full" else f"rag-{base}-{qid}"
        resp = call(key, messages, a.effort, cache_key)
        msg = resp["choices"][0]["message"]
        result = {
            "qid": qid, "mode": a.mode, "question": question, "effort": a.effort,
            "records_in_context": len(ctx), "context_chars": len(system),
            "usage": resp.get("usage"), "seconds": resp.get("_seconds"),
            "finish_reason": resp["choices"][0].get("finish_reason"),
            "parsed": parse_json(msg.get("content")), "raw": msg.get("content"),
            "reasoning": msg.get("reasoning"),
        }
        path = os.path.join(a.out, f"{qid}.{a.mode}.json")
        with open(path, "w") as f:
            json.dump(result, f, indent=1, ensure_ascii=False)
        u = resp.get("usage") or {}
        print(f"  -> {path}  prompt_tokens={u.get('prompt_tokens')} "
              f"cached={((u.get('prompt_tokens_details') or {}).get('cached_tokens'))} "
              f"completion={u.get('completion_tokens')}  {resp.get('_seconds')}s")


if __name__ == "__main__":
    main()
