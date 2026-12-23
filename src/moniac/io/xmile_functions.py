"""The built-in functions of XMILE and of moniac, mapped onto each other.

:func:`read_call` turns a call in an XMILE equation into a call of moniac's functions,
and :func:`write_call` writes a call of a moniac function as XMILE text. The standard
functions of XMILE 1.0 (section 3.5) that moniac has are mapped by name and argument
order:

=============================  ======================================================
XMILE                          moniac
=============================  ======================================================
``INT(x)``                     ``x // 1``: XMILE rounds down, ``INTEGER`` toward zero
``a MOD b``                    ``MODULO(a, b)``
``RANDOM(lo, hi, seed)``       ``RANDOM_UNIFORM(lo, hi, seed)``
``NORMAL(mean, sd, seed)``     ``RANDOM_NORMAL(-INF, INF, mean, sd, seed)``
``EXPRND(mean, seed)``         ``RANDOM_EXPONENTIAL(-INF, INF, 0, mean, seed)``
``POISSON(mean, seed)``        ``RANDOM_POISSON(-INF, INF, mean, 0, 1, seed)``
``DELAY(x, t, init)``          ``DELAY_FIXED(x, t, init)``; ``init`` is ``INITIAL(x)`` if left out
``DELAY1``, ``DELAY3``         ``DELAY1``/``DELAY1I``, ``DELAY3``/``DELAY3I``
``DELAYN(x, t, n, init)``      ``DELAYN(x, t, init, n)``
``SMTH1``, ``SMTH3``           ``SMOOTH``/``SMOOTHI``, ``SMOOTH3``/``SMOOTH3I``
``SMTHN(x, t, n, init)``       ``SMOOTHN(x, t, init, n)``
``FORCST(x, t, h)``            ``FORECAST(x, t, h)``
``INIT(x)``                    ``INITIAL(x)``
``PULSE(volume, t0, every)``   ``volume / dt * PULSE_TRAIN(t0, dt, every, INF)``
=============================  ======================================================

A function of moniac that XMILE lacks is written in moniac's own namespace
(``moniac.TANH(x)``), which the header of the file declares; another tool reports it as
an unknown function. ``PULSE(t0, w)`` of moniac, which has no XMILE function of the same
meaning, is written as the comparison that defines it, so other tools read it.
"""

from __future__ import annotations

import re
from collections.abc import Callable

from .. import ir
from ..core import functions as F
from ..errors import ModelError
from ..i18n import msg
from .xmile_expr import XmileSyntaxError

#: The namespace of XMILE 1.0.
NAMESPACE = "http://docs.oasis-open.org/xmile/ns/XMILE/v1.0"
#: The XML namespace of what moniac adds to a document: the attributes
#: ``moniac:saveper`` (the save interval) and ``moniac:kind`` (a computed constant).
MONIAC_NAMESPACE = "https://voidmain443.github.io/moniac/xmile"


class UnknownFunction(XmileSyntaxError):
    """A call of a function that moniac does not have; ``name`` is the function."""

    def __init__(self, name: str):
        super().__init__(name)
        self.name = name


class BadArguments(XmileSyntaxError):
    """A call with a number or kind of arguments that moniac cannot map."""

    def __init__(self, name: str, detail: str):
        super().__init__(f"{name}: {detail}")
        self.name = name


Args = tuple[ir.Expr, ...]
_DT = ir.Name("dt")
_INF = ir.Name("INF")


def _call(name: str, *args: ir.Expr) -> ir.Expr:
    return ir.Call(name, tuple(args))


def _same(name: str) -> Callable[[Args], ir.Expr]:
    return lambda a: ir.Call(name, a)


def _initial(plain: str, with_initial: str) -> Callable[[Args], ir.Expr]:
    """``F(x, t)`` or ``F(x, t, init)``."""
    return lambda a: ir.Call(plain if len(a) == 2 else with_initial, a)


