"""A bridge to PySD: run a moniac model with PySD's engine.

``m.to_pysd()`` writes the model as XMILE (:mod:`moniac.io.xmile_write`) into a temporary
folder and lets PySD translate and load it, which gives an independent second run of the
same equations::

    theirs = m.to_pysd().run()        # a pandas DataFrame, columns named as in the model
    ours = m.run()

PySD is optional: ``pip install "moniac[interop]"``. Functions that the XMILE writer puts
into moniac's own namespace (``moniac.TANH`` and the like) are unknown to PySD, and so
are some functions of XMILE itself (:data:`PYSD_LACKS`). A model that uses one raises
:class:`~moniac.ModelError`, which names the functions, before PySD is called.

PySD's reader of XMILE has no ``DT``, ``STARTTIME``, ``STOPTIME`` and ``PI``. It calls the
settings of time ``time_step``, ``initial_time``, ``final_time`` and ``saveper``, so its
document has these names (:data:`PYSD_NAMES`), and pi as a number.

PySD translates the document into a Python module. A model is text that people share,
and its text must stay out of any program, so PySD gets the structure and the numbers
only: no description, label or title, and a unit only when it is made of the characters
that units have (:func:`xmile_for_pysd`).

The names of dimensions and of their elements are text of the model as well, and PySD
3.15 writes them into the module: the elements with ``repr`` or as JSON, but the name of a
dimension between two quotes as it is (``"_subscript_dict['%s']" % dim`` in
``builders/python/python_expressions_builder.py``, ``"'%(dim)s': _subscript_dict['%(dim)s']"``
in ``python_model_builder.py``, ``f"'{ndim}': _subscript_dict['{dim}']"`` in
``subscripts.py``). PySD therefore gets a model with dimensions only when every such name
is made of ASCII letters, digits and underscores and does not begin with a digit: a name
of that form is the same text inside quotes, and PySD's reader of equations takes it as
one name. For any other name :func:`to_pysd` raises :class:`~moniac.ModelError`, which
lists the names.

PySD reads the equation of an arrayed stock from the stock itself and not from its
``<element>`` children, so a stock with a value for each element is given to PySD with a
variable of its own for the initial values, named after the stock with ``_initial`` at
the end.
"""

from __future__ import annotations

import math
import re
import shutil
import tempfile
import weakref
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import Any

from .. import ir
from ..core.dims import REDUCERS, not_too_deep, shown_names, shown_text
from ..core.lowering import check_depth, from_ir
from ..core.model import Model
from ..errors import ModelError, MoniacError
from ..i18n import msg
from .arrays import rebuild
from .xmile_write import document

# Letters and digits of any script, blanks and the signs of units: no quote, no backslash
# and no line break
_UNIT = re.compile(r"[\w /*^.,%$()\[\]+\-°·:]*")


# What PySD may get as the name of a dimension or of an element
_SAFE_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
# PySD 3.15 reads an underscore in the name of a dimension in an equation as a blank, and
# then does not find the dimension, which it keeps under the name as it was written
# (KeyError 'age group' for age_group)
_SAFE_DIMENSION = re.compile(r"[A-Za-z][A-Za-z0-9]*")

