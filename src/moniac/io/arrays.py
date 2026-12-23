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

from collections.abc import Callable, Iterator, Sequence

from .. import ir
from ..core import functions as F
from ..core.dims import MARKED, shown_count, shown_text
from ..errors import ParseError
from ..i18n import msg
from ..ir.nodes import is_label, label_text

#: The most elements a dimension of a file may have.
MAX_ELEMENTS = 100_000
#: The most parts (equations for single elements, and terms of a function written out over
#: a subrange) that the Vensim reader writes for one variable.
MAX_PARTS = 20_000
#: The most numbers in the lists of one variable, and the most elements that an XMILE file
#: gives one variable with an ``<element>`` each: the text of the file pays for those.
MAX_LISTED = 100_000
#: The most elements one variable may have: the product of the sizes of its dimensions.
MAX_CELLS = 1_000_000
#: The most elements that all the dimensions of one file may have together.
MAX_FILE_ELEMENTS = 200_000
#: The most that the Vensim reader writes out for one file: the names, numbers, signs and
#: calls in the equations that it writes for single elements and in the terms that it
#: writes for the elements of a subrange. The first run checks and compiles each of them,
#: in up to 0.07 ms and 12 KB, so a file at this limit is read and runs in less than 5
#: seconds and 1 GB. A file with many delays may pass here and have more hidden elements
#: than the engine takes (FN-STATE-2, ``core.stateful.MAX_HIDDEN``): the first run says so.
MAX_WRITTEN = 50_000
#: What a part or a term costs in :data:`MAX_WRITTEN` beside what stands in it: a part is an
#: equation of its own.
PART_COST = 1
#: What each hidden stock of a function with a memory costs there (``SMOOTH`` has one,
#: ``DELAY3`` three), and each call of a macro beside what the macro holds.
HIDDEN_COST = 3
#: The most numbers that the variables of one file get from lists of numbers.
MAX_NUMBERS = 2_000_000
#: The characters of a name that cost nothing where long names are counted: a term is
#: counted by :data:`MAX_WRITTEN` and :data:`MAX_AGAIN`, and what it writes beyond a
#: name of this length by :data:`MAX_WRITTEN_TEXT`.
NAME_FREE = 32
#: The most characters of long names that the readers write beyond what the file holds:
#: the characters of a name after its first 32, each time that the name is written for
#: one more element or a second time. A name may be as long as the file, so the terms
#: alone do not bound the text that a few lines ask for.
MAX_WRITTEN_TEXT = 5_000_000
#: The most digits of a number in a numbered range, ``(a1-a99999999999)``.
MAX_RANGE_DIGITS = 11
#: The most ranges that may stand inside each other.
MAX_RANGE_DEPTH = 100
#: The most levels that an equation of a file may be nested: calls inside calls,
#: parentheses inside parentheses.
MAX_NESTED = 80
#: The most terms of one sum or product written in a row, ``a + b + c``; the rows and the
#: levels on the way to any one name or number are together no more than this, where a
#: level inside a function counts as two terms and one inside a function over a
#: dimension as five (:func:`check_depth`).
MAX_ROW = 250
#: The most terms that the readers write a second time for one file, where a function of
#: the file has no function of moniac that names its argument once: XMILE's ``DELAY``
#: without an initial value, Vensim's ``VECTOR SELECT`` that weights its values.
MAX_AGAIN = 20_000

__all__ = [
    "MAX_AGAIN",
    "MAX_CELLS",
    "MAX_ELEMENTS",
    "MAX_LISTED",
    "MAX_NUMBERS",
    "MAX_FILE_ELEMENTS",
    "MAX_NESTED",
    "MAX_ROW",
    "check_depth",
    "MAX_PARTS",
    "MAX_RANGE_DEPTH",
    "MAX_RANGE_DIGITS",
    "MAX_WRITTEN",
    "MAX_WRITTEN_TEXT",
    "Budget",
    "check_count",
    "element_label",
    "numbered",
    "own_subscripts",
    "rebuild",
    "removes",
]


def rebuild(node: ir.Expr, fn: Callable[[ir.Expr], ir.Expr]) -> ir.Expr:
    """``node`` with ``fn`` applied to each of its children."""
    if isinstance(node, ir.Call):
        return ir.Call(node.func, tuple(fn(a) for a in node.args), node.site)
    if isinstance(node, ir.Unary):
        return ir.Unary(node.op, fn(node.operand))
    if isinstance(node, ir.Binary):
        return ir.Binary(node.op, fn(node.left), fn(node.right))
    if isinstance(node, ir.Compare):
        return ir.Compare(node.ops, tuple(fn(o) for o in node.operands))
    if isinstance(node, ir.Conditional):
        return ir.Conditional(fn(node.test), fn(node.then), fn(node.orelse))
    return node


