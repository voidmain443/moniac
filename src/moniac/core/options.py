"""Session settings: ``mn.options``.

``mn.options.dataframe = "polars"`` makes ``m.run()`` and the tables that analyses
return polars DataFrames for the rest of the session; ``with mn.options(dataframe="polars"):``
does it inside a ``with`` block only. pandas is the default.
"""

from __future__ import annotations

import importlib.util
from collections.abc import Iterator
from contextlib import contextmanager

from ..i18n import msg

#: The table libraries ``mn.options.dataframe`` can name.
DATAFRAME_LIBRARIES = ("pandas", "polars")


class Options:
    """Settings for the whole session, read and set as attributes.

    ``dataframe``
        The library of the tables moniac returns: ``"pandas"`` (the default) or
        ``"polars"`` (needs ``pip install "moniac[polars]"``). It applies to
        ``m.run()``, the tables of an :class:`~moniac.Ensemble` and the tables that
        analyses and experiments return. Tables kept inside result objects, such as
        ``fit.simulated``, stay pandas.

    Calling the object sets options for a ``with`` block and restores them after it::

        mn.options.dataframe = "polars"          # from now on
        with mn.options(dataframe="polars"):     # only inside the block
            df = m.run()
    """

    __slots__ = ("_dataframe",)

    def __init__(self) -> None:
        self._dataframe = "pandas"

    @property
    def dataframe(self) -> str:
        """The library of returned tables: ``"pandas"`` or ``"polars"``."""
        return self._dataframe

    @dataframe.setter
    def dataframe(self, value: str) -> None:
        name = str(value).lower()
        if name not in DATAFRAME_LIBRARIES:
            raise ValueError(
                msg(
                    "option_value",
                    name="dataframe",
                    value=repr(value),
                    options=", ".join(repr(o) for o in DATAFRAME_LIBRARIES),
                )
            )
        if name == "polars" and importlib.util.find_spec("polars") is None:
            raise ImportError(msg("need_polars"))
        self._dataframe = name

    @contextmanager
    def __call__(self, **settings) -> Iterator[Options]:
        """Set options for a ``with`` block: ``with mn.options(dataframe="polars"): ...``."""
        unknown = [k for k in settings if k not in self.names()]
        if unknown:
            raise TypeError(
                msg("option_unknown", names=", ".join(unknown), options=", ".join(self.names()))
            )
        before = {k: getattr(self, k) for k in settings}
        try:
            for k, v in settings.items():
                setattr(self, k, v)
            yield self
        finally:
            for k, v in before.items():
                setattr(self, k, v)

    @staticmethod
    def names() -> tuple[str, ...]:
        """The names of the options."""
        return ("dataframe",)

    def reset(self) -> None:
        """Put every option back to its default."""
        self._dataframe = "pandas"

    def __repr__(self) -> str:
        values = ", ".join(f"{k}={getattr(self, k)!r}" for k in self.names())
        return f"mn.options({values})"


#: The session's settings (``mn.options``).
options = Options()
