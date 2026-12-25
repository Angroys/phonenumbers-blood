"""Finding phone numbers in text."""
from . import _core
from ._core import ROOM, buffer, encode, error, give_back
from .phonenumber import PhoneNumber
from .phonenumberutil import (PhoneNumberFormat, _db, _fill, _flags,
                              _format_nsn_using_pattern, _nsn, format_number)
from .util import UnicodeMixin
from .unicode_util import Block, Category, is_letter


def _limit(lower, upper):
    """The part of a pattern that says how often something may come."""
    if lower < 0 or upper <= 0 or upper < lower:
        raise Exception("Illegal argument to _limit")
    return "{%d,%d}" % (lower, upper)


class Leniency(object):
    """How sure to be that something is a phone number, from the loosest."""
    POSSIBLE, VALID, STRICT_GROUPING, EXACT_GROUPING = range(4)


def _check(op, numobj, candidate, groups=""):
    d = _db()
    nsn, extension, raw = encode(_nsn(numobj)), encode(numobj.extension or ""), encode(numobj.raw_input or "")
    s, g = encode(candidate), encode(groups)
    zeros = -1
    if numobj.italian_leading_zero:
        zeros = 1 if numobj.number_of_leading_zeros is None else numobj.number_of_leading_zeros
    code = numobj.country_code
    r = _core.verify(d.p, d.n, op, code or 0, d.codes.get(code, 0), nsn, len(nsn), extension, len(extension), zeros, raw, len(raw),
                     _flags(numobj), numobj.country_code_source, s, len(s), g, len(g))
    if r <= 0:
        raise error(r)
    return r == 3


def _verify(leniency, numobj, candidate, matcher=None):
    if leniency not in (0, 1, 2, 3):
        raise Exception("Error: unsupported Leniency value %s" % leniency)
    return _check(leniency, numobj, candidate)


def _contains_more_than_one_slash_in_national_number(numobj, candidate):
    return _check(10, numobj, candidate)


def _is_national_prefix_present_if_required(numobj):
    return _check(11, numobj, "")


def _all_number_groups_remain_grouped(numobj, normalized_candidate, formatted_number_groups):
    return _check(12, numobj, normalized_candidate, "-".join(formatted_number_groups))


def _all_number_groups_are_exactly_present(numobj, normalized_candidate, formatted_number_groups):
    return _check(13, numobj, normalized_candidate, "-".join(formatted_number_groups))


def _contains_only_valid_x_chars(numobj, candidate):
    return _check(14, numobj, candidate)


def _get_national_number_groups_without_pattern(numobj):
    s = format_number(numobj, PhoneNumberFormat.RFC3966)
    end = s.find(";")
    return s[s.find("-") + 1:len(s) if end < 0 else end].split("-")


def _get_national_number_groups(numobj, formatting_pattern):
    return _format_nsn_using_pattern(_nsn(numobj), formatting_pattern, PhoneNumberFormat.RFC3966).split("-")


