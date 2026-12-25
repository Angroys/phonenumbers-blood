"""Helpers around `re`. The library itself matches in Blood; these are here for code that uses them."""
import re

_COMPILED_PATTERNS = None


def fullmatch(pattern, string):
    """Match a compiled pattern against the whole of a string."""
    return pattern.fullmatch(string)


def enable_pattern_cache():
    """Make re_compile keep what it compiles. The patterns of the metadata come compiled, so nothing else changes."""
    global _COMPILED_PATTERNS
    if _COMPILED_PATTERNS is None:
        _COMPILED_PATTERNS = {}


def re_compile(regex):
    """Compile a pattern, or take it from the cache if that is on."""
    if _COMPILED_PATTERNS is None:
        return re.compile(regex)
    pattern = _COMPILED_PATTERNS.get(regex)
    if pattern is None:
        pattern = _COMPILED_PATTERNS[regex] = re.compile(regex)
    return pattern
