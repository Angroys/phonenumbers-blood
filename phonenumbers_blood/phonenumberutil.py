"""Parsing, checking, comparing and formatting phone numbers.

The work is done in Blood (../src); this module turns its answers into Python objects."""
import re

from . import _core
from ._core import NULL, PARSED, ROOM, buffer, decode, encode, error, give_back, output, state
from .phonemetadata import REGION_CODE_FOR_NON_GEO_ENTITY, NumberFormat, PhoneMetadata, _live, _shipped
from .phonenumber import CountryCodeSource, PhoneNumber, _name_of
from .util import UnicodeMixin
from .data import _ALT_NUMBER_FORMATS, _COUNTRY_CODE_TO_REGION_CODE
from . import shortdata  # noqa: F401  registers its regions before the tables below count as unchanged

#: Calling code -> the regions that use it, the main one first.
COUNTRY_CODE_TO_REGION_CODE = _COUNTRY_CODE_TO_REGION_CODE
#: The regions with a numbering plan.
SUPPORTED_REGIONS = _core.WatchedSet()
#: The calling codes that belong to no region.
COUNTRY_CODES_FOR_NON_GEO_REGIONS = _core.WatchedSet()
_NANPA_REGIONS = _core.WatchedSet()

#: What stands for a region that is not known.
UNKNOWN_REGION = "ZZ"
NON_DIGITS_PATTERN = re.compile(r"(?:\D+)")

_MIN_LENGTH_FOR_NSN, _MAX_LENGTH_FOR_NSN, _MAX_LENGTH_COUNTRY_CODE, _MAX_INPUT_STRING_LENGTH = 2, 17, 3, 250
_NANPA_COUNTRY_CODE = 1
_PLUS_SIGN = "+"
_MOBILE_TOKENS = {54: "9"}
_GEO_MOBILE_COUNTRIES = frozenset((52, 54, 55, 62, 86))
_LETTERS = "A-Za-z"
_LABEL = r"[%s\d]+(?:-+[%s\d]+)*" % (_LETTERS, _LETTERS)
# The host names that may stand in the phone-context of an RFC 3966 number.
_RFC3966_DOMAINNAME_PATTERN = re.compile(r"^(?:%s\.)*[%s](?:[%s\d]*(?:-+[%s\d]+)*)\.?$" % (_LABEL, _LETTERS, _LETTERS, _LETTERS))


class _Names(object):
    @classmethod
    def to_string(cls, val):
        """The name of a value."""
        return _name_of(cls, val)


class PhoneNumberFormat(_Names):
    """The ways to write a number: +16502530000, +1 650-253-0000, (650) 253-0000 and tel:+1-650-253-0000."""
    E164, INTERNATIONAL, NATIONAL, RFC3966 = range(4)


class PhoneNumberType(_Names):
    """The kinds of number."""
    FIXED_LINE, MOBILE, FIXED_LINE_OR_MOBILE, TOLL_FREE, PREMIUM_RATE, SHARED_COST, VOIP, PERSONAL_NUMBER, PAGER, UAN, VOICEMAIL = range(11)
    UNKNOWN = 99

    @classmethod
    def values(cls):
        """All of them."""
        return tuple(range(11)) + (99,)


class MatchType(_Names):
    """How much two numbers have in common."""
    NOT_A_NUMBER, NO_MATCH, SHORT_NSN_MATCH, NSN_MATCH, EXACT_MATCH = range(5)


class ValidationResult(_Names):
    """What the length of a number says about it."""
    IS_POSSIBLE, INVALID_COUNTRY_CODE, TOO_SHORT, TOO_LONG, IS_POSSIBLE_LOCAL_ONLY, INVALID_LENGTH = range(6)


class NumberParseException(UnicodeMixin, Exception):
    """A text that cannot be read as a phone number; error_type says why."""
    INVALID_COUNTRY_CODE, NOT_A_NUMBER, TOO_SHORT_AFTER_IDD, TOO_SHORT_NSN, TOO_LONG = range(5)

    def __init__(self, error_type, msg):
        Exception.__init__(self, msg)
        self.error_type = error_type
        self._msg = msg

    def __reduce__(self):
        return type(self), (self.error_type, self._msg)

    def __unicode__(self):
        return "(%s) %s" % (self.error_type, self._msg)


# The reasons of the core, with the messages of the original.
_REFUSALS = {
    1: (NumberParseException.TOO_LONG, "The string supplied was too long to parse."),
    2: (NumberParseException.NOT_A_NUMBER, "The phone-context value is invalid"),
    3: (NumberParseException.NOT_A_NUMBER, "The string supplied did not seem to be a phone number."),
    4: (NumberParseException.INVALID_COUNTRY_CODE, "Missing or invalid default region."),
    5: (NumberParseException.TOO_SHORT_AFTER_IDD, "Phone number had an IDD, but after this was not long enough to be a viable phone number."),
    6: (NumberParseException.INVALID_COUNTRY_CODE, "Country calling code supplied was not recognised."),
    7: (NumberParseException.INVALID_COUNTRY_CODE, "Could not interpret numbers after plus-sign."),
    8: (NumberParseException.TOO_SHORT_NSN, "The string supplied is too short to be a phone number."),
    9: (NumberParseException.TOO_LONG, "The string supplied is too long to be a phone number."),
}


