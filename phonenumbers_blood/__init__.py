"""Phone numbers: parsing, checking, formatting and finding them. phonenumbers 9.0.46, rebuilt in Blood.

>>> import phonenumbers_blood as phonenumbers
>>> x = phonenumbers.parse("+442083661177")
>>> print(x)
Country Code: 44 National Number: 2083661177
>>> phonenumbers.format_number(x, phonenumbers.PhoneNumberFormat.NATIONAL)
'020 8366 1177'
>>> x == phonenumbers.parse("020 8366 1177", "GB")
True
>>> for match in phonenumbers.PhoneNumberMatcher("Call 510-748-8230 if it's before 9:30, or 703-4800500.", "US"):
...     print(match)
PhoneNumberMatch [5,17) 510-748-8230
PhoneNumberMatch [42,53) 703-4800500
"""
from .phonenumber import PhoneNumber, CountryCodeSource, FrozenPhoneNumber
from .phonemetadata import REGION_CODE_FOR_NON_GEO_ENTITY, NumberFormat, PhoneNumberDesc, PhoneMetadata
from .asyoutypeformatter import AsYouTypeFormatter
from .phonenumberutil import (
    COUNTRY_CODE_TO_REGION_CODE, SUPPORTED_REGIONS, UNKNOWN_REGION, COUNTRY_CODES_FOR_NON_GEO_REGIONS,
    NON_DIGITS_PATTERN, MatchType, NumberParseException, PhoneNumberFormat, PhoneNumberType, ValidationResult,
    can_be_internationally_dialled, convert_alpha_characters_in_number, country_code_for_region,
    country_code_for_valid_region, country_mobile_token, example_number, example_number_for_type,
    example_number_for_non_geo_entity, format_by_pattern, format_in_original_format,
    format_national_number_with_carrier_code, format_national_number_with_preferred_carrier_code,
    format_number_for_mobile_dialing, format_number, format_out_of_country_calling_number,
    format_out_of_country_keeping_alpha_chars, invalid_example_number, is_alpha_number, is_nanpa_country,
    is_number_match, is_number_geographical, is_number_type_geographical, is_possible_number,
    is_possible_number_for_type, is_possible_number_for_type_with_reason, is_possible_number_string,
    is_possible_number_with_reason, is_valid_number, is_valid_number_for_region, length_of_geographical_area_code,
    length_of_national_destination_code, national_significant_number, ndd_prefix_for_region, normalize_digits_only,
    normalize_diallable_chars_only, number_type, parse, region_code_for_country_code, region_codes_for_country_code,
    region_code_for_number, supported_calling_codes, supported_types_for_region, supported_types_for_non_geo_entity,
    truncate_too_long_number, is_mobile_number_portable_region)
from .shortnumberinfo import (
    SUPPORTED_SHORT_REGIONS, ShortNumberCost, is_possible_short_number_for_region, is_possible_short_number,
    is_valid_short_number_for_region, is_valid_short_number, expected_cost_for_region, expected_cost,
    connects_to_emergency_number, is_emergency_number, is_carrier_specific, is_carrier_specific_for_region,
    is_sms_service_for_region)
from .phonenumbermatcher import PhoneNumberMatch, PhoneNumberMatcher, Leniency
from .re_util import enable_pattern_cache

#: The release of the original that this follows.
__version__ = "9.0.46"

__all__ = [
    "PhoneNumber", "CountryCodeSource", "FrozenPhoneNumber", "REGION_CODE_FOR_NON_GEO_ENTITY", "NumberFormat",
    "PhoneNumberDesc", "PhoneMetadata", "AsYouTypeFormatter", "COUNTRY_CODE_TO_REGION_CODE", "SUPPORTED_REGIONS",
    "UNKNOWN_REGION", "COUNTRY_CODES_FOR_NON_GEO_REGIONS", "NON_DIGITS_PATTERN", "MatchType", "NumberParseException",
    "PhoneNumberFormat", "PhoneNumberType", "ValidationResult", "can_be_internationally_dialled",
    "convert_alpha_characters_in_number", "country_code_for_region", "country_code_for_valid_region",
    "country_mobile_token", "example_number", "example_number_for_type", "example_number_for_non_geo_entity",
    "format_by_pattern", "format_in_original_format", "format_national_number_with_carrier_code",
    "format_national_number_with_preferred_carrier_code", "format_number_for_mobile_dialing", "format_number",
    "format_out_of_country_calling_number", "format_out_of_country_keeping_alpha_chars", "invalid_example_number",
    "is_alpha_number", "is_nanpa_country", "is_number_geographical", "is_number_type_geographical", "is_number_match",
    "is_possible_number", "is_possible_number_for_type", "is_possible_number_for_type_with_reason",
    "is_possible_number_string", "is_possible_number_with_reason", "is_valid_number", "is_valid_number_for_region",
    "length_of_geographical_area_code", "length_of_national_destination_code", "national_significant_number",
    "ndd_prefix_for_region", "normalize_digits_only", "normalize_diallable_chars_only", "number_type", "parse",
    "region_code_for_country_code", "region_codes_for_country_code", "region_code_for_number",
    "supported_calling_codes", "supported_types_for_region", "supported_types_for_non_geo_entity",
    "truncate_too_long_number", "is_mobile_number_portable_region", "SUPPORTED_SHORT_REGIONS", "ShortNumberCost",
    "is_possible_short_number_for_region", "is_possible_short_number", "is_valid_short_number_for_region",
    "is_valid_short_number", "expected_cost_for_region", "expected_cost", "connects_to_emergency_number",
    "is_emergency_number", "is_carrier_specific", "is_carrier_specific_for_region", "is_sms_service_for_region",
    "PhoneNumberMatch", "PhoneNumberMatcher", "Leniency", "enable_pattern_cache",
]
