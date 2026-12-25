# phonenumbers-blood

An exact copy of the Python library [phonenumbers](https://github.com/daviddrysdale/python-phonenumbers) 9.0.46, with the
work done in Blood. It has the same names, arguments, results and errors:

```python
import phonenumbers_blood as phonenumbers
from phonenumbers_blood import geocoder

n = phonenumbers.parse("020 8366 1177", "GB")
phonenumbers.format_number(n, phonenumbers.PhoneNumberFormat.INTERNATIONAL)   # '+44 20 8366 1177'
geocoder.description_for_number(n, "en")                                      # 'London'
```

## Install

Needs a Mac with Apple silicon, macOS 15 or later. No compiler, no Blood and no setup. Download the `.whl` file from the
[latest release](../../releases/latest), then:

```sh
pip install phonenumbers_blood-9.0.46-py3-none-macosx_15_0_arm64.whl
```

Your code stays the same: `import phonenumbers` now uses this version, whether or not the original is installed.

- `BLOOD_OFF=phonenumbers` in the environment uses the original for one run, if it is installed.
- `pip uninstall phonenumbers-blood` brings the original back.

The original's own tests, run on the installed package with `import phonenumbers` unchanged: 320 of 320 pass.
In one mixed task with equal results it took 1.96 ms, the original 9.16 ms, with a peak memory of 27 MB against 28 MB
(fastest runs, Python 3.13, M4 Mac). More cases, also slower ones, are under the measurements below.

## Build

You need the Blood 0.0.23 compiler, macOS on Apple silicon, and Python 3.9 or newer (tested with 3.15).

    BLOOD=blood ./build.sh                          # src/*.blood -> phonenumbers_blood/_core.dylib
    pip install .

`tools/gen_data.py` makes `phonenumbers_blood/_data` again from an installed original, for example after a new release.
`tools/gen_unicode.py` makes the character tables in `src/unicode.blood`.

## What works

All 80 names of `phonenumbers.__all__`, and the modules `geocoder`, `carrier`, `timezone`, `shortnumberinfo`,
`phonenumbermatcher`, `asyoutypeformatter`, `phonemetadata`, `prefix`, `unicode_util`, `re_util` and `util`. Metadata that you
change or register from Python counts too.

- The original's own tests: 320 of 320 pass.
- `tests/compare.py` calls both libraries with ordinary, odd and broken input: 1,176,915 comparisons in the last two runs, 0
  different.
- `tests/check_regex.py` compares the pattern engine with Python's `re`: 107,996 comparisons, 0 different. 4 more stopped at the
  step limit.
- `tests/hostile.py`: texts of 300,000 characters, 115,500 calls with wrong arguments, 8 threads, and a search for leaks.

## What is missing or different

- The modules `phonenumbers.data.region_XX`, one per region, and the matching ones of `shortdata`, `geodata`, `carrierdata` and
  `tzdata`. Their content is there through `PhoneMetadata.metadata_for_region`, `GEOCODE_DATA` and the others.
- The type stubs (`.pyi`).
- Leftovers that the original's modules import for themselves, such as `phonenumberutil.U_DASH` or `carrier.prnt`.
- `NumberFormat` patterns of your own can use what the numbering plans use and a bit more. Anything else, such as lookahead, is a
  `NotImplementedError`. A pattern that needs over 20 million steps is a `RuntimeError`, where Python would go on.
- `enable_pattern_cache()` only concerns `re_util.re_compile`: the patterns of the numbering plans come compiled.
- Only a macOS library for Apple silicon has been built.

## Speed and memory

Milliseconds of processor time, median of 9 runs in one Python process, on a busy machine (`bench.py`). The second column is the
original after `enable_pattern_cache()`, its best case. Both sides create the Python objects.

| Task | Original | Original, cache on | Blood |
|---|---:|---:|---:|
| parse 1 number | 0.0098 | 0.0116 | 0.0018 |
| check and format 1 number | 0.0223 | 0.0166 | 0.0048 |
| parse 2000 numbers, 8 countries | 22.7 | 24.3 | 3.6 |
| parse 2000 numbers, all countries | 23.0 | 24.2 | 3.8 |
| `is_valid_number`, 2000 numbers | 10.1 | 7.9 | 3.4 |
| format 2000 numbers nationally | 17.8 | 9.3 | 4.5 |
| format 2000 numbers as E164 | 0.57 | 0.38 | 0.30 |
| parse, check, classify and format 2000 numbers | 93.1 | 74.7 | 26.9 |
| find numbers in 300 characters | 0.151 | 0.123 | 0.016 |
| find numbers in 300,000 characters | 181 | 167 | 17 |
| as-you-type, digits of 200 numbers | 9.7 | 8.5 | 4.7 |
| as-you-type, 200 numbers with spaces and brackets | 4.6 | 3.0 | 3.1 |
| place, carrier and time zone of 2000 numbers | 45.5 | 35.0 | 25.9 |
| `is_number_match`, 500 pairs of texts | 15.4 | 14.8 | 0.76 |

A key typed into `AsYouTypeFormatter` often costs more than in the original, because a call into the library takes about
1.2 microseconds. The original is much slower on the few keys where it picks a format.

Peak memory of a process (`tests/memory.py`; Python alone is 17 MB): after the import 21.2 MB against 20.4; with numbers of all
regions 22.4 to 22.8 for both; with places, carriers and time zones 24.7 against 131, because the data stays in a mapped file.

## Credit

phonenumbers is by David Drysdale and follows Google's libphonenumber. Both are under the Apache License 2.0, and so is this
package. See `LICENSE` and `NOTICE`.
