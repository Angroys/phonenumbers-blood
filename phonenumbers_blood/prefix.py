"""What the first digits of a number say: the lookup behind geocoder, carrier and timezone."""
from . import _core
from .phonenumberutil import PhoneNumberFormat, format_number

_ZH_HANT = ("zh_TW", "zh_HK", "zh_MO")


class PrefixData(_core.WatchedDict):
    """A dict of a data file. The lookups read the file; the dict fills up the first time someone looks into it."""

    def __init__(self, name):
        dict.__init__(self)
        self._name = name
        self._opened = None
        self._full = False
        self._texts = {}

    @property
    def _file(self):
        if self._opened is None:
            self._opened = _core.File(_core.path(self._name))
        return self._opened

    def _value(self, at):
        f = self._file
        words = f.words(at + 4, f.words(at, 1)[0] * 2)
        if words[0]:
            return {f.text(lang): f.text(name) for lang, name in zip(words[::2], words[1::2])}
        return tuple(f.text(name) for name in words[1::2])

    def _fill(self):
        if self._full:
            return
        f = self._file
        found = {}
        for n in range(1, 10):
            count, keys, records = f.words(20 + (n - 1) * 12, 3)
            for key, at in zip(f.words(keys, count), f.words(records, count)):
                found["%0*d" % (n, key)] = at
        names = f.words(f.words(16, 1)[0], f.words(12, 1)[0] * 2)
        found.update(zip(map(f.text, names[::2]), names[1::2]))
        self._full = True
        for key in sorted(found):
            dict.__setitem__(self, key, self._value(found[key]))

    def text(self, r):
        """The text at an offset the core gave, kept for the next time."""
        try:
            return self._texts[r]
        except KeyError:
            if len(self._texts) > 5000:
                self._texts.clear()
            s = self._texts[r] = self._file.text(r - 1)
            return s


def _filled(name):
    method = getattr(PrefixData, name)

    def first(self, *args, **kwargs):
        self._fill()
        return method(self, *args, **kwargs)
    first.__name__ = name
    return first


for _name in ("__contains__", "__delitem__", "__eq__", "__getitem__", "__ior__", "__iter__", "__len__", "__ne__", "__or__", "__repr__",
              "__reduce__", "__reversed__", "__ror__", "__setitem__", "clear", "copy", "get", "items", "keys", "pop", "popitem", "setdefault",
              "update", "values"):
    setattr(PrefixData, _name, _filled(_name))


def _find_lang(names, lang, script, region):
    full = "_".join(str(part) for part in (lang, script, region) if part is not None)
    tries = ["zh_Hant"] if full in _ZH_HANT else []
    tries.append(full)
    if script is not None:
        tries.append("%s_%s" % (lang, script))
    if region is not None:
        tries.append("%s_%s" % (lang, region))
    tries.append(lang)
    if lang not in ("zh", "ja", "ko"):
        tries.append("en")
    for name in tries:
        if name in names:
            return names[name]
    return None


def _digits_of(numobj):
    s = format_number(numobj, PhoneNumberFormat.E164)
    if not s.startswith("+"):
        raise Exception("Expect E164 number to start with +")
    return s[1:]


def _prefix_description_for_number(data, longest_prefix, numobj, lang, script=None, region=None):
    s = _digits_of(numobj)
    if type(data) is PrefixData and not data.changed:
        f = data._file
        b, a, c, e = _core.encode(s), _core.encode(str(lang)), _core.encode(script or ""), _core.encode(region or "")
        r = _core.prefix(f.p, f.n, b, len(b), a, len(a), c, len(c), e, len(e), (script is not None) | (region is not None) << 1, longest_prefix)
        if r <= 0:
            raise _core.error(r)
        return "" if r == 1 else data.text(r)
    # Data of your own is a plain dict.
    for n in range(longest_prefix, 0, -1):
        if s[:n] in data:
            name = _find_lang(data[s[:n]], lang, script, region)
            if name is not None:
                return name
    return ""
