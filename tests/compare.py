"""Compares this package with the original on generated input: every public function, results and errors alike.

    python tests/compare.py [seed] [seconds]        (needs phonenumbers 9.0.46)"""
import collections
import os
import random
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import phonenumbers as a
import phonenumbers_blood as b
from phonenumbers import carrier as ac, geocoder as ag, timezone as az
from phonenumbers_blood import carrier as bc, geocoder as bg, timezone as bz

seed = int(sys.argv[1]) if len(sys.argv) > 1 else 1
seconds = float(sys.argv[2]) if len(sys.argv) > 2 else 60
R = random.Random(seed)
counts, wrong = collections.Counter(), collections.Counter()
FIELDS = list(vars(a.PhoneNumber()))


def plain(x):
    if type(x).__name__ in ("PhoneNumber", "FrozenPhoneNumber"):
        return tuple((type(v).__name__, v) for v in vars(x).values()), repr(x), str(x)
    if type(x).__name__ == "PhoneNumberMatch":
        return x.start, x.end, x.raw_string, plain(x.number), repr(x), str(x)
    if isinstance(x, (list, tuple)):
        return type(x).__name__, [plain(y) for y in x]
    if type(x).__name__ in ("PhoneMetadata", "NumberFormat", "PhoneNumberDesc"):
        return repr(x)
    return type(x).__name__, x


def outcome(f, args, kwargs):
    try:
        return plain(f(*args, **kwargs))
    except Exception as e:
        # The words of errors that Python itself raises are not part of the library.
        words = str(e) if type(e).__name__ in ("NumberParseException", "Exception", "ValueError", "StopIteration") else ""
        return "raised", type(e).__name__, words


def check(name, f, g, x, y, **kwargs):
    r, s = outcome(f, x, kwargs), outcome(g, y, kwargs)
    counts[name] += 1
    if r != s:
        wrong[name] += 1
        if wrong[name] <= 3:
            print("DIFFERENT", name, repr(y)[:400], kwargs, "\n   original:", repr(r)[:400], "\n   blood:   ", repr(s)[:400])
    return r


REGIONS = sorted(a.SUPPORTED_REGIONS)
ODD_REGIONS = [None, "ZZ", "001", "us", "gb", "", "XX", "\u00df", "US\0"]
CODES = sorted(a.COUNTRY_CODE_TO_REGION_CODE)
LANGS = ["en", "de", "fr", "zh", "ko", "ja", "ru", "ar", "xx", "", "zh_Hant", "es", "sq", "iw", "he", "bs"]
KINDS = list(range(11)) + [99, 12, -1]
SEPARATORS = ["-", " ", ".", "/", "(", ")", "  ", "\u00a0", "\u2010", "\u3000", "x", "ext", ";", ",", "#", "~", "*", "\u200b", "[", "]", "\uff0d", "\u00ad", "_"]
EXTENSIONS = [" ext. 123", " x4567", "x9", ";ext=55", " extension 7", "#12", " int 5", ",,1234", ", 99", " доб. 44", " anexo 3", " EXT 777#", "\uff58\uff14",
              " extensi\u00f3n 8", " extensio\u0301n 8", "-12345#", " x 12345678901234567890123", " ext.\u0663\u0664", ";ext=", " x", " \u0130nt 3", ";;5", ",5", "~7"]
SCRIPTS = [0x660, 0x6F0, 0x966, 0xFF10, 0x1D7CE]
EXAMPLES = {}
for region in REGIONS:
    EXAMPLES[region] = [n for n in (a.example_number_for_type(region, k) for k in KINDS) if n is not None]
WORLD = [a.example_number_for_non_geo_entity(c) for c in a.COUNTRY_CODES_FOR_NON_GEO_REGIONS]


def digits(lo=1, hi=18):
    return "".join(R.choice("0123456789") for _ in range(R.randint(lo, hi)))


