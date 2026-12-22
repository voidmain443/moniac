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

from .. import ir
from ..core.dims import shown_count, shown_text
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
#: The most elements that all the dimensions of one file may have together.
MAX_FILE_ELEMENTS = 200_000
#: The most that the readers write out for one file: the terms of the equations that
#: they write for single elements, and the numbers that they give a variable for each of
#: its elements where the file has fewer.
MAX_WRITTEN = 2_000_000
#: The most digits of a number in a numbered range, ``(a1-a99999999999)``.
MAX_RANGE_DIGITS = 11
#: The most ranges that may stand inside each other.
MAX_RANGE_DEPTH = 100
#: The most levels that an equation of a file may be nested: calls inside calls,
#: parentheses inside parentheses.
MAX_NESTED = 80
#: The most terms of one sum or product written in a row, ``a + b + c``; the rows and the
#: levels on the way to any one name or number are together no more than this.
MAX_ROW = 250

__all__ = [
    "MAX_CELLS",
    "MAX_ELEMENTS",
    "MAX_FILE_ELEMENTS",
    "MAX_NESTED",
    "MAX_ROW",
    "check_depth",
    "MAX_PARTS",
    "MAX_RANGE_DEPTH",
    "MAX_RANGE_DIGITS",
    "MAX_WRITTEN",
    "Budget",
    "check_count",
    "element_label",
    "numbered",
]


class Budget:
    """What one file may ask a reader to build, counted before it is built.

    Each limit of :mod:`moniac.io.arrays` is asked of the thing it names. The limits of
    one dimension and of one variable are not enough for a file, which can name many
    dimensions and many variables in a few bytes each: the elements of all dimensions
    together have a limit, and so has what the reader writes out for all variables.
    """

    def __init__(self) -> None:
        self.elements = 0  # of all dimensions
        self.parts = 0  # of the variable being read
        self.written = 0  # for all variables

    def dimension(self, count: int, where: str) -> None:
        """``count`` more elements of a dimension of the file."""
        check_count(count, MAX_ELEMENTS, where, "elements")
        if self.elements + count > MAX_FILE_ELEMENTS:
            raise ParseError(
                msg(
                    "import_too_many_file_elements",
                    where=where,
                    count=self.elements + count,
                    limit=MAX_FILE_ELEMENTS,
                )
            )

    def add_dimension(self, count: int, where: str) -> None:
        self.dimension(count, where)
        self.elements += count

    def variable(self) -> None:
        """A new variable: its parts are counted from 0."""
        self.parts = 0

    def part(self, count: int, where: str) -> None:
        """``count`` more parts or written-out terms of the variable being read."""
        check_count(self.parts + count, MAX_PARTS, where, "parts")
        self.parts += count

    def write(self, count: int, where: str) -> None:
        """``count`` more terms or numbers written out for the file."""
        if self.written + count > MAX_WRITTEN:
            raise ParseError(msg("import_too_much_written", where=where, limit=MAX_WRITTEN))
        self.written += count


def check_depth(expr: ir.Expr, where: str, name: str) -> None:
    """Refuse an equation that is nested deeper, or has a longer row of terms, than the
    engine compiles. The tree is walked with a list, so its depth is never the depth of
    Python's own stack, and the error names the variable."""
    stack = [(expr, 1, 1)]
    while stack:
        node, nested, depth = stack.pop()
        if nested > MAX_NESTED or depth > MAX_ROW:
            raise ParseError(
                msg("import_equation_deep", where=where, name=name, nested=MAX_NESTED, row=MAX_ROW)
            )
        for place, child in enumerate(node.children()):
            # a + b + c is one row: the sum on the left of a sum is no level deeper
            same = place == 0 and isinstance(node, ir.Binary) and isinstance(child, ir.Binary)
            stack.append((child, nested if same else nested + 1, depth + 1))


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
        raise ParseError(
            msg(f"import_too_many_{what}", where=where, count=shown_count(count), limit=limit)
        )


def numbered(
    prefix: str, first: int, last: int, where: str, width: int = 0, budget: Budget | None = None
) -> list[str]:
    """The names ``prefix`` + number from ``first`` to ``last``, counted before built.
    ``width`` is the number of digits of a number written with zeros in front
    (``a01``)."""
    if last < first:
        text = f"({prefix}{first}-{prefix}{last})"
        raise ParseError(msg("import_bad_element", where=where, text=shown_text(text)))
    check_count(last - first + 1, MAX_ELEMENTS, where, "elements")
    if budget is not None:
        budget.dimension(last - first + 1, where)
    return [f"{prefix}{i:0{width}d}" for i in range(first, last + 1)]