# ---- The metadata in use -----------------------------------------------------------------------------------------

def _regenerate_derived_data():
    """Work out the sets of regions again from COUNTRY_CODE_TO_REGION_CODE."""
    regions, others = set(), set()
    for code, names in COUNTRY_CODE_TO_REGION_CODE.items():
        if len(names) == 1 and names[0] == REGION_CODE_FOR_NON_GEO_ENTITY:
            others.add(code)
        else:
            regions.update(names)
    regions.discard(REGION_CODE_FOR_NON_GEO_ENTITY)
    for kept, new in ((SUPPORTED_REGIONS, regions), (COUNTRY_CODES_FOR_NON_GEO_REGIONS, others),
                      (_NANPA_REGIONS, COUNTRY_CODE_TO_REGION_CODE[_NANPA_COUNTRY_CODE])):
        kept.clear()
        kept.update(new)


_regenerate_derived_data()
_SHIPPED = (COUNTRY_CODE_TO_REGION_CODE, PhoneMetadata._region_available, PhoneMetadata._short_region_available,
            PhoneMetadata._country_code_available, PhoneMetadata._region_metadata, PhoneMetadata._short_region_metadata,
            PhoneMetadata._country_code_metadata, _ALT_NUMBER_FORMATS)
for _part in _SHIPPED:
    _part.changed = False
_SHIPPED_REGIONS, _SHIPPED_NANPA = frozenset(SUPPORTED_REGIONS), frozenset(_NANPA_REGIONS)
_made = {}  # metadata made from objects, by what it was made from


def _db():
    """The metadata file that says what the Python objects say."""
    d = state.db
    if state.dirty or d.codes_from is not COUNTRY_CODE_TO_REGION_CODE or d.regions_from is not SUPPORTED_REGIONS or \
            d.counts != (len(COUNTRY_CODE_TO_REGION_CODE), len(SUPPORTED_REGIONS)):
        d = _refresh()
    return d


def _tables():
    return (COUNTRY_CODE_TO_REGION_CODE, PhoneMetadata._region_available, PhoneMetadata._short_region_available,
            PhoneMetadata._country_code_available, PhoneMetadata._region_metadata, PhoneMetadata._short_region_metadata,
            PhoneMetadata._country_code_metadata, _ALT_NUMBER_FORMATS)


def _refresh():
    tables = _tables()
    if not state.edited and all(a is b and not a.changed for a, b in zip(tables, _SHIPPED)) and \
            SUPPORTED_REGIONS == _SHIPPED_REGIONS and _NANPA_REGIONS == _SHIPPED_NANPA:
        d = _shipped()
    else:
        d = _make(tables)
    d.codes_from, d.regions_from = COUNTRY_CODE_TO_REGION_CODE, SUPPORTED_REGIONS
    d.counts = len(COUNTRY_CODE_TO_REGION_CODE), len(SUPPORTED_REGIONS)
    state.db, state.dirty = d, False
    return d


def _make(tables):
    codes, _, _, _, regions, short, nongeo, alternatives = tables
    for available in tables[1:4]:
        for code in list(available):
            PhoneMetadata._load(available, code)
    source = _core.Source()
    source.everything(codes, SUPPORTED_REGIONS, _NANPA_REGIONS, regions, short, nongeo, alternatives, _EMPTY_METADATA)
    for table in (regions, short, nongeo):
        for m in table.values():
            if not m._live:
                _follow(m)
    for formats in alternatives.values():
        for f in formats:
            _live(f)
    key = bytes(source.out)
    d = _made.get(key)
    if d is None:
        d = _core.Metadata(source.built(), source.patterns)
        while len(_made) > 3:
            del _made[next(iter(_made))]
        _made[key] = d
    return d


def _follow(m):
    """Notes that the library was made from this object, so that changes to it count."""
    for name in _core.DESCS:
        if getattr(m, name) is not None:
            _live(getattr(m, name))
    for formats in (m.number_format, m.intl_number_format):
        for f in formats:
            _live(f, leading_digits_pattern=_core.WatchedList(f.leading_digits_pattern))
    _live(m, number_format=_core.WatchedList(m.number_format), intl_number_format=_core.WatchedList(m.intl_number_format))


_EMPTY_METADATA = PhoneMetadata(id="", international_prefix="NA", register=False)
_refresh()


