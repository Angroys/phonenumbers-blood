"""The metadata as Python objects: numbering plans, descriptions of numbers, and formats.

The library reads the plans from a file in Blood; these objects are made from it when someone asks for them. Changing
them, or registering more, changes what the library does: the file is then made again from the objects."""
import threading

from . import _core
from .util import ImmutableMixin, UnicodeMixin, force_unicode, mutating_method, rpr

REGION_CODE_FOR_NON_GEO_ENTITY = "001"


class NumberFormat(UnicodeMixin, ImmutableMixin):
    """How to write the numbers that match a pattern."""

    @mutating_method
    def __init__(self, pattern=None, format=None, leading_digits_pattern=None, national_prefix_formatting_rule=None,
                 national_prefix_optional_when_formatting=None, domestic_carrier_code_formatting_rule=None):
        self.pattern = force_unicode(pattern)
        self.format = force_unicode(format)
        self.leading_digits_pattern = [force_unicode(p) for p in leading_digits_pattern or ()]
        self.national_prefix_formatting_rule = force_unicode(national_prefix_formatting_rule)
        optional = national_prefix_optional_when_formatting
        self.national_prefix_optional_when_formatting = None if optional is None else bool(optional)
        self.domestic_carrier_code_formatting_rule = force_unicode(domestic_carrier_code_formatting_rule)

    def merge_from(self, other):
        """Take over what is set in another format, and add its leading digits."""
        for name in ("pattern", "format", "national_prefix_formatting_rule", "national_prefix_optional_when_formatting",
                     "domestic_carrier_code_formatting_rule"):
            value = getattr(other, name)
            if value is not None:
                setattr(self, name, value)
        self.leading_digits_pattern.extend(other.leading_digits_pattern)

    def __eq__(self, other):
        return isinstance(other, NumberFormat) and repr(self) == repr(other)

    def __ne__(self, other):
        return not self.__eq__(other)

    __hash__ = None

    def __repr__(self):
        return str(self)

    def __unicode__(self):
        parts = ["pattern=" + rpr(self.pattern), "format=" + rpr(self.format)]
        if self.leading_digits_pattern:
            parts.append("leading_digits_pattern=[%s]" % ", ".join(map(rpr, self.leading_digits_pattern)))
        if self.national_prefix_formatting_rule is not None:
            parts.append("national_prefix_formatting_rule=" + rpr(self.national_prefix_formatting_rule))
        if self.national_prefix_optional_when_formatting is not None:
            parts.append("national_prefix_optional_when_formatting=%s" % self.national_prefix_optional_when_formatting)
        if self.domestic_carrier_code_formatting_rule is not None:
            parts.append("domestic_carrier_code_formatting_rule=" + rpr(self.domestic_carrier_code_formatting_rule))
        return "NumberFormat(%s)" % ", ".join(parts)


class PhoneNumberDesc(UnicodeMixin, ImmutableMixin):
    """What numbers of one kind look like: a pattern, the lengths, and an example."""

    @mutating_method
    def __init__(self, national_number_pattern=None, example_number=None, possible_length=None, possible_length_local_only=None):
        self.national_number_pattern = force_unicode(national_number_pattern)
        self.example_number = force_unicode(example_number)
        self.possible_length = () if possible_length is None else possible_length
        self.possible_length_local_only = () if possible_length_local_only is None else possible_length_local_only

    def merge_from(self, other):
        """Take over the pattern and example of another description, if set."""
        if other.national_number_pattern is not None:
            self.national_number_pattern = other.national_number_pattern
        if other.example_number is not None:
            self.example_number = other.example_number

    def __eq__(self, other):
        return isinstance(other, PhoneNumberDesc) and repr(self) == repr(other)

    def __ne__(self, other):
        return not self.__eq__(other)

    __hash__ = None

    def __repr__(self):
        return str(self)

    def __unicode__(self):
        parts = []
        for name in ("national_number_pattern", "example_number"):
            if getattr(self, name) is not None:
                parts.append("%s=%s" % (name, rpr(getattr(self, name))))
        for name in ("possible_length", "possible_length_local_only"):
            if getattr(self, name):
                parts.append("%s=%s" % (name, tuple(getattr(self, name))))
        return "PhoneNumberDesc(%s)" % ", ".join(parts)


