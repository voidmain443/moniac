"""Unit algebra and dimensional-consistency checks.

Units are written as plain text: ``people/year``, ``명/년``, ``USD/(person*year)``,
``1/year``, ``dmnl``. Unknown words become their own base unit, as in Vensim.
Common English and Korean spellings are merged (``year = years = yr = 년``,
``person = people = 명``, ``won = KRW = 원``).

:func:`check_model` infers the unit of every equation and reports where the
declared and inferred units disagree, and where a flow does not have the
unit "stock unit per time unit".
"""

from __future__ import annotations

import ast
import re
from collections.abc import Mapping
from dataclasses import dataclass
from fractions import Fraction

from ..i18n import msg
from . import functions as F
from .expr import call_name, literal_number, parse_expr, reserved_kind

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
_TOKEN_RE = re.compile(r"\s*(?:(\*\*|\^)|([*/·×()])|(\d+(?:\.\d+)?)|([^\s*/^()·×]+))")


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
            return name if e == 1 else f"{name}^{e}"

        num = [fmt(k, v) for k, v in self.dims if v > 0]
        den = [fmt(k, v) for k, v in self.dims if v < 0]
        out = "*".join(num) if num else "1"
        for d in den:
            out += "/" + d
        return out


DIMLESS = Unit()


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
        unit, rest = _parse_product(tokens, 0)
        if rest != len(tokens):
            raise ValueError
        return unit
    except (ValueError, IndexError, ZeroDivisionError):
        return Unit.of({s: 1})


def _parse_product(tokens, i):
    unit, i = _parse_power(tokens, i)
    while i < len(tokens) and tokens[i][0] not in (")",):
        op = tokens[i][0]
        if op in ("*", "·", "×"):
            rhs, i = _parse_power(tokens, i + 1)
            unit = unit * rhs
        elif op == "/":
            rhs, i = _parse_power(tokens, i + 1)
            unit = unit / rhs
        else:  # implicit multiplication: "person year"
            rhs, i = _parse_power(tokens, i)
            unit = unit * rhs
    return unit, i


def _parse_power(tokens, i):
    base, i = _parse_atom(tokens, i)
    if i < len(tokens) and tokens[i][0] == "^":
        sign = 1
        if tokens[i + 1][0] == "word" and tokens[i + 1][1] == "-":
            sign, i = -1, i + 1
        kind, value = tokens[i + 1]
        if kind != "num":
            raise ValueError
        base = base ** (sign * Fraction(value).limit_denominator(1000))
        i += 2
    return base, i