# ---- Calls into the core -----------------------------------------------------------------------------------------

def _nsn(numobj):
    if numobj.italian_leading_zero:
        zeros = numobj.number_of_leading_zeros
        if zeros is None:
            zeros = 1
        if zeros > 0:
            return "0" * min(zeros, 10) + str(numobj.national_number)
    return str(numobj.national_number)


def _ask(op, numobj, region=NULL, arg=0):
    """A question about a number; -1 is a possible answer."""
    d = _db()
    nsn = _nsn(numobj).encode()
    r = _core.ask(d.p, d.n, op, d.codes.get(numobj.country_code, 0), nsn, len(nsn), region, arg)
    if r <= 0:
        raise error(r)
    return r - 2


def _ask_text(op, text, region=NULL):
    d = _db()
    s = encode(text)
    r = _core.ask_text(d.p, d.n, op, s, len(s), region)
    if r <= 0:
        raise error(r)
    return r - 2


def _text(op, text):
    d = _db()
    s = encode(text)
    return output(_core.text, d.p, d.n, op, s, len(s))


_CARRIER, _CUSTOM, _MOBILE, _ABROAD, _ORIGINAL, _LETTERS, _ONE_FORMAT = range(1, 8)
_HAS_EXTENSION, _HAS_RAW, _HAS_CARRIER, _IS_ZERO, _HAS_CODE, _IS_ITALIAN = 1, 2, 4, 8, 16, 32


def _flags(numobj):
    return ((numobj.extension is not None) | (numobj.raw_input is not None) << 1 | (numobj.preferred_domestic_carrier_code is not None) << 2
            | (numobj.national_number == 0) << 3 | bool(numobj.italian_leading_zero) << 5)


def _write(op, numobj, region=NULL, arg=0, more=b""):
    d = _db()
    nsn = _nsn(numobj).encode()
    extension, raw = encode(numobj.extension or ""), encode(numobj.raw_input or "")
    carrier = encode(numobj.preferred_domestic_carrier_code or "")
    return decode(output(_core.write, d.p, d.n, op, d.codes[numobj.country_code], nsn, len(nsn), extension, len(extension), raw, len(raw),
                         carrier, len(carrier), region, _flags(numobj), numobj.country_code_source, arg, more, len(more)))


def _known(numobj):
    _db()
    return numobj.country_code in COUNTRY_CODE_TO_REGION_CODE


def _fill(numobj, data, base=0, raw=None):
    """Sets the fields of a number from what the core read, and returns why it was refused (0 if it was not)."""
    code, number, why, which, source, zeros, n, m = PARSED.unpack_from(data, base)
    if which & 1:
        numobj.raw_input = raw
    at = base + 40
    if which & 2:
        numobj.extension = decode(data[at:at + n])
    if which & 4:
        numobj.country_code = code
    if which & 8:
        numobj.country_code_source = source
    if which & 32:
        numobj.preferred_domestic_carrier_code = decode(data[at + n:at + n + m])
    if which & 16:
        if zeros:
            numobj.italian_leading_zero = True
            if zeros != 1:
                numobj.number_of_leading_zeros = zeros
        numobj.national_number = number
    return why


# ---- Parsing -----------------------------------------------------------------------------------------------------

def parse(number, region=None, keep_raw_input=False, numobj=None, _check_region=True):
    """Read a phone number.

    number -- the text, in almost any form people write numbers in.
    region -- the region ("US") it is dialled in; only needed for numbers without a plus sign and calling code.
    keep_raw_input -- also keep the text, where the calling code came from, and a carrier code.
    numobj -- a PhoneNumber to fill instead of a new one.

    Returns a PhoneNumber, or raises NumberParseException."""
    if numobj is None:
        numobj = PhoneNumber()
    if number is None:
        raise NumberParseException(NumberParseException.NOT_A_NUMBER, "The phone number supplied was None.")
    if len(number) > _MAX_INPUT_STRING_LENGTH:
        raise NumberParseException(*_REFUSALS[1])
    d = _db()
    s = encode(number)
    out = buffer()
    r = _core.parse(d.p, d.n, s, len(s), d.region(region), bool(keep_raw_input) | bool(_check_region) << 1, out, ROOM)
    if r != 1:
        raise error(r)
    code, national, why, which, source, zeros, n, m = PARSED.unpack_from(out)
    if which == 20 and not why and not zeros:
        numobj.country_code = code
        numobj.national_number = national
    else:
        why = _fill(numobj, out, 0, number)
    give_back(out)
    if why:
        if why > 9:
            raise AssertionError("no metadata for this calling code") if why == 11 else AttributeError("no metadata for region %r" % (region,))
        raise NumberParseException(*_REFUSALS[why])
    return numobj


def _is_viable_phone_number(number):
    return _ask_text(0, number) == 1