class PhoneMetadata(UnicodeMixin, ImmutableMixin):
    """The numbering plan of a region, or of a calling code that belongs to none."""
    _metadata_lock = threading.Lock()
    # What can be loaded (code -> loader, None once it is), and what is.
    _region_available = _core.WatchedDict()
    _short_region_available = _core.WatchedDict()
    _country_code_available = _core.WatchedDict()
    _region_metadata = _core.WatchedDict()
    _short_region_metadata = _core.WatchedDict()
    _country_code_metadata = _core.WatchedDict()

    @classmethod
    def _load(kls, available, code):
        loader = available.get(code)
        if loader is not None:
            with kls._metadata_lock:
                loader(code)
                # Loading does not change what the library knows, so nobody is told.
                dict.__setitem__(available, code, None)

    @classmethod
    def metadata_for_region(kls, region_code, default=None):
        """The numbering plan of a region, or `default`."""
        kls._load(kls._region_available, region_code)
        return kls._region_metadata.get(region_code, default)

    @classmethod
    def short_metadata_for_region(kls, region_code, default=None):
        """The short numbers of a region, or `default`."""
        kls._load(kls._short_region_available, region_code)
        return kls._short_region_metadata.get(region_code, default)

    @classmethod
    def metadata_for_nongeo_region(kls, country_code, default=None):
        """The numbering plan of a calling code without a region, or `default`."""
        kls._load(kls._country_code_available, country_code)
        return kls._country_code_metadata.get(country_code, default)

    @classmethod
    def metadata_for_region_or_calling_code(kls, country_calling_code, region_code):
        """The numbering plan of the region, or of the calling code if the region is "001"."""
        if region_code == REGION_CODE_FOR_NON_GEO_ENTITY:
            return kls.metadata_for_nongeo_region(country_calling_code, None)
        return kls.metadata_for_region(region_code, None)

    @classmethod
    def register_region_loader(kls, region_code, loader):
        """Say how to load a region: `loader(region_code)` makes its PhoneMetadata."""
        kls._region_available[region_code] = loader

    @classmethod
    def register_short_region_loader(kls, region_code, loader):
        """The same for the short numbers of a region."""
        kls._short_region_available[region_code] = loader

    @classmethod
    def register_nongeo_region_loader(kls, country_code, loader):
        """The same for a calling code without a region."""
        kls._country_code_available[country_code] = loader

    @classmethod
    def load_all(kls):
        """Load every region and calling code, short numbers aside."""
        for available in (kls._region_available, kls._country_code_available):
            for code in list(available):
                kls._load(available, code)

    @mutating_method
    def __init__(self, id, general_desc=None, fixed_line=None, mobile=None, toll_free=None, premium_rate=None, shared_cost=None,
                 personal_number=None, voip=None, pager=None, uan=None, emergency=None, voicemail=None, short_code=None,
                 standard_rate=None, carrier_specific=None, sms_services=None, no_international_dialling=None, country_code=None,
                 international_prefix=None, preferred_international_prefix=None, national_prefix=None, preferred_extn_prefix=None,
                 national_prefix_for_parsing=None, national_prefix_transform_rule=None, number_format=None, intl_number_format=None,
                 main_country_for_code=False, leading_digits=None, leading_zero_possible=False,
                 mobile_number_portable_region=False, short_data=False, register=True):
        given = locals()
        for name in _core.DESCS:
            setattr(self, name, given[name])
        for name in _core.TEXTS:
            setattr(self, name, force_unicode(given[name]))
        self.country_code = country_code
        same = mobile is fixed_line or None not in (mobile, fixed_line) and mobile.national_number_pattern == fixed_line.national_number_pattern
        self.same_mobile_and_fixed_line_pattern = same
        self.number_format = [] if number_format is None else number_format
        self.intl_number_format = [] if intl_number_format is None else intl_number_format
        self.main_country_for_code = bool(main_country_for_code)
        self.leading_zero_possible = bool(leading_zero_possible)
        self.mobile_number_portable_region = mobile_number_portable_region
        self.short_data = short_data
        if register:
            self._register()

    def _register(self):
        if self.id == REGION_CODE_FOR_NON_GEO_ENTITY:
            known, key, kind = PhoneMetadata._country_code_metadata, self.country_code, "non-geo PhoneMetadata"
        elif self.short_data:
            known, key, kind = PhoneMetadata._short_region_metadata, self.id, "short PhoneMetadata"
        else:
            known, key, kind = PhoneMetadata._region_metadata, self.id, "PhoneMetadata"
        if key not in known:
            known[key] = self
        elif known[key] != self:
            raise Exception("Duplicate %s for %s (from %s:%s)" % (kind, key, self.id, self.country_code))

    def __eq__(self, other):
        return isinstance(other, PhoneMetadata) and repr(self) == repr(other)

    def __ne__(self, other):
        return not self.__eq__(other)

    __hash__ = None

    def __repr__(self):
        return str(self)

    def __unicode__(self):
        parts = ["PhoneMetadata(id='%s', country_code=%r, international_prefix=%s" %
                 (self.id, self.country_code, rpr(self.international_prefix)), "general_desc=%s" % self.general_desc]
        for name in _core.DESCS[1:]:
            if getattr(self, name) is not None:
                parts.append("%s=%s" % (name, getattr(self, name)))
        for name in _core.TEXTS[2:7]:
            if getattr(self, name) is not None:
                parts.append("%s=%s" % (name, rpr(getattr(self, name))))
        for name in ("number_format", "intl_number_format"):
            if getattr(self, name):
                parts.append("%s=[%s]" % (name, ",\n        ".join(map(str, getattr(self, name)))))
        if self.main_country_for_code:
            parts.append("main_country_for_code=True")
        if self.leading_digits is not None:
            parts.append("leading_digits='%s'" % self.leading_digits)
        for name in ("leading_zero_possible", "mobile_number_portable_region", "short_data"):
            if getattr(self, name):
                parts.append(name + "=True")
        return ",\n    ".join(parts) + ")"


