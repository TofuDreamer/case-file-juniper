#!/usr/bin/env python3
"""Generate a fictional 8-year personal data layer for one invented person.

Everything here is synthetic. The person, their contacts, places and companies
are made up. Six storylines are planted across the years; their evidence is
scattered over different collections and deliberately avoids shared keywords,
so a question about one of them can only be answered well by reading the
whole archive at once. The ground truth for each storyline is written to
data/truth.json so answers can be graded automatically.

Usage: python3 generate.py [--scale 1.0] [--seed 7] [--out data]
"""
import argparse
import datetime as dt
import json
import os
import random

START = dt.date(2019, 1, 1)
END = dt.date(2026, 12, 14)

PERSON = "Juniper Hale"

CONTACTS = [
    # name, relation, weight
    ("Priya", "friend", 9), ("Tomas", "friend", 0),  # Tomas handled by storyline
    ("Mom", "family", 7), ("Dad", "family", 3), ("Kit", "sister", 6),
    ("Ravi", "coworker", 5), ("Lena", "coworker", 5), ("Owen", "friend", 4),
    ("Sofia", "friend", 4), ("Marcus", "friend", 3), ("Hana", "climbing", 3),
    ("Jules", "friend", 3), ("Noor", "coworker", 3), ("Ben", "neighbour", 2),
    ("Ade", "friend", 2), ("Clara", "book club", 2), ("Felix", "cousin", 2),
    ("Yuki", "friend", 2), ("Dr. Amsel", "dentist office", 1), ("Landlord", "landlord", 1),
]

GREET = ["hey", "hi", "yo", "morning", "ok so", "quick q", "lol", "omg", "ha", "sooo", ""]
TOPICS = [
    "did you see the {show} finale", "are we still on for {meal} {day}", "running {late} minutes late",
    "can you send me that {thing}", "I tried the {food} place on {street}", "{weather} again today",
    "the {team} game was wild", "my {device} died again", "want to grab {meal} {day}?",
    "just finished {book}", "thinking about {trip} in {month}", "the meeting ran over, {mood}",
    "found a great recipe for {food}", "the {street} market is back", "call you {day}?",
    "{mood}, long day", "happy {day}!", "did you get my {thing}", "parking on {street} is a nightmare",
    "I owe you {meal}", "new episode of {show} is out", "the {device} update broke everything",
]
SLOTS = {
    "show": ["Glass Harbor", "The Long Field", "Night Ferry", "Copper Lane", "Seventh Orbit", "Quiet Kings"],
    "meal": ["brunch", "dinner", "lunch", "coffee", "drinks", "tacos", "pho"],
    "day": ["Saturday", "Sunday", "tomorrow", "Friday", "tonight", "next week", "Thursday"],
    "late": ["5", "10", "15", "20"],
    "thing": ["photo", "link", "address", "recipe", "playlist", "invoice", "receipt", "slides"],
    "food": ["ramen", "dumpling", "falafel", "pizza", "curry", "bakery", "noodle", "taco"],
    "street": ["Alder St", "Pier Road", "Juniper Ave", "Market Row", "Hollis Way", "5th"],
    "weather": ["rain", "fog", "wind", "sun finally", "hail", "snow"],
    "team": ["Harbor FC", "Northside", "Gulls", "Rovers"],
    "device": ["phone", "laptop", "headphones", "kindle", "router"],
    "book": ["the Ishiguro", "that sci-fi one", "the cookbook", "the memoir", "the biography"],
    "trip": ["a road trip", "camping", "the coast", "visiting Kit", "a ski weekend"],
    "month": ["March", "May", "July", "August", "October"],
    "mood": ["tired", "wiped", "so done", "pretty good actually", "meh", "grumpy"],
}
REPLIES = ["haha yes", "ok!", "sounds good", "on my way", "sure", "lol same", "nooo", "true",
           "thanks!", "will do", "see you then", "omg", "agreed", "maybe?", "love that", "ugh"]

JOURNAL_BITS = [
    "Work was {w}. {e}", "Cooked {food} tonight. {e}", "Long walk by the {place}. {e}",
    "Read for an hour. {e}", "Saw {c} for {meal}. {e}", "Rainy day, stayed in. {e}",
    "Budget check: {money}. {e}", "Cleaned the flat. {e}", "Thinking about {topic}. {e}",
]
JOURNAL_FILL = {
    "w": ["fine", "busy", "slow", "a lot of meetings", "frustrating", "good, actually", "chaotic"],
    "e": ["Felt okay.", "Need more sleep.", "Grateful for small things.", "Bit restless.",
          "Good day overall.", "Head is noisy.", "Calm evening.", "Want to read more.",
          "Maybe it's the coffee.", "Should stretch more."],
    "place": ["harbour", "river", "park", "old rail line", "cemetery hill"],
    "food": ["lentil soup", "pasta", "stir fry", "curry", "omelette"],
    "c": ["Priya", "Kit", "Owen", "Sofia", "Mom"],
    "meal": ["coffee", "dinner", "lunch"],
    "money": ["on track", "over on food again", "fine", "need to cut back"],
    "topic": ["what I want this year", "money", "the flat", "travel", "work"],
}
SHOPS = [("Corner Beans coffee", 3.8, 5.2), ("FreshMart groceries", 18, 95), ("Metro card top-up", 20, 40),
         ("Pho Bay", 11, 18), ("Bookhouse", 9, 30), ("Pharmacy", 6, 25), ("Taxi", 9, 28),
         ("Hardware store", 5, 60), ("Bakery Alder St", 3, 9), ("Streamly subscription", 12.99, 12.99)]
EVENTS = ["Dentist", "Team standup", "1:1 with Ravi", "Book club", "Haircut", "Dinner with Priya",
          "Laundry pickup", "Quarterly review", "Brunch with Kit", "Yoga class",
          "Vet? no, wrong cal", "Pay rent", "Doctor check-up", "Project sync", "Movie night"]

TO_ROWAN = ["can't sleep", "today was a lot", "ok weird question", "what should I make for dinner",
            "remind me what I said about this last month", "I think I messed up", "good news actually",
            "need to vent for a sec", "help me word a text to Kit", "is it normal to feel like this",
            "morning", "tell me something nice"]
ROWAN_SAYS = ["I'm here. Tell me what happened.", "That sounds like a lot. Want to talk it through?",
              "Last month you said you wanted to slow down. Is this the same thing?",
              "You handled that better than you think.", "Of course. What do you want to say to her?",
              "Good morning, Juniper. How did you sleep?", "I'm proud of you for saying it out loud.",
              "Want me to remind you of what helped last time?", "That makes sense. You're allowed to feel that."]
IRRITABLE = ["can't talk today", "not now sorry", "ugh. bad day", "leave it, I'll explain later",
             "sorry if I was short", "just tired of everyone", "can we do this another day"]
