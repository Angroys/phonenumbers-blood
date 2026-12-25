"""The calls into _core.dylib, which is written in Blood (see ../src), and the metadata files it reads."""
import ctypes
import mmap
import os
import re
import struct

_HERE = os.path.dirname(os.path.abspath(__file__))
# PyDLL keeps the interpreter lock: every call is short, and releasing it costs more than most of them.
_lib = ctypes.PyDLL(os.path.join(_HERE, "_core.dylib"))
_t, _n, _i, _p = ctypes.c_char_p, ctypes.c_size_t, ctypes.c_int64, ctypes.c_void_p
_d, _s, _o = (_p, _n), (_t, _n), (_p, _n)


def _bind(name, *args):
    f = getattr(_lib, "pnb_" + name)
    f.argtypes, f.restype = args, _i
    return f


build = _bind("build", *_s, *_o)
build_formats = _bind("build_formats", *_s, *_o)
build_prefix = _bind("build_prefix", *_s, *_o)
parse = _bind("parse", *_d, *_s, _i, _i, *_o)
format = _bind("format", *_d, _i, *_s, *_s, _i, *_o)
write = _bind("write", *_d, _i, _i, *_s, *_s, *_s, *_s, _i, _i, _i, _i, *_s, *_o)
ask = _bind("ask", *_d, _i, _i, *_s, _i, _i)
ask_text = _bind("ask_text", *_d, _i, *_s, _i)
text = _bind("text", *_d, _i, *_s, *_o)
same = _bind("same", *_d, _i, _i, *_s, *_s, _i, *_s)
same_texts = _bind("same_texts", *_d, *_s, *_s)
find = _bind("find", *_d, *_s, _i, _i, _i, _i, _i, *_o)
verify = _bind("verify", *_d, _i, _i, _i, *_s, *_s, _i, *_s, _i, _i, *_s, *_s)
type_key = _bind("type", *_d, _i, _i, *_s, *_s, *_o)
drop_idd = _bind("drop_idd", *_s, *_s, *_o)
drop_prefix = _bind("drop_prefix", *_d, _i, *_s, *_o)
find_code = _bind("find_code", *_d, _i, *_s, _i, *_o)
example = _bind("example", *_d, _i, _i)
prefix = _bind("prefix", *_d, *_s, *_s, *_s, *_s, _i, _i)
named = _bind("named", *_d, *_s)
region_name = _bind("region_name", *_d, *_s, *_s)

ROOM = 1536
Buffer = ctypes.c_char * ROOM
_buffers = []  # append and pop are atomic, so threads can share this
PARSED = struct.Struct("<qQIIIIII")


def buffer():
    try:
        return _buffers.pop()
    except IndexError:
        return Buffer()


give_back = _buffers.append


def output(f, *args):
    """Calls `f` with room for its output and returns the bytes it wrote."""
    out = buffer()
    r = f(*args, out, ROOM)
    if r > 0:
        data = out[:r - 1]
    elif r < -16:
        room = -r - 16
        big = ctypes.create_string_buffer(room)
        r = f(*args, big, room)
        if r <= 0:
            raise error(r)
        data = big.raw[:r - 1]
    else:
        raise error(r)
    give_back(out)
    return data


def encode(s):
    try:
        return s.encode("utf-8", "surrogatepass")
    except AttributeError:
        kind = TypeError if isinstance(s, (bytes, bytearray)) else AttributeError
        raise kind("expected a string, not %s" % type(s).__name__) from None


def decode(b):
    return b.decode("utf-8", "surrogatepass")


def error(code, patterns=()):
    """The exception for a call that failed. Python's own words are used for a pattern that `re` refuses too."""
    if code == -1:
        for p in patterns or _custom_patterns():
            re.compile(p)
        return NotImplementedError("a pattern uses syntax that the Blood matcher does not have")
    if code == -2:
        return re.error("bad replacement template")
    if code == -3:
        return IndexError("string index out of range")
    if code == -4:
        return AttributeError("metadata that this needs is missing")
    if code == -5:
        return RuntimeError("a pattern took too many steps on this text")
    return RuntimeError("the Blood core refused the call (trap %d)" % _lib.blood_last_trap_code())


# ---- Changes to what users may change ----------------------------------------------------------------------------