#: The names of PySD 3.15 for what XMILE calls ``DT``, ``STARTTIME`` and ``STOPTIME``, for
#: the save interval, and pi as a number: PySD's reader of XMILE has none of XMILE's names.
PYSD_NAMES = {
    "dt": "time_step",
    "t0": "initial_time",
    "t1": "final_time",
    "saveper": "saveper",
    "pi": repr(math.pi),
}
#: Functions of moniac that are written as functions of XMILE 1.0 (``LOG10``, ``MOD``,
#: ``RANDOM``, ``NORMAL``, ``EXPRND``, ``POISSON``) which PySD 3.15 cannot run: it stops
#: with "Not implemented function", and with a ParseError of its own at ``MOD``.
#: ``tests/test_pysd_bridge.py`` checks each against PySD, and fails when PySD learns one.
PYSD_LACKS = (
    "LOG10",
    "MODULO",
    "RANDOM_UNIFORM",
    "RANDOM_NORMAL",
    "RANDOM_EXPONENTIAL",
    "RANDOM_POISSON",
)
#: The names that PySD 3.15 takes for a function in front of a parenthesis, in quotes or
#: not, and the words of its equations. A lookup with such a name gets another one in the
#: document. ``tests/test_pysd_bridge.py`` compares them with those of PySD.
PYSD_FUNCTIONS = frozenset(
    """abs active_initial allocate_available allocate_by_priority and arccos arcsin arctan
    arithmetic call cos cosh delay delay1 delay3 delay_fixed delay_n delayn elmcount else
    exp forcst get_time_value if if_then_else init initial inline_lookup int integer
    invert_matrix ln log log10 logic lookup max min mod modulo negative not npv or pi power
    prod pulse pulse_train quantum ramp random random_0_1 random_exponential random_normal
    random_uniform reference safediv sample_if_true sin sinh smooth smooth_n smth1 smth3
    smthn sqrt step stock subscripts_ref sum tan tanh then time trend vector_rank
    vector_reorder vector_select vector_sort_order vmax vmax_xmile vmin vmin_xmile xidz
    xpulse xpulse_train xramp zidz""".split()
)
#: What PySD calls the time and its settings: a variable of the same name takes the place
#: of the setting.
PYSD_TIMES = ("time", "time_step", "initial_time", "final_time", "saveper")
# Infinity in an equation of the document; PySD 3.15 has no name for it. Names of the
# model are never INF in capitals, which is reserved.
_INFINITY = re.compile(r"(?<![\w.\"])INF(?![\w\"])")


def _key(name: str) -> str:
    """The form in which two names are one name for PySD 3.15."""
    return re.sub(r"[\s_]+", "_", name).lower()


def _unit(unit: str | None) -> str | None:
    return unit if unit is not None and _UNIT.fullmatch(unit) else None


def _with_equations(e: ir.Element, fn: Callable[[ir.Expr], ir.Expr]) -> ir.Element:
    """``e`` with ``fn`` applied to each of its equations."""
    return replace(
        e,
        equation=None if e.equation is None else fn(e.equation),
        rate=None if e.rate is None else fn(e.rate),
        cases=tuple(ir.Case(c.subs, fn(c.equation)) for c in e.cases),
    )


#: The place of the initial value in the functions whose memory PySD 3.15 keeps in an array
#: of the type of that value: of an integer, the first step would lose the decimals.
_INITIAL = {"SMOOTHI": 2, "SMOOTH3I": 2, "SMOOTHN": 2, "DELAY1I": 2, "DELAY3I": 2, "DELAYN": 2}


def _numbers(expr: ir.Expr, own: set[str], test: bool = False) -> ir.Expr:
    """``expr`` with every comparison, ``and``, ``or`` and ``not`` that stands where a number
    does (``test`` is False) as ``1 if … else 0``, which is its value in moniac. In PySD it is
    a truth value of NumPy: two of them add up to 1, and a difference of two is an error."""

    def called(node: ir.Expr, *names: str) -> bool:
        return isinstance(node, ir.Call) and node.func in names and node.func not in own

    joins = (isinstance(expr, ir.Binary) and expr.op in ("and", "or")) or (
        isinstance(expr, ir.Unary) and expr.op == "not"
    )
    joins = joins or called(expr, "AND", "OR", "NOT")
    if isinstance(expr, ir.Conditional):
        return ir.Conditional(
            _numbers(expr.test, own, True), _numbers(expr.then, own), _numbers(expr.orelse, own)
        )
    if called(expr, "IF_THEN_ELSE") and isinstance(expr, ir.Call):
        args = tuple(_numbers(a, own, i == 0) for i, a in enumerate(expr.args))
        return ir.Call(expr.func, args, expr.site)
    out = rebuild(expr, lambda child: _numbers(child, own, joins))
    if called(out, *_INITIAL) and isinstance(out, ir.Call):
        n = _INITIAL[out.func]
        initial = ir.Binary("/", out.args[n], ir.Number(1))  # a quotient is no integer
        out = ir.Call(out.func, (*out.args[:n], initial, *out.args[n + 1 :]), out.site)
    if (joins or isinstance(expr, ir.Compare)) and not test:
        return ir.Conditional(out, ir.Number(1), ir.Number(0))
    return out


def xmile_for_pysd(model: Model) -> str:
    """The XMILE document that PySD gets: ``model`` without the text that people wrote.

    The names are identifiers and the equations are written from their expression trees,
    so neither can hold other text. Descriptions, labels, the title and the rest of the
    front matter are left out, and a unit with a character outside those of units is too.
    A dimension or an element with a name that is not ASCII letters, digits and
    underscores raises :class:`~moniac.ModelError`: PySD writes these names into Python
    code, the names of dimensions without escaping them. An equation that is too deep or
    too long for a model in JSON raises it as well (IR-DOC-5).
    """
    with not_too_deep(ModelError):  # the caller's own stack was deep already
        return _xmile_for_pysd(model)


