"""Makes phonenumbers_blood/_data from the data modules of an installed copy of the original.

    python -I tools/gen_data.py SITE_PACKAGES

Only data is read: numbering plans, formats, and the names of places, carriers, time zones and countries."""
import os
import sys

root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [sys.argv[1]]
from phonenumbers import PhoneMetadata, phonenumberutil, shortnumberinfo
from phonenumbers.asyoutypeformatter import _EMPTY_METADATA
from phonenumbers.data import _ALT_NUMBER_FORMATS
from phonenumbers.geodata import GEOCODE_DATA, GEOCODE_LONGEST_PREFIX
from phonenumbers.geodata.locale import LOCALE_DATA
from phonenumbers.carrierdata import CARRIER_DATA, CARRIER_LONGEST_PREFIX
from phonenumbers.tzdata import TIMEZONE_DATA, TIMEZONE_LONGEST_PREFIX

import importlib.util
spec = importlib.util.spec_from_file_location("_core", os.path.join(root, "phonenumbers_blood", "_core.py"))
_core = importlib.util.module_from_spec(spec)
spec.loader.exec_module(_core)


def save(name, data):
    os.makedirs(os.path.join(root, "phonenumbers_blood", "_data"), exist_ok=True)
    with open(os.path.join(root, "phonenumbers_blood", "_data", name), "wb") as f:
        f.write(data)
    print(name, len(data))


PhoneMetadata.load_all()
for region in shortnumberinfo.SUPPORTED_SHORT_REGIONS:
    PhoneMetadata.short_metadata_for_region(region)
source = _core.Source()
source.everything(phonenumberutil.COUNTRY_CODE_TO_REGION_CODE, phonenumberutil.SUPPORTED_REGIONS, phonenumberutil._NANPA_REGIONS,
                  PhoneMetadata._region_metadata, PhoneMetadata._short_region_metadata, PhoneMetadata._country_code_metadata,
                  _ALT_NUMBER_FORMATS, _EMPTY_METADATA)
save("numbers.bin", source.built())


def prefix_file(name, by_prefix, longest, by_name):
    source = _core.Source()
    records = {}

    def record(value):
        pairs = tuple(value.items()) if isinstance(value, dict) else tuple((None, v) for v in value)
        return records.setdefault(pairs, len(records))
    lengths = [[] for _ in range(19)]
    for key, value in by_prefix.items():
        lengths[len(key)].append((int(key), record(value)))
    names = [(key, record(value)) for key, value in sorted(by_name.items())]
    source.number(_core.PREFIX_MAGIC)
    source.number(longest)
    source.number(len(records))
    for pairs in records:
        source.number(len(pairs))
        for lang, text in pairs:
            source.string(lang)
            source.string(text)
    for n in range(1, 19):
        source.number(len(lengths[n]))
        for key, r in sorted(lengths[n]):
            source.number(key & 0xFFFFFFFF)
            if n > 9:
                source.number(key >> 32)
            source.number(r)
    source.number(len(names))
    for key, r in names:
        source.string(key)
        source.number(r)
    save(name, source.built(_core.build_prefix))


prefix_file("places.bin", GEOCODE_DATA, GEOCODE_LONGEST_PREFIX, {})
prefix_file("countries.bin", {}, 0, LOCALE_DATA)
prefix_file("carriers.bin", CARRIER_DATA, CARRIER_LONGEST_PREFIX, {})
prefix_file("zones.bin", TIMEZONE_DATA, TIMEZONE_LONGEST_PREFIX, {})
