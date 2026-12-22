"""A bridge to PySD: run a moniac model with PySD's engine.

``m.to_pysd()`` writes the model as XMILE (:mod:`moniac.io.xmile_write`) into a temporary
folder and lets PySD translate and load it, which gives an independent second run of the
same equations::

    theirs = m.to_pysd().run()        # a pandas DataFrame, columns named as in the model
    ours = m.run()

PySD is optional: ``pip install "moniac[interop]"``. Functions that the XMILE writer puts
into moniac's own namespace (``moniac.TANH`` and the like) are unknown to PySD, so a model
that uses one raises :class:`~moniac.ModelError`, which names the functions.
"""

from __future__ import annotations

import re
import shutil
import tempfile
import weakref
from pathlib import Path
from typing import Any

from ..core.model import Model
from ..errors import ModelError, MoniacError
from ..i18n import msg
from .xmile_write import to_xmile


def to_pysd(model: Model, **kwargs: Any):
    """``model`` as a PySD model (``pysd.py_backend.model.Model``), through XMILE.

    Keyword arguments go to ``pysd.read_xmile``. The files PySD writes while it
    translates live in a temporary folder that is removed with the returned model.
    PySD integrates with Euler's method whatever the model's ``method`` is.
    """
    try:
        import pysd  # pyright: ignore[reportMissingImports] - an optional dependency
    except ImportError:
        raise MoniacError(msg("pysd_missing")) from None
    text = to_xmile(model)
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