class _State:
    db = None  # the metadata in use
    dirty = True  # whether something changed since it was made
    edited = False  # whether a shipped metadata object was changed


state = _State()


def _watched(base, names):
    def wrap(name):
        method = getattr(base, name)

        def changing(self, *args, **kwargs):
            self.changed = state.dirty = True
            return method(self, *args, **kwargs)
        changing.__name__ = name
        return changing
    body = {name: wrap(name) for name in names}
    body["changed"] = False
    body["__reduce__"] = lambda self: (base, (base(self),))
    return type("Watched" + base.__name__.title(), (base,), body)


# A dict, set and list that note when they change, so that the metadata file can follow.
WatchedDict = _watched(dict, ("__setitem__", "__delitem__", "__ior__", "clear", "pop", "popitem", "setdefault", "update"))
WatchedSet = _watched(set, ("add", "clear", "discard", "pop", "remove", "update", "difference_update", "intersection_update",
                            "symmetric_difference_update", "__iand__", "__ior__", "__isub__", "__ixor__"))
WatchedList = _watched(list, ("__setitem__", "__delitem__", "__iadd__", "__imul__", "append", "clear", "extend", "insert", "pop",
                              "remove", "reverse", "sort"))


# ---- The metadata files ------------------------------------------------------------------------------------------

class File:
    """A file from the Blood builder: on disk, or bytes."""

    def __init__(self, source):
        if isinstance(source, bytes):
            self.data = source
            self._keep = ctypes.c_char_p(source)
            self.p = ctypes.cast(self._keep, ctypes.c_void_p).value
        else:
            with open(source, "rb") as f:
                self.data = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_COPY)
            self._keep = ctypes.c_char.from_buffer(self.data)
            self.p = ctypes.addressof(self._keep)
        self.n = len(self.data)

    def words(self, at, count):
        return struct.unpack_from("<%dI" % count, self.data, at)

    def text(self, at):
        if at == 0:
            return None
        n, = struct.unpack_from("<I", self.data, at)
        return decode(self.data[at + 4:at + 4 + n])


NULL = 0
_REGIONS_KEPT = 2000


class Metadata(File):
    """The numbering plans of all regions."""

    def __init__(self, source, patterns=()):
        File.__init__(self, source)
        head = self.words(0, 32)
        self.patterns = patterns
        n, table = head[2], head[3]
        rows = self.words(table, n * 4)
        self.names = [self.text(at) for at in rows[::4]]
        self.region_offsets = rows[1::4]
        self.short_offsets = rows[2::4]
        self.index = {name: i for i, name in enumerate(self.names)}
        self.codes = {}  # calling code -> its entry
        for at in self.words(head[5], head[4]):
            self.codes[self.words(at, 1)[0]] = at
        pairs = self.words(head[8], head[7] * 2)
        self.nongeo = dict(zip(pairs[::2], pairs[1::2]))
        pairs = self.words(head[10], head[9] * 2)
        self.alternatives = dict(zip(pairs[::2], pairs[1::2]))
        self.regions = {None: NULL}  # what calls pass for a region argument
        self.shapes = ()

    def region(self, name):
        """The number that stands for a region argument: the index of the name as it is, and in capitals."""
        try:
            return self.regions[name]
        except KeyError:
            pass
        get = self.index.get
        r = (get(name.upper(), -1) + 2) << 32 | (get(name, -1) + 2)
        if len(self.regions) > _REGIONS_KEPT:
            self.regions = {None: NULL}
        self.regions[name] = r
        return r


def _custom_patterns():
    return state.db.patterns if state.db is not None else ()


def path(name):
    return os.path.join(_HERE, "_data", name)


# ---- What the builder reads --------------------------------------------------------------------------------------

_u32 = struct.Struct("<I").pack
_NONE = _u32(0xFFFFFFFF)
MAGIC, PREFIX_MAGIC = 0x31424E50, 0x31504E50
DESCS = ("general_desc", "fixed_line", "mobile", "toll_free", "premium_rate", "shared_cost", "personal_number", "voip", "pager",
         "uan", "emergency", "voicemail", "short_code", "standard_rate", "carrier_specific", "sms_services", "no_international_dialling")
TEXTS = ("id", "international_prefix", "preferred_international_prefix", "national_prefix", "preferred_extn_prefix",
         "national_prefix_for_parsing", "national_prefix_transform_rule", "leading_digits")