def _xmile_for_pysd(model: Model) -> str:
    model.compiled  # noqa: B018 - what PySD gets is a model that compiles, as to_xmile asks
    if model.module_records or model.macro_records:
        # PySD 3.15 reads the models of an XMILE file into one namespace, ignores <module>
        # and reads no <macro>: it would run another model
        names = shown_names([*model.module_records, *model.macro_records])
        raise ModelError(msg("xmile_modules", names=names))
    tree = model.to_ir()
    # what from_ir asks at the end, asked here before the passes below: they call
    # themselves for each level of an equation, and a sum of 340 terms ended them in
    # RecursionError
    check_depth(tree)
    names = [n for d in tree.dims for n in (d.name, *d.elements)]
    unsafe = sorted({shown_text(n) for n in names if not _SAFE_NAME.fullmatch(n)})
    if unsafe:
        raise ModelError(msg("pysd_names", names=shown_names([repr(n) for n in unsafe])))
    unsafe = sorted(d.name for d in tree.dims if not _SAFE_DIMENSION.fullmatch(d.name))
    if unsafe:
        raise ModelError(msg("pysd_dimensions", names=shown_names([repr(n) for n in unsafe])))
    for e in tree.elements:
        if _key(e.name) in PYSD_TIMES:
            raise ModelError(msg("pysd_time", name=e.name, built_in=_key(e.name)))
    taken = {_key(e.name) for e in tree.elements} | {_key(d.name) for d in tree.dims}

    tried: dict[str, int] = {}  # the next number for a name: not from 2 for each part

    def unique(base: str) -> str:
        name, n = base, tried.get(base, 2)
        while _key(name) in taken:
            name, n = f"{base}_{n}", n + 1
        tried[base] = n
        taken.add(_key(name))
        return name

    renamed: dict[str, str] = {}
    for e in tree.elements:
        if e.kind == "lookup" and _key(e.name).strip("_") in PYSD_FUNCTIONS:
            renamed[e.name] = unique(f"{e.name}_table")

    def rename(node: ir.Expr) -> ir.Expr:
        if isinstance(node, ir.Call) and node.func in renamed:
            return ir.Call(renamed[node.func], node.args, node.site)
        if isinstance(node, ir.Name) and node.id in renamed:
            return ir.Name(renamed[node.id])
        return node

    own = {e.name for e in tree.elements}
    shape = {e.name: e.dims for e in tree.elements}
    elements: list[ir.Element] = []
    for e in tree.elements:
        e = _with_equations(e, lambda expr: _numbers(expr, own))
        # PySD 3.15 has an extreme as a number and keeps its dimensions beside it: it fails
        # in the equation of a variable with dimensions, and in a longer equation of a
        # number the result gets the dimensions. As a variable of its own it is a number
        extremes: list[ir.Element] = []

        def apart(node: ir.Expr, of: str = e.name, made: list = extremes) -> ir.Expr:
            extreme = isinstance(node, ir.Call) and node.func in ("VMIN", "VMAX")
            # PySD cannot run one that leaves a dimension: see lacking()
            if not extreme or node.func in own or _keeps_dimension(node, shape):
                return node
            made.append(ir.Element(unique(f"{of}_{node.func.lower()}"), "aux", equation=node))
            return ir.Name(made[-1].name)

        def longer(expr: ir.Expr, whole: bool = not e.dims, apart=apart) -> ir.Expr:
            if whole and isinstance(expr, ir.Call) and expr.func in ("VMIN", "VMAX"):
                return expr
            return ir.transform(expr, apart)

        e = _with_equations(e, longer)
        elements += [_with_equations(x, lambda expr: ir.transform(expr, rename)) for x in extremes]
        e = replace(e, doc=None, label=None, unit=_unit(e.unit))
        if renamed:
            e = _with_equations(e, lambda expr: ir.transform(expr, rename))
            e = replace(e, name=renamed.get(e.name, e.name))
        if e.kind == "stock" and (e.values or e.cases):
            # PySD 3.15 reads the equation of a stock from the stock itself, never from
            # its <element>s, so the initial values go into a variable of their own
            name = unique(f"{e.name}_initial")
            start = replace(e, name=name, kind="aux" if e.cases else "const", rate=None)
            start = replace(start, source=None, target=None, inflows=(), outflows=())
            elements.append(start)
            e = replace(e, values=(), cases=(), equation=ir.Name(name))
        elements.append(e)
    settings = replace(tree.settings, time_unit=_unit(tree.settings.time_unit))
    plain = replace(tree, name="model", settings=settings, elements=tuple(elements), meta={})
    return document(from_ir(plain), mark="{dim}!", reserved=PYSD_NAMES, key=_key, parts=False)