def _extract_possible_number(number):
    return decode(_text(5, number))


def _normalize(number):
    return decode(_text(4, number))


def normalize_digits_only(number, keep_non_digits=False):
    """Turn the digits of any script into 0 to 9, and drop the rest unless told to keep it.

    >>> normalize_digits_only("034-56&+a#234")
    '03456234'
    """
    return decode(_text(1 if keep_non_digits else 0, str(number)))


def normalize_diallable_chars_only(number):
    """Keep only what a phone can dial: digits, +, * and #."""
    return decode(_text(2, number))


def convert_alpha_characters_in_number(number):
    """Turn letters into the digits on their keys, and leave the rest as it is.

    >>> convert_alpha_characters_in_number("1-800-FLOWERS")
    '1-800-3569377'
    """
    return decode(_text(3, number))


def _maybe_strip_extension(number):
    data = _text(6, number)
    cut = int.from_bytes(data[-4:], "little")
    return decode(data[:-4]), decode(encode(number)[:cut])


def is_alpha_number(number):
    """Whether a text is a number with letters in it, such as 1800 MICROSOFT."""
    return len(number) <= _MAX_INPUT_STRING_LENGTH and _ask_text(1, number) == 1


def _check_region_for_parsing(number, default_region):
    return _is_valid_region_code(default_region) or bool(number) and number[0] in "+\uff0b"


def _extract_country_code(number):
    r = _ask_text(4, number)
    return r >> 3, number[r & 7:]


def _plan_of(metadata):
    """A metadata object as the core knows it: the file, and where in the file."""
    d = _db()
    key = id(metadata)
    if metadata._live:
        for offsets, table in ((d.region_offsets, PhoneMetadata._region_metadata), (d.short_offsets, PhoneMetadata._short_region_metadata)):
            if table.get(metadata.id) is metadata and metadata.id in d.index:
                return d, offsets[d.index[metadata.id]]
        if PhoneMetadata._country_code_metadata.get(metadata.country_code) is metadata:
            return d, d.nongeo[metadata.country_code]
    source = _core.Source()
    codes = {code: ("?",) for code in COUNTRY_CODE_TO_REGION_CODE}
    source.everything(codes, (), (), {"?": metadata}, {}, {}, {}, _EMPTY_METADATA)
    d = _core.Metadata(source.built(), source.patterns)
    return d, d.region_offsets[d.index["?"]]


def _maybe_strip_i18n_prefix_and_normalize(number, possible_idd_prefix):
    p, s = encode(possible_idd_prefix), encode(number)
    data = output(_core.drop_idd, p, len(p), s, len(s))
    return int.from_bytes(data[-4:], "little"), decode(data[:-4])


def _maybe_strip_national_prefix_carrier_code(number, metadata):
    d, at = _plan_of(metadata)
    s = encode(number)
    data = output(_core.drop_prefix, d.p, d.n, at, s, len(s))
    done, has_carrier, n = _core.struct.unpack_from("<III", data)
    return decode(data[12:12 + n]) if has_carrier else None, decode(data[12 + n:]), done == 1


def _maybe_extract_country_code(number, metadata, keep_raw_input, numobj):
    if len(number) == 0:
        return 0, ""
    d, at = (_db(), 0) if metadata is None else _plan_of(metadata)
    s = encode(number)
    out = _core.ctypes.create_string_buffer(len(s) * 2 + 200)
    r = _core.find_code(d.p, d.n, at, s, len(s), bool(keep_raw_input), out, len(out))
    if r <= 0:
        raise error(r)
    data = out.raw
    why = _fill(numobj, data)
    if why:
        raise NumberParseException(*_REFUSALS[why])
    return PARSED.unpack_from(data)[0], decode(data[40:39 + r])


# ---- Formatting --------------------------------------------------------------------------------------------------

def national_significant_number(numobj):
    """The number without its calling code, with its leading zeros."""
    return _nsn(numobj)


def format_number(numobj, num_format):
    """Write a number in one of the ways of PhoneNumberFormat."""
    code = numobj.country_code
    if numobj.national_number == 0:
        raw = numobj.raw_input or ""
        if raw and code is not None and numobj.country_code_source == CountryCodeSource.FROM_DEFAULT_COUNTRY and num_format == PhoneNumberFormat.E164:
            return "+%s%s" % (code, raw)
        if raw or code is None:
            return numobj.raw_input
    if num_format == 0:
        return "+%s%s" % (code, _nsn(numobj))
    d = _db()
    at = d.codes.get(code)
    if at is None:
        return _nsn(numobj)
    nsn = _nsn(numobj).encode()
    extension = encode(numobj.extension) if numobj.extension else b""
    out = buffer()
    r = _core.format(d.p, d.n, at, nsn, len(nsn), extension, len(extension), num_format if num_format in (1, 2, 3) else 9, out, ROOM)
    if r <= 0:
        return decode(output(_core.format, d.p, d.n, at, nsn, len(nsn), extension, len(extension), num_format if num_format in (1, 2, 3) else 9))
    s = out[:r - 1]
    give_back(out)
    return s.decode("utf-8", "surrogatepass")


