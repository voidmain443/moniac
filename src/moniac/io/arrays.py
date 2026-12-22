"""What the readers share for dimensions: the limits and the names of elements.

A file is untrusted input, and it decides how many elements a model has. The readers
therefore count before they build: a numbered range (``(a1-a1000000000)`` in Vensim), a
``size`` (``<dim name="d" size="1000000000"/>`` in XMILE) or an equation written for the
parts of a variable is refused above these limits before a list of that length exists.
A variable with several dimensions has the product of their sizes as its number of
elements, and that product has a limit of its own.

A name from a file names an element only if it is one by the rule of the language
(LANG-DIM-1), in the form NFKC. A name that is none is an error that shows it; the
readers never put another name in its place.
"""

from __future__ import annotations

from ..core.dims import shown_text
from ..errors import ParseError
from ..i18n import msg
from ..ir.nodes import is_label, label_text

#: The most elements a dimension of a file may have.
MAX_ELEMENTS = 100_000
#: The most parts (equations for single elements) and the most numbers that the readers
#: build for one variable.
MAX_PARTS = 100_000
#: The most elements one variable may have: the product of the sizes of its dimensions.
MAX_CELLS = 1_000_000

__all__ = ["MAX_CELLS", "MAX_ELEMENTS", "MAX_PARTS", "element_label", "check_count", "numbered"]


def element_label(text: str, where: str) -> str:
    """The name of an element as a model holds it, or a :class:`~moniac.ParseError` that
    shows the text when it cannot name an element (LANG-DIM-1)."""
    label = label_text(text)
    if not is_label(label):
        raise ParseError(msg("import_bad_element", where=where, text=shown_text(text)))
    return label


def check_count(count: int, limit: int, where: str, what: str) -> None:
    """Refuse ``count`` things above ``limit`` before any of them is built. ``what`` is
    ``"elements"`` (of a dimension), ``"parts"`` or ``"numbers"`` (of a variable) or
    ``"cells"`` (the elements of one variable)."""
    if count > limit:
        raise ParseError(msg(f"import_too_many_{what}", where=where, count=count, limit=limit))


def numbered(prefix: str, first: int, last: int, where: str) -> list[str]:
    """The names ``prefix`` + number from ``first`` to ``last``, counted before built."""
    if last < first:
        text = f"({prefix}{first}-{prefix}{last})"
        raise ParseError(msg("import_bad_element", where=where, text=shown_text(text)))
    check_count(last - first + 1, MAX_ELEMENTS, where, "elements")
    return [f"{prefix}{i}" for i in range(first, last + 1)]
