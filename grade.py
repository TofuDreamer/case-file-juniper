#!/usr/bin/env python3
"""Grade answers in results/ against the archive and the planted ground truth.

For every answer it checks:
  quotes   - each citation's UID exists and its quote appears verbatim in that record
  evidence - how many of the storyline's key records were cited (capped at 5 needed)
  mentions - the answer names the real cause / subject
  facts    - exact facts where the storyline has them (dates, counts, totals)
  links    - relations the model found between records: a link counts when both
             ends belong to the planted storyline (precision x up to 4 good links)
Score per answer is the mean of the checks that apply, 0-100.

Usage: python3 grade.py [--results results] [--md report.md]
"""
import argparse
import glob
import json
import os
import re


def norm(s):
    return re.sub(r"\s+", " ", s or "").strip().strip('"\'').lower()


def grade_one(res, truth, said, when):
    t = truth[res["qid"]]
    p = res.get("parsed") or {}
    answer = p.get("answer", "") or ""
    cites = [c for f in p.get("findings", []) for c in f.get("citations", [])]
    ok = 0
    bad = []
    for c in cites:
        uid = (c.get("uid") or "").strip()
        q = norm(c.get("quote"))
        if uid in said and q and q in norm(said[uid]):
            ok += 1
        else:
            bad.append(uid)
    quotes = ok / len(cites) if cites else 0.0
    cited = {(c.get("uid") or "").strip() for c in cites}
    # UIDs named in links count as evidence too (they must exist in the archive)
    for l in p.get("links", []) or []:
        for k in ("from_uid", "to_uid"):
            u = (l.get(k) or "").strip()
            if u in said:
                cited.add(u)
    key = t["key_uids"]
    need = min(len(key), 5)
    evidence = min(1.0, len(cited & set(key)) / need) if need else 1.0
    text = answer + " " + " ".join(f.get("claim", "") for f in p.get("findings", []))
    mentions = sum(bool(re.search(m, text, re.I)) for m in t["must_mention"]) / len(t["must_mention"])
    # links: relations the model discovered between records
    story = set(t["key_uids"]) | set(t.get("support_uids", []))
    links = p.get("links", []) or []
    on_story, years = [], []
    for l in links:
        a_, b_ = (l.get("from_uid") or "").strip(), (l.get("to_uid") or "").strip()
        if a_ in said and b_ in said and a_ != b_ and a_ in story and b_ in story:
            on_story.append((a_, b_))
            ya, yb = int(when[a_][:4]), int(when[b_][:4])
            years.append(abs(ya - yb))
    link_precision = len(on_story) / len(links) if links else 0.0
    link_score = link_precision * min(1.0, len(on_story) / 4)
    checks = {"quotes": quotes, "evidence": evidence, "mentions": mentions, "links": link_score}
    if t.get("fact_patterns"):
        checks["facts"] = sum(bool(re.search(f, text, re.I)) for f in t["fact_patterns"]) / len(t["fact_patterns"])
    score = round(100 * sum(checks.values()) / len(checks))
    return {"qid": res["qid"], "mode": res["mode"], "score": score,
            "checks": {k: round(v, 2) for k, v in checks.items()},
            "citations": len(cites), "bad_citations": bad[:10],
            "links": len(links), "links_on_story": len(on_story),
            "longest_link_years": max(years) if years else 0,
            "prompt_tokens": (res.get("usage") or {}).get("prompt_tokens"),
            "seconds": res.get("seconds"), "answer": answer}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", default="results")
    ap.add_argument("--data", default="data")
    ap.add_argument("--md", default=None)
    a = ap.parse_args()
    truth = json.load(open(os.path.join(a.data, "truth.json")))
    said, when = {}, {}
    with open(os.path.join(a.data, "records.jsonl")) as f:
        for line in f:
            r = json.loads(line)
            said[r["uid"]] = r["said"]
            when[r["uid"]] = r["occurred_at"]
    rows = []
    for path in sorted(glob.glob(os.path.join(a.results, "*.json"))):
        res = json.load(open(path))
        if isinstance(res, dict) and res.get("qid") in truth:
            rows.append(grade_one(res, truth, said, when))
    out = ["| question | mode | score | quotes verbatim | key evidence | names cause | facts | links on story | longest link | prompt tokens |",
           "|---|---|---|---|---|---|---|---|---|---|"]
    for r in sorted(rows, key=lambda r: (r["qid"], r["mode"])):
        c = r["checks"]
        out.append(f"| {r['qid']} | {r['mode']} | **{r['score']}** | {c['quotes']:.0%} | {c['evidence']:.0%} | "
                   f"{c['mentions']:.0%} | {c['facts']:.0%} | {r['links_on_story']}/{r['links']} | {r['longest_link_years']} y | {r['prompt_tokens'] or '-'} |"
                   if "facts" in c else
                   f"| {r['qid']} | {r['mode']} | **{r['score']}** | {c['quotes']:.0%} | {c['evidence']:.0%} | "
                   f"{c['mentions']:.0%} | - | {r['links_on_story']}/{r['links']} | {r['longest_link_years']} y | {r['prompt_tokens'] or '-'} |")
    for mode in ("full", "rag"):
        s = [r["score"] for r in rows if r["mode"] == mode]
        if s:
            out.append(f"\n**{mode}: mean score {sum(s) / len(s):.0f} over {len(s)} questions**")
    report = "\n".join(out)
    print(report)
    if a.md:
        with open(a.md, "w") as f:
            f.write(report + "\n")
    with open(os.path.join(a.results, "grades.json"), "w") as f:
        json.dump(rows, f, indent=1, ensure_ascii=False)


if __name__ == "__main__":
    main()