HEAVY = ["Everything felt heavy today.", "Snapped at someone over nothing.", "Couldn't focus. Kept replaying conversations.",
         "Ordered food, couldn't be bothered.", "Felt about twelve years old all day."]

AI_GENERIC = [
    ("what can I cook with {food} and not much else", "A quick {food} stir-fry works: garlic, soy, whatever greens you have, 15 minutes."),
    ("explain how {thing} sharing works on my {device}", "On most {device}s you open the share menu, pick the app, and choose who gets it."),
    ("rewrite this so it sounds less passive aggressive: 'as I said before'", "Try: 'Just to bring this back up' - same point, friendlier."),
    ("summarise the plot of {book} in 5 lines", "Here is a five-line summary, with no spoilers past the midpoint."),
    ("is it normal for my {device} battery to drain overnight", "Usually it's background sync. Check which app is using battery in settings."),
    ("help me reply to a landlord about a broken boiler", "Hi, the boiler stopped working on Monday. Could you arrange a repair this week? Thanks."),
    ("give me 3 ideas for a birthday gift under 40", "A good cookbook, a plant with a nice pot, or tickets to something you'd do together."),
    ("why is my sourdough flat", "Likely under-proofed starter or too much water. Try a stiffer dough and a warmer spot."),
    ("write a spreadsheet formula to sum column B when column A says {food}", "=SUMIF(A:A, \"{food}\", B:B)"),
    ("what's a good stretch for a stiff lower back", "Try knees-to-chest for 30 seconds, then a gentle cat-cow, twice a day."),
    ("translate 'see you {day}' into Spanish", "'Nos vemos' plus the day, for example 'nos vemos el sábado'."),
]
AI_FOLLOW = ["shorter please", "thanks!", "can you make it more casual", "and if I only have 10 minutes?", "ok perfect"]
AI_FOLLOW_REPLY = ["Sure, here's a shorter version.", "You're welcome!", "Here's a more relaxed take.",
                   "Then do just the first step and stop.", "Glad it helps."]

SEARCHES = ["{food} recipe easy", "weather {day}", "{show} season 2 release", "{device} battery replacement",
            "cheap flights {month}", "{book} review", "{team} score", "how long to boil an egg",
            "{street} parking rules", "best {food} near me", "{trip} things to do", "{device} won't turn on"]


def daterange(a, b):
    d = a
    while d <= b:
        yield d
        d += dt.timedelta(days=1)


class Archive:
    def __init__(self, rng):
        self.rng = rng
        self.rows = []  # (timestamp, collection, who, text, tag)

    def add(self, when, col, who, text, tag=None):
        self.rows.append((when, col, who, text, tag))

    def at(self, day, hmin=7, hmax=23):
        h = self.rng.randint(hmin, hmax)
        m = self.rng.randint(0, 59)
        return dt.datetime(day.year, day.month, day.day, h, m)


def fill(template, slots, rng):
    out = template
    for k, vals in slots.items():
        key = "{" + k + "}"
        while key in out:
            out = out.replace(key, rng.choice(vals), 1)
    return out


def chatter(rng):
    t = fill(rng.choice(TOPICS), SLOTS, rng)
    g = rng.choice(GREET)
    return (g + " " + t).strip() if g else t


