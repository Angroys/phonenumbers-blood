"""Writes src/unicode.blood: the character facts the port needs, from this Python's own Unicode tables."""
import os
import re
import unicodedata

ALL = [chr(i) for i in range(0x110000)]


def ranges(test):
    out, start = [], None
    for i, c in enumerate(ALL):
        if test(c):
            if start is None:
                start = i
        elif start is not None:
            out.append((start, i - 1))
            start = None
    if start is not None:
        out.append((start, 0x10FFFF))
    return out


def table(name, doc, rows):
    flat = [str(x) for r in rows for x in r]
    lines = [", ".join(flat[i:i + 16]) for i in range(0, len(flat), 16)]
    return f"/// {doc}\nconst {name}: [u32; {len(flat)}] = [\n    " + ",\n    ".join(lines) + ",\n]\n"


digits = []  # runs of characters whose digit values go up by one: first, last, value of the first
for i, c in enumerate(ALL):
    v = unicodedata.digit(c, -1)
    if i < 128 or v < 0:
        continue
    if digits and digits[-1][1] == i - 1 and digits[-1][2] + i - digits[-1][0] == v:
        digits[-1][1] = i
    else:
        digits.append([i, i, v])
word, space, nd = re.compile(r"\w"), re.compile(r"\s"), re.compile(r"\d")
high = lambda f: ranges(lambda c: c >= "\x80" and f(c))
text = f"""/// Character facts from Unicode {unicodedata.unidata_version}. Written by tools/gen_unicode.py; do not edit.
namespace pnb

"""
text += table("DIGITS", "Characters above ASCII with a digit value: first, last, value of the first.", digits)
text += table("DECIMALS", "Characters above ASCII that `\\d` matches.", high(nd.match))
text += table("WORDS", "Characters above ASCII that `\\w` matches.", high(word.match))
text += table("SPACES", "Characters above ASCII that `\\s` matches.", high(space.match))
text += table("CURRENCY", "Currency symbols above ASCII.", high(lambda c: unicodedata.category(c) == "Sc"))
latin = lambda c: (c <= "\u024f" or "\u1e00" <= c <= "\u1eff" or "\u0300" <= c <= "\u036f") and unicodedata.category(c) in (
    "Lu", "Ll", "Lt", "Lm", "Lo", "Mn")
text += table("LATIN", "Letters and accents of the Latin blocks above ASCII.", high(latin))
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src", "unicode.blood"), "w") as f:
    f.write(text)
