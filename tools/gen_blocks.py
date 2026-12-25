"""Prints the names and ranges for phonenumbers_blood/unicode_util.py: python -I tools/gen_blocks.py SITE_PACKAGES"""
import sys
sys.path[:0] = [sys.argv[1]]
from phonenumbers.unicode_util import Block, Category
line = "   "
for name, r in vars(Block).items():
    if name.isupper() and name[0] != "_" and r.start >= 0:
        word = " %s:%x-%x" % (name, r.start, r.end)
        if len(line) + len(word) > 125:
            print(line)
            line = "   "
        line += word
print(line)
print(" ".join("%s:%s" % (n, v) for n, v in vars(Category).items() if n.isupper()))
