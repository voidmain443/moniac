"""Exception and warning types, and how a message shows the text of a model."""

from __future__ import annotations

import unicodedata

#: The most characters of a model's text that a message shows in one place.
SHOWN = 60


def shown_text(text: object, most: int = SHOWN) -> str:
    """``text`` as a message shows it: on one line, at most ``most`` characters."""
    text = str(text)[: most + 1]
    if not text.isprintable():
        text = "".join(c if c.isprintable() else "\N{REPLACEMENT CHARACTER}" for c in text)
    return text if len(text) <= most else text[: most - 3] + "..."


def printable(text: str) -> str:
    """``text`` without the characters that a terminal obeys instead of showing them:
    control and formatting characters, the line break excepted."""
    if text.isprintable():
        return text
    return "".join(
        c if c == "\n" or unicodedata.category(c) not in _UNSEEN else "\N{REPLACEMENT CHARACTER}"
        for c in text
    )


_UNSEEN = ("Cc", "Cf", "Cs", "Zl", "Zp")


class MoniacError(Exception):
    """Base class for all moniac errors.

    A message may quote the text of a model, so characters that do not print are replaced
    in every one of them.
    """

    def __init__(self, *args: object):
        super().__init__(*(printable(a) if isinstance(a, str) else a for a in args))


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
