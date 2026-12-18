#!/usr/bin/env python3
"""Turn your own exports into an archive that ask.py can read in one request.

Supported inputs (pass any mix, each flag can repeat):
  --chatgpt  conversations.json from ChatGPT (Settings > Data controls > Export)
  --claude   conversations.json from Claude (Settings > Privacy > Export data)
  --ics      a calendar file (.ics) from Google Calendar, Apple Calendar, Outlook
  --whatsapp a chat exported as .txt from WhatsApp (Export chat > Without media)

Writes <out>/records.jsonl and <out>/corpus.txt in the same shape as the demo
archive, oldest first. Nothing is sent anywhere by this script.

Then ask your own questions:
  python3 ask.py --data mine --questions my_questions.json --mode full --q all

PRIVACY: ask.py sends the whole archive to the SubQ API (api.subq.ai). Read
their terms before you send your own life to it, and remove what you would not
want to share. --since and --exclude help trim.

Usage:
  python3 import_exports.py --chatgpt ~/Downloads/chatgpt/conversations.json \\
      --claude ~/Downloads/claude/conversations.json --ics ~/Downloads/me.ics \\
      --whatsapp "~/Downloads/WhatsApp Chat with Sam.txt" --me "Sam Lee" --out mine
"""
import argparse
import datetime as dt
import json
import os
import re
import sys

MAX_TOKENS = 3_800_000
CHARS_PER_TOKEN = 2.8  # measured on the demo archive: 9.85M chars -> 3.48M tokens


def iso(ts):
    return ts.strftime("%Y-%m-%dT%H:%M")


def clean(text, limit=2000):
    text = re.sub(r"\s+", " ", text or "").strip()
    return text if len(text) <= limit else text[:limit] + " [...]"


def from_chatgpt(path, me):
    out = []
    for conv in json.load(open(os.path.expanduser(path))):
        title = conv.get("title") or ""
        nodes = [n.get("message") for n in (conv.get("mapping") or {}).values() if n.get("message")]
        nodes.sort(key=lambda m: m.get("create_time") or 0)
        for m in nodes:
            role = (m.get("author") or {}).get("role")
            if role not in ("user", "assistant"):
                continue
            parts = (m.get("content") or {}).get("parts") or []
            text = clean(" ".join(p for p in parts if isinstance(p, str)))
            if not text or not m.get("create_time"):
                continue
            when = dt.datetime.fromtimestamp(m["create_time"])
            who = f"{me} -> ChatGPT" if role == "user" else f"ChatGPT -> {me}"
            out.append((when, "ai", who, text, title))
    return out


def from_claude(path, me):
    out = []
    for conv in json.load(open(os.path.expanduser(path))):
        title = conv.get("name") or ""
        for m in conv.get("chat_messages") or []:
            text = m.get("text")
            if not text:
                text = " ".join(c.get("text", "") for c in m.get("content") or [] if isinstance(c, dict))
            text = clean(text)
            ts = m.get("created_at")
            if not text or not ts:
                continue
            when = dt.datetime.fromisoformat(ts.replace("Z", "+00:00")).astimezone().replace(tzinfo=None)
            who = f"{me} -> Claude" if m.get("sender") == "human" else f"Claude -> {me}"
            out.append((when, "ai", who, text, title))
    return out


def from_ics(path, me):
    out, ev = [], {}
    raw = open(os.path.expanduser(path), encoding="utf-8", errors="replace").read()
    raw = re.sub(r"\r?\n[ \t]", "", raw)  # unfold continuation lines
    for line in raw.splitlines():
        if line == "BEGIN:VEVENT":
            ev = {}
        elif line == "END:VEVENT":
            start = ev.get("DTSTART", "")
            m = re.match(r"(\d{8})(T(\d{4}))?", start)
            if m and ev.get("SUMMARY"):
                when = dt.datetime.strptime(m.group(1) + (m.group(3) or "0000"), "%Y%m%d%H%M")
                out.append((when, "calendar", me, clean(ev["SUMMARY"].replace("\\,", ",")), ""))
        elif ":" in line:
            k, v = line.split(":", 1)
            ev[k.split(";")[0]] = v
    return out