_format_lists = {}  # what a list of formats says -> it, laid out


def _formats_blob(formats):
    source = _core.Source()
    source.formats(formats)
    key = bytes(source.out)
    blob = _format_lists.get(key)
    if blob is None:
        blob = source.built(_core.build_formats)
        while len(_format_lists) > 50:
            del _format_lists[next(iter(_format_lists))]
        _format_lists[key] = blob
    return blob


def _with_formats(op, numobj, formats, num_format):
    try:
        return _write(op, numobj, arg=num_format if num_format in (0, 1, 2, 3) else 9, more=_formats_blob(formats))
    except NotImplementedError:
        for f in formats:
            for p in [f.pattern] + f.leading_digits_pattern:
                re.compile(p)
        raise


def format_by_pattern(numobj, number_format, user_defined_formats):
    """Write a number with your own list of NumberFormat; $NP and $FG in their prefix rules stand for the national prefix
    and the first group."""
    if not _known(numobj):
        return _nsn(numobj)
    return _with_formats(_CUSTOM, numobj, list(user_defined_formats), number_format)


def _format_nsn_using_pattern(national_number, formatting_pattern, number_format, carrier_code=None):
    if carrier_code and number_format == PhoneNumberFormat.NATIONAL and formatting_pattern.domestic_carrier_code_formatting_rule:
        rule = formatting_pattern.domestic_carrier_code_formatting_rule.replace("$CC", carrier_code)
    else:
        rule = formatting_pattern.national_prefix_formatting_rule
    f = NumberFormat(formatting_pattern.pattern, formatting_pattern.format, national_prefix_formatting_rule=rule)
    blob = _formats_blob([f])
    d, s = _db(), encode(national_number)
    return decode(output(_core.write, d.p, d.n, _ONE_FORMAT, 0, s, len(s), b"", 0, b"", 0, b"", 0, 0, 0, 0,
                         number_format if number_format in (0, 1, 2, 3) else 9, blob, len(blob)))


def format_national_number_with_carrier_code(numobj, carrier_code):
    """Write a number for dialling at home through a carrier."""
    if not _known(numobj):
        return _nsn(numobj)
    return _write(_CARRIER, numobj, more=encode(carrier_code or ""))


def format_national_number_with_preferred_carrier_code(numobj, fallback_carrier_code):
    """The same with the carrier the number was parsed with, or else the fallback."""
    return format_national_number_with_carrier_code(numobj, numobj.preferred_domestic_carrier_code or fallback_carrier_code)


def format_number_for_mobile_dialing(numobj, region_calling_from, with_formatting):
    """Write a number the way a mobile phone in a region has to dial it; empty if it cannot."""
    if not _known(numobj):
        return "" if numobj.raw_input is None else numobj.raw_input
    return _write(_MOBILE, numobj, _db().region(region_calling_from), bool(with_formatting))


def format_out_of_country_calling_number(numobj, region_calling_from):
    """Write a number the way to dial it from a region."""
    if not _known(numobj):
        if _is_valid_region_code(region_calling_from):
            return _nsn(numobj)
        return format_number(numobj, PhoneNumberFormat.INTERNATIONAL)
    if not _is_valid_region_code(region_calling_from) and numobj.national_number == 0:
        return format_number(numobj, PhoneNumberFormat.INTERNATIONAL)
    return _write(_ABROAD, numobj, _db().region(region_calling_from))


def format_in_original_format(numobj, region_calling_from):
    """Write a number the way it was typed, as far as its parts tell; needs keep_raw_input when parsing."""
    if _known(numobj):
        return _write(_ORIGINAL, numobj, _db().region(region_calling_from))
    if numobj.raw_input is not None:
        return numobj.raw_input
    source = numobj.country_code_source
    if source == CountryCodeSource.FROM_NUMBER_WITH_IDD:
        return format_out_of_country_calling_number(numobj, region_calling_from)
    if source in (CountryCodeSource.FROM_NUMBER_WITH_PLUS_SIGN, CountryCodeSource.FROM_NUMBER_WITHOUT_PLUS_SIGN):
        s = format_number(numobj, PhoneNumberFormat.INTERNATIONAL)
        return s if source == CountryCodeSource.FROM_NUMBER_WITH_PLUS_SIGN else s[1:]
    return format_number(numobj, PhoneNumberFormat.NATIONAL)


