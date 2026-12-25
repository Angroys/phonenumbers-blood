"""Small helpers shared by the modules, with the names the original gives them."""
from . import _core

unicod = u = str
to_long = int
print3 = print

U_EMPTY_STRING = ""
U_SPACE, U_DASH, U_TILDE, U_PLUS, U_STAR, U_ZERO = " ", "-", "~", "+", "*", "0"
U_SLASH, U_SEMICOLON, U_X_LOWER, U_X_UPPER, U_PERCENT = "/", ";", "x", "X", "%"


def prnt(*args, **kwargs):
    """Print, with the sep, end and file of Python's own print."""
    print(*args, sep=kwargs.get("sep", " "), end=kwargs.get("end", "\n"), file=kwargs.get("file"))


def rpr(s):
    """A representation of a string that is plain ASCII.

    >>> rpr("a'b")
    "'a\\\\'b'"
    >>> rpr("\\u00e9")
    "u('\\\\u00e9')"
    """
    if s is None:
        return "None"
    out, plain = [], True
    for c in s:
        n = ord(c)
        if 32 <= n < 127:
            out.append("\\" + c if c in "'\\" else c)
        else:
            plain = False
            out.append("\\u%04x" % n if n <= 0xFFFF else "\\U%08x" % n)
    quoted = "'%s'" % "".join(out)
    return quoted if plain else "u(%s)" % quoted


def force_unicode(s):
    """str(s), but None stays None."""
    return None if s is None else str(s)


class UnicodeMixin(object):
    """Gives a class __str__ from its __unicode__."""
    def __str__(self):
        return self.__unicode__()


class ImmutableMixin(object):
    """Refuses changes to attributes unless _mutable is set."""
    _mutable = False
    _live = False  # whether the metadata in use was made from this object

    def __setattr__(self, name, value):
        if name != "_mutable":
            if not self._mutable:
                raise TypeError("Can't modify immutable instance")
            if self._live:
                _core.state.dirty = _core.state.edited = True
        object.__setattr__(self, name, value)

    def __delattr__(self, name):
        if not self._mutable:
            raise TypeError("Can't modify immutable instance")
        if self._live:
            _core.state.dirty = _core.state.edited = True
        object.__delattr__(self, name)


def mutating_method(func):
    """Lets a method of an immutable class change the object."""
    def wrapper(self, *args, **kwargs):
        before = self._mutable
        self._mutable = True
        try:
            return func(self, *args, **kwargs)
        finally:
            self._mutable = before
    return wrapper
