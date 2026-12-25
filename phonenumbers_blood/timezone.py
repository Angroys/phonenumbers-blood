"""The time zones a phone number may be in.

>>> import phonenumbers_blood
>>> time_zones_for_number(phonenumbers_blood.parse("+442083661177"))
('Europe/London',)
"""
from . import _core
from .phonenumberutil import PhoneNumberType, is_number_type_geographical, number_type
from .prefix import PrefixData, _digits_of
from .tzdata import TIMEZONE_DATA, TIMEZONE_LONGEST_PREFIX

__all__ = ["UNKNOWN_TIMEZONE", "time_zones_for_geographical_number", "time_zones_for_number"]

UNKNOWN_TIMEZONE = "Etc/Unknown"
_UNKNOWN_TIME_ZONE_LIST = (UNKNOWN_TIMEZONE,)
_zones = {}  # record in the file -> tuple


def _zones_for_digits(s):
    if type(TIMEZONE_DATA) is PrefixData and not TIMEZONE_DATA.changed:
        f, b = TIMEZONE_DATA._file, _core.encode(s)
        r = _core.prefix(f.p, f.n, b, len(b), b"", 0, b"", 0, b"", 0, 4, TIMEZONE_LONGEST_PREFIX)
        if r <= 0:
            raise _core.error(r)
        if r == 1:
            return _UNKNOWN_TIME_ZONE_LIST
        if r not in _zones:
            _zones[r] = TIMEZONE_DATA._value(r - 1)
        return _zones[r]
    for n in range(TIMEZONE_LONGEST_PREFIX, 0, -1):
        if s[:n] in TIMEZONE_DATA:
            return TIMEZONE_DATA[s[:n]]
    return _UNKNOWN_TIME_ZONE_LIST


def time_zones_for_geographical_number(numobj):
    """The time zones of a number that belongs to a place, as a tuple of names. The number is taken to be valid."""
    return _zones_for_digits(_digits_of(numobj))


def time_zones_for_number(numobj):
    """The time zones of any number: those of its country if it belongs to no place, Etc/Unknown if it is not valid."""
    kind = number_type(numobj)
    if kind == PhoneNumberType.UNKNOWN:
        return _UNKNOWN_TIME_ZONE_LIST
    if not is_number_type_geographical(kind, numobj.country_code):
        return _zones_for_digits(str(numobj.country_code))
    return time_zones_for_geographical_number(numobj)