def _order(name: str) -> Callable[[Args], ir.Expr]:
    """``F(x, t, n[, init])`` of XMILE as ``F(x, t, init, n)`` of moniac."""
    return lambda a: _call(name, a[0], a[1], a[3] if len(a) == 4 else a[0], a[2])


def _pulse(a: Args) -> ir.Expr:
    volume, rest = a[0], a[1:]
    start = rest[0] if rest else ir.Name("initial_time")
    if len(rest) == 2:
        train = _call("PULSE_TRAIN", start, _DT, rest[1], _INF)
    else:
        train = _call("PULSE", start, _DT)
    return ir.Binary("*", ir.Binary("/", volume, _DT), train)


def _delay(a: Args) -> ir.Expr:
    # without an initial value the output starts at the input's value at the start;
    # DELAY_FIXED reads its third argument at every step, hence INITIAL
    return _call("DELAY_FIXED", a[0], a[1], a[2] if len(a) == 3 else _call("INITIAL", a[0]))


def _forecast(a: Args) -> ir.Expr:
    if len(a) == 4 and ir.literal_number(a[3]) != 0:
        raise BadArguments("FORCST", "an initial trend other than 0")
    return ir.Call("FORECAST", a[:3])


def _normal(a: Args) -> ir.Expr:
    return ir.Call("RANDOM_NORMAL", (ir.Unary("-", _INF), _INF, *a))


def _exprnd(a: Args) -> ir.Expr:
    return ir.Call("RANDOM_EXPONENTIAL", (ir.Unary("-", _INF), _INF, ir.Number(0), *a))


def _poisson(a: Args) -> ir.Expr:
    unbounded = (ir.Unary("-", _INF), _INF, a[0], ir.Number(0), ir.Number(1))
    return ir.Call("RANDOM_POISSON", (*unbounded, *a[1:]))


def _trend(a: Args) -> ir.Expr:
    return _call("TREND", a[0], a[1], a[2] if len(a) == 3 else ir.Number(0))


def _safediv(a: Args) -> ir.Expr:
    return ir.Call("ZIDZ" if len(a) == 2 else "XIDZ", a)


# XMILE name -> (fewest arguments, most arguments or None, the moniac expression)
_READ: dict[str, tuple[int, int | None, Callable[[Args], ir.Expr]]] = {
    **{
        name: (1, 1, _same(name))
        for name in ("ABS", "ARCCOS", "ARCSIN", "ARCTAN", "COS", "EXP", "LN", "LOG10")
    },
    **{name: (1, 1, _same(name)) for name in ("SIN", "SQRT", "TAN", "TANH")},
    "INT": (1, 1, lambda a: ir.Binary("//", a[0], ir.Number(1))),
    "MAX": (2, None, _same("MAX")),
    "MIN": (2, None, _same("MIN")),
    "PI": (0, 0, lambda a: ir.Name("PI")),
    "MOD": (2, 2, _same("MODULO")),
    "SAFEDIV": (2, 3, _safediv),
    "IF_THEN_ELSE": (3, 3, _same("IF_THEN_ELSE")),
    "RANDOM": (2, 3, _same("RANDOM_UNIFORM")),
    "NORMAL": (2, 3, _normal),
    "EXPRND": (1, 2, _exprnd),
    "POISSON": (1, 2, _poisson),
    "DELAY": (2, 3, _delay),
    "DELAY1": (2, 3, _initial("DELAY1", "DELAY1I")),
    "DELAY3": (2, 3, _initial("DELAY3", "DELAY3I")),
    "DELAYN": (3, 4, _order("DELAYN")),
    "SMTH1": (2, 3, _initial("SMOOTH", "SMOOTHI")),
    "SMTH3": (2, 3, _initial("SMOOTH3", "SMOOTH3I")),
    "SMTHN": (3, 4, _order("SMOOTHN")),
    "TREND": (2, 3, _trend),
    "FORCST": (3, 4, _forecast),
    "INIT": (1, 1, _same("INITIAL")),
    "PULSE": (1, 3, _pulse),
    "RAMP": (2, 2, _same("RAMP")),
    "STEP": (2, 2, _same("STEP")),
}

