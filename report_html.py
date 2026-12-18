#!/usr/bin/env python3
"""Render results/ into one static HTML page: whole archive vs retrieval, side by side.

Usage: python3 report_html.py [--results results] [--out results/report.html]
Run grade.py first.
"""
import argparse
import html
import json
import os


def esc(s):
    return html.escape(str(s or ""))


CSS = """
body{font:15px/1.5 -apple-system,Segoe UI,Helvetica,Arial,sans-serif;background:#f6f3ee;color:#1d1b19;margin:0}
.wrap{max-width:1180px;margin:0 auto;padding:32px 28px 60px}
h1{font-size:30px;margin:0 0 4px}.sub{color:#6b645c;margin:0 0 22px}
.stats{display:flex;gap:14px;margin:0 0 28px;flex-wrap:wrap}
.stat{background:#fff;border:1px solid #e3ddd4;border-radius:10px;padding:12px 16px;min-width:150px}
.stat b{display:block;font-size:24px}.stat span{color:#6b645c;font-size:13px}
.q{background:#fff;border:1px solid #e3ddd4;border-radius:12px;margin:0 0 22px;overflow:hidden}
.qh{padding:14px 18px;border-bottom:1px solid #eee7dd;font-weight:600;font-size:16px}
.cols{display:grid;grid-template-columns:1fr 1fr}
.col{padding:14px 18px}.col+.col{border-left:1px solid #eee7dd;background:#fbfaf8}
.tag{display:inline-block;font-size:12px;font-weight:600;border-radius:999px;padding:2px 10px;margin-right:8px}
.full .tag{background:#1d1b19;color:#fff}.rag .tag,.agent .tag{background:#e3ddd4;color:#1d1b19}
.score{float:right;font-weight:700;font-size:20px}.meta{color:#6b645c;font-size:12px;margin:4px 0 10px}
.ans{margin:0 0 10px}
.cite{font:12.5px/1.45 ui-monospace,Menlo,monospace;margin:3px 0;padding:4px 8px;border-radius:6px;background:#f3efe8}
.ok{color:#2f7d4f;font-weight:700}.no{color:#b3412f;font-weight:700}
.links{margin:10px 0 0}.lk{font-size:12.5px;margin:3px 0;color:#3b3632}.lk b{font-weight:600}
.rel{display:inline-block;background:#c96f4a;color:#fff;border-radius:4px;padding:0 6px;font-size:11px;margin:0 4px}
svg{display:block;margin:6px 0 4px}
"""


COLORS = {"messages": "#4a6fa5", "journal": "#c96f4a", "money": "#2f7d4f",
          "calendar": "#8a5fa8", "health": "#b38a2f", "decisions": "#1d1b19",
          "search": "#5f8a8a", "location": "#7a7a3a", "screen": "#a55f7a", "ai": "#3a6a5a"}
T0, T1 = 2019.0, 2027.0


def year_frac(ts):
    y, m, d = int(ts[:4]), int(ts[5:7]), int(ts[8:10])
    return y + (m - 1) / 12 + (d - 1) / 365


