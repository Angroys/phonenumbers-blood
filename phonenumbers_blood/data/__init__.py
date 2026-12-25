"""Which regions there are, and other ways to write their numbers. The numbering plans come from ../_data/numbers.bin."""
from .. import _core
from ..phonemetadata import PhoneMetadata, _formats_at, _load_region, _shipped, _shipped_names

_AVAILABLE_REGION_CODES = _shipped_names(_shipped().region_offsets)
_AVAILABLE_NONGEO_COUNTRY_CODES = sorted(_shipped().nongeo)

for _code in _AVAILABLE_REGION_CODES:
    PhoneMetadata.register_region_loader(_code, _load_region)
for _code in _AVAILABLE_NONGEO_COUNTRY_CODES:
    PhoneMetadata.register_nongeo_region_loader(_code, _load_region)


def _codes():
    d = _shipped()
    for code, at in d.codes.items():
        n = d.words(at + 4, 1)[0]
        yield code, tuple(d.names[i] for i in d.words(at + 16, n))


_COUNTRY_CODE_TO_REGION_CODE = _core.WatchedDict(_codes())


_ALT_NUMBER_FORMATS = _core.WatchedDict((code, _formats_at(_shipped(), at)) for code, at in _shipped().alternatives.items())
for _code, _formats in _ALT_NUMBER_FORMATS.items():
    globals()["PHONE_ALT_FORMAT_%d" % _code] = _formats
