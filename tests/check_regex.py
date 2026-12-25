"""The matcher in Blood against Python's `re`, on random patterns and texts. Run: python tests/check_regex.py [seed] [count]"""
import ctypes, os, random, re, sys, warnings
warnings.simplefilter("ignore")
here = os.path.dirname(os.path.abspath(__file__))
lib = ctypes.PyDLL(os.path.join(here, "..", "phonenumbers_blood", "_core.dylib"))
P, N, I = ctypes.c_char_p, ctypes.c_size_t, ctypes.c_int64
lib.pnb_re.argtypes = (P, N, I, P, N, I, I, ctypes.c_void_p, N)
lib.pnb_re.restype = I
out = (I * 42)()

def ours(p, s, at, mode):
    a, b = p.encode(), s.encode()
    r = lib.pnb_re(a, len(a), 0, b, len(b), at, mode, out, 42)
    if r == 0: raise SystemExit(f"trap {lib.blood_last_trap_code()} on {p!r} {s!r}")
    if r == 3: return "bad"
    if r == 4: return "steps"
    return None if r == 2 else list(out)

R = random.Random(int(sys.argv[1]) if len(sys.argv) > 1 else 1)
CH = "0123456789ab -\n\u00e9\u0665"
def cls():
    n = R.randint(1, 3)
    items = "".join(R.choice(["0", "1-4", "a", "b", r"\d", "5-9", " ", r"\s", r"\w", r"\-", "é", r"\D"]) for _ in range(n))
    return "[" + R.choice(["", "", "^"]) + items + "]"
def atom(d):
    x = R.random()
    if x < .3: return R.choice("0123ab")
    if x < .45: return R.choice([r"\d", r"\D", r"\w", r"\s", r"\S", ".", "é"])
    if x < .6: return cls()
    if x < .64: return R.choice(["^", "$", r"\b", r"\B"])
    if d > 2: return "1"
    if x < .82: return "(?:" + alt(d + 1) + ")"
    if x < .94: return "(" + alt(d + 1) + ")"
    return R.choice(["(?=", "(?!"]) + alt(d + 1) + ")"
def seq(d):
    o = ""
    for _ in range(R.randint(0 if R.random() < .1 else 1, 3)):
        a = atom(d)
        if a not in ("^", "$", r"\b", r"\B") and not a.startswith(("(?=", "(?!")) and R.random() < .4:
            a += R.choice(["?", "*", "+", "{2}", "{1,3}", "{0,2}", "{2,}", "{,2}"]) + R.choice(["", "", "?"])
        o += a
    return o
def alt(d): return "|".join(seq(d) for _ in range(R.choice([1, 1, 1, 2, 3])))
n = bad = skipped = 0
total = int(sys.argv[2]) if len(sys.argv) > 2 else 30000
for _ in range(total):
    p = alt(0)
    try: c = re.compile(p)
    except re.error: continue
    if c.groups > 20: continue
    for _ in range(4):
        s = "".join(R.choice(CH) for _ in range(R.randint(0, 9)))
        for mode, f in ((0, c.match), (1, c.fullmatch), (2, c.search)):
            m = f(s); g = ours(p, s, 0, mode)
            off = lambda i: -1 if i < 0 else len(s[:i].encode())
            want = None if m is None else [off(x) for k in range(c.groups + 1) for x in m.span(k)]
            got = g if g is None or isinstance(g, str) else g[:2 * c.groups + 2]
            if g == "steps": skipped += 1; continue
            n += 1
            if want != got:
                bad += 1
                if bad < 8: print(repr(p), repr(s), mode, want, got)
print(f"{n} comparisons, {bad} different, {skipped} stopped at the step limit")
sys.exit(bad > 0)
