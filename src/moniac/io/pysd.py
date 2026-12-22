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
from dataclasses import replace
from pathlib import Path
from typing import Any

from .. import ir
from ..core.dims import shown_names, shown_text
from ..core.lowering import from_ir
from ..core.model import Model
from ..errors import ModelError, MoniacError
from ..i18n import msg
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
# Infinity in an equation of the document; PySD 3.15 has no name for it. Names of the
# model are never INF in capitals, which is reserved.
_INFINITY = re.compile(r"(?<![\w.\"])INF(?![\w\"])")


def _unit(unit: str | None) -> str | None:
    return unit if unit is not None and _UNIT.fullmatch(unit) else None


def xmile_for_pysd(model: Model) -> str:
    """The XMILE document that PySD gets: ``model`` without the text that people wrote.

    The names are identifiers and the equations are written from their expression trees,
    so neither can hold other text. Descriptions, labels, the title and the rest of the
    front matter are left out, and a unit with a character outside those of units is too.
    A dimension or an element with a name that is not ASCII letters, digits and
    underscores raises :class:`~moniac.ModelError`: PySD writes these names into Python
    code, the names of dimensions without escaping them.
    """
    model.compiled  # noqa: B018 - what PySD gets is a model that compiles, as to_xmile asks
    tree = model.to_ir()
    names = [n for d in tree.dims for n in (d.name, *d.elements)]
    unsafe = sorted({shown_text(n) for n in names if not _SAFE_NAME.fullmatch(n)})
    if unsafe:
        raise ModelError(msg("pysd_names", names=shown_names([repr(n) for n in unsafe])))
    unsafe = sorted(d.name for d in tree.dims if not _SAFE_DIMENSION.fullmatch(d.name))
    if unsafe:
        raise ModelError(msg("pysd_dimensions", names=shown_names([repr(n) for n in unsafe])))
    taken = {e.name.lower() for e in tree.elements} | {d.name.lower() for d in tree.dims}
    elements: list[ir.Element] = []
    for e in tree.elements:
        e = replace(e, doc=None, label=None, unit=_unit(e.unit))
        if e.kind == "stock" and (e.values or e.cases):
            # PySD 3.15 reads the equation of a stock from the stock itself, never from
            # its <element>s, so the initial values go into a variable of their own
            name, n = f"{e.name}_initial", 2
            while name.lower() in taken:
                name, n = f"{e.name}_initial_{n}", n + 1
            taken.add(name.lower())
            start = replace(e, name=name, kind="aux" if e.cases else "const", rate=None)
            start = replace(start, source=None, target=None, inflows=(), outflows=())
            elements.append(start)
            e = replace(e, values=(), cases=(), equation=ir.Name(name))
        elements.append(e)
    settings = replace(tree.settings, time_unit=_unit(tree.settings.time_unit))
    plain = replace(tree, name="model", settings=settings, elements=tuple(elements), meta={})
    return document(from_ir(plain), mark="{dim}!", reserved=PYSD_NAMES)


def lacking(model: Model) -> list[str]:
    """The functions of ``model`` that PySD cannot run, by moniac's names, in order.

    They are the functions that XMILE has no place for, which the writer puts into
    moniac's namespace, and those of :data:`PYSD_LACKS`; the operator ``%`` is
    ``MODULO``, and ``INF`` is a name that PySD lacks.
    """
    tree = model.to_ir()
    own = {e.name for e in tree.elements}  # a lookup is called by its name
    text = xmile_for_pysd(model)
    found = set(re.findall(r"moniac\.([A-Z_0-9]+)\(", text))
    if _INFINITY.search(text):  # written only where the equation keeps it
        found.add("INF")
    for e in tree.elements:
        for expr in (e.equation, e.rate, *(case.equation for case in e.cases)):
            for node in ir.walk(expr) if expr is not None else ():
                if isinstance(node, ir.Call) and node.func not in own:
                    found |= {node.func.upper()} & set(PYSD_LACKS)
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
    except (AttributeError, KeyError) as exc:
        # a name of the model met a name of PySD's own program, for instance a variable
        # named ``component``; an error that PySD raises itself goes on as it is
        shutil.rmtree(folder, ignore_errors=True)
        error = shown_text(f"{type(exc).__name__}: {exc}")
        raise ModelError(msg("pysd_failed", error=error)) from exc
    except BaseException:
        shutil.rmtree(folder, ignore_errors=True)
        raise
    weakref.finalize(loaded, shutil.rmtree, folder, True)
    return loaded