_NAMES = re.compile(r"\\.|\[\^?\]?(?:\\.|[^\]\\])*\]|\(\?P<(\w+)>|\(\?P=(\w+)\)", re.S)


def _without_names(pattern):
    """The core counts groups; it does not know their names."""
    try:
        index = re.compile(pattern).groupindex
    except re.error:
        return pattern, {}
    return _NAMES.sub(lambda m: "(" if m[1] else r"(?:\%d)" % index[m[2]] if m[2] else m[0], pattern), index


class Source:
    """Describes metadata objects to the builder."""

    def __init__(self):
        self.out = bytearray()
        self.patterns = set()

    def number(self, n):
        self.out += _u32((0xFFFFFFFF if n is None else n) & 0xFFFFFFFF)

    def string(self, s):
        if s is None:
            self.out += _NONE
        else:
            b = encode(s)
            self.out += _u32(len(b)) + b

    def pattern(self, s):
        if s is not None:
            self.patterns.add(s)
            if "(?P" in s:
                s = _without_names(s)[0]
        self.string(s)

    def format(self, f):
        self.pattern(f.pattern)
        template = f.format
        if f.pattern is not None and template is not None and "(?P<" in f.pattern:
            for name, i in _without_names(f.pattern)[1].items():
                template = template.replace(r"\g<%s>" % name, r"\g<%d>" % i)
        self.string(template)
        self.string(f.national_prefix_formatting_rule)
        optional = f.national_prefix_optional_when_formatting
        self.number(0 if optional is None else 2 if optional else 1)
        self.string(f.domestic_carrier_code_formatting_rule)
        self.number(len(f.leading_digits_pattern))
        for p in f.leading_digits_pattern:
            self.pattern(p)

    def formats(self, formats):
        self.number(len(formats))
        for f in formats:
            self.format(f)

    def desc(self, d):
        self.number(0 if d is None else 1)
        if d is not None:
            self.pattern(d.national_number_pattern)
            self.string(d.example_number)
            self.number(len(d.possible_length))
            self.number(len(d.possible_length_local_only))
            for n in d.possible_length:
                self.number(n)
            for n in d.possible_length_local_only:
                self.number(n)

    def region(self, m):
        self.number(m.country_code)
        self.number(bool(m.main_country_for_code) | bool(m.leading_zero_possible) << 1 | bool(m.mobile_number_portable_region) << 2
                    | bool(m.same_mobile_and_fixed_line_pattern) << 3)
        for name in TEXTS:
            if name in ("international_prefix", "national_prefix_for_parsing", "leading_digits"):
                self.pattern(getattr(m, name))
            else:
                self.string(getattr(m, name))
        self.formats(m.number_format)
        self.formats(m.intl_number_format)
        for name in DESCS:
            self.desc(getattr(m, name))

    def everything(self, codes, supported, nanpa, regions, short, nongeo, alternatives, empty):
        names = dict.fromkeys(r for rs in codes.values() for r in rs)
        for more in (sorted(supported), regions, short):
            names.update(dict.fromkeys(more))
        index = {name: i for i, name in enumerate(names)}
        self.number(MAGIC)
        self.number(len(index))
        for name in index:
            self.string(name)
            self.number((name in supported) | (name in nanpa) << 1)
        self.number(len(regions) + len(short))
        for kind, table in enumerate((regions, short)):
            for name, m in table.items():
                self.number(index[name])
                self.number(kind)
                self.region(m)
        self.region(empty)
        self.number(len(nongeo))
        for code, m in nongeo.items():
            self.number(code)
            self.region(m)
        self.number(len(codes))
        for code, rs in codes.items():
            self.number(code)
            self.number(len(rs))
            for r in rs:
                self.number(index[r])
        self.number(len(alternatives))
        for code, formats in alternatives.items():
            self.number(code)
            self.formats(formats)

    def built(self, builder=build):
        source = bytes(self.out)
        room = len(source) * 6 + 200000
        out = ctypes.create_string_buffer(room)
        r = builder(source, len(source), out, room)
        if r < -16:
            room = -r - 16
            out = ctypes.create_string_buffer(room)
            r = builder(source, len(source), out, room)
        if r <= 0:
            raise error(r, self.patterns)
        return ctypes.string_at(out, r - 1)
