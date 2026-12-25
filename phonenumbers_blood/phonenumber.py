"""The phone number itself."""
from .util import ImmutableMixin, UnicodeMixin, force_unicode, mutating_method, rpr, to_long


class CountryCodeSource(object):
    """Where the calling code of a parsed number came from."""
    UNSPECIFIED = 0
    FROM_NUMBER_WITH_PLUS_SIGN = 1
    FROM_NUMBER_WITH_IDD = 5
    FROM_NUMBER_WITHOUT_PLUS_SIGN = 10
    FROM_DEFAULT_COUNTRY = 20

    @classmethod
    def to_string(cls, val):
        """The name of a value."""
        return _name_of(cls, val)


def _name_of(cls, val):
    for name, value in vars(cls).items():
        if name.isupper() and value == val:
            return name
    return "INVALID (%d)" % val


class PhoneNumber(UnicodeMixin):
    """A phone number in its parts: calling code, national number, extension and leading zeros, and what was typed."""

    def __init__(self, country_code=None, national_number=None, extension=None, italian_leading_zero=None,
                 number_of_leading_zeros=None, raw_input=None, country_code_source=CountryCodeSource.UNSPECIFIED,
                 preferred_domestic_carrier_code=None):
        self.country_code = None if country_code is None else int(country_code)
        self.national_number = None if national_number is None else to_long(national_number)
        self.extension = force_unicode(extension)
        self.italian_leading_zero = None if italian_leading_zero is None else bool(italian_leading_zero)
        self.number_of_leading_zeros = None if number_of_leading_zeros is None else int(number_of_leading_zeros)
        self.raw_input = force_unicode(raw_input)
        self.country_code_source = CountryCodeSource.UNSPECIFIED if country_code_source is None else country_code_source
        self.preferred_domestic_carrier_code = force_unicode(preferred_domestic_carrier_code)

    def clear(self):
        """Empty every field."""
        for name in _FIELDS:
            setattr(self, name, None)
        self.country_code_source = CountryCodeSource.UNSPECIFIED

    def merge_from(self, other):
        """Take over every field that is set in another number."""
        for name in _FIELDS:
            value = getattr(other, name)
            if value is not None:
                setattr(self, name, value)
        if other.country_code_source is not CountryCodeSource.UNSPECIFIED:
            self.country_code_source = other.country_code_source

    def __eq__(self, other):
        return (isinstance(other, PhoneNumber) and
                self.country_code == other.country_code and
                self.national_number == other.national_number and
                self.extension == other.extension and
                bool(self.italian_leading_zero) == bool(other.italian_leading_zero) and
                self.number_of_leading_zeros == other.number_of_leading_zeros and
                self.raw_input == other.raw_input and
                self.country_code_source == other.country_code_source and
                self.preferred_domestic_carrier_code == other.preferred_domestic_carrier_code)

    def __ne__(self, other):
        return not self.__eq__(other)

    # Two equal numbers can change, so a number has no hash; FrozenPhoneNumber has.
    __hash__ = None

    def __repr__(self):
        raw = "" if self.raw_input is None else "raw_input=%s, " % rpr(self.raw_input)
        return ("%s(country_code=%s, national_number=%s, extension=%s, italian_leading_zero=%s, number_of_leading_zeros=%s, "
                "%scountry_code_source=%s, preferred_domestic_carrier_code=%s)" %
                (type(self).__name__, self.country_code, self.national_number, rpr(self.extension), self.italian_leading_zero,
                 self.number_of_leading_zeros, raw, self.country_code_source, rpr(self.preferred_domestic_carrier_code)))

    def __unicode__(self):
        s = "Country Code: %s National Number: %s" % (self.country_code, self.national_number)
        if self.italian_leading_zero is not None:
            s += " Leading Zero(s): %s" % self.italian_leading_zero
        if self.number_of_leading_zeros is not None:
            s += " Number of leading zeros: %d" % self.number_of_leading_zeros
        if self.extension is not None:
            s += " Extension: %s" % self.extension
        if self.country_code_source is not CountryCodeSource.UNSPECIFIED:
            s += " Country Code Source: %s" % self.country_code_source
        if self.preferred_domestic_carrier_code is not None:
            s += " Preferred Domestic Carrier Code: %s" % self.preferred_domestic_carrier_code
        return s


_FIELDS = ("country_code", "national_number", "extension", "italian_leading_zero", "number_of_leading_zeros", "raw_input",
           "preferred_domestic_carrier_code")


class FrozenPhoneNumber(PhoneNumber, ImmutableMixin):
    """A phone number that cannot change, so it can be a dictionary key. Made from another number, or like one."""

    def __hash__(self):
        return hash((self.country_code, self.national_number, self.extension, bool(self.italian_leading_zero),
                     self.number_of_leading_zeros, self.raw_input, self.country_code_source,
                     self.preferred_domestic_carrier_code))

    @mutating_method
    def __init__(self, *args, **kwargs):
        if len(args) == 1 and not kwargs and isinstance(args[0], PhoneNumber):
            PhoneNumber.__init__(self, **args[0].__dict__)
        else:
            PhoneNumber.__init__(self, *args, **kwargs)