WA = re.compile(r"^\[?(\d{1,4}[./-]\d{1,2}[./-]\d{1,4}),? (\d{1,2}:\d{2})(?::\d{2})? ?([AaPp]\.?[Mm]\.?)?\]? ?[-–]? (.+?): (.*)$")


def parse_wa_date(d, t, ampm):
    for fmt in ("%m/%d/%y", "%d/%m/%y", "%m/%d/%Y", "%d/%m/%Y", "%d.%m.%y", "%d.%m.%Y", "%Y/%m/%d", "%Y-%m-%d"):
        try:
            day = dt.datetime.strptime(d, fmt)
            break
        except ValueError:
            continue
    else:
        return None
    h, mi = map(int, t.split(":"))
    if ampm:
        pm = ampm.lower().startswith("p")
        h = (h % 12) + (12 if pm else 0)
    return day.replace(hour=h, minute=mi)


def from_whatsapp(path, me):
    out = []
    for line in open(os.path.expanduser(path), encoding="utf-8", errors="replace"):
        m = WA.match(line.strip().replace("‎", ""))
        if not m:
            if out:  # continuation of the previous message
                w, c, who, text, t = out[-1]
                out[-1] = (w, c, who, clean(text + " " + line), t)
            continue
        when = parse_wa_date(m.group(1), m.group(2), m.group(3))
        if not when:
            continue
        sender, text = m.group(4), m.group(5)
        if text in ("<Media omitted>", "<附件已省略>"):
            continue
        out.append((when, "messages", sender, clean(text), ""))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--chatgpt", action="append", default=[])
    ap.add_argument("--claude", action="append", default=[])
    ap.add_argument("--ics", action="append", default=[])
    ap.add_argument("--whatsapp", action="append", default=[])
    ap.add_argument("--me", default="me", help="your name as it should appear")
    ap.add_argument("--since", default=None, help="drop records before YYYY-MM-DD")
    ap.add_argument("--exclude", action="append", default=[], help="drop records containing this text (case-insensitive)")
    ap.add_argument("--out", default="mine")
    a = ap.parse_args()

    rows = []
    for p in a.chatgpt:
        rows += from_chatgpt(p, a.me)
    for p in a.claude:
        rows += from_claude(p, a.me)
    for p in a.ics:
        rows += from_ics(p, a.me)
    for p in a.whatsapp:
        rows += from_whatsapp(p, a.me)
    if a.since:
        rows = [r for r in rows if r[0].strftime("%Y-%m-%d") >= a.since]
    for x in a.exclude:
        rows = [r for r in rows if x.lower() not in r[3].lower()]
    if not rows:
        sys.exit("No records found. Check the file paths and formats.")
    rows.sort(key=lambda r: r[0])

    prefix = {"ai": "AIC", "calendar": "CAL", "messages": "MSG"}
    count = {k: 0 for k in prefix}
    records = []
    for when, col, who, text, _ in rows:
        count[col] += 1
        records.append({"uid": f"{prefix[col]}-{count[col]:06d}", "collection": col,
                        "occurred_at": iso(when), "who": who, "said": text, "input_type": "import"})

    lines = [f'{r["uid"]} | {r["occurred_at"]} | {r["collection"]} | {r["who"]} | {r["said"]}' for r in records]
    total = sum(len(l) + 1 for l in lines)
    budget = int(MAX_TOKENS * CHARS_PER_TOKEN)
    dropped = 0
    while total > budget:  # keep the most recent records that fit
        total -= len(lines[dropped]) + 1
        dropped += 1
    if dropped:
        print(f"Archive is larger than one request; dropping the oldest {dropped:,} records "
              f"(before {records[dropped]['occurred_at'][:10]}). Use --since to choose yourself.")
        records, lines = records[dropped:], lines[dropped:]

    os.makedirs(a.out, exist_ok=True)
    with open(os.path.join(a.out, "records.jsonl"), "w") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    with open(os.path.join(a.out, "corpus.txt"), "w") as f:
        f.write("\n".join(lines) + "\n")
    print(f"{len(records):,} records, about {total / CHARS_PER_TOKEN / 1e6:.2f}M tokens -> {a.out}/")
    print({k: v for k, v in count.items() if v})


if __name__ == "__main__":
    main()