class PhoneNumberMatcher(object):
    """Goes through the phone numbers in a text.

    >>> [m.raw_string for m in PhoneNumberMatcher("Call 510-748-8230 before 9:30, or 703-4800500.", "US")]
    ['510-748-8230', '703-4800500']
    """
    _NOT_READY, _READY, _DONE = 0, 1, 2

    def __init__(self, text, region, leniency=Leniency.VALID, max_tries=65535, min_candidate_length=1):
        """text -- the text to search; None is an empty one.
        region -- the region that numbers without a plus sign belong to, or None.
        leniency -- how sure to be of a number, from Leniency.
        max_tries -- how many wrong candidates to look at before giving up.
        min_candidate_length -- how many characters a number has at least."""
        if leniency is None:
            raise ValueError("Need a leniency value")
        if int(max_tries) < 0:
            raise ValueError("Need max_tries to be positive int")
        self.text = "" if text is None else text
        self.preferred_region = region
        self.leniency = leniency
        self._max_tries = int(max_tries)
        self._min_candidate_length = int(min_candidate_length)
        self._state = PhoneNumberMatcher._NOT_READY
        self._last_match = None
        self._search_index = 0
        self._bytes = None
        self._byte_index = 0

    @classmethod
    def _is_latin_letter(cls, letter):
        if not is_letter(letter) and Category.get(letter) != Category.NON_SPACING_MARK:
            return False
        return Block.get(letter) in (Block.BASIC_LATIN, Block.LATIN_1_SUPPLEMENT, Block.LATIN_EXTENDED_A, Block.LATIN_EXTENDED_ADDITIONAL,
                                     Block.LATIN_EXTENDED_B, Block.COMBINING_DIACRITICAL_MARKS)

    @classmethod
    def _is_invalid_punctuation_symbol(cls, character):
        return character == "%" or Category.get(character) == Category.CURRENCY_SYMBOL

    def _find(self):
        d = _db()
        if self._bytes is None:
            if not isinstance(self.text, str):
                raise TypeError("expected a string, not %s" % type(self.text).__name__)
            self._bytes = encode(self.text)
        s = self._bytes
        leniency = self.leniency if self.leniency in (0, 1, 2, 3) else 4 if self.leniency >= Leniency.VALID else -1
        out = buffer()
        r = _core.find(d.p, d.n, s, len(s), self._byte_index, d.region(self.preferred_region), leniency,
                       min(self._max_tries, 2 ** 62), max(min(self._min_candidate_length, 2 ** 62), -1), out, ROOM)
        if r <= 0:
            if r == -4 and leniency in (4, -1):
                raise Exception("Error: unsupported Leniency value %s" % self.leniency)
            raise error(r)
        _, end, tries, start, size = _core.struct.unpack_from("<QQQII", out)
        if self._max_tries < 2 ** 62:
            self._max_tries = tries
        if r == 1:
            give_back(out)
            return None
        numobj = PhoneNumber()
        _fill(numobj, out, 32)
        give_back(out)
        self._byte_index = end
        start += self._search_index
        return PhoneNumberMatch(start, self.text[start:start + size], numobj)

    def has_next(self):
        """Whether there is another number."""
        if self._state == PhoneNumberMatcher._NOT_READY:
            self._last_match = self._find()
            if self._last_match is None:
                self._state = PhoneNumberMatcher._DONE
            else:
                self._search_index = self._last_match.end
                self._state = PhoneNumberMatcher._READY
        return self._state == PhoneNumberMatcher._READY

    def next(self):
        """The next PhoneNumberMatch; StopIteration if there is none."""
        if not self.has_next():
            raise StopIteration("No next match")
        found = self._last_match
        self._last_match = None
        self._state = PhoneNumberMatcher._NOT_READY
        return found

    def __iter__(self):
        while self.has_next():
            yield self.next()


class PhoneNumberMatch(UnicodeMixin):
    """A phone number in a text: where it starts and ends, how it is written there, and the PhoneNumber."""

    def __init__(self, start, raw_string, numobj):
        if start < 0:
            raise Exception("Start index not >= 0")
        if raw_string is None or numobj is None:
            raise Exception("Invalid argument")
        self.start = start
        self.raw_string = raw_string
        self.end = start + len(raw_string)
        self.number = numobj

    def __eq__(self, other):
        return (isinstance(other, PhoneNumberMatch) and self.start == other.start and self.raw_string == other.raw_string and
                self.end == other.end and self.number == other.number)

    def __ne__(self, other):
        return not self.__eq__(other)

    __hash__ = None

    def __repr__(self):
        return "PhoneNumberMatch(start=%r, raw_string=%r, numobj=%r)" % (self.start, self.raw_string, self.number)

    def __unicode__(self):
        return "PhoneNumberMatch [%s,%s) %s" % (self.start, self.end, self.raw_string)