#: Functions of XMILE 1.0 that moniac has no function for.
MISSING = ("LOGNORMAL", "PREVIOUS", "SELF")
#: The names that the reader takes for functions of XMILE, in upper case.
READ_NAMES = frozenset({*_READ, *MISSING})
#: What else the reader of equations takes for a function in front of a parenthesis.
OTHER_NAMES = ("SUM", "PROD", "MEAN", "SIZE", "VMIN", "VMAX", "LOOKUP")
#: The names of the functions of XMILE 1.0, in lower case. XMILE reserves them, so a
#: variable with such a name is written in double quotes.
STANDARD_NAMES = frozenset(
    name.lower() for name in (*_READ, *MISSING) if name not in ("SAFEDIV", "IF_THEN_ELSE", "TANH")
)


def read_call(name: str, args: Args) -> ir.Expr:
    """The moniac expression for a call of the XMILE function ``name``.

    ``name`` is the name as written; ``std.`` in front is dropped, and ``moniac.`` in
    front selects a built-in function of moniac. Raises :class:`UnknownFunction` for a
    function moniac lacks and :class:`BadArguments` for a wrong number of arguments.
    """
    upper = name.upper()
    if upper.startswith("MONIAC."):
        own = upper[len("MONIAC.") :]
        if own == "FLOORDIV" and len(args) == 2:
            return ir.Binary("//", args[0], args[1])
        if own not in F.PUBLIC_FUNCTIONS or own in F.SPECIAL:
            raise UnknownFunction(name)
        return ir.Call(own, args)
    if upper.startswith("STD."):
        upper = upper[len("STD.") :]
    if upper not in _READ:
        raise UnknownFunction(name)
    fewest, most, build = _READ[upper]
    if len(args) < fewest or (most is not None and len(args) > most):
        raise BadArguments(upper, f"{len(args)} arguments")
    return build(args)


# --------------------------------------------------------------------------
# writing
# --------------------------------------------------------------------------

_SAME = ("ABS", "EXP", "LN", "LOG10", "SQRT", "SIN", "COS", "TAN", "ARCSIN", "ARCCOS")
_WRITE_NAMES = {
    **{name: name for name in (*_SAME, "ARCTAN", "MIN", "MAX", "STEP")},
    "RANDOM_UNIFORM": "RANDOM",
    "SMOOTH": "SMTH1",
    "SMOOTHI": "SMTH1",
    "SMOOTH3": "SMTH3",
    "SMOOTH3I": "SMTH3",
    "DELAY1": "DELAY1",
    "DELAY1I": "DELAY1",
    "DELAY3": "DELAY3",
    "DELAY3I": "DELAY3",
    "DELAY_FIXED": "DELAY",
    "TREND": "TREND",
    "FORECAST": "FORCST",
    "INITIAL": "INIT",
}
_ORDERED = {"SMOOTHN": "SMTHN", "DELAYN": "DELAYN"}


def _is_infinity(expr: ir.Expr, sign: float) -> bool:
    negative = isinstance(expr, ir.Unary) and expr.op == "-"
    inner = expr.operand if isinstance(expr, ir.Unary) else expr
    if isinstance(inner, ir.Name) and inner.id == "INF":
        return (sign < 0) == negative
    return ir.literal_number(expr) == sign * float("inf")


def _draws(expr: ir.Expr) -> bool:
    """True if ``expr`` calls a function with a random stream or a memory of its own."""
    for call in ir.calls(expr):
        builtin = F.BUILTINS.get(call.func.upper())
        if builtin is not None and builtin.kind in ("random", "stateful"):
            return True
    return False


def _in_pairs(name: str, args: list[str]) -> str:
    """``MIN`` or ``MAX`` of the values ``args``: XMILE gives them two arguments, and other
    readers take no more, so several are the least of the least of two halves."""
    if len(args) <= 2:
        return f"{name}({', '.join(args)})"
    half = len(args) // 2
    both = (
        part[0] if len(part) == 1 else _in_pairs(name, part) for part in (args[:half], args[half:])
    )
    return f"{name}({', '.join(both)})"


