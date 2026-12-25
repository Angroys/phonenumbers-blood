"""Times the original (phonenumbers 9.0.46) and this package in one process: median of 9 runs each, in turns.
Processor time, so that other programs on the machine disturb it less.

    python bench.py [--cache] [words of a case]      --cache switches on the original's own pattern cache, its best case"""
import gc
import random
import statistics
import sys
import time

import phonenumbers as a
import phonenumbers_blood as b
from phonenumbers import carrier as ac, geocoder as ag, timezone as az
from phonenumbers_blood import carrier as bc, geocoder as bg, timezone as bz

if "--cache" in sys.argv:
    a.enable_pattern_cache()
RUNS = 9
R = random.Random(3)
FEW = ["GB", "US", "DE", "FR", "IT", "RO", "IN", "BR"]


def texts(n, regions):
    out = []
    for i in range(n):
        r = regions[i % len(regions)]
        m = a.example_number_for_type(r, R.choice([0, 1, 1, 3])) or a.example_number(r)
        s = str(m.national_number)
        m.national_number = int(s[:-3] + "%03d" % R.randint(0, 999))
        out.append((a.format_number(m, R.choice([0, 1, 2, 2])), r))
    return out


few, world = texts(2000, FEW), texts(2000, sorted(a.SUPPORTED_REGIONS))
WORDS = "the price of a call is due before noon and our office in town opens at 9:30 on 12/04/2025 for order 48213 or so".split()


def prose(size):
    out, n = [], 0
    while n < size:
        out.append(R.choice(WORDS) if R.random() < .97 else R.choice(few)[0])
        n += len(out[-1]) + 1
    return " ".join(out)


keys = [(("+" if s[0] == "+" else "") + a.normalize_digits_only(s), r) for s, r in few[:200]]
small, large = prose(300), prose(300_000)


def parsed(p, items):
    return [p.parse(s, r) for s, r in items]


def everything(p, items):
    out = []
    for s, r in items:
        n = p.parse(s, r)
        out.append((p.is_valid_number(n), p.is_possible_number(n), p.region_code_for_number(n), p.number_type(n), p.format_number(n, 0), p.format_number(n, 1), p.format_number(n, 2)))
    return out


def typed(p, items):
    out = []
    for s, r in items:
        f = p.AsYouTypeFormatter(r)
        for c in s:
            x = f.input_digit(c)
        out.append(x)
    return out


def named(m, numbers):
    g, c, z = m
    return [(g.description_for_number(n, "en"), c.name_for_number(n, "en"), z.time_zones_for_number(n)) for n in numbers]


def found(p, text):
    return [(m.start, m.raw_string) for m in p.PhoneNumberMatcher(text, "GB")]


A, B = parsed(a, few), parsed(b, few)
A2, B2 = parsed(a, world), parsed(b, world)
P, Q = (a, b), ((ag, ac, az), (bg, bc, bz))
CASES = [
    ("parse 1 number (GB)", 500, lambda i: parsed(P[i], few[:1])),
    ("check and format 1 parsed number (3 ways)", 300, lambda i: [(P[i].is_valid_number(n), [P[i].format_number(n, k) for k in (0, 1, 2)]) for n in (A, B)[i][:1]]),
    ("parse 2000 numbers, 8 countries", 1, lambda i: parsed(P[i], few)),
    ("parse 2000 numbers, all countries", 1, lambda i: parsed(P[i], world)),
    ("is_valid_number, 2000 numbers, 8 countries", 1, lambda i: [P[i].is_valid_number(n) for n in (A, B)[i]]),
    ("format 2000 numbers nationally, all countries", 1, lambda i: [P[i].format_number(n, 2) for n in (A2, B2)[i]]),
    ("format 2000 numbers as E164", 1, lambda i: [P[i].format_number(n, 0) for n in (A2, B2)[i]]),
    ("parse, check, classify, format 3 ways, 2000 numbers, 8 countries", 1, lambda i: everything(P[i], few)),
    ("the same, all countries", 1, lambda i: everything(P[i], world)),
    ("find numbers in 300 characters", 20, lambda i: found(P[i], small)),
    ("find numbers in 300,000 characters", 1, lambda i: found(P[i], large)),
    ("as-you-type, digits of 200 numbers", 1, lambda i: typed(P[i], keys)),
    ("as-you-type, 200 numbers with spaces and brackets", 1, lambda i: typed(P[i], few[:200])),
    ("place, carrier and time zone, 2000 numbers", 1, lambda i: named(Q[i], (A, B)[i])),
    ("is_number_match of 500 pairs of texts", 1, lambda i: [P[i].is_number_match(s, "+" + s[-9:]) for s, _ in few[:500]]),
]

only = [x for x in sys.argv[1:] if not x.startswith("--")]
print("%-68s %12s %12s" % ("milliseconds" + (", original with its cache" if "--cache" in sys.argv else ""), "original", "blood"))
for name, repeat, f in CASES:
    if only and not any(o in name for o in only):
        continue
    x, y = f(0), f(1)
    assert repr(x) == repr(y), name
    times = ([], [])
    gc.collect()
    for run in range(RUNS):
        for i in (0, 1) if run % 2 else (1, 0):
            t = time.process_time()
            for _ in range(repeat):
                r = f(i)
            times[i].append((time.process_time() - t) / repeat * 1000)
            del r
    print("%-68s %12.4f %12.4f" % (name, statistics.median(times[0]), statistics.median(times[1])), flush=True)
