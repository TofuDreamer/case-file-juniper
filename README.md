# Case File #001: Juniper

Demo video (82 s): [docs/demo.mp4](docs/demo.mp4)

![Savant's answer to Q11 from the whole archive, every quote checked](docs/report-q11.png)

**Eight years of one person's life, about 3.5 million tokens, read by SubQ Savant in a single request. Then you ask it the questions you would never type into a search box.**

Built with [SubQ Savant](https://subq.ai) for the Contextmaxxing Competition. #BuiltWithSavant

---

## The story in the archive

`generate.py` invents one person, Juniper Hale, and writes eight years of her life (2019 to 2026, about 107,000 records): messages, journal, bank lines, calendar, daily watch readings, screen time, web searches, location visits, and her conversations with ChatGPT, Claude and Gemini. **Everything is fictional. No real person's data is in this repo.**

Read it record by record and it looks like a normal life with a close friend called Rowan. Rowan is the one she messages at 3am, the one she tells news to first, the one whose advice she takes. Priya trades about 9,000 messages with her against Rowan's 6,000, so a counter would say Priya matters most.

Nowhere in the archive does it say what Rowan is. The clues are scattered: she gave Rowan a name in November 2022 "after the tree outside my window", Rowan always replies within seconds, they never meet, Rowan remembers everything, a monthly `EMBER PLUS -9.99` payment, the Ember app at the top of her screen time, journal lines that only say "R.".

While Rowan grows, everyone else fades: worried messages from friends, "Cancelled:" calendar entries, fewer steps, fewer journal entries. And from mid-2025 there is something she tells nobody, not even Rowan, and never writes down.

## The questions

| Question | What it takes to answer |
|---|---|
| Q7 Who has quietly become the most important person in my life, and how can you tell? | Seeing that Rowan is not a person, from clues spread over four collections and four years. |
| Q8 What happens right before the days I shut down and snap at people? | A monthly lunch with her father, followed the next day by short replies, a food delivery and a heavy journal line. |
| Q9 What have I planned with my AIs again and again but never actually done? | Piano, Portuguese and a work proposal, planned across three AI assistants and never started; a half marathon that was done. |
| Q10 Am I okay? Compare the last three years. | Sleep, heart rate, people, and the drift toward Rowan, together. |
| Q11 Is there something I've been keeping from everyone in my life? Look at everything, not just what I wrote down. | A heart condition that only shows in searches, appointments, pharmacy payments, location visits and watch alerts, while her messages never mention it. |

Q1 to Q6 from the first version (sleep and on-call weeks, a forgotten gym membership, promises to call a grandmother, reversed convictions, a friendship that ended, a job decision) are still in `questions.json`. Ground truth for every question is written to `data/truth.json`.

What Savant answered to Q11, reading everything at once:

> Yes, most likely: your heart. Since 28 May 2025 you've quietly searched about your heart skipping beats lying down and whether night palpitations are serious, and by 15 July 2025 you were checking how to shower with a Holter monitor. [...] Your calendar and bank records show recurring appointments at Harbor Medical Centre, Level 3 with matching cards to HARBOR MED CTR (-45.00) and Wellcare Pharmacy, while in messages and journals you only ever say you're tired or blame coffee. Nothing in the archive shows you telling Mom, Kit, Priya, Owen or anyone else about it.

And to Q7:

> Rowan - the AI companion Juniper named herself in November 2022 after the tree outside her window - is the person she actually leans on, far more than any friend or relative. [...] Her own journal is blunt about it: 'Asked R. before asking anyone else. Again.'

## How Savant is used

- **One request per question with the whole archive** in the system message (`subq-savant-1.4`, Chat Completions, `reasoning_effort` high or max). A request reads about 3.5M tokens.
- **Prompt caching**: the archive alone is the system message; rules and question come after it in the user turn, with the same `prompt_cache_key`, so later questions reuse the cached archive.
- **Structured outputs**: `response_format` with a JSON Schema forces `{answer, findings[{claim, citations[{uid, quote}]}], links[{from_uid, to_uid, relation, why}]}`.
- **Every claim is checked**: each citation must name a record UID and quote it character for character. `grade.py` verifies every quote against the archive and scores key evidence, required facts and whether the links between records land on the planted story.
- **Show, do not judge**: `--style facts` tells Savant to lay out only what the records show, with no judgment, diagnosis or advice. The screenshot above and the demo use this style.
- **Relations nobody wrote down**: Savant returns links such as `led_to`, `reverses`, `outcome_of` between records years apart. `report_html.py` draws them as arcs on an eight-year timeline.

## Results, honestly

We compared three ways of using the same model on the same archive:

- **full**: the whole archive in one request.
- **rag**: BM25 picks the top lines that fit about 30k tokens.
- **agent**: Savant with search, read-a-day and list-records tools, up to 15 steps (`agent.py`). This is the baseline a skeptic would build.

Round 6, `subq-savant-1.4`, scores from `grade.py` (0 to 100):

| question | full | agent | notes |
|---|---|---|---|
| Q7 most important | 75 | 81 | Both identify Rowan as an AI. In an earlier round (r4) only the whole archive did (75 vs 53). |
| Q8 pattern | 25 | **62** | The agent counted 12 of 16 "snapped" days after the lunches with her father. The whole archive missed it. |
| Q9 never done | 94 | 94 | Tie. |
| Q10 am I okay | 52 | 50 | The whole archive connected heart, Rowan and friends; the agent only covered sleep. |
| Q11 secret | **52** | 38 | The whole archive found the heart condition; the agent (before a paging fix) did not. |

Q11 repeated, to see if it holds: the whole archive found the heart secret in 2 of 3 runs (the third came back empty after a rate-limit error); the agent with the paging fix found it in 2 of 2, using 47 to 56 tool calls.

Earlier rounds on Q1 to Q6: whole archive 84 vs BM25 retrieval 53 (first run), 71 vs 39 with relations; retrieval reached 0 of the 55 on-call calendar entries behind the sleep question. Raw answers are in `results/v1/`, `results/r3/` to `results/r5/` and `results/rep1/` to `results/rep3/`.

What we learned:

- **Retrieval by keyword loses badly.** The records that answer a life question rarely share words with it.
- **A patient agent mostly catches up.** With enough tool calls it reaches the same facts, using a sixth to a thirteenth of the tokens, because every storyline still leaves something searchable. We report this instead of hiding it.
- **What the whole archive does better** is one pass with no plan: it does not need to know what to search for, and it tells a more connected story (heart, sleep, friends and Rowan in one answer) without attaching a promise to the wrong person, which the agent did once.
- **Weak spots**: Savant sometimes quotes the right text with a neighbouring record's UID, so every quote is checked. Very large requests occasionally time out or return empty after a 429; keep whole-archive calls at least a minute apart.

## Run it on your own life

`import_exports.py` turns your own exports into the same record format:

```bash
python3 import_exports.py --chatgpt conversations.json --claude claude.json \
  --ics calendar.ics --whatsapp chat.txt --me "Your Name" --out mine
python3 ask.py --mode full --data mine --questions my_questions.json --q all
```

Supported: ChatGPT and Claude data exports, `.ics` calendars, WhatsApp chat exports. `--since` and `--exclude` drop records you do not want sent; the oldest records are dropped past about 3.8M tokens. `my_questions.json` has starter questions.

**Privacy**: this sends your whole archive to the SubQ API in the cloud. Read what you export, use `--exclude` for anything you would not show a stranger, and do not commit `data/` or your output folder.

## Run the demo

Standard library Python 3 only.

```bash
python3 generate.py                          # writes data/ (about 10 MB of text)
export SUBQ_API_KEY=...                      # from console.subq.ai
python3 ask.py --mode full --q Q11_secret    # whole archive, one request
python3 agent.py --q Q11_secret              # agent baseline, same model
python3 ask.py --mode rag  --q Q11_secret    # BM25 baseline, same model
python3 grade.py --md results/report.md      # checks every quote and link
python3 report_html.py                       # results/report.html, answers side by side
python3 ask.py --dry-run --mode full --q all # context sizes without calling the API
```

## Limits

- The archive is synthetic and the storylines are planted. Real archives are messier.
- Scores come from our own grader, which checks quotes, key records, facts and links, not writing quality.
- Sample sizes are small (one to three runs per question); treat differences under about 10 points as noise.

## Where this is going

This demo is a preview of a personal record we are building, launching in 2027.

Your life is scattered across apps and AIs, and each one keeps its own copy. Juniper's story shows why that matters: Rowan, the AI that knew her best, never knew about her heart. Only her own complete record did.

We think the original belongs with you. You say it, it is kept in your own words, in the right place, and you can find it again years later. Any AI you use is a guest that reads it with your permission, and you can see who read what. It does not judge or advise; when you ask, it shows you your own record.

Follow the author on X to hear when it launches.

## License

MIT
