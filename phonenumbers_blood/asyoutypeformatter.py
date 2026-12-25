"""Formatting a phone number while it is typed."""
from . import _core
from ._core import NULL, ROOM, buffer, decode, encode, error, give_back, output
from .phonenumberutil import _db

_PARTS = ("_current_output", "_accrued_input", "_accrued_input_without_formatting", "_formatting_template",
          "_prefix_before_national_number", "_extracted_national_prefix")


class AsYouTypeFormatter(object):
    """Formats a number one key at a time.

    >>> formatter = AsYouTypeFormatter("US")
    >>> [formatter.input_digit(d) for d in "6502532222"][-1]
    '(650) 253-2222'
    """

    def __init__(self, region_code):
        """region_code -- the region the number is typed in."""
        self._default_country = region_code.upper()
        self._metadata = _db()
        self._shown = None  # the text so far, once formatting is off for good
        self._waiting = []  # keys since then that the state does not have yet
        self._step(0)

    def _catch_up(self):
        waiting, self._waiting = self._waiting, []
        for key, op in waiting:
            self._step(op, encode(key))

    def _step(self, op, key=b""):
        if self._waiting:
            self._catch_up()
        d = self._metadata
        state = b"" if op == 0 else self._state
        data = output(_core.type_key, d.p, d.n, op, d.region(self._default_country) if op == 0 else NULL, state, len(state), key, len(key))
        n = int.from_bytes(data[:4], "little")
        self._state = data[4 + n:]
        return decode(data[4:4 + n])

    def clear(self):
        """Start again with a new number."""
        self._shown = None
        self._waiting = []
        self._step(0)

    def input_digit(self, next_char, remember_position=False):
        """Type a digit (or a leading plus sign); returns the number so far. Other characters switch formatting off.
        With remember_position, get_remembered_position tells where this key ends up."""
        if len(next_char) > 1 and next_char.isdigit():
            raise TypeError("digit() argument 1 must be a unicode character, not str")
        if self._shown is not None:
            # After a character that is no digit, the answer is what was typed: no need to call the core for that.
            self._shown += next_char
            self._waiting.append((next_char, 2 if remember_position else 1))
            return self._shown
        d, state, key, out = self._metadata, self._state, encode(next_char), buffer()
        r = _core.type_key(d.p, d.n, 2 if remember_position else 1, NULL, state, len(state), key, len(key), out, ROOM)
        if r <= 0:
            return self._step(2 if remember_position else 1, key)
        data = out[:r - 1]
        give_back(out)
        n = data[0] + 4 if data[1] == 0 else int.from_bytes(data[:4], "little") + 4
        self._state = data[n:]
        shown = data[4:n].decode("utf-8", "surrogatepass")
        if data[n + 4] & 2:
            self._shown = shown
        return shown

    def get_remembered_position(self):
        """Where the key typed with remember_position stands in the formatted number."""
        if self._waiting:
            self._catch_up()
        d = self._metadata
        r = _core.type_key(d.p, d.n, 4, NULL, self._state, len(self._state), b"", 0, None, 0)
        if r <= 0:
            raise error(r)
        return r - 1

    def _input_accrued_national_number(self):
        return self._step(3)

    def _parts(self):
        if self._waiting:
            self._catch_up()
        sizes = _core.struct.unpack_from("<7I", self._state, 28)
        parts, at = [], 60
        for n in sizes:
            parts.append(self._state[at:at + n])
            at += n
        return parts, self._state[at:]

    def __getattr__(self, name):
        # The state is kept as bytes for the core; its texts can be read by the names they have in the original.
        if name in _PARTS and "_state" in self.__dict__:
            return decode(self._parts()[0][_PARTS.index(name)]).replace("\x01", "\u2008")
        raise AttributeError("%r object has no attribute %r" % (type(self).__name__, name))

    def _set_national_number(self, value):
        parts, formats = self._parts()
        parts[6] = encode(value)
        sizes = _core.struct.pack("<7I", *map(len, parts))
        self._state = self._state[:28] + sizes + self._state[56:60] + b"".join(parts) + formats

    _national_number = property(lambda self: decode(self._parts()[0][6]), _set_national_number)