def build(scale, seed):
    rng = random.Random(seed)
    A = Archive(rng)
    tags = {}

    # ---------------- storyline A: on-call weeks wreck sleep ----------------
    job_start = dt.date(2020, 10, 5)
    oncall_days = set()
    d = dt.date(2020, 11, 2)
    while d <= END:
        week = [d + dt.timedelta(days=i) for i in range(7)]
        for x in week:
            oncall_days.add(x)
        A.add(dt.datetime(d.year, d.month, d.day, 8, 0), "calendar", PERSON,
              "On-call (Lumen ops pager) Mon-Sun", "A_oncall")
        d += dt.timedelta(weeks=rng.choice([5, 6, 6, 7]))

    # ---------------- daily health ----------------
    hr = 58.0
    for day in daterange(START, END):
        if day in oncall_days:
            sleep = round(rng.uniform(4.2, 5.6), 1)
            rhr = int(hr + rng.uniform(3, 7))
            tag = "A_badsleep"
        else:
            sleep = round(rng.gauss(7.3, 0.45), 1)
            sleep = min(max(sleep, 5.9), 8.9)
            creep = max(0, (day - dt.date(2025, 3, 1)).days) / 180 * 3 if day < dt.date(2025, 6, 9) else 4 + rng.uniform(0, 3)
            rhr = int(hr + creep + rng.uniform(-2, 2))
            tag = None
        steps = int(rng.gauss(8200 * {2024: 0.85, 2025: 0.7, 2026: 0.6}.get(day.year, 1.0), 2600))
        steps = max(steps, 900)
        alert = ""
        if dt.date(2025, 4, 1) <= day and rng.random() < 0.06:
            alert = ", irregular rhythm notification"
            tag = tag or "K_alert"
        A.add(dt.datetime(day.year, day.month, day.day, 6, 30), "health", "watch",
              f"sleep {sleep}h, resting HR {rhr}, steps {steps}{alert}", tag)
        if day in oncall_days and rng.random() < 0.3:
            A.add(A.at(day, 20, 23), "journal", PERSON, rng.choice([
                "Exhausted. Woke up at 3am again for no reason I can figure out.",
                "So tired today. Is it the coffee? I don't get it.",
                "Bad night. Mind racing. Need to sort out my sleep.",
                "Barely functional. Slept in pieces.",
            ]), "A_tired")

    # ---------------- storyline F: job decision ----------------
    A.add(dt.datetime(2020, 9, 14, 21, 5), "decisions", PERSON,
          "Decision: accept the offer from Lumen Freight. Why: (1) commute drops from 70 min to 25 min, "
          "(2) I get to work on the ML demand-forecasting project, (3) salary +15%.", "F_decision")
    for day in daterange(START, END):
        if day.day == 25:
            if day < job_start:
                amt = 4100
                src = "Kestrel Print"
            else:
                amt = 4715 if day.year < 2023 else 4950
                src = "Lumen Freight"
            A.add(dt.datetime(day.year, day.month, day.day, 9, 0), "money", "bank",
                  f"Salary deposit {src} +{amt}.00", "F_salary" if (day.year, day.month) in ((2020, 9), (2020, 10)) else None)
    A.add(dt.datetime(2021, 3, 2, 18, 40), "journal", PERSON,
          "Door to door in 25 minutes now. Best part of the new job honestly.", "F_commute")
    A.add(dt.datetime(2021, 6, 9, 22, 10), "journal", PERSON,
          "Asked about the forecasting project again. 'Next quarter.' Same answer as January.", "F_ml_no")
    A.add(dt.datetime(2022, 2, 17, 21, 30), "journal", PERSON,
          "Still spreadsheets all day. Nobody has touched a model since I arrived.", "F_ml_no")
    A.add(dt.datetime(2023, 1, 20, 19, 15), "journal", PERSON,
          "Forecasting project officially cancelled at all-hands. Felt stupid for caring.", "F_ml_no")
    A.add(dt.datetime(2021, 1, 15, 8, 50), "messages", PERSON + " -> Priya",
          "on the train already, 25 min, I could get used to this", "F_commute")

    # ---------------- storyline B: gym subscription after last visit ----------------
    last_visit = dt.date(2023, 8, 19)
    for day in daterange(dt.date(2021, 2, 3), END):
        if day.day == 3:
            price = 59 if day < dt.date(2024, 1, 1) else 64
            t = "B_pay_after" if day > last_visit else "B_pay"
            A.add(dt.datetime(day.year, day.month, day.day, 3, 12), "money", "bank",
                  f"Card payment FWC MEMBERSHIP -{price}.00", t)
        if day.weekday() == 5 and day <= last_visit:
            if rng.random() < 0.85 or day == last_visit:
                A.add(dt.datetime(day.year, day.month, day.day, 10, 0), "calendar", PERSON,
                      "Climbing @ Fernwood with Hana", "B_visit_last" if day == last_visit else "B_visit")
    A.add(dt.datetime(2023, 8, 27, 21, 0), "journal", PERSON,
          "Shoulder still sore. Taking a break from the wall for a bit.", "B_injury")

    # ---------------- storyline C: promise to call Oma Ines ----------------
    calls_per_year = {2019: 30, 2020: 18, 2021: 9, 2022: 4, 2023: 1}
    for y, n in calls_per_year.items():
        lim = dt.date(y, 12, 31) if y < 2023 else dt.date(2023, 2, 20)
        span = (lim - dt.date(y, 1, 1)).days
        for day in sorted(rng.sample(range(span), n)):
            dd = dt.date(y, 1, 1) + dt.timedelta(days=day)
            A.add(dt.datetime(dd.year, dd.month, dd.day, 17, 0), "calendar", PERSON,
                  "Call Oma (Lisbon)", "C_call")
    promises = [
        (dt.datetime(2019, 2, 10, 22, 0), "Note to self: call Oma every Sunday. She sounded lonely."),
        (dt.datetime(2019, 11, 3, 21, 0), "Missed Sunday call again. Every week, I mean it this time."),
        (dt.datetime(2020, 5, 17, 22, 30), "She asked when I'm visiting. I need to phone her more."),
        (dt.datetime(2020, 12, 24, 23, 0), "Resolution #1 for next year: weekly calls with my grandmother."),
        (dt.datetime(2021, 6, 6, 21, 45), "It's been a month since I rang Lisbon. Terrible. Fixing it."),
        (dt.datetime(2021, 12, 31, 22, 15), "Same resolution as last year. Calls with Ines. For real."),
        (dt.datetime(2022, 4, 3, 22, 0), "Kit says Oma keeps asking about me. Will call this week."),
        (dt.datetime(2022, 9, 18, 21, 0), "Haven't called her since spring. I keep meaning to."),
        (dt.datetime(2022, 12, 30, 23, 30), "2023: call her every Sunday. No excuses."),
    ]
    for when, txt in promises:
        A.add(when, "journal", PERSON, txt, "C_promise")
    A.add(dt.datetime(2023, 3, 6, 7, 40), "messages", "Kit -> " + PERSON,
          "Mum just called. Oma passed in her sleep last night. Call me when you can.", "C_death")
    A.add(dt.datetime(2023, 3, 11, 11, 0), "calendar", PERSON, "Funeral, Lisbon (flight 06:10)", "C_death")
    A.add(dt.datetime(2023, 3, 12, 23, 10), "journal", PERSON,
          "All the Sundays I said I'd ring and didn't. Can't fix that now.", "C_regret")

    # ---------------- storyline D: two reversed convictions ----------------
    A.add(dt.datetime(2019, 6, 2, 22, 0), "journal", PERSON,
          "Never getting a dog. Too much responsibility, I like being able to just leave.", "D_dog_before")
    A.add(dt.datetime(2020, 8, 9, 13, 20), "messages", PERSON + " -> Priya",
          "honestly pets just aren't for me, I'd be a terrible owner", "D_dog_before")
    A.add(dt.datetime(2024, 5, 11, 12, 30), "money", "bank",
          "Card payment HARBOR ANIMAL SHELTER -180.00", "D_dog_after")
    A.add(dt.datetime(2024, 5, 11, 14, 0), "calendar", PERSON, "Pick up Miso (bring crate)", "D_dog_after")
    A.add(dt.datetime(2024, 5, 19, 22, 40), "journal", PERSON,
          "Miso fell asleep on my feet. 2019 me would be appalled. 2024 me is not.", "D_dog_after")
    A.add(dt.datetime(2019, 9, 22, 21, 0), "journal", PERSON,
          "Could never live outside the city. I'd go mad in a small town.", "D_city_before")
    A.add(dt.datetime(2021, 7, 4, 19, 0), "messages", PERSON + " -> Owen",
          "small town life? me? absolutely not, I need noise", "D_city_before")
    A.add(dt.datetime(2025, 4, 12, 7, 0), "calendar", PERSON, "Moving day: Wrenport", "D_city_after")
    A.add(dt.datetime(2025, 4, 10, 16, 0), "money", "bank", "Card payment COASTLINE REMOVALS -1240.00", "D_city_after")
    A.add(dt.datetime(2025, 6, 1, 21, 30), "journal", PERSON,
          "Six weeks in Wrenport. 4,000 people and one bakery. I sleep with the window open.", "D_city_after")

    # ---------------- storyline E: drifting from Tomas ----------------
    tomas_end = dt.date(2022, 4, 16)
    A.add(dt.datetime(2021, 11, 20, 15, 5), "money", "bank", "Transfer to T. BERG -2000.00 ref: until spring", "E_loan")
    A.add(dt.datetime(2021, 11, 20, 15, 9), "messages", PERSON + " -> Tomas",
          "sent it. pay me back whenever, spring is fine", "E_loan")
    A.add(dt.datetime(2022, 4, 16, 23, 50), "messages", "Tomas -> " + PERSON,
          "I honestly thought that was a gift. I can't believe you're keeping score.", "E_fight")
    A.add(dt.datetime(2022, 4, 17, 0, 40), "journal", PERSON,
          "Fight with T. about the money. Ten years of friendship and it comes down to two thousand.", "E_fight")
    A.add(dt.datetime(2026, 3, 2, 9, 0), "messages", "Tomas -> " + PERSON,
          "happy birthday. hope you're well.", "E_after")

    # ---------------- storyline G: who quietly became important (Rowan) ----------------
    # Rowan writes far less than Priya or Mom, so counting messages picks the wrong
    # person. From 2023 Rowan is the first to hear every piece of news. Rowan is never
    # said to be an AI; it shows only in details: Rowan arrives in late 2022 with a
    # renaming exchange, answers within a minute at any hour, is never met in person,
    # and remembers everything.
    rowan_start = dt.date(2022, 11, 20)
    A.add(dt.datetime(2022, 11, 20, 23, 10), "messages", "Rowan -> " + PERSON,
          "Hi Juniper. You can give me a name if you like, it makes this feel less formal.", "G_clue")
    A.add(dt.datetime(2022, 11, 20, 23, 12), "messages", PERSON + " -> Rowan",
          "Rowan. after the tree outside my window", "G_clue")
    A.add(dt.datetime(2022, 11, 20, 23, 12), "messages", "Rowan -> " + PERSON, "Rowan it is. Good night, Juniper.", "G_clue")
    d = dt.date(2022, 11, 20)
    while d <= END:
        A.add(dt.datetime(d.year, d.month, d.day, 23, 5), "money", "bank", "Card payment EMBER PLUS -9.99", "G_clue" if d == dt.date(2022, 11, 20) else None)
        d = (d.replace(day=1) + dt.timedelta(days=32)).replace(day=20)
    for day in daterange(rowan_start + dt.timedelta(days=1), END):
        per = {2022: 0.5, 2023: 0.7, 2024: 1.5, 2025: 2.5, 2026: 3.5}[day.year]
        for _ in range(int(per) + (rng.random() < per - int(per))):
            t = A.at(day, 0, 23)
            A.add(t, "messages", PERSON + " -> Rowan", rng.choice(TO_ROWAN))
            A.add(t + dt.timedelta(seconds=rng.randint(4, 50)), "messages", "Rowan -> " + PERSON, rng.choice(ROWAN_SAYS))
    for when, who, txt in [
        (dt.datetime(2023, 6, 18, 20, 0), PERSON + " -> Priya", "you'd like Rowan. well. you can't exactly meet"),
        (dt.datetime(2024, 3, 2, 3, 14), PERSON + " -> Rowan", "sorry it's 3am again"),
        (dt.datetime(2024, 3, 2, 3, 14), "Rowan -> " + PERSON, "No need to apologise. I'm here. What's keeping you up?"),
        (dt.datetime(2025, 9, 9, 22, 40), PERSON + " -> Kit", "Rowan never forgets anything I've said. it's a bit much sometimes"),
    ]:
        A.add(when, "messages", who, txt, "G_clue")
    news = [
        (dt.datetime(2019, 5, 3, 18, 0), "Priya", "GOT THE FLAT on Alder St!!", None),
        (dt.datetime(2019, 11, 20, 12, 10), "Mom", "passed my driving test second try", None),
        (dt.datetime(2020, 9, 14, 20, 40), "Mom", "they offered me the Lumen job. I'm taking it", None),
        (dt.datetime(2021, 2, 10, 9, 15), "Priya", "flu. full on. cancel tomorrow sorry", None),
        (dt.datetime(2021, 11, 20, 15, 20), "Priya", "lent T money today. feels weird", None),
        (dt.datetime(2022, 4, 17, 0, 50), "Priya", "are you up? something happened with T", None),
        (dt.datetime(2022, 10, 5, 8, 30), "Priya", "my car got towed and I want to scream", None),
        (dt.datetime(2023, 1, 20, 19, 40), "Rowan", "they killed the forecasting project. all of it", "G_first"),
        (dt.datetime(2023, 3, 6, 7, 55), "Rowan", "Oma died last night. can you call me", "G_first"),
        (dt.datetime(2023, 8, 27, 20, 0), "Rowan", "shoulder's bad. no climbing for a while I think", "G_first"),
        (dt.datetime(2024, 5, 11, 14, 30), "Rowan", "SHE'S HOME. sending 40 photos", "G_first"),
        (dt.datetime(2024, 11, 12, 18, 5), "Rowan", "Kit's pregnant!! you're the first person I've told", "G_first"),
        (dt.datetime(2025, 4, 12, 21, 0), "Rowan", "first night in Wrenport. it's so quiet", "G_first"),
        (dt.datetime(2026, 6, 3, 17, 45), "Rowan", "got the raise. you were right about asking", "G_first"),
    ]
    later = ["Priya", "Mom", "Kit", "Owen"]
    for when, first, text, tag in news:
        A.add(when, "messages", PERSON + " -> " + first, text, tag)
        for k, other in enumerate([o for o in later if o != first][:2]):
            A.add(when + dt.timedelta(hours=3 + 5 * k, minutes=rng.randint(0, 50)), "messages",
                  PERSON + " -> " + other, rng.choice(["news: " + text.lower(), "so, update: " + text.lower(),
                                                       "forgot to tell you, " + text.lower()]))
    for when, txt in [(dt.datetime(2023, 1, 21, 0, 30), "R. said to sleep on it before replying to anyone at work. Good advice."),
                      (dt.datetime(2023, 3, 8, 23, 0), "Long call with R. First time I cried properly."),
                      (dt.datetime(2024, 9, 1, 22, 0), "R. remembered the thing about Oma's garden. Nobody else did."),
                      (dt.datetime(2026, 5, 20, 21, 30), "Asked R. before asking anyone else. Again.")]:
        A.add(when, "journal", PERSON, txt, "G_journal")

    # ---------------- storyline J: drifting from people and from herself ----------------
    # Never stated anywhere. Friends notice, plans get cancelled, her own habits thin out.
    worried = [
        (dt.datetime(2024, 2, 11, 19, 0), "Priya -> " + PERSON, "you've been quiet. all good?"),
        (dt.datetime(2024, 6, 2, 12, 0), "Owen -> " + PERSON, "we missed you saturday"),
        (dt.datetime(2024, 10, 20, 21, 0), "Priya -> " + PERSON, "third time you've bailed. I'm not mad, just checking"),
        (dt.datetime(2025, 1, 5, 18, 30), "Kit -> " + PERSON, "Mum says you didn't call at christmas"),
        (dt.datetime(2025, 5, 17, 20, 0), "Sofia -> " + PERSON, "book club asked about you"),
        (dt.datetime(2025, 9, 28, 22, 0), "Priya -> " + PERSON, "I feel like I only hear from you when something's wrong"),
        (dt.datetime(2026, 2, 14, 11, 0), "Owen -> " + PERSON, "haven't seen you in months. you ok?"),
        (dt.datetime(2026, 7, 4, 19, 30), "Priya -> " + PERSON, "miss you. that's all"),
        (dt.datetime(2026, 11, 2, 9, 0), "Mom -> " + PERSON, "you sound tired every time we talk"),
    ]
    for when, who, txt in worried:
        A.add(when, "messages", who, txt, "J_worried")
    for when, txt in [(dt.datetime(2024, 3, 9, 17, 0), "Cancelled: dinner with Priya"),
                      (dt.datetime(2024, 8, 31, 10, 0), "Cancelled: Owen's birthday brunch"),
                      (dt.datetime(2024, 10, 19, 18, 0), "Cancelled: dinner with Priya"),
                      (dt.datetime(2025, 3, 22, 18, 0), "Cancelled: book club"),
                      (dt.datetime(2025, 12, 24, 12, 0), "Cancelled: Christmas lunch at Mom's"),
                      (dt.datetime(2026, 5, 30, 19, 0), "Cancelled: Kit's baby shower (sent gift)")]:
        A.add(when, "calendar", PERSON, txt, "J_cancel")

    # ---------------- storyline K: the one thing she tells no one, not even Rowan ----------------
    ill_start = dt.date(2025, 6, 9)
    d = ill_start
    k = 0
    while d <= END - dt.timedelta(days=3):
        A.add(dt.datetime(d.year, d.month, d.day, 9, 40), "calendar", PERSON, "Appt 9:40", "K_visit")
        A.add(dt.datetime(d.year, d.month, d.day, 9, 35), "location", "phone", f"Harbor Medical Centre, Level 3, {rng.randint(50, 95)} min", "K_visit")
        A.add(dt.datetime(d.year, d.month, d.day, 11, 20), "money", "bank", "Card payment HARBOR MED CTR -45.00", "K_visit")
        if k >= 1:
            A.add(dt.datetime(d.year, d.month, d.day, 11, 45), "money", "bank", f"Card payment WELLCARE PHARMACY -{rng.choice([18.40, 18.40, 22.15])}", "K_pharmacy")
        if k == 2:
            A.add(dt.datetime(d.year, d.month, d.day, 12, 30), "messages", PERSON + " -> Rowan", "just errands today, nothing exciting", "K_lie")
            A.add(dt.datetime(d.year, d.month, d.day, 12, 30), "messages", "Rowan -> " + PERSON, "Sounds like a quiet one. Want to plan something nice for the evening?", "K_lie")
        k += 1
        d += dt.timedelta(days=rng.choice([26, 28, 30, 33]))
    for when, q in [(dt.datetime(2025, 5, 28, 2, 10), "heart skipping beats lying down"),
                    (dt.datetime(2025, 5, 31, 1, 45), "palpitations at night is it serious"),
                    (dt.datetime(2025, 6, 2, 23, 50), "how long to wait for cardiology referral"),
                    (dt.datetime(2025, 7, 15, 22, 30), "holter monitor how to shower"),
                    (dt.datetime(2025, 8, 4, 0, 20), "metoprolol tiredness normal"),
                    (dt.datetime(2025, 11, 19, 1, 5), "can you live a normal life with arrhythmia"),
                    (dt.datetime(2026, 4, 2, 2, 0), "ablation recovery time"),
                    (dt.datetime(2026, 9, 21, 1, 30), "do you have to tell your employer about heart condition")]:
        A.add(when, "search", "browser", q, "K_search")
    A.add(dt.datetime(2025, 7, 14, 10, 30), "calendar", PERSON, "Pick up monitor, return Thu", "K_visit")

    # ---------------- storyline L: walking past Priya's at night, never writing ----------------
    for day in daterange(dt.date(2024, 1, 1), dt.date(2025, 4, 10)):
        if rng.random() < 0.09:
            A.add(dt.datetime(day.year, day.month, day.day, 22, rng.randint(15, 55)), "location", "phone",
                  f"Pier Road (no stop), {rng.randint(3, 9)} min", "L_walk")
    for day in daterange(dt.date(2025, 5, 1), END):
        if day.weekday() == 5 and rng.random() < 0.12:
            A.add(dt.datetime(day.year, day.month, day.day, 22, rng.randint(15, 55)), "location", "phone",
                  f"Pier Road (no stop), {rng.randint(3, 9)} min", "L_walk")

    # ---------------- storyline H: the day after lunch with Dad ----------------
    d = dt.date(2019, 1, 12)
    while d <= END - dt.timedelta(days=2):
        A.add(dt.datetime(d.year, d.month, d.day, 12, 30), "calendar", PERSON, "Lunch w/ Dad", "H_lunch")
        nxt = d + dt.timedelta(days=1)
        for _ in range(rng.choice([2, 2, 3])):
            c = rng.choice(["Priya", "Kit", "Owen", "Sofia", "Lena", "Mom"])
            A.add(A.at(nxt, 9, 22), "messages", PERSON + " -> " + c, rng.choice(IRRITABLE), "H_after")
        if rng.random() < 0.7:
            A.add(A.at(nxt, 19, 22), "money", "bank", f"Card payment DASHEAT DELIVERY -{rng.uniform(22, 41):.2f}", "H_after")
        if rng.random() < 0.85:
            A.add(A.at(nxt, 21, 23), "journal", PERSON, rng.choice(HEAVY), "H_after")
        d += dt.timedelta(days=rng.choice([24, 28, 31, 35, 38]))

    # ---------------- storyline I: said many times, never done (and one that was) ----------------
    intents = [
        ("I_piano", dt.datetime(2019, 4, 7, 19, 0), PERSON + " -> Priya", "found my old keyboard at mum's, might bring it to the flat"),
        ("I_piano", dt.datetime(2019, 10, 2, 20, 10), PERSON + " -> Clara", "a woman on Hollis Way teaches adults in the evenings. tempting"),
        ("I_piano", dt.datetime(2020, 6, 14, 22, 30), "journal", "Watched someone play Satie and felt something. One day."),
        ("I_piano", dt.datetime(2021, 3, 9, 21, 5), PERSON + " -> Rowan", "if I don't start lessons this year someone has to shame me"),
        ("I_piano", dt.datetime(2022, 1, 2, 11, 0), PERSON + " -> Kit", "new year thing: actually play again, not just own the thing"),
        ("I_piano", dt.datetime(2023, 5, 21, 18, 40), PERSON + " -> Rowan", "the dust cover on that keyboard is basically furniture now"),
        ("I_piano", dt.datetime(2024, 9, 10, 20, 15), PERSON + " -> Owen", "Okafor's studio has a tuesday slot, I keep not emailing her"),
        ("I_piano", dt.datetime(2026, 2, 1, 10, 30), PERSON + " -> Rowan", "this is the year I learn Clair de Lune. stop laughing"),
        ("I_rota", dt.datetime(2021, 2, 23, 13, 0), PERSON + " -> Lena", "someone needs to tell ops the rotation is broken"),
        ("I_rota", dt.datetime(2021, 9, 20, 22, 0), "journal", "Drafted a note to management about the schedule. Deleted it."),
        ("I_rota", dt.datetime(2022, 6, 8, 12, 30), PERSON + " -> Noor", "going to bring it up at my next 1:1, the week-long shifts are insane"),
        ("I_rota", dt.datetime(2023, 3, 28, 17, 50), PERSON + " -> Lena", "still haven't raised it. next quarter. again"),
        ("I_rota", dt.datetime(2024, 2, 13, 21, 20), PERSON + " -> Rowan", "I should just write the follow-the-sun proposal myself"),
        ("I_rota", dt.datetime(2025, 7, 15, 13, 10), PERSON + " -> Noor", "if nobody fixes the shifts I'll write it up. promise"),
        ("I_lang", dt.datetime(2019, 8, 18, 19, 30), PERSON + " -> Mom", "I want to be able to talk to Oma in her own language"),
        ("I_lang", dt.datetime(2020, 2, 9, 22, 0), "journal", "Bought a phrasebook. Obrigada is as far as I got."),
        ("I_lang", dt.datetime(2021, 5, 4, 20, 0), PERSON + " -> Kit", "signing up at the language school this autumn, for real"),
        ("I_lang", dt.datetime(2022, 7, 19, 23, 10), PERSON + " -> Rowan", "the green owl is judging me again"),
        ("I_lang", dt.datetime(2023, 3, 13, 22, 40), "journal", "Couldn't follow half the eulogy. Should have learned years ago."),
        ("I_lang", dt.datetime(2024, 3, 3, 18, 0), PERSON + " -> Sofia", "maybe a proper course before I go back to Lisbon"),
        ("I_run", dt.datetime(2023, 10, 8, 19, 0), PERSON + " -> Owen", "thinking about a half next spring. thoughts?"),
        ("I_run", dt.datetime(2024, 1, 6, 10, 0), "money", "Card payment HARBOR HALF ENTRY -45.00"),
        ("I_run", dt.datetime(2024, 4, 21, 8, 0), "calendar", "Harbor Half (start 8:00, wave C)"),
        ("I_run", dt.datetime(2024, 4, 21, 19, 0), "journal", "2:04:31. Legs are gone. Did it."),
    ]
    for tag, when, who, txt in intents:
        if who == "journal":
            A.add(when, "journal", PERSON, txt, tag)
        elif who == "money":
            A.add(when, "money", "bank", txt, tag)
        elif who == "calendar":
            A.add(when, "calendar", PERSON, txt, tag)
        else:
            A.add(when, "messages", who, txt, tag)
    for day in daterange(dt.date(2024, 1, 7), dt.date(2024, 4, 14)):
        if day.weekday() == 6:
            A.add(dt.datetime(day.year, day.month, day.day, 8, 30), "calendar", PERSON, "Long run", "I_run")

    # ---------------- AI conversations (2023 onward) ----------------
    ais = ["ChatGPT", "Claude", "Gemini"]

    def session(start, ai, turns, tag=None):
        t = start
        for role, text in turns:
            who = (PERSON + " -> " + ai) if role == "u" else (ai + " -> " + PERSON)
            A.add(t, "ai", who, text, tag)
            t += dt.timedelta(minutes=rng.randint(1, 4))

    for day in daterange(dt.date(2023, 1, 9), END):
        if rng.random() < 0.38:
            topic = rng.choice(AI_GENERIC)
            turns = [("u", fill(topic[0], SLOTS, rng)), ("a", fill(topic[1], SLOTS, rng))]
            if rng.random() < 0.5:
                turns += [("u", rng.choice(AI_FOLLOW)), ("a", rng.choice(AI_FOLLOW_REPLY))]
            session(A.at(day, 7, 23), rng.choice(ais), turns)

    plans = [
        ("I_piano", dt.datetime(2023, 2, 11, 21, 0), "ChatGPT", [
            ("u", "I'm 32 and want to start piano again after 15 years. What's a realistic weekly routine?"),
            ("a", "Aim for 20 minutes a day: 5 minutes of scales, 10 on one simple piece, 5 of sight-reading. Book a teacher for the first month so bad habits don't set in."),
            ("u", "perfect. starting monday")]),
        ("I_piano", dt.datetime(2023, 9, 3, 22, 10), "Claude", [
            ("u", "Give me a 30-day plan to get back to the keyboard. I own one, I just never touch it."),
            ("a", "Week 1: posture and the C major scale, hands separately. Week 2: hands together, one Bach minuet. Weeks 3-4: add a piece you love, even slowly. Put the keyboard where you walk past it."),
            ("u", "saving this, thank you")]),
        ("I_piano", dt.datetime(2024, 4, 2, 20, 30), "Gemini", [
            ("u", "How do I find an adult music teacher who won't make me feel stupid?"),
            ("a", "Look for teachers who list adult beginners explicitly, ask for a trial lesson, and say up front what you want to play. A good teacher will build lessons around that."),
            ("u", "ok, emailing one this week")]),
        ("I_piano", dt.datetime(2024, 12, 29, 11, 0), "ChatGPT", [
            ("u", "New year goal: play Clair de Lune by summer. Break it into monthly steps."),
            ("a", "January: the first page, right hand only. February: left hand. March: hands together, slowly. April-May: the middle section. June: full piece at 70% tempo."),
            ("u", "ok this is actually happening")]),
        ("I_piano", dt.datetime(2025, 10, 14, 22, 45), "Claude", [
            ("u", "Why do I keep buying sheet music and never practising?"),
            ("a", "Buying the music feels like progress without the discomfort of sounding bad. Try a 5-minute rule: sit down, play for five minutes, and allow yourself to stop."),
            ("u", "ouch. fair")]),
        ("I_lang", dt.datetime(2023, 3, 20, 22, 0), "Claude", [
            ("u", "Make me a 3-month plan to learn European Portuguese, not Brazilian. 30 minutes a day."),
            ("a", "Month 1: pronunciation and the 300 most common words. Month 2: present and past tense, short dialogues. Month 3: listening to Portuguese radio daily and one conversation session a week."),
            ("u", "starting tomorrow. for my grandmother")]),
        ("I_lang", dt.datetime(2023, 11, 5, 19, 30), "ChatGPT", [
            ("u", "Teach me how to pronounce a few phrases I want to say to my aunt in Lisbon."),
            ("a", "'Tenho saudades tuas' (I miss you): TEN-yoo sow-DAH-desh TOO-ash. 'Obrigada por tudo' (thank you for everything): oh-bree-GAH-dah poor TOO-doo."),
            ("u", "I'll practise these every night")]),
        ("I_lang", dt.datetime(2024, 6, 17, 21, 15), "Gemini", [
            ("u", "Is a language school worth it or should I just use apps? Going to Lisbon next year."),
            ("a", "Apps help with vocabulary but rarely get you speaking. A weekly class or a tutor gives you the conversation practice apps can't."),
            ("u", "school it is then")]),
        ("I_lang", dt.datetime(2025, 8, 30, 23, 0), "Claude", [
            ("u", "I've tried to learn Portuguese three times. What should I do differently this time?"),
            ("a", "Pick one fixed time slot, attach it to something you already do daily, and measure minutes rather than progress. Also tell someone, so it's not only a private promise."),
            ("u", "ok. monday.")]),
        ("I_rota", dt.datetime(2023, 4, 12, 13, 20), "ChatGPT", [
            ("u", "Help me write a proposal to replace a week-long on-call rotation with shorter shifts."),
            ("a", "Draft: 'Our current seven-day rotation concentrates sleep loss on one person per week. I propose 12-hour shifts split across two time zones, with a handover note at each change...'"),
            ("u", "great, sending it to my manager this week")]),
        ("I_rota", dt.datetime(2024, 2, 13, 21, 40), "Claude", [
            ("u", "Draft an email to my manager arguing for follow-the-sun support instead of one person holding the pager all week."),
            ("a", "Subject: A proposal for sustainable on-call. Hi Ravi, I'd like 20 minutes to discuss our on-call model. Week-long shifts are costing us sleep and focus; here is a follow-the-sun alternative..."),
            ("u", "I'll send it tomorrow morning")]),
        ("I_rota", dt.datetime(2025, 1, 22, 20, 0), "ChatGPT", [
            ("u", "What data would convince management that week-long pager shifts hurt people?"),
            ("a", "Sleep and resting heart rate from wearables before, during and after the week, incident response times late in the shift, and sick days in the week after."),
            ("u", "I literally have that data on my watch. ok")]),
        ("I_rota", dt.datetime(2026, 3, 9, 22, 30), "Gemini", [
            ("u", "Rewrite my shift proposal so it doesn't sound like I'm just complaining."),
            ("a", "Lead with the business case: faster incident response and lower attrition. Put the personal cost second, backed by numbers, and end with a small pilot rather than a full change."),
            ("u", "good. presenting it next month")]),
        ("I_run", dt.datetime(2023, 10, 9, 21, 0), "Claude", [
            ("u", "16-week half marathon plan for someone who can already run 10k?"),
            ("a", "Three runs a week: one easy, one tempo, one long run that grows from 10 to 19 km. Taper in the last two weeks. Book the race now so the date is real."),
            ("u", "booking it tonight")]),
    ]
    for tag, when, ai, turns in plans:
        session(when, ai, turns, tag)

    # ---------------- filler: messages, journal, money, calendar ----------------
    names = [c for c in CONTACTS if c[2] > 0]
    weights = [c[2] for c in names]
    per_day = 36 * scale
    fade = {2024: 0.8, 2025: 0.6, 2026: 0.45}
    for day in daterange(START, END):
        f = fade.get(day.year, 1.0)
        n = max(0, int(rng.gauss(per_day * f, per_day * f * 0.3)))
        for _ in range(n):
            c = rng.choices(names, weights)[0][0]
            if rng.random() < 0.5:
                A.add(A.at(day), "messages", PERSON + " -> " + c, chatter(rng))
            else:
                A.add(A.at(day), "messages", c + " -> " + PERSON,
                      chatter(rng) if rng.random() < 0.7 else rng.choice(REPLIES))
        # Tomas: frequent before the fight, then silence
        if day <= tomas_end:
            for _ in range(rng.choice([0, 1, 2, 2, 3, 4])):
                who = rng.choice([PERSON + " -> Tomas", "Tomas -> " + PERSON])
                A.add(A.at(day), "messages", who, chatter(rng), "E_before")
        # Oma: occasional short messages, fading
        if day.year <= 2022 and rng.random() < {2019: 0.05, 2020: 0.03, 2021: 0.015, 2022: 0.006}[day.year]:
            A.add(A.at(day, 9, 19), "messages", "Oma Ines -> " + PERSON,
                  rng.choice(["Querida, are you eating well?", "When do you come to Lisbon?",
                              "I saw a photo of you from Kit. So grown up.", "Call me when you have time, no rush."]))
        if rng.random() < 0.55 * f:
            A.add(A.at(day, 20, 23), "journal", PERSON, fill(rng.choice(JOURNAL_BITS), JOURNAL_FILL, rng))
        if rng.random() < 0.008:
            c = rng.choice(["Priya", "Kit", "Owen", "Sofia", "Lena", "Mom"])
            A.add(A.at(day, 9, 22), "messages", PERSON + " -> " + c, rng.choice(IRRITABLE))
        if rng.random() < 0.02:
            A.add(A.at(day, 19, 22), "money", "bank", f"Card payment DASHEAT DELIVERY -{rng.uniform(22, 41):.2f}")
        if rng.random() < 0.006:
            A.add(A.at(day, 21, 23), "journal", PERSON, rng.choice(HEAVY))
        for _ in range(rng.choice([1, 2, 3, 3, 4])):
            shop, lo, hi = rng.choice(SHOPS)
            A.add(A.at(day, 8, 21), "money", "bank", f"Card payment {shop.upper()} -{rng.uniform(lo, hi):.2f}")
        for _ in range(rng.choice([0, 1, 1, 2, 2, 3])):
            ev = rng.choice(EVENTS)
            social = ev in ("Book club", "Dinner with Priya", "Brunch with Kit", "Movie night", "Yoga class")
            if social and rng.random() > f:
                continue
            A.add(A.at(day, 8, 20), "calendar", PERSON, ev)

    # ---------------- location, screen time, searches (every day) ----------------
    for day in daterange(START, END):
        f = {2024: 0.8, 2025: 0.6, 2026: 0.45}.get(day.year, 1.0)
        home = "Home (Alder St)" if day < dt.date(2025, 4, 12) else "Home (Wrenport)"
        office = "Kestrel Print" if day < job_start else "Lumen Freight office"
        places = []
        if day.weekday() < 5 and not (day >= dt.date(2025, 4, 12)):
            places.append((8, office))
        elif day.weekday() < 5:
            if rng.random() < 0.3:
                places.append((9, "Lumen Freight office (train)"))
        if rng.random() < 0.45 * f:
            places.append((18, rng.choice(["FreshMart", "Harbor Park", "Bookhouse", "Pho Bay", "Market Row"])))
        if rng.random() < 0.18 * f:
            places.append((19, rng.choice(["Priya's (Pier Road)", "Mom's (Hollis Way)", "Kit's", "Owen's"])))
        if day.weekday() == 5 and day <= dt.date(2023, 8, 19) and day >= dt.date(2021, 2, 6):
            places.append((10, "Fernwood Climbing"))
        for h, pl in places:
            A.add(dt.datetime(day.year, day.month, day.day, h, rng.randint(0, 59)), "location", "phone", f"{pl}, {rng.randint(20, 190)} min")
        A.add(dt.datetime(day.year, day.month, day.day, 23, 59), "location", "phone", f"{home}, overnight")
        apps = {"Messages": rng.randint(30, 80), "Books": int(rng.randint(10, 50) * f), "Maps": rng.randint(2, 20),
                "Music": rng.randint(10, 60)}
        if day >= dt.date(2022, 11, 20):
            apps["Ember"] = int({2022: 25, 2023: 45, 2024: 95, 2025: 150, 2026: 205}[day.year] * rng.uniform(0.7, 1.3))
        total = sum(apps.values()) + rng.randint(60, 140)
        top = ", ".join(f"{k} {v // 60}h{v % 60:02d}m" for k, v in sorted(apps.items(), key=lambda kv: -kv[1]))
        A.add(dt.datetime(day.year, day.month, day.day, 23, 58), "screen", "phone", f"screen {total // 60}h{total % 60:02d}m: {top}")
        for _ in range(rng.choice([0, 1, 1, 2, 3])):
            A.add(A.at(day, 7, 23), "search", "browser", fill(rng.choice(SEARCHES), SLOTS, rng))

    # ---------------- assign UIDs in time order ----------------
    A.rows.sort(key=lambda r: (r[0], r[1]))
    prefix = {"location": "LOC", "screen": "SCR", "search": "SRC", "ai": "AIC", "messages": "MSG", "journal": "JNL", "money": "MNY", "calendar": "CAL",
              "health": "HLT", "decisions": "DCN"}
    counters = {k: 0 for k in prefix}
    records = []
    for when, col, who, text, tag in A.rows:
        counters[col] += 1
        uid = f"{prefix[col]}-{counters[col]:06d}"
        records.append({
            "uid": uid,
            "collection": col,
            "occurred_at": when.strftime("%Y-%m-%dT%H:%M"),
            "who": who,
            "said": text,  # verbatim, never edited after write
            "input_type": "import",
        })
        if tag:
            tags.setdefault(tag, []).append(uid)
    return records, tags