def format_out_of_country_keeping_alpha_chars(numobj, region_calling_from):
    """The same as format_out_of_country_calling_number, but letters that were typed stay."""
    if not numobj.raw_input:
        return format_out_of_country_calling_number(numobj, region_calling_from)
    if not _known(numobj):
        return numobj.raw_input
    if region_calling_from is None:
        raise AttributeError("'NoneType' object has no attribute 'upper'")
    return _write(_LETTERS, numobj, _db().region(region_calling_from))


def _raw_input_contains_national_prefix(raw_input, national_prefix, region_code):
    digits = normalize_digits_only(raw_input)
    if not digits.startswith(national_prefix):
        return False
    try:
        return is_valid_number(parse(digits[len(national_prefix):], region_code))
    except NumberParseException:
        return False


# ---- Questions about numbers -------------------------------------------------------------------------------------

def number_type(numobj):
    """The kind of a number, one of PhoneNumberType."""
    return _ask(0, numobj) if _known(numobj) else PhoneNumberType.UNKNOWN


def is_valid_number(numobj):
    """Whether the number fits the numbering plan of its region. It may still not be in use."""
    return _known(numobj) and _ask(2, numobj) == 1


def is_valid_number_for_region(numobj, region_code):
    """Whether the number fits the numbering plan of this region."""
    if region_code is None:
        return False
    code = numobj.country_code
    if code is None or not -2 ** 63 <= code < 2 ** 63:
        return False
    return _ask(3, numobj, _db().region(region_code), int(code)) == 1


def region_code_for_number(numobj):
    """The region a number belongs to, or None."""
    if not _known(numobj):
        return None
    r = _ask(1, numobj)
    return None if r < 0 else state.db.names[r]


def _region_code_for_number_from_list(numobj, regions):
    nsn = _nsn(numobj)
    for region in regions:
        metadata = PhoneMetadata.metadata_for_region(region.upper(), None)
        if metadata is None:
            continue
        if metadata.leading_digits is not None:
            if re.match(metadata.leading_digits, nsn):
                return region
        elif _kind_in_plan(nsn, metadata) != PhoneNumberType.UNKNOWN:
            return region
    return None


def _kind_in_plan(nsn, metadata):
    d, _ = _plan_of(metadata)
    name = metadata.id if metadata.id in d.index else "?"
    s = nsn.encode()
    for code, at in d.codes.items():
        r = _core.ask(d.p, d.n, 3, at, s, len(s), d.region(name), metadata.country_code or 0)
        if r <= 0:
            raise error(r)
        return PhoneNumberType.UNKNOWN if r == 2 else PhoneNumberType.FIXED_LINE
    return PhoneNumberType.UNKNOWN


def _match_national_number(number, number_desc, allow_prefix_match):
    if number_desc is None or not number_desc.national_number_pattern:
        return False
    match = re.match if allow_prefix_match else re.fullmatch
    return match(number_desc.national_number_pattern, number) is not None


def _is_number_matching_desc(national_number, number_desc):
    if number_desc is None or number_desc.possible_length and len(national_number) not in number_desc.possible_length:
        return False
    return _match_national_number(national_number, number_desc, False)


def is_possible_number_for_type_with_reason(numobj, numtype):
    """What the length says about whether this can be a number of a kind, as a ValidationResult."""
    if not _known(numobj):
        return ValidationResult.INVALID_COUNTRY_CODE
    return _ask(4, numobj, arg=numtype if numtype in PhoneNumberType.values() else 99)


def is_possible_number_with_reason(numobj):
    """What the length says about whether this can be a number, as a ValidationResult."""
    return is_possible_number_for_type_with_reason(numobj, PhoneNumberType.UNKNOWN)


def is_possible_number_for_type(numobj, numtype):
    """Whether the length is right for a number of a kind."""
    return is_possible_number_for_type_with_reason(numobj, numtype) in (0, 4)


def is_possible_number(numobj):
    """Whether the length is right for a number: a quicker and looser check than is_valid_number."""
    return is_possible_number_for_type_with_reason(numobj, PhoneNumberType.UNKNOWN) in (0, 4)


def is_possible_number_string(number, region_dialing_from):
    """The same for a text."""
    try:
        return is_possible_number(parse(number, region_dialing_from))
    except NumberParseException:
        return False


def truncate_too_long_number(numobj):
    """Drop digits from the end until the number is valid. Returns whether that worked; if not, nothing changes."""
    if not _known(numobj):
        return False
    s = _nsn(numobj)
    n = _ask(6, numobj, arg=len(s) - len(str(numobj.national_number)))
    if n > 0:
        numobj.national_number //= 10 ** n
    return n >= 0


def can_be_internationally_dialled(numobj):
    """Whether the number can be called from abroad, as far as is known."""
    return not _known(numobj) or _ask(5, numobj) == 1


