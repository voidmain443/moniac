"""Exception and warning types, and how a message shows the text of a model."""

from __future__ import annotations

#: The most characters of a model's text that a message shows in one place.
SHOWN = 60


def shown_text(text: object) -> str:
    """``text`` as a message shows it: on one line, at most :data:`SHOWN` characters."""
    text = str(text)[: SHOWN + 1]
    if not text.isprintable():
        text = "".join(c if c.isprintable() else "\N{REPLACEMENT CHARACTER}" for c in text)
    return text if len(text) <= SHOWN else text[: SHOWN - 3] + "..."


class MoniacError(Exception):
    """Base class for all moniac errors."""


class ParseError(MoniacError):
    """The model text could not be read."""

    def __init__(self, message: str, line: int | None = None):
        super().__init__(message)
        self.line = line


class EquationError(MoniacError):
    """An equation is not valid.

    ``line`` is the number of the line that defines the equation, when the error comes
    from reading a model file (None otherwise).
    """

    def __init__(self, message: str, line: int | None = None):
        super().__init__(message)
        self.line = line


class ModelError(MoniacError):
    """The model structure is not valid (undefined names, loops, wiring)."""


class DimensionError(ModelError):
    """A dimension, an element of one or a subscript does not fit the model.

    ``name`` is the variable the error concerns (None when it concerns a dimension
    itself), and ``line`` the number of the line that defines it, when the error comes
    from reading a model file.
    """

    def __init__(self, message: str, name: str | None = None, line: int | None = None):
        super().__init__(message)
        self.name = name
        self.line = line


class UndefinedNameError(ModelError):
    """An equation refers to a name that is not defined."""


class AlgebraicLoopError(ModelError):
    """Auxiliaries depend on each other in a circle with no stock in between."""


class SimulationError(MoniacError):
    """The simulation could not be run."""


class SimulationWarning(UserWarning):
    """Something looks wrong in the simulation results (NaN, infinity)."""
