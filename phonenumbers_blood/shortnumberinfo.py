"""Short numbers, such as those of emergency services: which are possible and valid, and what they cost."""
from .phonenumberutil import _ask, _ask_text, _db, _example, _extract_possible_number, _match_national_number
from .shortdata import _AVAILABLE_REGION_CODES as SUPPORTED_SHORT_REGIONS


class ShortNumberCost(object):
    """What a call to a short number costs."""
    TOLL_FREE, STANDARD_RATE, PREMIUM_RATE, UNKNOWN_COST = range(4)


def _region(name):
    return _db().region(name)


def is_possible_short_number_for_region(short_numobj, region_dialing_from):
    """Whether the length is right for a short number of a region."""
    return _ask(20, short_numobj, _region(region_dialing_from)) == 1


def is_possible_short_number(numobj):
    """Whether the length is right for a short number of any region with its calling code."""
    return _ask(21, numobj) == 1


def is_valid_short_number_for_region(short_numobj, region_dialing_from):
    """Whether this is a short number of a region. It may still not be in use."""
    return _ask(22, short_numobj, _region(region_dialing_from)) == 1


def is_valid_short_number(numobj):
    """Whether this is a short number of any region with its calling code."""
    return _ask(23, numobj) == 1


def expected_cost_for_region(short_numobj, region_dialing_from):
    """What a short number costs in a region, as a ShortNumberCost."""
    return _ask(24, short_numobj, _region(region_dialing_from))


def expected_cost(numobj):
    """What a short number costs at most in the regions with its calling code, as a ShortNumberCost."""
    return _ask(25, numobj)


def _reaches_emergency(op, number, region_code):
    if region_code is None and not _extract_possible_number(number).startswith(("+", "\uff0b")):
        raise AttributeError("'NoneType' object has no attribute 'upper'")
    return _ask_text(op, number, _region(region_code)) == 1


def connects_to_emergency_number(number, region_code):
    """Whether dialling this text in a region reaches an emergency service, also with digits after the number."""
    return _reaches_emergency(2, number, region_code)


def is_emergency_number(number, region_code):
    """Whether this text is exactly the number of an emergency service of a region."""
    return _reaches_emergency(3, number, region_code)


def is_carrier_specific(numobj):
    """Whether a short number works with one carrier only."""
    return _ask(26, numobj) == 1


def is_carrier_specific_for_region(numobj, region_dialing_from):
    """The same, in one region."""
    return _ask(27, numobj, _region(region_dialing_from)) == 1


def is_sms_service_for_region(numobj, region_dialing_from):
    """Whether a short number of a region is for text messages."""
    return _ask(28, numobj, _region(region_dialing_from)) == 1


def _short_example(region_code, which):
    d = _db()
    i = d.index.get(region_code, -1)
    return (_example(d, d.short_offsets[i], which) if i >= 0 else None) or ""


def _example_short_number(region_code):
    return _short_example(region_code, 12)


def _example_short_number_for_cost(region_code, cost):
    which = {ShortNumberCost.TOLL_FREE: 3, ShortNumberCost.STANDARD_RATE: 13, ShortNumberCost.PREMIUM_RATE: 4}.get(cost)
    return "" if which is None else _short_example(region_code, which)