def some_number():
    """A number of the original."""
    x = R.random()
    if x < .05:
        n = R.choice(WORLD)
    else:
        n = R.choice(EXAMPLES[R.choice(REGIONS)] or WORLD)
    m = a.PhoneNumber()
    m.merge_from(n)
    if R.random() < .5:
        s = str(m.national_number)
        i = R.randint(0, len(s))
        s = R.choice([s[:i] + digits(1, 3) + s[i + 1:], s[:-1] or "1", s[:i] + digits(1, max(1, len(s) - i)), s + digits(1, 4)])
        m.national_number = int(s[:19])
    return m


def odd_number():
    """A number with fields as nobody should set them."""
    m = some_number()
    for _ in range(R.randint(1, 3)):
        k = R.randint(0, 8)
        if k == 0: m.country_code = R.choice([None, 0, 1, 7, 44, 39, 52, 54, 800, 999, 210, -5, 10 ** 12, 10 ** 30])
        if k == 1: m.national_number = R.choice([0, 1, 12, 911, 112, 999, 10 ** 9, 10 ** 25])
        if k == 2: m.italian_leading_zero = R.choice([True, False, None])
        if k == 3: m.number_of_leading_zeros = R.choice([None, 0, 1, 2, 3, 12, -1])
        if k == 4: m.extension = R.choice([None, "", "12", "x", "0"])
        if k == 5: m.raw_input = R.choice([None, "", "+1 650 253 0000", "0" + str(m.national_number), str(m.national_number), "1800 FLOWERS", "abc", "a\0b", "\u0661\u0662"])
        if k == 6: m.country_code_source = R.choice([0, 1, 5, 10, 20])
        if k == 7: m.preferred_domestic_carrier_code = R.choice([None, "", "15", "31", " ", "\\1"])
    return m


def twin(m):
    n = b.PhoneNumber()
    n.__dict__.update(m.__dict__)
    return n


def decorated(s):
    out = []
    for c in s:
        if R.random() < .15:
            out.append(R.choice(SEPARATORS))
        out.append(c)
    return "".join(out)


def as_text(m):
    f = R.random()
    if f < .3:
        s = a.format_number(m, R.randint(0, 3))
    elif f < .45:
        s = a.format_out_of_country_calling_number(m, R.choice(REGIONS))
    elif f < .6:
        s = "0" * R.randint(0, 3) + str(m.national_number)
    elif f < .7:
        s = str(m.country_code) + str(m.national_number)
    else:
        s = decorated(R.choice(["+", "00", "", "0", "1", "011", "\uff0b", "++"]) + str(m.country_code) + str(m.national_number))
    if R.random() < .2:
        s += R.choice(EXTENSIONS)
    if R.random() < .1:
        base = R.choice(SCRIPTS)
        s = "".join(chr(base + ord(c) - 48) if "0" <= c <= "9" and R.random() < .8 else c for c in s)
    if R.random() < .08:
        s = "tel:" + s + R.choice([";phone-context=+1", ";phone-context=example.com", ";phone-context=", ";isub=1", ";phone-context=+44;isub=2", ";phone-context=1.2.", ";phone-context=a-b.c-", ";phone-context=+", ";ext=3;phone-context=+1-2"])
    if R.random() < .1:
        keys = {"2": "ABCabc", "3": "DEF", "4": "GHIi\u0131", "5": "JKL", "6": "MNO", "7": "PQRSs\u017f", "8": "TUV", "9": "WXYZx"}
        s = "".join(R.choice(keys[c]) if c in keys and R.random() < .7 else c for c in s)
    return s


ALPHABET = "0123456789" * 3 + "+-() .,;/x#*abcXYZ\n\t\0\\$~[]_%" + "\u00a0\u0665\u00e9\u0301\uff0b\uff11\u2060\ud800\U0001d7d8\U0001f600\u00b2\u2460\u200f\u20ac"


def junk():
    if R.random() < .1:
        return R.choice(["", " ", "+", "0", "+0", "++", "00", "\0", "+1", "+1 ", "x", "1x2", "a" * 300, "1" * 249, "1" * 250, "1" * 251, "+" * 250, "(" * 100 + "123",
                         "1-" * 100, ";phone-context=", "tel:", "12;ext=" + "1" * 30, " " * 200 + "123", "+" + "9" * 100, "\ud83d", "0" * 40, "12" + " " * 200 + "x1"])
    return "".join(R.choice(ALPHABET) for _ in range(R.randint(0, 25)))


