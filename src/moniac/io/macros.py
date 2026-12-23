"""What the readers share for macros: the limits, the order of the calls and the check.

Vensim's ``:MACRO:`` blocks (:mod:`moniac.io.vensim_macros`) and XMILE's ``<macro>``
(:mod:`moniac.io.xmile`) become macros of moniac (:class:`moniac.ir.Macro`) under the
same limits. A file is untrusted input: the number of its macros and of their
parameters is asked before anything is read for them, the depth of the calls is asked
while they are put in order, and the model that holds them is checked as the compiler
checks it (:func:`moniac.core.macros.check_macros`), so that a file whose macros cannot
be expanded is an error that names its place in the file.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping

from .. import ir
from ..core.macros import MAX_DEPTH, check_macros
from ..errors import MoniacError, ParseError

#: The most macros that a reader makes from one file. The Vensim reader counts one more
#: for each output after the colon.
MAX_MACROS = 1000
#: The most parameters of one macro. The Vensim reader counts the outputs after the colon
#: and the variables of the model that the macro reads.
MAX_MACRO_PARAMS = 100
#: The most variables, names, numbers and operators that the Vensim reader writes for
#: macros beyond those of the file: in the copies of macros that it makes for outputs,
#: in the arguments repeated for them, and the arguments that it adds to calls. An XMILE
#: macro returns one value, so the XMILE reader writes no copy.
MAX_OUTPUT_NODES = 300_000


def call_order(
    calls: Mapping[str, Iterable[str]],
    too_deep: Callable[[str], ParseError],
    cycle: Callable[[str], None],
) -> list[str]:
    """The keys of ``calls``, each after those that it calls. ``calls`` has, for every
    macro, the keys of the macros that it calls, each of them a key of ``calls``.

    A macro that a call reaches again while its own calls are put in order is given to
    ``cycle``, which raises or marks it; the macros on the way to it are put after it
    nevertheless, so that a reader that marks it can leave them out as callers of a
    macro that was left out. Calls nested deeper than the model allows (SEM-MACRO-3)
    are the error ``too_deep`` of the macro where the depth passes the limit. Each macro
    and each call is looked at once.
    """
    depth: dict[str, int] = {}
    out: list[str] = []
    for start in calls:
        stack = [(start, False)]
        path: dict[str, None] = {}  # the macros whose calls are being put in order
        while stack:
            key, done = stack.pop()
            if done:
                del path[key]
                depth[key] = 1 + max((depth.get(k, 0) for k in calls[key]), default=0)
                if depth[key] > MAX_DEPTH:
                    raise too_deep(key)
                out.append(key)
            elif key in path:
                cycle(key)
            elif key not in depth:
                path[key] = None
                stack.append((key, True))
                stack.extend((k, False) for k in calls[key] if k not in depth)
    return out


def check(model: ir.Model, error: Callable[[str, str], ParseError]) -> None:
    """Check the macros of ``model`` as the compiler does. A macro that cannot be
    expanded is the error that ``error(name, text)`` gives for the macro or the variable
    ``name`` where the check stopped and the message ``text``."""
    if not model.macros:
        return
    checked: list[str] = []
    try:
        check_macros(model, checked)
    except MoniacError as exc:
        raise error(checked[-1], str(exc)) from None
