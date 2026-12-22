"""A bridge to PySD: run a moniac model with PySD's engine.

``m.to_pysd()`` writes the model as XMILE (:mod:`moniac.io.xmile_write`) into a temporary
folder and lets PySD translate and load it, which gives an independent second run of the
same equations::

    theirs = m.to_pysd().run()        # a pandas DataFrame, columns named as in the model
    ours = m.run()

PySD is optional: ``pip install "moniac[interop]"``. Functions that the XMILE writer puts
into moniac's own namespace (``moniac.TANH`` and the like) are unknown to PySD, so a model
that uses one raises :class:`~moniac.ModelError`, which names the functions.

PySD translates the document into a Python module. A model is text that people share,
and its text must stay out of any program, so PySD gets the structure and the numbers
only: no description, label or title, and a unit only when it is made of the characters
that units have (:func:`xmile_for_pysd`).
"""

from __future__ import annotations

import re
import shutil
import tempfile
import weakref
from dataclasses import replace
from pathlib import Path
from typing import Any

from ..core.lowering import from_ir
from ..core.model import Model
from ..errors import ModelError, MoniacError
from ..i18n import msg
from .xmile_write import to_xmile

# Letters and digits of any script, blanks and the signs of units: no quote, no backslash
# and no line break
_UNIT = re.compile(r"[\w /*^.,%$()\[\]+\-°·:]*")


def _unit(unit: str | None) -> str | None:
    return unit if unit is not None and _UNIT.fullmatch(unit) else None


def xmile_for_pysd(model: Model) -> str:
    """The XMILE document that PySD gets: ``model`` without the text that people wrote.

    The names are identifiers and the equations are written from their expression trees,
    so neither can hold other text. Descriptions, labels, the title and the rest of the
    front matter are left out, and a unit with a character outside those of units is too.
    """
    tree = model.to_ir()
    elements = tuple(replace(e, doc=None, label=None, unit=_unit(e.unit)) for e in tree.elements)
    settings = replace(tree.settings, time_unit=_unit(tree.settings.time_unit))
    plain = replace(tree, name="model", settings=settings, elements=elements, meta={})
    return to_xmile(from_ir(plain))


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
    own = sorted(set(re.findall(r"moniac\.([A-Z_0-9]+)\(", text)))
    if own:
        raise ModelError(msg("pysd_functions", names=", ".join(own)))
    folder = Path(tempfile.mkdtemp(prefix="moniac-pysd-"))
    try:
        path = folder / "model.xmile"
        path.write_text(text, encoding="utf-8")
        loaded = pysd.read_xmile(str(path), **kwargs)
    except BaseException:
        shutil.rmtree(folder, ignore_errors=True)
        raise
    weakref.finalize(loaded, shutil.rmtree, folder, True)
    return loaded