def is_number_type_geographical(num_type, country_code):
    """Whether numbers of this kind belong to a place."""
    return num_type in (PhoneNumberType.FIXED_LINE, PhoneNumberType.FIXED_LINE_OR_MOBILE) or \
        country_code in _GEO_MOBILE_COUNTRIES and num_type == PhoneNumberType.MOBILE


def is_number_geographical(numobj):
    """Whether the number belongs to a place."""
    return is_number_type_geographical(number_type(numobj), numobj.country_code)


def length_of_geographical_area_code(numobj):
    """How many digits of the national number are the area code; 0 if it has none."""
    if not _known(numobj):
        return 0
    if numobj.national_number == 0 and numobj.raw_input:
        return 0  # no numbering plan has a number 0, so it has no kind either
    return _ask(7, numobj, arg=_flags(numobj))


def length_of_national_destination_code(numobj):
    """How many digits of the national number say where or to what network it goes; 0 if none do."""
    if _known(numobj) and not (numobj.national_number == 0 and numobj.raw_input):
        return _ask(8, numobj)
    groups = NON_DIGITS_PATTERN.split(format_number(numobj, PhoneNumberFormat.INTERNATIONAL))
    return 0 if len(groups) <= 3 else len(groups[2])


def country_mobile_token(country_code):
    """The digit that comes before the area code in mobile numbers of a country, or an empty string."""
    return _MOBILE_TOKENS.get(country_code, "")


# ---- Regions and calling codes -----------------------------------------------------------------------------------

def _is_valid_region_code(region_code):
    return region_code is not None and region_code in SUPPORTED_REGIONS


def supported_calling_codes():
    """All calling codes, as a set."""
    return set(COUNTRY_CODE_TO_REGION_CODE)


def region_code_for_country_code(country_code):
    """The main region of a calling code, or ZZ."""
    regions = COUNTRY_CODE_TO_REGION_CODE.get(country_code)
    return UNKNOWN_REGION if regions is None else regions[0]


def region_codes_for_country_code(country_code):
    """All regions of a calling code, the main one first."""
    return COUNTRY_CODE_TO_REGION_CODE.get(country_code, ())


def _plan(region_code):
    d = _db()
    i = d.index.get(region_code.upper(), -1)
    return d, d.region_offsets[i] if i >= 0 else 0


def country_code_for_valid_region(region_code):
    """The calling code of a region; an Exception if there is no such region."""
    d, at = _plan(region_code)
    if not at:
        raise Exception("Invalid region code %s" % region_code)
    code = d.words(at, 1)[0]
    return None if code == 0xFFFFFFFF else code


def country_code_for_region(region_code):
    """The calling code of a region, or 0."""
    return country_code_for_valid_region(region_code) if _is_valid_region_code(region_code) else 0


def ndd_prefix_for_region(region_code, strip_non_digits):
    """What to dial before a national number, such as 0, or None. Some have a ~ where you wait for a tone."""
    if region_code is None:
        return None
    d, at = _plan(region_code)
    prefix = d.text(d.words(at + 20, 1)[0]) if at else None
    if not prefix:
        return None
    return prefix.replace("~", "") if strip_non_digits else prefix


def is_nanpa_country(region_code):
    """Whether a region is part of the North American Numbering Plan."""
    return region_code in _NANPA_REGIONS


def is_mobile_number_portable_region(region_code):
    """Whether mobile numbers can move between carriers in a region."""
    d = _db()
    i = d.index.get(region_code, -1)
    at = d.region_offsets[i] if i >= 0 else 0
    return at != 0 and d.words(at + 4, 1)[0] & 4 != 0


_KIND_DESCS = {0: 1, 1: 2, 2: 1, 3: 3, 4: 4, 5: 5, 6: 7, 7: 6, 8: 8, 9: 9, 10: 11}


def _kinds_in(d, at):
    kinds = set()
    for kind, which in _KIND_DESCS.items():
        desc = d.words(at + 64 + which * 4, 1)[0]
        if kind == PhoneNumberType.FIXED_LINE_OR_MOBILE or desc == 0:
            continue
        pattern, _, example, lengths, _, first = d.words(desc, 6)
        if example or pattern or lengths != 1 or first != 0xFFFFFFFF:
            kinds.add(kind)
    return kinds


def supported_types_for_region(region_code):
    """The kinds of number a region has, as a set."""
    if not _is_valid_region_code(region_code):
        return set()
    return _kinds_in(*_plan(region_code))


def supported_types_for_non_geo_entity(country_code):
    """The kinds of number a calling code without a region has, as a set."""
    d = _db()
    return _kinds_in(d, d.nongeo[country_code]) if country_code in d.nongeo else set()


# ---- Examples ----------------------------------------------------------------------------------------------------

def _example(d, at, which):
    r = _core.example(d.p, d.n, at, which)
    if r <= 0:
        raise error(r)
    return d.text(r - 1)


