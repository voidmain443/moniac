"""Unit algebra and dimensional-consistency checks.

Units are written as plain text: ``people/year``, ``명/년``, ``USD/(person*year)``,
``1/year``, ``dmnl``. Unknown words become their own base unit, as in Vensim.
Common English and Korean spellings are merged (``year = years = yr = 년``,
``person = people = 명``, ``won = KRW = 원``).

:func:`infer_units`, the unit pass of the compiler, infers the unit of every equation of
a model's IR and reports where the declared and inferred units disagree, and where a
flow does not have the unit "stock unit per time unit"; :func:`check_model` runs it for
``m.check()``.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from fractions import Fraction

from .. import ir
from ..errors import shown_text
from ..i18n import msg
from . import functions as F
from .dims import shown_count
from .expr import reserved_kind

_DIMLESS_WORDS = {
    "1",
    "dmnl",
    "dimensionless",
    "unitless",
    "무차원",
    "%",
    "percent",
    "fraction",
    "ratio",
    "비율",
}
_ALIASES = {
    "year": "year",
    "yr": "year",
    "y": "year",
    "annum": "year",
    "년": "year",
    "연": "year",
    "quarter": "quarter",
    "qtr": "quarter",
    "분기": "quarter",
    "month": "month",
    "mo": "month",
    "mon": "month",
    "개월": "month",
    "월": "month",
    "달": "month",
    "week": "week",
    "wk": "week",
    "주": "week",
    "day": "day",
    "일": "day",
    "hour": "hour",
    "hr": "hour",
    "h": "hour",
    "시간": "hour",
    "minute": "minute",
    "min": "minute",
    "분": "minute",
    "second": "second",
    "sec": "second",
    "초": "second",
    "period": "period",
    "기": "period",
    "person": "person",
    "people": "person",
    "capita": "person",
    "명": "person",
    "인": "person",
    "$": "USD",
    "usd": "USD",
    "dollar": "USD",
    "달러": "USD",
    "won": "KRW",
    "krw": "KRW",
    "원": "KRW",
}
_TOKEN_RE = re.compile(r"\s*(?:(\*\*|\^)|([*/·×()])|([0-9]+(?:\.[0-9]+)?)|([^\s*/^()·×]+))")
# the power after ^ or **, which may have a sign: year^-1 (UNIT-1)
_EXPONENT_RE = re.compile(r"\s*+([+-]?)\s*+([0-9]+(?:\.[0-9]+)?)")
#: The most brackets inside each other in the text of a unit (UNIT-3).
MAX_NESTED = 100


@dataclass(frozen=True)
class Unit:
    """A product of base units with rational exponents."""

    dims: tuple[tuple[str, Fraction], ...] = ()

    @staticmethod
    def of(mapping: Mapping[str, Fraction | int]) -> Unit:
        return Unit(tuple(sorted((k, Fraction(v)) for k, v in mapping.items() if v != 0)))

    def as_dict(self) -> dict[str, Fraction]:
        return dict(self.dims)

    def __mul__(self, other: Unit) -> Unit:
        d = self.as_dict()
        for k, v in other.dims:
            d[k] = d.get(k, 0) + v
        return Unit.of(d)

    def __truediv__(self, other: Unit) -> Unit:
        return self * other**-1

    def __pow__(self, power) -> Unit:
        p = Fraction(power).limit_denominator(1000)
        return Unit.of({k: v * p for k, v in self.dims})

    @property
    def dimensionless(self) -> bool:
        return not self.dims

    def __str__(self) -> str:
        if not self.dims:
            return "1"

        def fmt(name, e):
            e = abs(e)
            return name if e == 1 else f"{name}^{_power_text(e)}"

        num = [fmt(k, v) for k, v in self.dims if v > 0]
        den = [fmt(k, v) for k, v in self.dims if v < 0]
        out = "*".join(num) if num else "1"
        for d in den:
            out += "/" + d
        return out


DIMLESS = Unit()


def _power_text(power: Fraction) -> str:
    """A positive power as text. Python writes no whole number of thousands of digits, so
    one too large for a double is shown as a power of ten."""
    parts = (power.numerator, power.denominator)
    if max(parts).bit_length() <= 1024:
        return str(power)
    return "/".join(shown_count(p) for p in parts if p != 1)


def _too_large(unit: Unit) -> bool:
    """Whether a power of ``unit`` is no finite number (UNIT-3)."""
    return any(abs(p.numerator) >= p.denominator << 1024 for _, p in unit.dims)


def _normalize_word(word: str) -> str | None:
    low = word.lower()
    if low in _DIMLESS_WORDS:
        return None
    if low in _ALIASES:
        return _ALIASES[low]
    if (
        low.isascii()
        and low.isalpha()
        and len(low) > 3
        and low.endswith("s")
        and not low.endswith("ss")
    ):
        singular = low[:-1]
        if singular in _ALIASES:
            return _ALIASES[singular]
        return singular
    return word if not word.isascii() else low


def parse_unit(text: str | None) -> Unit | None:
    """Parse a unit string; ``None`` for an empty/undeclared unit."""
    if text is None:
        return None
    s = str(text).strip()
    if not s:
        return None
    tokens = []
    pos = 0
    while pos < len(s):
        if tokens and tokens[-1][0] == "^" and (e := _EXPONENT_RE.match(s, pos)):
            tokens.append(("num", float(e.group(1) + e.group(2))))
            pos = e.end()
            continue
        m = _TOKEN_RE.match(s, pos)
        if not m or m.end() == pos:
            return Unit.of({s: 1})
        pos = m.end()
        pow_, op, num, word = m.groups()
        if pow_:
            tokens.append(("^", None))
        elif op:
            tokens.append((op, None))
        elif num:
            tokens.append(("num", float(num)))
        elif word:
            tokens.append(("word", word))
    try:
        unit, rest = _parse_product(tokens, 0, 0)
        if rest != len(tokens) or _too_large(unit):
            raise ValueError
        return unit
    except (ValueError, IndexError, OverflowError):  # OverflowError: a power beyond a double
        return Unit.of({s: 1})


def _parse_product(tokens, i, depth):
    # the powers of all factors, added up in one table: a product of the units one by one
    # would copy and sort the powers that are there again for every factor
    unit, i = _parse_power(tokens, i, depth)
    powers = unit.as_dict()
    while i < len(tokens) and tokens[i][0] != ")":
        op = tokens[i][0]
        # without a sign between two factors they are multiplied: "person year"
        factor, i = _parse_power(tokens, i + (op in ("*", "·", "×", "/")), depth)
        for name, power in factor.dims:
            powers[name] = powers.get(name, 0) + (-power if op == "/" else power)
    return Unit.of(powers), i


def _parse_power(tokens, i, depth):
    base, i = _parse_atom(tokens, i, depth)
    if i < len(tokens) and tokens[i][0] == "^":
        kind, value = tokens[i + 1]
        if kind != "num":
            raise ValueError
        base = base ** Fraction(value).limit_denominator(1000)
        i += 2
    return base, i


def _parse_atom(tokens, i, depth):
    kind, value = tokens[i]
    if kind == "(":
        if depth == MAX_NESTED:
            raise ValueError
        unit, i = _parse_product(tokens, i + 1, depth + 1)
        if tokens[i][0] != ")":
            raise ValueError
        return unit, i + 1
    if kind == "num":
        return DIMLESS, i + 1
    if kind == "word":
        name = _normalize_word(value)
        return (DIMLESS if name is None else Unit.of({name: 1})), i + 1
    raise ValueError


def same_unit(a: str | None, b: str | None) -> bool:
    """Whether two unit texts mean the same unit (UNIT-4); a text without a unit is the
    same as none."""
    if a is not None and b is not None and str(a).strip() == str(b).strip():
        return bool(str(a).strip())  # one text is one unit: nothing to read
    ua, ub = parse_unit(a), parse_unit(b)
    return ua is not None and ub is not None and ua == ub


# --------------------------------------------------------------------------
# checking
# --------------------------------------------------------------------------


@dataclass
class Issue:
    level: str  # "error", "warning" or "info"
    code: str
    name: str
    message: str

    def __str__(self) -> str:
        return f"[{self.level}] {self.message}"


class _Wild:
    def __repr__(self) -> str:
        return "WILD"


WILD = _Wild()


class _Inferrer:
    def __init__(self, model: ir.Model):
        self.units = {e.name: parse_unit(e.unit) for e in model.elements}
        self.lookups = {e.name for e in model.elements if e.kind == "lookup"}
        time_unit = model.settings.time_unit
        self.time = parse_unit(time_unit) if time_unit else None
        self.issues: list[Issue] = []
        self._seen: set[tuple] = set()

    def issue(self, code: str, about: str, /, level: str = "warning", **words) -> None:
        """Note the problem ``code`` of the element ``about``, once for the same ``words``
        (names and units). The message shows each of them shortened: a model can give a
        variable or a unit any text."""
        key = (code, about, *words.values())
        if key not in self._seen:
            self._seen.add(key)
            message = msg(code, **{k: shown_text(v) for k, v in words.items()})
            self.issues.append(Issue(level, code, about, message))

    # combination helpers ---------------------------------------------------
    def same(self, a, b, owner):
        if a is WILD:
            return b
        if b is WILD:
            return a
        if a is None:
            return b
        if b is None:
            return a
        if a != b:
            self.issue("unit_add", owner, name=owner, a=a, b=b)
        return a

    @staticmethod
    def mul(a, b):
        if a is None or b is None:
            return None
        if a is WILD and b is WILD:
            return WILD
        return (DIMLESS if a is WILD else a) * (DIMLESS if b is WILD else b)

    @staticmethod
    def div(a, b):
        if a is None or b is None:
            return None
        if a is WILD and b is WILD:
            return WILD
        return (DIMLESS if a is WILD else a) / (DIMLESS if b is WILD else b)

    def expect_time(self, u, owner, func):
        if self.time is None or u is None or u is WILD:
            return
        if u != self.time:
            self.issue("unit_expect", owner, name=owner, func=func, expected=self.time, got=u)

    def expect_dimless(self, u, owner, func):
        if u is None or u is WILD or u == DIMLESS:
            return
        self.issue("unit_dimensionless", owner, name=owner, func=func, unit=u)

    # inference -------------------------------------------------------------
    def infer(self, node: ir.Expr, owner: str):
        if isinstance(node, (ir.Number, ir.Points)):
            return WILD
        if isinstance(node, ir.Name):
            rk = reserved_kind(node.id)
            if rk == "pi":
                return DIMLESS
            if rk == "inf":  # infinity is a number: it takes the unit its place needs
                return WILD
            if rk:
                return self.time
            return self.units.get(node.id)
        if isinstance(node, ir.Subscript):  # an element has the unit of its variable
            return self.units.get(node.value.id)
        if isinstance(node, ir.Unary):
            if node.op == "not":
                return DIMLESS
            return self.infer(node.operand, owner)
        if isinstance(node, ir.Binary):
            a, b = self.infer(node.left, owner), self.infer(node.right, owner)
            if node.op in ("and", "or"):
                return DIMLESS
            if node.op in ("+", "-", "%"):
                return self.same(a, b, owner)
            if node.op == "*":
                return self.mul(a, b)
            if node.op in ("/", "//"):
                return self.div(a, b)
            if node.op == "**":
                return self.power(a, node.right)
        if isinstance(node, ir.Compare):
            left = self.infer(node.operands[0], owner)
            for c in node.operands[1:]:
                left = self.same(left, self.infer(c, owner), owner)
            return DIMLESS
        if isinstance(node, ir.Conditional):
            self.infer(node.test, owner)
            return self.same(self.infer(node.then, owner), self.infer(node.orelse, owner), owner)
        if isinstance(node, ir.Call):
            return self.call(node, owner)
        return None

    def power(self, base, exponent_node: ir.Expr):
        e = ir.literal_number(exponent_node)
        if base is WILD:
            return WILD
        if base is None:
            return None
        if base == DIMLESS:
            return DIMLESS
        try:
            unit = None if e is None else base**e
        except (OverflowError, ValueError):  # an infinity or NaN: the unit is not known
            return None
        return None if unit is None or _too_large(unit) else unit

    def call(self, node: ir.Call, owner: str):
        fname = node.func
        if fname in self.lookups:
            for a in node.args:
                self.infer(a, owner)
            return self.units.get(fname)
        up = F.canonical(fname)
        if up == "ELMCOUNT":  # its argument is a dimension, and the count is a number
            return DIMLESS
        if up is not None and F.BUILTINS[up].kind == "table":
            # the first argument names the lookup: FORWARD and BACKWARD give its values
            for a in node.args[1:]:
                self.infer(a, owner)
            first = node.args[0]
            if up in ("LOOKUP_FORWARD", "LOOKUP_BACKWARD") and isinstance(first, ir.Name):
                return self.units.get(first.id)
            return None
        args = [self.infer(a, owner) for a in node.args]
        if up is None:
            return None
        if up == "GET_DATA_AT_TIME":
            self.expect_time(args[1], owner, up)
            return args[0]
        if up in ("VECTOR_SORT_ORDER", "VECTOR_RANK"):
            return DIMLESS
        if up == "VECTOR_SELECT":
            return self.same(args[1], args[2], owner)
        if up == "ALLOCATE_BY_PRIORITY":
            return self.same(args[0], args[-1], owner)
        if up in ("ACTIVE_INITIAL", "QUEUE_FIFO"):
            return self.same(args[0], args[1], owner)
        if up == "DELAY_CONVEYOR":
            self.expect_time(args[1], owner, up)
            return self.same(args[0], args[2], owner)
        if up.startswith("RANDOM_") and up not in ("RANDOM_UNIFORM", "RANDOM_NORMAL"):
            return self.same(args[0], args[1], owner)  # the unit of the bounds
        if up in ("SUM", "VMIN", "VMAX"):
            return args[0]
        if up == "PROD":  # a unit to the power of the number of elements: only 1 is known
            return DIMLESS if args[0] == DIMLESS else None
        if up == "IF_THEN_ELSE":
            return self.same(args[1], args[2], owner)
        if up in ("MIN", "MAX"):
            out = args[0]
            for a in args[1:]:
                out = self.same(out, a, owner)
            return out
        if up in ("ABS", "INTEGER", "ROUND"):
            return args[0]
        if up in ("QUANTUM", "MODULO"):
            return self.same(args[0], args[1], owner)
        if up in ("SIGN", "AND", "OR", "NOT", "PULSE", "PULSE_TRAIN"):
            return DIMLESS
        if up in (
            "EXP",
            "LN",
            "LOG",
            "LOG10",
            "SIN",
            "COS",
            "TAN",
            "ARCSIN",
            "ARCCOS",
            "ARCTAN",
            "TANH",
        ):
            self.expect_dimless(args[0], owner, up)
            return DIMLESS
        if up == "SQRT":
            return self.power(args[0], ir.Number(0.5))
        if up == "POWER":
            return self.power(args[0], node.args[1])
        if up == "XIDZ":
            return self.same(self.div(args[0], args[1]), args[2], owner)
        if up == "ZIDZ":
            return self.div(args[0], args[1])
        if up == "STEP":
            self.expect_time(args[1], owner, up)
            return args[0]
        if up == "RAMP":
            return self.mul(args[0], self.time if self.time is not None else None)
        if up == "RANDOM_UNIFORM":
            return self.same(args[0], args[1], owner)
        if up == "RANDOM_NORMAL":
            out = args[0]
            for a in args[1:4]:
                out = self.same(out, a, owner)
            return out
        if up in (
            "SMOOTH",
            "SMOOTHI",
            "SMOOTH3",
            "SMOOTH3I",
            "SMOOTHN",
            "DELAY1",
            "DELAY1I",
            "DELAY3",
            "DELAY3I",
            "DELAYN",
        ):
            self.expect_time(args[1], owner, up)
            out = args[0]
            if len(args) > 2:
                out = self.same(out, args[2], owner)
            return out
        if up == "DELAY_FIXED":
            self.expect_time(args[1], owner, up)
            return self.same(args[0], args[2], owner)
        if up == "TREND":
            self.expect_time(args[1], owner, up)
            return self.div(DIMLESS, self.time) if self.time is not None else None
        if up == "FORECAST":
            self.expect_time(args[1], owner, up)
            return args[0]
        if up == "INITIAL":
            return args[0]
        if up == "NPV":
            return self.same(self.mul(args[0], self.time) if self.time else None, args[2], owner)
        if up == "PINK_NOISE":
            return self.same(args[0], args[1], owner)
        if up == "SAMPLE_IF_TRUE":
            return self.same(args[1], args[2], owner)
        return None

    def compare_declared(self, name: str, declared, inferred) -> None:
        if declared is None or inferred is None or inferred is WILD:
            return
        if declared != inferred:
            self.issue("unit_mismatch", name, name=name, declared=declared, inferred=inferred)


@dataclass
class UnitReport:
    """What unit inference found.

    Attributes
    ----------
    issues:
        Problems, errors first, then warnings, then notes.
    inferred:
        The unit each equation gives, by element name; None when the equation gives no
        definite unit (a plain number, or an input without a unit).
    """

    issues: list[Issue] = field(default_factory=list)
    inferred: dict[str, Unit | None] = field(default_factory=dict)


def _definite(u) -> Unit | None:
    return u if isinstance(u, Unit) else None


def infer_units(
    model: ir.Model,
    inflows: Mapping[str, list[str]] | None = None,
    outflows: Mapping[str, list[str]] | None = None,
) -> UnitReport:
    """Pass 2 of the compiler: infer the unit of every equation of an IR and check it.

    ``inflows`` and ``outflows`` give the flows of every stock (as
    :func:`moniac.core.passes.wiring` finds them); flows must have the stock's unit per
    unit of time.
    """
    inflows = inflows or {}
    outflows = outflows or {}
    inf = _Inferrer(model)
    report = UnitReport()
    missing = []
    for e in model.elements:
        name = e.name
        declared = inf.units.get(name)
        if e.kind in ("stock", "flow", "aux", "const") and declared is None:
            missing.append(name)
        if e.cases and e.kind in ("aux", "flow", "const", "stock"):
            for case in e.cases:  # every part has the unit of the variable
                got = inf.infer(case.equation, name)
                if _definite(got) is not None or name not in report.inferred:
                    report.inferred[name] = _definite(got)
                inf.compare_declared(name, declared, got)
        elif e.kind in ("aux", "flow") and e.equation is not None:
            got = inf.infer(e.equation, name)
            report.inferred[name] = _definite(got)
            inf.compare_declared(name, declared, got)
        elif e.kind == "const" and e.value is None and e.equation is not None:
            got = inf.infer(e.equation, name)
            report.inferred[name] = _definite(got)
            inf.compare_declared(name, declared, got)
        elif e.kind == "stock":
            got = inf.infer(e.equation if e.equation is not None else ir.Number(0), name)
            report.inferred[name] = _definite(got)
            inf.compare_declared(name, declared, got)
        if e.kind == "stock":
            if e.rate is not None and inf.time is not None and declared is not None:
                inf.compare_declared(name, declared / inf.time, inf.infer(e.rate, name))
    if inf.time is not None:
        for stock in model.names("stock"):
            su = inf.units.get(stock)
            if su is None:
                continue
            expected = su / inf.time
            for f in list(inflows.get(stock, [])) + list(outflows.get(stock, [])):
                fu = inf.units.get(f)
                if fu is not None and fu != expected:
                    inf.issue("unit_flow", f, flow=f, flow_unit=fu, stock=stock, expected=expected)
    connected = {f for fl in inflows.values() for f in fl} | {
        f for fl in outflows.values() for f in fl
    }
    for f in model.names("flow"):
        if f not in connected:
            inf.issue("flow_unconnected", f, level="info", name=f)
    for name in missing:
        inf.issue("unit_missing", name, level="info", name=name)
    order = {"error": 0, "warning": 1, "info": 2}
    report.issues = sorted(inf.issues, key=lambda i: order[i.level])
    return report


def check_model(model) -> list[Issue]:
    """Infer units for every equation of a :class:`~moniac.Model` and report inconsistencies."""
    comp = model.compiled
    return infer_units(comp.ir, comp.inflows, comp.outflows).issues