def text_with_numbers():
    parts = []
    for _ in range(R.randint(1, 6)):
        parts.append(R.choice(["call", "on", "12/25/2024", "2012-01-02 08:00", "$", "\u20ac", "a", "\u00e9", ",", "(", ")", "pp. 12-34 (1995)", "12345678901234567890", ":", "/", "x", "#", "%", "\n", "\u0416", "9:30",
                               junk()]))
        parts.append(as_text(some_number()))
    return R.choice(["", " ", " "]).join(parts)


def region_of(m):
    if R.random() < .6:
        return a.region_code_for_country_code(m.country_code)
    return R.choice(REGIONS + ODD_REGIONS * 3)


ONE = """can_be_internationally_dialled is_number_geographical is_possible_number is_possible_number_with_reason is_valid_number
length_of_geographical_area_code length_of_national_destination_code national_significant_number number_type region_code_for_number
is_possible_short_number is_valid_short_number expected_cost is_carrier_specific""".split()
WITH_REGION = """format_out_of_country_calling_number format_in_original_format format_out_of_country_keeping_alpha_chars is_valid_number_for_region
is_possible_short_number_for_region is_valid_short_number_for_region expected_cost_for_region is_carrier_specific_for_region
is_sms_service_for_region""".split()
TEXT = "convert_alpha_characters_in_number is_alpha_number normalize_digits_only normalize_diallable_chars_only".split()
FORMATS = [dict(pattern=r"(\d{3})(\d{3})(\d+)", format=r"(\1) \2-\3"), dict(pattern=r"(\d+)(\d{3})", format=r"\1 \2", national_prefix_formatting_rule="$NP ($FG)"),
           dict(pattern=r"(\d{2})(\d{2,5})(\d{3})", format=r"\1.\2.\3", leading_digits_pattern=["[1-5]"], national_prefix_formatting_rule="$NP$FG"),
           dict(pattern=r"(\d)(\d*)", format=r"\2\\\1x", national_prefix_formatting_rule=""), dict(pattern=r"\d(\d*)", format=r"\g<1>\g<0>"),
           dict(pattern=r"(\d+)", format=r"\2"), dict(pattern="(", format=r"\1"), dict(pattern=r"(?P<a>\d+)", format=r"\1-\g<a>"), dict(pattern=r"(?P<b>\d)(?P=b)(\d+)", format=r"\g<b>\2"), dict(pattern=r"(\d{4})?(\d+)", format=r"\1-\2")]


def number_checks(m):
    n = twin(m)
    for name in ONE:
        check(name, getattr(a, name), getattr(b, name), (m,), (n,))
    for k in (0, 1, 2, 3, 7):
        check("format_number", a.format_number, b.format_number, (m, k), (n, k))
    r = region_of(m)
    for name in WITH_REGION:
        check(name, getattr(a, name), getattr(b, name), (m, r), (n, r))
    for pretty in (True, False):
        check("format_number_for_mobile_dialing", a.format_number_for_mobile_dialing, b.format_number_for_mobile_dialing, (m, r, pretty), (n, r, pretty))
    k = R.choice(KINDS)
    for name in ("is_possible_number_for_type", "is_possible_number_for_type_with_reason"):
        check(name, getattr(a, name), getattr(b, name), (m, k), (n, k))
    c = R.choice(["", "15", "014", None, "\\1", "x"])
    for name in ("format_national_number_with_carrier_code", "format_national_number_with_preferred_carrier_code"):
        check(name, getattr(a, name), getattr(b, name), (m, c), (n, c))
    chosen = R.sample(FORMATS, R.randint(0, 2))
    k = R.randint(0, 3)
    check("format_by_pattern", a.format_by_pattern, b.format_by_pattern, (m, k, [a.NumberFormat(**f) for f in chosen]), (n, k, [b.NumberFormat(**f) for f in chosen]))
    lang, script, region = R.choice(LANGS), R.choice([None, None, "Hant", "Latn"]), R.choice([None, None, "TW", "HK", "US", r])
    for name in ag.__all__:
        check(name, getattr(ag, name), getattr(bg, name), (m, lang, script, region), (n, lang, script, region))
    for name in ac.__all__:
        check(name, getattr(ac, name), getattr(bc, name), (m, lang, script, region), (n, lang, script, region))
    for name in az.__all__[1:]:
        check(name, getattr(az, name), getattr(bz, name), (m,), (n,))
    try:
        check("FrozenPhoneNumber", lambda x: hash(a.FrozenPhoneNumber(x)), lambda x: hash(b.FrozenPhoneNumber(x)), (m,), (n,))
    except TypeError:
        pass
    m2, n2 = twin(m), twin(m)
    m2 = a.PhoneNumber()
    m2.__dict__.update(m.__dict__)
    check("truncate_too_long_number", a.truncate_too_long_number, b.truncate_too_long_number, (m2,), (n2,))
    check("truncate_too_long_number", lambda x: x, lambda x: x, (m2,), (n2,))


