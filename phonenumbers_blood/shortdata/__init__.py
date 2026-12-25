"""Which regions have short numbers."""
from ..phonemetadata import PhoneMetadata, _load_short_region, _shipped, _shipped_names

_AVAILABLE_REGION_CODES = _shipped_names(_shipped().short_offsets)

for _code in _AVAILABLE_REGION_CODES:
    PhoneMetadata.register_short_region_loader(_code, _load_short_region)