# ---- Objects from the metadata file ------------------------------------------------------------------------------

def _shipped():
    """The metadata file that comes with the package."""
    global _file
    if _file is None:
        _file = _core.Metadata(_core.path("numbers.bin"))
    return _file


_file = None


def _format_at(d, at):
    words = d.words(at, 8)
    leading = d.words(at + 32, words[7] * 2)[::2]
    f = NumberFormat(d.text(words[0]), d.text(words[2]), [d.text(p) for p in leading], d.text(words[3]),
                     (None, False, True)[words[4]], d.text(words[5]))
    return _live(f, leading_digits_pattern=_core.WatchedList(f.leading_digits_pattern))


def _formats_at(d, at):
    n, = d.words(at, 1)
    return _core.WatchedList(_format_at(d, f) for f in d.words(at + 4, n))


def _desc_at(d, at):
    if at == 0:
        return None
    pattern, _, example, n, local = d.words(at, 5)
    lengths = tuple(-1 if x == 0xFFFFFFFF else x for x in d.words(at + 20, n + local))
    return _live(PhoneNumberDesc(d.text(pattern), d.text(example), lengths[:n], lengths[n:]))


def _live(thing, **changed):
    for name, value in changed.items():
        object.__setattr__(thing, name, value)
    object.__setattr__(thing, "_live", True)
    return thing


def _metadata_at(d, at, short):
    words = d.words(at, 33)
    flags = words[1]
    return _live(PhoneMetadata(
        country_code=None if words[0] == 0xFFFFFFFF else words[0], number_format=_formats_at(d, words[14]),
        intl_number_format=_formats_at(d, words[15]), main_country_for_code=flags & 1, leading_zero_possible=flags & 2,
        mobile_number_portable_region=bool(flags & 4), short_data=short, register=False,
        **dict(zip(_core.TEXTS, map(d.text, words[2:10]))),
        **dict(zip(_core.DESCS, (_desc_at(d, x) for x in words[16:])))))


def _load_region(code):
    d = _shipped()
    if code in d.nongeo:
        dict.__setitem__(PhoneMetadata._country_code_metadata, code, _metadata_at(d, d.nongeo[code], False))
    else:
        dict.__setitem__(PhoneMetadata._region_metadata, code, _metadata_at(d, d.region_offsets[d.index[code]], False))


def _load_short_region(code):
    d = _shipped()
    dict.__setitem__(PhoneMetadata._short_region_metadata, code, _metadata_at(d, d.short_offsets[d.index[code]], True))


def _shipped_names(offsets):
    d = _shipped()
    return sorted(name for name, at in zip(d.names, offsets) if at)
