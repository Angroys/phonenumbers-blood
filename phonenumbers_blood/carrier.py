"""The carrier a mobile number was given out by. Numbers can move, so it may have another one now.

>>> import phonenumbers_blood
>>> name_for_number(phonenumbers_blood.parse("+40721234567"), "en")
'Vodafone'
"""
from .carrierdata import CARRIER_DATA, CARRIER_LONGEST_PREFIX
from .phonenumberutil import PhoneNumberType, is_mobile_number_portable_region, number_type, region_code_for_number
from .prefix import _prefix_description_for_number

__all__ = ["name_for_valid_number", "name_for_number", "safe_display_name"]


def name_for_valid_number(numobj, lang, script=None, region=None):
    """The name of the carrier in a language, or an empty string. The number is taken to be valid."""
    return _prefix_description_for_number(CARRIER_DATA, CARRIER_LONGEST_PREFIX, numobj, lang, script, region)


def name_for_number(numobj, lang, script=None, region=None):
    """The same for any number; empty if it is not a mobile or pager number."""
    if _is_mobile(number_type(numobj)):
        return name_for_valid_number(numobj, lang, script, region)
    return ""


def safe_display_name(numobj, lang, script=None, region=None):
    """The same, but empty where numbers can move between carriers."""
    if is_mobile_number_portable_region(region_code_for_number(numobj)):
        return ""
    return name_for_number(numobj, lang, script, region)


def _is_mobile(ntype):
    return ntype in (PhoneNumberType.MOBILE, PhoneNumberType.FIXED_LINE_OR_MOBILE, PhoneNumberType.PAGER)
