"""The ``rng`` argument of the functions that draw random numbers.

moniac follows the Scientific Python convention for random numbers (SPEC 7): a function
that draws them takes ``rng``, which is an int, a :class:`numpy.random.Generator` or
None. :func:`resolve_rng` turns it into the int that seeds a run:

* an int is used as it is, so ``rng=7`` gives the numbers that ``seed=7`` gave;
* a Generator is asked for one integer, so a run takes one draw from it;
* None draws fresh entropy from the operating system, so every run differs.

The older ``seed`` argument still works until 1.0 and warns with a
:class:`DeprecationWarning`.
"""

from __future__ import annotations

import enum
import inspect
import numbers
import warnings

import numpy as np

from ..i18n import msg

#: What ``rng`` accepts.
RNG = int | np.random.Generator | None


class Unset(enum.Enum):
    """The default of an argument that was not given (the deprecated ``seed``)."""

    UNSET = "unset"

    def __repr__(self) -> str:
        return "<unset>"


#: The default of the deprecated ``seed`` arguments.
UNSET = Unset.UNSET


def caller_stacklevel() -> int:
    """The ``stacklevel`` for :func:`warnings.warn` that names the first caller outside
    moniac, so a warning points at the user's line whatever path led to it."""
    level = 0
    frame = inspect.currentframe()
    while frame is not None:
        name = frame.f_globals.get("__name__", "")
        if level and not (name == "moniac" or name.startswith("moniac.")):
            break
        frame = frame.f_back
        level += 1
    return level


def resolve_rng(rng: RNG, seed: int | None | Unset = UNSET) -> int:
    """The int that seeds a run, from ``rng`` or the deprecated ``seed``.

    Giving ``seed`` warns with a :class:`DeprecationWarning` and uses its value as
    ``rng``; ``seed=None`` therefore means fresh entropy now, where it meant 0 before.
    """
    if seed is not UNSET:
        warnings.warn(msg("seed_deprecated"), DeprecationWarning, stacklevel=caller_stacklevel())
        rng = seed
    if rng is None:
        return int(np.random.default_rng().integers(2**63))
    if isinstance(rng, np.random.Generator):
        return int(rng.integers(2**63))
    if isinstance(rng, numbers.Integral) and not isinstance(rng, bool):
        return int(rng)
    raise TypeError(msg("bad_rng", kind=type(rng).__name__))


def scipy_seed(seed: int) -> int | np.random.Generator:
    """What to pass as the ``seed`` of SciPy's optimisers for a run's int seed.

    SciPy turns an int into a legacy ``RandomState``, which takes 0 to 2**32 - 1: such
    an int goes as it is (the numbers that ``seed=`` gave), a larger one as a Generator.
    """
    return seed if 0 <= seed < 2**32 else np.random.default_rng(abs(seed))