def _keeps_dimension(call: ir.Call, shape: dict[str, tuple[str, ...]]) -> bool:
    """Whether the function over a dimension ``call`` leaves another one: ``VMAX(m[r, c!])``
    has a value for each ``r``. PySD's ``MAX`` of XMILE is one number over all of them."""
    stack: list[ir.Expr] = [*call.args]
    while stack:
        node = stack.pop()
        if isinstance(node, ir.Name) and shape.get(node.id):
            return True
        if isinstance(node, ir.Subscript):
            dims = shape.get(node.value.id, ())
            if any(s in dims and s not in node.reduce for s in node.subs):
                return True
        elif not (isinstance(node, ir.Call) and node.func in REDUCERS):
            stack.extend(node.children())
        elif _keeps_dimension(node, shape):
            return True
    return False


def lacking(model: Model) -> list[str]:
    """The functions of ``model`` that PySD cannot run, by moniac's names, in order.

    They are the functions that XMILE has no place for, which the writer puts into
    moniac's namespace, and those of :data:`PYSD_LACKS`; the operator ``%`` is
    ``MODULO``, and ``INF`` is a name that PySD lacks. ``VMIN`` and ``VMAX`` are among
    them where they leave a dimension.
    """
    tree = model.to_ir()
    own = {e.name for e in tree.elements}  # a lookup is called by its name
    shape = {e.name: e.dims for e in tree.elements}
    text = xmile_for_pysd(model)
    found = set(re.findall(r"moniac\.([A-Z_0-9]+)\(", text))
    if _INFINITY.search(text):  # written only where the equation keeps it
        found.add("INF")
    for e in tree.elements:
        for expr in (e.equation, e.rate, *(case.equation for case in e.cases)):
            for node in ir.walk(expr) if expr is not None else ():
                if isinstance(node, ir.Call) and node.func not in own:
                    found |= {node.func.upper()} & set(PYSD_LACKS)
                    if node.func in ("VMIN", "VMAX") and _keeps_dimension(node, shape):
                        found.add(node.func)
                elif isinstance(node, ir.Binary) and node.op == "%":
                    found.add("MODULO")
    return sorted(found)


def to_pysd(model: Model, **kwargs: Any):
    """``model`` as a PySD model (``pysd.py_backend.model.Model``), through XMILE.

    Keyword arguments go to ``pysd.read_xmile``. The files PySD writes while it
    translates live in a temporary folder that is removed with the returned model.
    PySD integrates with Euler's method whatever the model's ``method`` is. PySD gets the
    variables, equations and units of the model, not its descriptions.
    """
    try:
        import pysd  # pyright: ignore[reportMissingImports] - an optional dependency
    except ImportError:
        raise MoniacError(msg("pysd_missing")) from None
    text = xmile_for_pysd(model)
    names = lacking(model)
    if names:
        raise ModelError(msg("pysd_functions", names=", ".join(names)))
    folder = Path(tempfile.mkdtemp(prefix="moniac-pysd-"))
    try:
        path = folder / "model.xmile"
        path.write_text(text, encoding="utf-8")
        loaded = pysd.read_xmile(str(path), **kwargs)
    except Exception as exc:
        # PySD's own errors, and those of its program where a name of the model met one of
        # its names, for instance a variable named ``component``. The first line says what
        # happened; what may follow is the tree of the parser
        shutil.rmtree(folder, ignore_errors=True)
        lines = [" ".join(x.split()) for x in str(exc).splitlines() if x.strip()]
        error = shown_text(f"{type(exc).__name__}: {lines[0] if lines else ''}", 160)
        raise ModelError(msg("pysd_failed", error=error)) from exc
    except BaseException:
        shutil.rmtree(folder, ignore_errors=True)
        raise
    weakref.finalize(loaded, shutil.rmtree, folder, True)
    return loaded