def timeline_svg(links, rec, width=520, height=96):
    """Dots for linked records on an 8-year axis, arcs for each link."""
    pad = 14
    x = lambda ts: pad + (year_frac(ts) - T0) / (T1 - T0) * (width - 2 * pad)
    base = height - 22
    out = [f"<svg width='{width}' height='{height}' viewBox='0 0 {width} {height}'>",
           f"<line x1='{pad}' y1='{base}' x2='{width - pad}' y2='{base}' stroke='#cfc7bb'/>"]
    for y in range(2019, 2027):
        xx = x(f"{y}-01-01")
        out.append(f"<text x='{xx + 2}' y='{height - 6}' font-size='10' fill='#8b8279'>{y}</text>")
        out.append(f"<line x1='{xx}' y1='{base - 3}' x2='{xx}' y2='{base + 3}' stroke='#cfc7bb'/>")
    pts = set()
    for a_, b_, good in links:
        xa, xb = x(rec[a_][1]), x(rec[b_][1])
        h = min(base - 6, 10 + abs(xb - xa) * 0.35)
        col = "#c96f4a" if good else "#b3412f"
        dash = "" if good else " stroke-dasharray='3,3'"
        out.append(f"<path d='M{xa:.1f},{base} Q{(xa + xb) / 2:.1f},{base - 2 * h:.1f} {xb:.1f},{base}' "
                   f"fill='none' stroke='{col}' stroke-width='1.6' opacity='0.85'{dash}/>")
        pts.update([a_, b_])
    for u in pts:
        out.append(f"<circle cx='{x(rec[u][1]):.1f}' cy='{base}' r='4' fill='{COLORS.get(rec[u][0], '#555')}'/>")
    out.append("</svg>")
    return "".join(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", default="results")
    ap.add_argument("--data", default="data")
    ap.add_argument("--out", default=None)
    ap.add_argument("--modes", default="full,rag", help="comma list of full, rag, agent")
    ap.add_argument("--only", default="", help="comma list of question ids to show")
    ap.add_argument("--questions", default="questions.json")
    a = ap.parse_args()
    labels = {"full": "Whole archive", "rag": "Top-k retrieval", "agent": "Agent with search tools"}
    modes = [(m, labels[m]) for m in a.modes.split(",")]
    out = a.out or os.path.join(a.results, "report.html")
    questions = json.load(open(a.questions))
    gpath = os.path.join(a.results, "grades.json")
    if os.path.exists(gpath):
        grades = {(g["qid"], g["mode"]): g for g in json.load(open(gpath))}
    else:  # your own archive: no ground truth, so no scores; show answers and check quotes only
        grades = {}
        for qid in questions:
            for m in a.modes.split(","):
                fp = os.path.join(a.results, f"{qid}.{m}.json")
                if os.path.exists(fp):
                    u = json.load(open(fp)).get("usage") or {}
                    grades[(qid, m)] = {"qid": qid, "mode": m, "score": None,
                                        "prompt_tokens": u.get("prompt_tokens"), "seconds": None}
    said, rec = {}, {}
    with open(os.path.join(a.data, "records.jsonl")) as f:
        for line in f:
            r = json.loads(line)
            said[r["uid"]] = r["said"]
            rec[r["uid"]] = (r["collection"], r["occurred_at"])
    tpath = os.path.join(a.data, "truth.json")
    truth = json.load(open(tpath)) if os.path.exists(tpath) else {}
    full_tok = [g["prompt_tokens"] for (q, m), g in grades.items() if m == "full" and g["prompt_tokens"]]
    only = [x for x in a.only.split(",") if x]
    parts = [f"<!DOCTYPE html><html><head><meta charset='utf-8'><title>Case File #027: Juniper</title><style>{CSS}</style></head><body><div class='wrap'>",
             ("<h1>Case File #027: Juniper</h1><p class='sub'>Eight years of one (fictional) person's life, read in a single SubQ Savant request. " if truth else "<h1>Your case file</h1><p class='sub'>Your own archive, read in a single SubQ Savant request. ")
             + "Every quote below is checked against the archive.</p><div class='stats'>",
             f"<div class='stat'><b>{len(said):,}</b><span>records in the archive</span></div>",
             f"<div class='stat'><b>{(max(full_tok) / 1e6 if full_tok else 0):.2f}M</b><span>tokens per request</span></div>",
             ]
    for m, label in modes:
        sc = [g["score"] for (q, mm), g in grades.items() if mm == m and (not only or q in only) and g["score"] is not None]
        if sc:
            parts.append(f"<div class='stat'><b>{sum(sc) / len(sc):.0f}</b><span>{label.lower()}, mean score</span></div>")
    parts.append("</div>")
    legend = " ".join(f"<span style='color:{c}'>●</span> {k}" for k, c in COLORS.items())
    parts.append(f"<p class='meta'>Arcs are relations Savant found between records; dots are records, coloured by collection: {legend}</p>")
    for qid, q in questions.items():
        if only and qid not in only:
            continue
        cols = "" if len(modes) > 1 else " style='grid-template-columns:1fr'"
        parts.append(f"<div class='q'><div class='qh'>{esc(q['question'])}</div><div class='cols'{cols}>")
        for mode, label in modes:
            g = grades.get((qid, mode))
            parts.append(f"<div class='col {mode}'><span class='tag'>{label}</span>")
            if not g:
                parts.append("<p class='meta'>not run</p></div>")
                continue
            res = json.load(open(os.path.join(a.results, f"{qid}.{mode}.json")))
            p = res.get("parsed") or {}
            if g["score"] is not None:
                parts.append(f"<span class='score'>{g['score']}</span>")
            parts.append(f"<div class='meta'>{res.get('records_in_context', 0):,} records in context · "
                         f"{(g.get('prompt_tokens') or 0):,} tokens · {g.get('seconds') or '-'} s</div>")
            parts.append(f"<p class='ans'>{esc(p.get('answer') or '(no parsable answer)')}</p>")
            t = truth.get(qid, {})
            story = set(t.get("key_uids", [])) | set(t.get("support_uids", []))
            lks = []
            for l in p.get("links", []) or []:
                a_, b_ = (l.get("from_uid") or "").strip(), (l.get("to_uid") or "").strip()
                if a_ in rec and b_ in rec and a_ != b_:
                    if rec[a_][1] > rec[b_][1]:
                        a_, b_ = b_, a_
                    lks.append((a_, b_, a_ in story and b_ in story, l.get("relation", ""), l.get("why", "")))
            if p.get("links") and truth:
                parts.append(f"<div class='meta'>Relations found: {sum(1 for k in lks if k[2])} on the story"
                             f" / {len(p.get('links', []) or [])} proposed</div>")
                parts.append(timeline_svg([(k[0], k[1], k[2]) for k in lks], rec))
                parts.append("<div class='links'>")
                for a_, b_, good, rel, why in sorted(lks, key=lambda k: rec[k[0]][1])[:6]:
                    mark = "<span class='ok'>✓</span>" if good else "<span class='no'>✗</span>"
                    parts.append(f"<div class='lk'>{mark} <b>{rec[a_][1][:10]}</b> {esc(rec[a_][0])} {esc(a_)}"
                                 f"<span class='rel'>{esc(rel)}</span><b>{rec[b_][1][:10]}</b> {esc(rec[b_][0])} {esc(b_)}"
                                 f" · {esc(why)}</div>")
                parts.append("</div>")
            shown = 0
            for f_ in p.get("findings", []):
                for c in f_.get("citations", []):
                    if shown >= 6:
                        break
                    uid = (c.get("uid") or "").strip()
                    quote = c.get("quote") or ""
                    good = uid in said and " ".join(quote.split()).strip("\"'").lower() in " ".join(said[uid].split()).lower()
                    mark = "<span class='ok'>✓</span>" if good else "<span class='no'>✗</span>"
                    parts.append(f"<div class='cite'>{mark} {esc(uid)} “{esc(quote)}”</div>")
                    shown += 1
            parts.append("</div>")
        parts.append("</div></div>")
    parts.append("</div></body></html>")
    with open(out, "w") as f:
        f.write("".join(parts))
    print(out)


if __name__ == "__main__":
    main()
