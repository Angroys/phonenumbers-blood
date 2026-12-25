"""Peak memory of a process that uses one of the two, or neither:

    python tests/memory.py none|phonenumbers|phonenumbers_blood  import|core|all"""
import importlib
import os
import resource
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
name, part = sys.argv[1:3]
if name != "none":
    p = importlib.import_module(name)
    if part != "import":
        numbers = [n for r in sorted(p.SUPPORTED_REGIONS) for n in (p.example_number_for_type(r, k) for k in (0, 1, 3)) if n]
        written = [(p.is_valid_number(n), p.region_code_for_number(n), p.format_number(n, 1))[2] for n in numbers]
        found = sum(1 for _ in p.PhoneNumberMatcher(" ".join(written) * 20, "US"))
        if part == "all":
            places, carriers, zones = (importlib.import_module(name + m) for m in (".geocoder", ".carrier", ".timezone"))
            for n in numbers:
                places.description_for_number(n, "en"), carriers.name_for_number(n, "en"), zones.time_zones_for_number(n)
print(name, part, "%.1f MB" % (resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2 ** 20))
