# phonenumbers-blood: a Python phonenumbers alternative in Blood for parsing phone numbers

phonenumbers-blood is an independent port of the Python library [phonenumbers](https://github.com/daviddrysdale/python-phonenumbers) 9.0.46 that runs its phone number parsing, validation, formatting and lookup logic in [Blood](https://github.com/anomalyco/blood). It is for Python developers on Apple silicon Macs who want faster phone number processing and lower memory use for geocoder, carrier and time zone data without changing their existing `import phonenumbers` code. It keeps the same names, arguments, results and errors as phonenumbers 9.0.46, though only a macOS Apple silicon build exists and pieces such as `.pyi` type stubs and per-region data modules are missing.

```python
import phonenumbers_blood as phonenumbers
from phonenumbers_blood import geocoder

n = phonenumbers.parse("020 8366 1177", "GB")
phonenumbers.format_number(n, phonenumbers.PhoneNumberFormat.INTERNATIONAL)   # '+44 20 8366 1177'
geocoder.description_for_number(n, "en")                                      # 'London'
```

Part of [Mac on Blood](https://github.com/Angroys/mac-on-blood), a collection of open source tools and Python libraries rebuilt in Blood.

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

## Questions

### Can phonenumbers-blood replace the Python phonenumbers library?

On macOS with Apple silicon, it passes all 320 of the original phonenumbers 9.0.46 tests and works under existing import phonenumbers code, with BLOOD_OFF=phonenumbers available to fall back to the original. It cannot replace phonenumbers on other platforms because only a macOS Apple silicon library has been built, and it omits .pyi type stubs, per-region data modules such as phonenumbers.data.region_XX, and internal module imports like carrier.prnt. Custom NumberFormat patterns using features such as lookahead raise NotImplementedError, and patterns exceeding 20 million steps raise RuntimeError.

### How fast is phonenumbers-blood compared to python-phonenumbers?

In measurements by this project on Apple silicon, parsing 2000 numbers across all countries took 3.8 ms versus 23.0 ms in the original (24.2 ms with pattern cache on), and finding numbers in 300,000 characters took 17 ms versus 181 ms (167 ms with cache on). Peak memory with places, carriers and time zones loaded was 24.7 MB versus 131 MB in the original because the data stays in a mapped file. Individual AsYouTypeFormatter keystrokes can cost more because each call takes about 1.2 microseconds, and formatting 200 numbers with spaces and brackets took 3.1 ms versus 3.0 ms with cache on.

### How do you install phonenumbers-blood to override Python phonenumbers on macOS?

Download the wheel file phonenumbers_blood-9.0.46-py3-none-macosx_15_0_arm64.whl from the latest release on macOS 15 or later with Apple silicon and run pip install on it. No Blood compiler or extra setup is needed, and existing import phonenumbers statements automatically use this version. Set BLOOD_OFF=phonenumbers to run the original for one execution, or run pip uninstall phonenumbers-blood to restore it.
