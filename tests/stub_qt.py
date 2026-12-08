"""Minimal fake PyQt6 so project modules can be imported / smoke-tested without Qt installed.
This verifies Python-level wiring only (names, imports, class bodies, our own logic) - NOT real Qt behaviour."""
import sys, types


class _Meta(type):
    def __getattr__(cls, n):
        if n.startswith("__"):
            raise AttributeError(n)
        return _Meta(n, (Stub,), {})
    def __or__(a, b): return a
    def __ror__(a, b): return a
    def __and__(a, b): return a
    def __rand__(a, b): return a
    def __invert__(a): return a


def _op(self, *a): return Stub()


class Stub(metaclass=_Meta):
    def __init__(self, *a, **k): pass
    def __getattr__(self, n):
        if n.startswith("__"):
            raise AttributeError(n)
        return Stub()
    __call__ = _op
    __add__ = __radd__ = __sub__ = __rsub__ = __mul__ = __rmul__ = __truediv__ = __rtruediv__ = _op
    __floordiv__ = __rfloordiv__ = __neg__ = __or__ = __ror__ = __and__ = __mod__ = _op
    def __lt__(s, o): return False
    def __gt__(s, o): return False
    def __le__(s, o): return True
    def __ge__(s, o): return True
    def __eq__(s, o): return s is o
    def __hash__(s): return id(s)
    def __bool__(s): return True
    def __int__(s): return 1
    def __float__(s): return 1.0
    def __index__(s): return 1
    def __iter__(s): return iter(())
    def __len__(s): return 0
    def __str__(s): return "stub"
    def __format__(s, spec): return "1"


class _Mod(types.ModuleType):
    def __getattr__(self, n):
        if n.startswith("__"):
            raise AttributeError(n)
        v = _Meta(n, (Stub,), {})
        setattr(self, n, v)
        return v


def install():
    for name in ("PyQt6", "PyQt6.QtCore", "PyQt6.QtGui", "PyQt6.QtWidgets", "PyQt6.QtNetwork", "PyQt6.QtSvg"):
        m = _Mod(name)
        sys.modules[name] = m
        if name != "PyQt6":
            setattr(sys.modules["PyQt6"], name.split(".")[1], m)
    sys.modules["PyQt6.QtCore"].QT_VERSION_STR = "6.x"
    sys.modules["PyQt6.QtCore"].PYQT_VERSION_STR = "6.x"