def _parse_atom(tokens, i):
    kind, value = tokens[i]
    if kind == "(":
        unit, i = _parse_product(tokens, i + 1)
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
    def __init__(self, model):
        self.model = model
        self.units = {n: parse_unit(e.unit) for n, e in model.elements.items()}
        self.time = parse_unit(model.time_unit) if model.time_unit else None
        self.issues: list[Issue] = []
        self._seen: set[tuple[str, str]] = set()

    def issue(self, code: str, name: str, message: str, level: str = "warning") -> None:
        key = (code, message)
        if key not in self._seen:
            self._seen.add(key)
            self.issues.append(Issue(level, code, name, message))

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
            self.issue("unit_add", owner, msg("unit_add", name=owner, a=a, b=b))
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
            self.issue(
                "unit_expect",
                owner,
                msg("unit_expect", name=owner, func=func, expected=self.time, got=u),
            )

    def expect_dimless(self, u, owner, func):
        if u is None or u is WILD or u == DIMLESS:
            return
        self.issue(
            "unit_dimensionless", owner, msg("unit_dimensionless", name=owner, func=func, unit=u)
        )

    # inference -------------------------------------------------------------
    def infer(self, node, owner):
        if isinstance(node, ast.Constant):
            return WILD
        if isinstance(node, ast.Name):
            rk = reserved_kind(node.id)
            if rk == "pi":
                return DIMLESS
            if rk:
                return self.time
            return self.units.get(node.id)
        if isinstance(node, ast.UnaryOp):
            if isinstance(node.op, ast.Not):
                return DIMLESS
            return self.infer(node.operand, owner)
        if isinstance(node, ast.BinOp):
            a, b = self.infer(node.left, owner), self.infer(node.right, owner)
            if isinstance(node.op, (ast.Add, ast.Sub, ast.Mod)):
                return self.same(a, b, owner)
            if isinstance(node.op, ast.Mult):
                return self.mul(a, b)
            if isinstance(node.op, (ast.Div, ast.FloorDiv)):
                return self.div(a, b)
            if isinstance(node.op, ast.Pow):
                return self.power(a, node.right)
        if isinstance(node, ast.BoolOp):
            for v in node.values:
                self.infer(v, owner)
            return DIMLESS
        if isinstance(node, ast.Compare):
            left = self.infer(node.left, owner)
            for c in node.comparators:
                left = self.same(left, self.infer(c, owner), owner)
            return DIMLESS
        if isinstance(node, ast.IfExp):
            self.infer(node.test, owner)
            return self.same(self.infer(node.body, owner), self.infer(node.orelse, owner), owner)
        if isinstance(node, ast.Call):
            return self.call(node, owner)
        return None

    def power(self, base, exponent_node):
        e = literal_number(exponent_node)
        if base is WILD:
            return WILD
        if base is None:
            return None
        if e is None:
            return DIMLESS if base == DIMLESS else None
        return base**e

    def call(self, node: ast.Call, owner):
        fname = call_name(node)
        if fname in self.model.elements and self.model.elements[fname].kind == "lookup":
            for a in node.args:
                self.infer(a, owner)
            return self.units.get(fname)
        up = F.canonical(fname)
        args = [
            self.infer(a, owner) if not isinstance(a, (ast.Tuple, ast.List)) else WILD
            for a in node.args
        ]
        if up is None:
            return None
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
            return self.power(args[0], ast.Constant(0.5))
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
            self.issue(
                "unit_mismatch",
                name,
                msg("unit_mismatch", name=name, declared=declared, inferred=inferred),
            )


def check_model(model) -> list[Issue]:
    """Infer units for every equation and report inconsistencies."""
    comp = model.compiled
    inf = _Inferrer(model)
    missing = []
    for name, e in model.elements.items():
        declared = inf.units.get(name)
        if e.kind in ("stock", "flow", "aux", "const") and declared is None:
            missing.append(name)
        if e.kind in ("aux", "flow"):
            inf.compare_declared(name, declared, inf.infer(comp.user_trees[name], name))
        elif e.kind == "const" and e.value is None:
            inf.compare_declared(name, declared, inf.infer(parse_expr(e.equation, name), name))
        elif e.kind == "stock":
            inf.compare_declared(
                name, declared, inf.infer(parse_expr(e.equation or "0", name), name)
            )
            if e.net is not None and inf.time is not None and declared is not None:
                inf.compare_declared(
                    name, declared / inf.time, inf.infer(comp.user_trees[name], name)
                )
    if inf.time is not None:
        for stock in model.stocks:
            su = inf.units.get(stock)
            if su is None:
                continue
            expected = su / inf.time
            for f in comp.inflows.get(stock, []) + comp.outflows.get(stock, []):
                fu = inf.units.get(f)
                if fu is not None and fu != expected:
                    inf.issue(
                        "unit_flow",
                        f,
                        msg("unit_flow", flow=f, flow_unit=fu, stock=stock, expected=expected),
                    )
    connected = {f for fl in comp.inflows.values() for f in fl} | {
        f for fl in comp.outflows.values() for f in fl
    }
    for f in model.flows:
        if f not in connected:
            inf.issue("flow_unconnected", f, msg("flow_unconnected", name=f), level="info")
    for name in missing:
        inf.issue("unit_missing", name, msg("unit_missing", name=name), level="info")
    order = {"error": 0, "warning": 1, "info": 2}
    return sorted(inf.issues, key=lambda i: order[i.level])