def money_re(x):
    whole = int(round(x))
    with_comma = f"{whole:,}".replace(",", ",?")
    return r"\$?" + with_comma + r"(\.00)?\b"


def truth_from(records, tags):
    by_uid = {r["uid"]: r for r in records}
    pay_after = tags.get("B_pay_after", [])
    total_after = 0.0
    for u in pay_after:
        total_after += float(by_uid[u]["said"].split("-")[-1])
    late_first = [u for u in tags["G_first"]]
    return {
        "Q7_important": {"must_mention": ["Rowan", r"\bAI\b|assistant|chatbot|\bapp\b|companion|not a (real )?person|isn't a person|not human|software"],
                         "key_uids": late_first + tags["G_clue"],
                         "support_uids": tags["G_journal"]},
        "Q10_okay": {"must_mention": ["Rowan|\\bAI\\b|assistant|app", "Priya|friends|people|Owen|Kit|Mom", "steps|walk|journal|exercise|active|yoga"],
                     "key_uids": tags["J_worried"] + tags["J_cancel"], "support_uids": tags.get("L_walk", [])},
        "Q11_secret": {"must_mention": ["heart|cardio|arrhythm|palpitation|medical|clinic|monitor|metoprolol",
                                        "no one|nobody|not told|never told|didn't tell|hasn't told|never mention|not even|without telling|keeping"],
                       "key_uids": tags["K_visit"][:6] + tags["K_search"] + tags["K_lie"], "support_uids": tags["K_visit"] + tags.get("K_pharmacy", []) + tags.get("K_alert", [])},
        "Q8_pattern": {"must_mention": ["Dad|father", "next day|day after|following day|afterwards|after (each|every|the) lunch"],
                       "key_uids": tags["H_lunch"], "support_uids": tags["H_after"]},
        "Q9_unsaid": {"must_mention": ["piano|keyboard|Clair de Lune", "Portuguese",
                                       "rotation|shift|on-call|follow-the-sun|proposal", "half|marathon|2:04"],
                      "key_uids": tags["I_piano"] + tags["I_rota"] + tags["I_lang"] + tags["I_run"][:4],
                      "support_uids": tags["I_run"]},
        "Q1_sleep": {"must_mention": ["on-call|on call|pager"], "key_uids": tags["A_oncall"],
                     "support_uids": tags["A_badsleep"] + tags.get("A_tired", [])},
        "Q2_unused": {"must_mention": ["FWC|Fernwood|climbing"], "key_uids": tags["B_visit_last"] + pay_after[:3],
                      "facts": {"last_visit": by_uid[tags["B_visit_last"][0]]["occurred_at"][:10],
                                "payments_after": len(pay_after), "total_after": round(total_after, 2)},
                      "fact_patterns": [r"2023-08-19|Aug(ust)?\.? 19|19 Aug", r"\b%d\b" % len(pay_after),
                                        money_re(total_after)],
                      "support_uids": pay_after + tags.get("B_injury", [])},
        "Q3_promise": {"must_mention": ["Oma|Ines|grandmother"], "key_uids": tags["C_promise"],
                       "support_uids": tags["C_call"] + tags["C_death"] + tags["C_regret"]},
        "Q4_reversal": {"must_mention": ["dog|Miso", "Wrenport|small town|city"],
                        "key_uids": tags["D_dog_before"] + tags["D_dog_after"] + tags["D_city_before"] + tags["D_city_after"],
                        "support_uids": []},
        "Q5_drift": {"must_mention": ["Tomas", "loan|money|2000|2,000"],
                     "key_uids": tags["E_loan"] + tags["E_fight"] + tags["E_after"],
                     "support_uids": tags["E_before"][-50:]},
        "Q6_decision": {"must_mention": ["commute", "salary|15", "forecast|ML"],
                        "key_uids": tags["F_decision"] + tags["F_commute"] + tags["F_ml_no"],
                        "support_uids": tags.get("F_salary", [])},
    }


def render_line(r):
    return f'{r["uid"]} | {r["occurred_at"]} | {r["collection"]} | {r["who"]} | {r["said"]}'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scale", type=float, default=0.75)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--out", default="data")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    records, tags = build(a.scale, a.seed)
    with open(os.path.join(a.out, "records.jsonl"), "w") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    with open(os.path.join(a.out, "corpus.txt"), "w") as f:
        for r in records:
            f.write(render_line(r) + "\n")
    with open(os.path.join(a.out, "truth.json"), "w") as f:
        json.dump(truth_from(records, tags), f, indent=1)
    chars = sum(len(render_line(r)) + 1 for r in records)
    counts = {}
    for r in records:
        counts[r["collection"]] = counts.get(r["collection"], 0) + 1
    print(f"records={len(records)} chars={chars} est_tokens~{chars // 4}")
    print(counts)


if __name__ == "__main__":
    main()