def text_checks(s, r):
    keep = R.random() < .5
    m, n = a.PhoneNumber(), b.PhoneNumber()
    got = check("parse", a.parse, b.parse, (s, r), (s, r), keep_raw_input=keep)
    check("parse_into", a.parse, b.parse, (s, r, keep, m), (s, r, keep, n))
    check("parse_into", lambda x: x, lambda x: x, (m,), (n,))
    if got[0] != "raised" and R.random() < .3:
        number_checks(m)
    check("parse_unchecked", a.parse, b.parse, (s, r, keep, None, False), (s, r, keep, None, False))
    for name in TEXT:
        check(name, getattr(a, name), getattr(b, name), (s,), (s,))
    check("normalize_digits_only", a.normalize_digits_only, b.normalize_digits_only, (s, True), (s, True))
    for name in ("is_possible_number_string",):
        check(name, getattr(a, name), getattr(b, name), (s, r), (s, r))
    for name in ("connects_to_emergency_number", "is_emergency_number"):
        check(name, getattr(a, name), getattr(b, name), (s, r), (s, r))


def typing_checks(s, r):
    f, g = outcome(a.AsYouTypeFormatter, (r,), {}), outcome(b.AsYouTypeFormatter, (r,), {})
    if f[0] == "raised" or g[0] == "raised":
        return check("AsYouTypeFormatter", lambda: f, lambda: g, (), ())
    f, g = a.AsYouTypeFormatter(r), b.AsYouTypeFormatter(r)
    for c in s:
        remember = R.random() < .1
        if R.random() < .02:
            f.clear(), g.clear()
        if check("input_digit", f.input_digit, g.input_digit, (c, remember), (c, remember))[0] == "raised":
            break
        if R.random() < .5:
            check("get_remembered_position", f.get_remembered_position, g.get_remembered_position, (), ())


def matcher_checks(s, r):
    level, tries, size = R.choice([0, 1, 1, 2, 3]), R.choice([65535, 65535, 0, 1, 5]), R.choice([1, 1, 7, 12])
    check("PhoneNumberMatcher", lambda *x: list(a.PhoneNumberMatcher(*x)), lambda *x: list(b.PhoneNumberMatcher(*x)), (s, r, level, tries, size), (s, r, level, tries, size))


def match_checks():
    m = some_number()
    k = as_text(m)
    other = as_text(m) if R.random() < .7 else R.choice([as_text(some_number()), junk(), None, "", str(m.national_number)[-6:]])
    m2 = R.choice([m, some_number(), odd_number()])
    check("is_number_match", a.is_number_match, b.is_number_match, (k, other), (k, other))
    check("is_number_match", a.is_number_match, b.is_number_match, (m2, other), (twin(m2), other))
    check("is_number_match", a.is_number_match, b.is_number_match, (other, m2), (other, twin(m2)))
    check("is_number_match", a.is_number_match, b.is_number_match, (m, m2), (twin(m), twin(m2)))


