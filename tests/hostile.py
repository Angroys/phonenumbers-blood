"""Input that is meant to break things: Python has to survive it, give errors as Python errors, and not lose memory."""
import copy
import os
import pickle
import random
import resource
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import phonenumbers_blood as p
from phonenumbers_blood import _core, carrier, geocoder, timezone

R = random.Random(7)
BIG = 300_000
TEXTS = {
    "digits": "1" * BIG, "brackets": "(" * BIG, "pairs": "(1)" * (BIG // 3), "dashes": "1-" * (BIG // 2), "spaces": " " * BIG, "plus": "+" * BIG,
    "slashes": "1/2" * (BIG // 3), "x": "1x" * (BIG // 2), "wide": "\uff11" * 100_000, "emoji": "\U0001f600" * 75_000, "surrogates": "\ud800" * 100_000,
    "nul": "\0" * BIG, "letters": "abc" * (BIG // 3), "ext": "123 ext. " * (BIG // 9), "open": "+1 (650 " * (BIG // 8), "lines": "650 253 0000\n" * (BIG // 13),
    "dots": "12...." * (BIG // 6), "context": "tel:1;phone-context=" * (BIG // 20),
    "noise": "".join(R.choice("0123456789+-() ./x#;,~\u00a0\uff0be\n") for _ in range(BIG)),
}
SKIPPED = {"PhoneMetadata", "NumberFormat", "PhoneNumberDesc", "enable_pattern_cache"}


def attempt(f, *args):
    try:
        return f(*args)
    except Exception as e:
        assert not isinstance(e, (MemoryError, SystemError)), e
        assert "trap" not in str(e), (f, str(args)[:200], e)
        return e


slowest = (0, "")
for name, text in TEXTS.items():
    for f in (p.normalize_digits_only, p.normalize_diallable_chars_only, p.convert_alpha_characters_in_number, p.is_alpha_number, p.phonenumberutil._normalize,
              p.phonenumberutil._extract_possible_number, p.phonenumberutil._is_viable_phone_number, p.phonenumberutil._maybe_strip_extension):
        attempt(f, text)
    for region in ("US", None, "DE"):
        attempt(p.parse, text, region)
        attempt(p.parse, text[:250], region)
        attempt(p.is_number_match, text, text[:200])
        attempt(p.is_number_match, text[:200], text[:249])
        attempt(p.is_emergency_number, text, region)
        for level in range(4):
            t = time.time()
            attempt(lambda: list(p.PhoneNumberMatcher(text, region, level)))
            slowest = max(slowest, (time.time() - t, name + " in the matcher"))
print("huge texts: ok; slowest %.2f s (%s)" % slowest)

# Every function with arguments of every wrong kind.
VALUES = [None, "", "1", "+1", b"1", 0, 1, -1, 2 ** 70, 1.5, float("nan"), [], {}, object(), p.PhoneNumber(), p.parse("+16502530000"), "US", "\ud800", "a\0b",
          p.PhoneNumber(10 ** 30, 10 ** 400, "\ud800" * 5000, True, 10 ** 9, "\0" * 5000, 5, "9" * 5000), p.NumberFormat("(", "\\9"), [p.NumberFormat("(a|b)*?c", "\\1")],
          [p.NumberFormat(r"(\d+)" * 30, "\\30")], [p.NumberFormat("(?:" * 200 + ")" * 200, "")], [p.NumberFormat(r"(?:(?:\d*)*)*x", "x")], [p.NumberFormat(r"\d{60000}{60000}", "")]]
calls = 0
functions = [getattr(p, n) for n in p.__all__ if n not in SKIPPED and callable(getattr(p, n))]
functions += [getattr(m, n) for m in (geocoder, carrier, timezone) for n in m.__all__ if callable(getattr(m, n))]
for f in functions:
    for _ in range(1500):
        args = [copy.deepcopy(R.choice(VALUES)) if R.random() < .5 else R.choice(VALUES) for _ in range(R.randint(0, 4))]
        r = attempt(f, *args)
        if hasattr(r, "input_digit"):
            for v in ("1", "\ud800", "", "\0"):
                attempt(r.input_digit, v, True)
            attempt(r.get_remembered_position)
        if isinstance(r, p.PhoneNumberMatcher):
            attempt(list, r)
        calls += 1
print("wrong arguments: %d calls, ok" % calls)

# Patterns that take forever stop with an error.
t = time.time()
slow = attempt(p.format_by_pattern, p.parse("+4915123456789"), 2, [p.NumberFormat(r"(?:\d*\d*)*(?:\d*\d*)*x", "x")])
print("endless pattern: %s after %.2f s" % (type(slow).__name__ if isinstance(slow, Exception) else repr(slow), time.time() - t))

# Copies and pickles.
n = p.parse("+390236618300 ext. 5", keep_raw_input=True)
for x in (n, p.FrozenPhoneNumber(n), p.PhoneMetadata.metadata_for_region("GB")):
    assert pickle.loads(pickle.dumps(x)) == x and copy.deepcopy(x) == x
print("copies and pickles: ok")


def work(errors, seed):
    r = random.Random(seed)
    try:
        for _ in range(3000):
            s = "+1650253%04d" % r.randint(0, 9999)
            m = p.parse(s)
            assert p.format_number(m, 0) == s and geocoder.description_for_number(m, "en") == "Mountain View, CA"
            assert len(list(p.PhoneNumberMatcher("call " + s + " now", "US"))) == 1
    except BaseException as e:
        errors.append(e)


errors = []
threads = [threading.Thread(target=work, args=(errors, i)) for i in range(8)]
[t.start() for t in threads]
[t.join() for t in threads]
assert not errors, errors[0]
print("8 threads: ok")


def round_():
    for s in ("+16502530000", "020 8366 1177", "1800 FLOWERS", "junk", "+44 20 7946 0000 ext. 12"):
        m = attempt(p.parse, s, "GB")
        if isinstance(m, p.PhoneNumber):
            for k in range(4):
                p.format_number(m, k)
            p.format_in_original_format(m, "GB"), p.is_valid_number(m), geocoder.description_for_number(m, "en")
    f = p.AsYouTypeFormatter("US")
    for c in "6502530000":
        f.input_digit(c)
    list(p.PhoneNumberMatcher("a 650 253 0000 b +442083661177 c", "US", 3))
    p.format_by_pattern(m, 2, [p.NumberFormat(r"(\d+)", "\\1")])


for _ in range(2000):
    round_()
before = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
for _ in range(20000):
    round_()
grown = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss - before
print("memory: %d KB more after 20000 more rounds" % (grown // 1024))
assert grown < 2 << 20
