"""Where a phone number belongs, in words.

>>> import phonenumbers_blood
>>> description_for_number(phonenumbers_blood.parse("+16502530000"), "en")
'Mountain View, CA'
"""
from . import _core
from .geodata import GEOCODE_DATA, GEOCODE_LONGEST_PREFIX
from .geodata.locale import LOCALE_DATA
from .phonenumberutil import (UNKNOWN_REGION, NumberParseException, PhoneNumberType, _ask, _known, _nsn, country_mobile_token,
                              is_number_type_geographical, number_type, parse, region_code_for_country_code, region_code_for_number,
                              state)
from .prefix import PrefixData, _prefix_description_for_number

__all__ = ["country_name_for_number", "description_for_valid_number", "description_for_number"]


def country_name_for_number(numobj, lang, script=None, region=None):
    """The name of the country a number belongs to, in a language; empty if it is not known or could be several."""
    r = _ask(9, numobj) if _known(numobj) else -1
    if r == 1048576:
        return ""
    return _region_display_name(UNKNOWN_REGION if r < 0 else state.db.names[r], lang, script, region)


def _region_display_name(region_code, lang, script=None, region=None):
    if type(LOCALE_DATA) is PrefixData and not LOCALE_DATA.changed and region_code is not None:
        f = LOCALE_DATA._file
        a, b = _core.encode(region_code), _core.encode(str(lang))
        r = _core.region_name(f.p, f.n, a, len(a), b, len(b))
        if r <= 0:
            raise _core.error(r)
        return "" if r == 1 else LOCALE_DATA.text(r)
    names = LOCALE_DATA.get(region_code, {})
    name = names.get(lang, "")
    return str(names.get(name[1:], "") if name.startswith("*") else name)


def description_for_valid_number(numobj, lang, script=None, region=None):
    """The place a number belongs to, or else its country, in a language.

    script, region -- to tell variants of the language apart, such as zh_Hant. If the region is another one than that of the
    number, only the country is given. The number is taken to be valid."""
    number_region = region_code_for_number(numobj)
    if region is not None and region != number_region:
        return _region_display_name(number_region, lang, script, region)
    token = country_mobile_token(numobj.country_code)
    asked = numobj
    if token:
        nsn = _nsn(numobj)
        if nsn.startswith(token):
            region = region_code_for_country_code(numobj.country_code)
            try:
                asked = parse(nsn[len(token):], region)
            except NumberParseException:
                pass
    place = _prefix_description_for_number(GEOCODE_DATA, GEOCODE_LONGEST_PREFIX, asked, lang, script, region)
    return place or country_name_for_number(numobj, lang, script, region)


def description_for_number(numobj, lang, script=None, region=None):
    """The same for any number; empty if it is not valid."""
    kind = number_type(numobj)
    if kind == PhoneNumberType.UNKNOWN:
        return ""
    if not is_number_type_geographical(kind, numobj.country_code):
        return country_name_for_number(numobj, lang, script, region)
    return description_for_valid_number(numobj, lang, script, region)