def fixed_checks():
    """What does not depend on chance."""
    for name in a.__all__:
        x, y = getattr(a, name), getattr(b, name)
        if not callable(x) and name != "NON_DIGITS_PATTERN":
            check("constants", lambda: x, lambda: y, (), ()) if type(x) is type(y) else check("constants", lambda: (sorted(x), x == y), lambda: (sorted(y), True), (), ())
        if isinstance(x, type):
            public = lambda t: sorted(k for k in dir(t) if k[0] != "_")
            check("members", public, public, (x,), (y,))
            for k in public(x):
                if not callable(getattr(x, k)):
                    check("members", getattr, getattr, (x, k), (y, k))
    for cls in (a.PhoneNumberType, a.PhoneNumberFormat, a.MatchType, a.ValidationResult, a.CountryCodeSource):
        for v in list(range(-1, 25)) + [99]:
            check("to_string", cls.to_string, getattr(b, cls.__name__).to_string, (v,), (v,))
    for r in REGIONS + ODD_REGIONS:
        for name in "country_code_for_region country_code_for_valid_region example_number invalid_example_number is_mobile_number_portable_region is_nanpa_country supported_types_for_region".split():
            if (name, r) != ("example_number", None):
                check(name, getattr(a, name), getattr(b, name), (r,), (r,))
        for strip in (True, False):
            check("ndd_prefix_for_region", a.ndd_prefix_for_region, b.ndd_prefix_for_region, (r, strip), (r, strip))
        for k in KINDS:
            if r is not None:
                check("example_number_for_type", a.example_number_for_type, b.example_number_for_type, (r, k), (r, k))
        for name in ("metadata_for_region", "short_metadata_for_region"):
            check(name, getattr(a.PhoneMetadata, name), getattr(b.PhoneMetadata, name), (r,), (r,))
    for c in CODES + [0, 999, None, -1, 2000]:
        for name in "country_mobile_token region_code_for_country_code region_codes_for_country_code supported_types_for_non_geo_entity example_number_for_non_geo_entity".split():
            check(name, getattr(a, name), getattr(b, name), (c,), (c,))
        check("metadata_for_nongeo_region", a.PhoneMetadata.metadata_for_nongeo_region, b.PhoneMetadata.metadata_for_nongeo_region, (c,), (c,))
        for k in KINDS:
            check("is_number_type_geographical", a.is_number_type_geographical, b.is_number_type_geographical, (k, c), (k, c))
    check("supported_calling_codes", a.supported_calling_codes, b.supported_calling_codes, (), ())
    from phonenumbers.data import _ALT_NUMBER_FORMATS as x
    from phonenumbers_blood.data import _ALT_NUMBER_FORMATS as y
    check("alternative formats", lambda d: repr(sorted(d.items())), lambda d: repr(sorted(d.items())), (x,), (y,))
    for text in (None, 5, b"12345", ["1"], 1.5):
        check("parse, wrong type", a.parse, b.parse, (text, "US"), (text, "US"))
    for args in (("x", "US", None), ("x", "US", 1, -1), (None, "US"), ("+1 650 253 0000", None), ("650 253 0000", "US", 7)):
        check("PhoneNumberMatcher", lambda *x: list(a.PhoneNumberMatcher(*x)), lambda *x: list(b.PhoneNumberMatcher(*x)), args, args)


if __name__ == "__main__":
    fixed_checks()
    end = time.time() + seconds
    while time.time() < end:
        m = some_number()
        number_checks(m)
        number_checks(odd_number())
        for s in (as_text(m), junk()):
            text_checks(s, region_of(m))
        typing_checks(R.choice([as_text(m), digits(), junk(), str(m.national_number)]), region_of(m))
        matcher_checks(text_with_numbers(), region_of(m))
        match_checks()
    print("%d comparisons of %d functions, %d different" % (sum(counts.values()), len(counts), sum(wrong.values())))
    if wrong:
        print(wrong)
    sys.exit(bool(wrong))