def _group(text: str) -> str:
    """``text`` in brackets, unless it is one name or number."""
    return text if re.fullmatch(r"[\w.]+", text) else f"({text})"


def write_call(
    call: ir.Call,
    args: list[str],
    *,
    fixed_step: bool,
    dt: str = "DT",
    repeat: Callable[[int], None] = lambda count: None,
) -> str:
    """A call of a built-in function of moniac as XMILE text.

    ``args`` are the arguments, already written. ``fixed_step`` says that the model's
    integration method has a fixed step, where ``PULSE`` can be written out as the
    comparison of times that defines it; ``dt`` is the name of the time step in it.
    ``repeat`` is told the number of characters that a form writes a second time, before
    it writes them, and raises when the document may not hold them.
    """
    name = call.func.upper()
    if name == "GET_DATA_AT_TIME":  # a data variable becomes an auxiliary in XMILE
        raise ModelError(msg("xmile_get_data"))
    joined = ", ".join(args)
    g = [_group(a) for a in args]
    if name in ("MIN", "MAX"):
        return _in_pairs(name, args)
    if name in _WRITE_NAMES:
        return f"{_WRITE_NAMES[name]}({joined})"
    if name in _ORDERED:
        return f"{_ORDERED[name]}({args[0]}, {args[1]}, {args[3]}, {args[2]})"
    if name == "IF_THEN_ELSE" and len(args) == 3:
        return f"(IF {args[0]} THEN {args[1]} ELSE {args[2]})"
    if name in ("AND", "OR"):
        return "(" + f" {name} ".join(g) + ")"
    if name == "NOT" and len(args) == 1:
        return f"(NOT {g[0]})"
    if name == "INTEGER" and len(args) == 1 and not _draws(call.args[0]):
        repeat(2 * len(g[0]))
        return f"(IF {g[0]} < 0 THEN -INT(-{g[0]}) ELSE INT({args[0]}))"
    if name == "LOG" and len(args) == 2:
        return f"(LN({args[0]}) / LN({args[1]}))"
    if name == "MODULO" and len(args) == 2:
        return f"({g[0]} MOD {g[1]})"
    if name == "POWER" and len(args) == 2:
        return f"({g[0]} ^ {g[1]})"
    if name in ("XIDZ", "ZIDZ") and len(args) in (2, 3) and not _draws(call.args[1]):
        fallback = args[2] if name == "XIDZ" else "0"
        repeat(len(g[1]))
        return f"(IF {g[1]} = 0 THEN {fallback} ELSE {g[0]} / {g[1]})"
    if name == "RAMP" and len(args) == 2:
        return f"RAMP({joined})"
    if name == "PULSE" and len(args) == 2 and fixed_step and not _draws(call):
        at = f"TIME + {dt} / 2"
        repeat(len(g[0]))
        return f"(IF {at} > {g[0]} AND {at} < {g[0]} + MAX({args[1]}, {dt}) THEN 1 ELSE 0)"
    if name == "RANDOM_NORMAL" and len(args) in (4, 5):
        if _is_infinity(call.args[0], -1.0) and _is_infinity(call.args[1], 1.0):
            return f"NORMAL({', '.join(args[2:])})"
    unbounded = (
        len(args) > 2 and _is_infinity(call.args[0], -1.0) and _is_infinity(call.args[1], 1.0)
    )
    if name == "RANDOM_EXPONENTIAL" and unbounded and ir.literal_number(call.args[2]) == 0:
        return f"EXPRND({', '.join(args[3:])})"
    if name == "RANDOM_POISSON" and unbounded and len(args) > 4:
        if ir.literal_number(call.args[3]) == 0 and ir.literal_number(call.args[4]) == 1:
            return f"POISSON({', '.join([args[2], *args[5:]])})"
    return f"moniac.{name}({joined})"
