#!/usr/bin/env python3
"""Cut a smaller archive out of a bigger one, to test what Savant finds with less data.

Example: one year of AI chats only
  python3 make_subset.py --data data --out data-2025-ai --start 2025-01-01 --end 2025-12-31 --only ai
"""
import argparse
import json
import os

ap = argparse.ArgumentParser()
ap.add_argument("--data", default="data")
ap.add_argument("--out", required=True)
ap.add_argument("--start", default="0000")
ap.add_argument("--end", default="9999")
ap.add_argument("--only", default="", help="comma list of collections to keep")
a = ap.parse_args()
keep = set(x for x in a.only.split(",") if x)
os.makedirs(a.out, exist_ok=True)
n = 0
with open(os.path.join(a.data, "records.jsonl")) as f, \
        open(os.path.join(a.out, "records.jsonl"), "w") as rj, open(os.path.join(a.out, "corpus.txt"), "w") as ct:
    for line in f:
        r = json.loads(line)
        day = r["occurred_at"][:10]
        if not (a.start <= day <= a.end + "~"):
            continue
        if keep and r["collection"] not in keep:
            continue
        rj.write(line)
        ct.write(f'{r["uid"]} | {r["occurred_at"]} | {r["collection"]} | {r["who"]} | {r["said"]}\n')
        n += 1
print(n, "records ->", a.out)