def removes(node: ir.Expr) -> bool:
    """Whether a mark inside ``node`` belongs to it and to nothing around it."""
    return isinstance(node, ir.Call) and node.func.upper() in MARKED


def own_subscripts(node: ir.Expr) -> Iterator[ir.Subscript]:
    """The subscripted variables of ``node`` that are not inside a function over
    dimensions of their own."""
    if isinstance(node, ir.Subscript):
        yield node
    elif not removes(node):
        for child in node.children():
            yield from own_subscripts(child)


class Budget:
    """What one file may ask a reader to build, counted before it is built.

    Each limit of :mod:`moniac.io.arrays` is asked of the thing it names. The limits of
    one dimension and of one variable are not enough for a file, which can name many
    dimensions and many variables in a few bytes each: the elements of all dimensions
    together have a limit, and so has what the reader writes out for all variables.
    """

    def __init__(self) -> None:
        self.elements = 0  # of all dimensions
        self.pending = 0  # of the dimensions that are being read around this one
        self.parts = 0  # of the variable being read
        self.written = 0  # for all variables
        self.numbers = 0  # of all variables whose definitions are lists of numbers
        self.text = 0  # the characters of the long names in what is written out
        self.again = 0  # terms written a second time, for all variables

    def dimension(self, count: int, where: str) -> None:
        """``count`` more elements of a dimension of the file."""
        check_count(count, MAX_ELEMENTS, where, "elements")
        # with what the ranges around this one hold so far: a range inside a range is
        # read before the outer one is finished
        total = self.elements + self.pending + count
        if total > MAX_FILE_ELEMENTS:
            raise ParseError(
                msg(
                    "import_too_many_file_elements",
                    where=where,
                    count=total,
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
        """``count`` more names, numbers, signs and calls written out for the file, a part
        and a hidden stock with what they cost beside them."""
        if self.written + count > MAX_WRITTEN:
            raise ParseError(msg("import_too_much_written", where=where, limit=MAX_WRITTEN))
        self.written += count

    def number(self, count: int, where: str) -> None:
        """``count`` more numbers that a variable gets from its lists of numbers."""
        if self.numbers + count > MAX_NUMBERS:
            raise ParseError(msg("import_too_many_file_numbers", where=where, limit=MAX_NUMBERS))
        self.numbers += count

    def write_text(self, count: int, where: str) -> None:
        """``count`` more characters of long names written out for the file
        (:func:`name_size`): a term costs its names as well."""
        if self.text + count > MAX_WRITTEN_TEXT:
            raise ParseError(msg("import_too_much_text", where=where, limit=MAX_WRITTEN_TEXT))
        self.text += count

    def repeat(self, count: int, where: str) -> None:
        """``count`` more terms that a reader writes a second time."""
        if self.again + count > MAX_AGAIN:
            raise ParseError(msg("import_too_much_again", where=where, limit=MAX_AGAIN))
        self.again += count


#: What a level costs in terms of a row. The compiler and the passes before it call
#: themselves for each level of an equation, and the frames of Python's stack that one
#: level takes were measured under every supported Python: 3 for an operator, 6 for a
#: call and 15 for a function over a dimension with the sum inside it. With 250 terms an
#: equation takes 750 frames of the 1000 that Python gives, so a file that a reader
#: accepts also runs from a caller that is 150 frames deep itself.
_CALL_COST = 2
_REDUCER_COST = 5


def _cost(node: ir.Expr) -> int:
    if isinstance(node, ir.Call):
        return _REDUCER_COST if node.func.upper() in _OVER_DIMENSION else _CALL_COST
    return _CALL_COST if isinstance(node, ir.Conditional) else 1


_OVER_DIMENSION = frozenset(MARKED)


def _long(node: ir.Expr) -> int:
    """The characters of the names of one node beyond the first :data:`NAME_FREE` of
    each: of a variable, of a function, of each subscript."""
    if isinstance(node, ir.Name):
        return max(0, len(node.id) - NAME_FREE)
    if isinstance(node, ir.Call):
        return max(0, len(node.func) - NAME_FREE)
    if isinstance(node, ir.Subscript):
        return sum(max(0, len(s) - NAME_FREE) for s in node.subs)
    return 0


#: The hidden stocks of the functions with a memory that have more than one.
_STAGES = {"SMOOTH3": 3, "SMOOTH3I": 3, "DELAY3": 3, "DELAY3I": 3, "TREND": 2, "FORECAST": 2}


def weight(
    expr: ir.Expr, order: Callable[[ir.Expr], float], macros: Callable[[str], int | None]
) -> int:
    """What ``expr`` costs in :data:`MAX_WRITTEN` each time that it is written: its names,
    numbers, signs and calls, and what the first run makes of the calls. ``order`` gives the value of the order of
    ``DELAY N``, and ``macros`` what the macro of a name costs (None for no macro)."""
    total = 0
    for node in ir.walk(expr):
        # a variable with subscripts is one name, and an operator joins two of the rest
        total += not isinstance(node, (ir.Subscript, ir.Binary, ir.Compare))
        if not isinstance(node, ir.Call):
            continue
        func, inside = node.func.upper(), macros(node.func)
        if inside is not None:
            total += HIDDEN_COST + inside
        elif func in ("DELAYN", "SMOOTHN") and len(node.args) == 4:
            total += HIDDEN_COST * int(min(max(order(node.args[3]), 1), MAX_WRITTEN))
        elif func in F.BUILTINS and F.BUILTINS[func].kind == "stateful":
            total += HIDDEN_COST * _STAGES.get(func, 1)
    return total


def name_size(expr: ir.Expr) -> int:
    """What the long names of ``expr`` cost each time that ``expr`` is written."""
    return sum(_long(node) for node in ir.walk(expr))


def measure(expr: ir.Expr) -> tuple[int, int, int, int, int]:
    """The size of ``expr`` written out, the number of its nodes, the levels that it is
    nested, the length of its longest way from the top to a name or a number, and the
    characters of long names that it writes a second time (:func:`name_size`).

    A reader may put one tree into an equation at two places. Such a tree is one object
    here and is looked at once, so the time is that of the nodes and not that of the
    text they would write; the size counts it at every place. Nothing here calls
    itself, so the depth of the tree is never the depth of Python's own stack.
    """
    seen: dict[int, tuple[int, int, int, int]] = {}
    once = 0  # the long names of every node, each counted once
    stack = [expr]
    while stack:
        node = stack[-1]
        if id(node) in seen:
            stack.pop()
            continue
        children = node.children()
        waiting = [c for c in children if id(c) not in seen]
        if waiting:
            stack.extend(waiting)
            continue
        stack.pop()
        size, nested, longest, text = 1, 0, 0, _long(node)  # a name or a number: no level
        once += text
        for place, child in enumerate(children):
            child_size, child_nested, child_longest, child_text = seen[id(child)]
            # a + b + c is one row: the sum on the left of a sum is no level deeper
            same = place == 0 and isinstance(node, ir.Binary) and isinstance(child, ir.Binary)
            size += child_size
            text += child_text
            nested = max(nested, child_nested + (0 if same else 1))
            longest = max(longest, child_longest)
        seen[id(node)] = (size, nested, longest + _cost(node), text)
    size, nested, longest, text = seen[id(expr)]
    return size, len(seen), nested, longest, text - once


def check_depth(expr: ir.Expr, where: str, name: str, budget: Budget | None = None) -> None:
    """Refuse an equation that is nested deeper, or has a longer row of terms, than the
    engine compiles from a caller that is deep itself; the error names the variable.
    With ``budget``, what the equation writes a second time is counted for the file."""
    size, nodes, nested, longest, text = measure(expr)
    if nested > MAX_NESTED or longest > MAX_ROW:
        raise ParseError(
            msg("import_equation_deep", where=where, name=name, nested=MAX_NESTED, row=MAX_ROW)
        )
    if budget is not None and size - nodes > Sizes.FREE:  # a short argument is free
        budget.repeat(size - nodes - Sizes.FREE, where)
    if budget is not None and text:
        budget.write_text(text, where)


class Sizes:
    """The size of the trees that a reader builds for one equation, each looked at once.

    A function that writes an argument a second time is charged for it when its call is
    built (:meth:`charge`), before anything walks the tree that holds the argument
    twice."""

    #: The nodes that a function may add around its arguments without a charge.
    FREE = 16

    def __init__(self, budget: Budget):
        self.budget = budget
        # the nodes and the characters of long names; the node keeps its id alive
        self.sizes: dict[int, tuple[ir.Expr, int, int]] = {}

    def size(self, expr: ir.Expr) -> tuple[int, int]:
        stack = [expr]
        while stack:
            node = stack[-1]
            if id(node) in self.sizes:
                stack.pop()
                continue
            waiting = [c for c in node.children() if id(c) not in self.sizes]
            if waiting:
                stack.extend(waiting)
                continue
            stack.pop()
            inside = [self.sizes[id(c)] for c in node.children()]
            self.sizes[id(node)] = (
                node,
                1 + sum(size for _, size, _ in inside),
                _long(node) + sum(text for _, _, text in inside),
            )
        return self.sizes[id(expr)][1:]

    def charge(self, built: ir.Expr, args: Sequence[ir.Expr], where: str) -> None:
        """Count what ``built`` holds beyond its arguments ``args``, each once."""
        size, text = self.size(built)
        given = [self.size(a) for a in args]
        extra = size - sum(s for s, _ in given) - self.FREE
        if extra > 0:
            self.budget.repeat(extra, where)
        again = text - sum(t for _, t in given)
        if again > 0:
            self.budget.write_text(again, where)

    def clear(self) -> None:
        self.sizes.clear()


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