def _parsed_or_none(number, region):
    try:
        return parse(number, region)
    except NumberParseException:
        return None


def example_number(region_code):
    """A valid fixed-line number of a region, or None."""
    return example_number_for_type(region_code, PhoneNumberType.FIXED_LINE)


def example_number_for_type(region_code, num_type):
    """A valid number of a region and kind, or of a kind from anywhere if the region is None. None if there is none."""
    which = _KIND_DESCS.get(num_type, 0)
    if region_code is not None:
        if not _is_valid_region_code(region_code):
            return None
        s = _example(*_plan(region_code), which)
        return None if s is None else _parsed_or_none(s, region_code)
    for region in SUPPORTED_REGIONS:
        found = example_number_for_type(region, num_type)
        if found is not None:
            return found
    d = _db()
    for code in COUNTRY_CODES_FOR_NON_GEO_REGIONS:
        s = _example(d, d.nongeo[code], which)
        found = None if s is None else _parsed_or_none("+%s%s" % (code, s), UNKNOWN_REGION)
        if found is not None:
            return found
    return None


def invalid_example_number(region_code):
    """A number of a region that can be parsed but is not valid, or None."""
    if not _is_valid_region_code(region_code):
        return None
    s = _example(*_plan(region_code), 1)
    for n in range(len(s) - 1 if s else 0, _MIN_LENGTH_FOR_NSN - 1, -1):
        found = _parsed_or_none(s[:n], region_code)
        if found is not None and not is_valid_number(found):
            return found
    return None


def example_number_for_non_geo_entity(country_calling_code):
    """A valid number of a calling code without a region, or None."""
    d = _db()
    if country_calling_code in d.nongeo:
        for which in (2, 3, 5, 7, 11, 9, 4):
            s = _example(d, d.nongeo[country_calling_code], which)
            found = None if s is None else _parsed_or_none("+%s%s" % (country_calling_code, s), UNKNOWN_REGION)
            if found is not None:
                return found
    return None


# ---- Comparing ---------------------------------------------------------------------------------------------------

def _core_fields(numobj):
    """The fields that count: code, number, extension, and the number of leading zeros or None."""
    zeros = None
    if numobj.italian_leading_zero:
        zeros = 1 if numobj.number_of_leading_zeros is None else numobj.number_of_leading_zeros
    return numobj.country_code, numobj.national_number, numobj.extension or None, zeros


def _same_numbers(a, b):
    code1, number1, extension1, zeros1 = _core_fields(a)
    code2, number2, extension2, zeros2 = _core_fields(b)
    if extension1 is not None and extension2 is not None and extension1 != extension2:
        return MatchType.NO_MATCH
    equal = (number1, extension1, zeros1) == (number2, extension2, zeros2)
    s1, s2 = str(number1), str(number2)
    tail = s1.endswith(s2) or s2.endswith(s1)
    if code1 != 0 and code2 != 0:
        if equal and code1 == code2:
            return MatchType.EXACT_MATCH
        return MatchType.SHORT_NSN_MATCH if tail and code1 == code2 else MatchType.NO_MATCH
    return MatchType.NSN_MATCH if equal else MatchType.SHORT_NSN_MATCH if tail else MatchType.NO_MATCH


def _same_number_and_text(numobj, text):
    if text is None:
        return MatchType.NOT_A_NUMBER
    code, number, extension, zeros = _core_fields(numobj)
    d = _db()
    if type(code) is not int or not -2 ** 63 <= code < 2 ** 63:
        # Only a number made by hand has such a code: compare it in the two steps the core would take.
        for region, check in ((UNKNOWN_REGION, True), (None, False)):
            try:
                return _same_numbers(numobj, parse(text, region, _check_region=check))
            except NumberParseException as e:
                if e.error_type != NumberParseException.INVALID_COUNTRY_CODE:
                    break
        return MatchType.NOT_A_NUMBER
    n, x, s = str(number).encode(), encode(extension or ""), encode(text)
    r = _core.same(d.p, d.n, code, d.codes.get(code, 0), n, len(n), x, len(x), -1 if zeros is None else zeros, s, len(s))
    if r <= 0:
        raise error(r)
    return r - 1


def is_number_match(num1, num2):
    """How much two numbers have in common, as a MatchType. Each can be a PhoneNumber or a text."""
    if isinstance(num1, PhoneNumber):
        return _same_numbers(num1, num2) if isinstance(num2, PhoneNumber) else _same_number_and_text(num1, num2)
    if isinstance(num2, PhoneNumber):
        return _same_number_and_text(num2, num1)
    if num1 is None or num2 is None:
        return MatchType.NOT_A_NUMBER
    d, a, b = _db(), encode(num1), encode(num2)
    r = _core.same_texts(d.p, d.n, a, len(a), b, len(b))
    if r <= 0:
        raise error(r)
    return r - 1
