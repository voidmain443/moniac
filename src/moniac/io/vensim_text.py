"""The text of Vensim macros: the line that opens one, and names as Vensim writes them."""

from __future__ import annotations

import re
from collections.abc import Container, Iterator
from dataclasses import dataclass, field

from ..core import functions as F
from ..core.dims import shown_text
from ..core.expr import join_multiword
from ..errors import ParseError
from ..i18n import msg
from .naming import canonical
from .vensim_arrays import split_name

# The repetitions are possessive (``*+``, ``++``), as in io/vensim.py: Python's ``re`` keeps
# memory for every repetition of a group unless it is told that it will not come back
QUOTED = r'"[^"\\]*+(?:\\.[^"\\]*+)*+"'
WORDS = r"[\w$']++(?:[ \t]++[\w$']++)*+"
_DIRECTIVE = re.compile(r":\s*(?:MACRO|END\s+OF\s+MACRO)\s*:", re.IGNORECASE)
_HEADER = re.compile(
    rf'(\s*+{QUOTED}\s*+|[^()"{{}}~|]*+)\(((?:{QUOTED}|[^()"{{}}~|]++)*+)\)', re.DOTALL
)
OPERATOR = r":\s*(?:AND|OR|NOT|NA)\s*:"
_OPEN = re.compile(r"\s*\(")
# What decides where a list of names is cut; a quote alone closes nothing
_CUT = re.compile(rf'{QUOTED}|[\[\]":,]', re.DOTALL)
# A name that Vensim reads without quotes, in the form of canonical()
PLAIN_NAME = re.compile(r"[^\W\d][\w$']*+(?: [\w$']++)*+")
# Vensim writes these two with a blank before the N; moniac's names are DELAYN and SMOOTHN
# (an underscore is the same as a blank in a name of Vensim)
_ORDER_N = re.compile(r"(?<![\w\"])(DELAY|SMOOTH)[ \t_]+N(?=[ \t]*\()", re.IGNORECASE)
# What separates the words of a name
_BETWEEN = re.compile(r"[ \t_]+")
# Words of Python's expressions that Vensim's do not have: no part of a function's name
_PYTHON_WORDS = frozenset({"if", "else", "and", "or", "not"})


#: The most parameters of one macro, those that the reader adds included.
MAX_MACRO_PARAMS = 100
#: The functions that the reader reads itself and moniac does not have. As the name of a
#: function of moniac, none of them is the identifier of a table or of a macro.
READER_FUNCTIONS = frozenset({"GAME"})


def spelled(text: str) -> str:
    """``text`` with Vensim's function names that hold blanks written as moniac's."""
    return join_multiword(_ORDER_N.sub(lambda m: m.group(1) + "N", text))


@dataclass
class Directive:
    """A line ``:MACRO: NAME(ins : outs)``, or ``:END OF MACRO:`` with ``end`` set."""

    name: str = ""
    ins: tuple[str, ...] = ()  # in the form of canonical(), as the outputs
    outs: tuple[str, ...] = ()
    written: dict[str, str] = field(default_factory=dict)  # the names as the file has them
    subscripts: bool = False  # a parameter of the header has subscripts
    end: bool = False


def places_outside(text: str, separator: str) -> Iterator[int]:
    """The places of ``separator``, a comma or a colon, outside quotes and square brackets
    of ``text``. A quote that closes nothing is a :class:`ValueError`."""
    depth = 0
    for m in _CUT.finditer(text):
        piece = m.group()
        if piece == '"':
            raise ValueError(piece)
        depth += (piece == "[") - (piece == "]")
        if piece == separator and depth == 0:
            yield m.start()


def split_outside(text: str, separator: str) -> list[str]:
    """``text`` cut at :func:`places_outside`."""
    out, pos = [], 0
    for place in places_outside(text, separator):
        out.append(text[pos:place])
        pos = place + 1
    return [*out, text[pos:]]


def joined_lines(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"\\\s*\n", " ", text)).strip()


def has_brackets(text: str) -> bool:
    """Whether ``text`` has a square bracket outside quotes."""
    return "[" in text and "[" in re.sub(QUOTED, "", text)


def read_directive(text: str, start: int, line: int) -> tuple[Directive, int] | None:
    """The line of a macro at ``start`` and the place after it, or None for other text."""
    mark = _DIRECTIVE.match(text, start)
    if mark is None:
        return None
    if "END" in mark.group().upper():
        return Directive(end=True), mark.end()
    head = _HEADER.match(text, mark.end())
    wrong = ParseError(
        msg("vensim_macro_header", line=line, text=shown_text(text[start : start + 80])), line
    )
    if head is None:
        raise wrong
    name, body = joined_lines(head.group(1)), joined_lines(head.group(2))
    if not name or sum(1 for _ in places_outside(body, ":")) > 1:
        raise wrong
    sides = split_outside(body, ":")
    # counted before a list of the names is made
    if sum(1 + sum(1 for _ in places_outside(side, ",")) for side in sides) > MAX_MACRO_PARAMS + 1:
        raise too_many_parameters(name, line)
    lists = [
        [n.strip() for n in split_outside(side, ",")] if side.strip() else [] for side in sides
    ]
    subscripts = has_brackets(body)
    if subscripts:
        lists = [[split_name(n, line)[0] for n in names] for names in lists]
    if len(sides) == 2 and not lists[1]:
        raise wrong
    written: dict[str, str] = {}
    for n in (name, *(n for names in lists for n in names)):
        if not canonical(n):
            raise wrong
        check_plain(n, line)
        written.setdefault(canonical(n), n)
    ins, outs = (tuple(map(canonical, names)) for names in (lists[0], lists[-1]))
    outs = outs if len(lists) == 2 else ()
    return Directive(name, ins, outs, written, subscripts), head.end()


def too_many_parameters(macro: str, line: int) -> ParseError:
    shown = shown_text(macro)
    return ParseError(
        msg("vensim_macro_params", line=line, name=shown, limit=MAX_MACRO_PARAMS), line
    )


def check_plain(name: str, line: int) -> None:
    """Refuse a name without quotes that no equation could write."""
    if not name.startswith('"') and not PLAIN_NAME.fullmatch(canonical(name)):
        raise ParseError(msg("vensim_name_quotes", line=line, name=shown_text(name)), line)


#: The most words that the name of a function in a Vensim file has. The longest names of
#: Vensim have four (``GET DATA BETWEEN TIMES``); more words are text without operators.
MAX_FUNCTION_WORDS = 6


def function_name(words: str, variables: Container[str] = ()) -> str:
    """``words``, which a parenthesis follows and which name nothing of the file, as the
    name of one function: ``VECTOR REORDER`` is ``VECTOR_REORDER``, a function that moniac
    may lack and that the first run then names.

    Text that lacks an operator between two names stays as it is, and is an equation with
    a syntax error: a number or a variable of the file in front (``variables`` has their
    names in the form of :func:`canonical`), a word that is an operator in Python, more
    than :data:`MAX_FUNCTION_WORDS` words.
    """
    parts = [p for p in _BETWEEN.split(words) if p]
    if len(parts) < 2:
        return words
    joined = "_".join(parts)
    if joined.upper() in F.PUBLIC_FUNCTIONS:
        return joined
    if (
        " " not in words
        and "\t" not in words
        or not parts[0][0].isalpha()
        or len(parts) > MAX_FUNCTION_WORDS  # asked before the names in front are made
        or any(canonical(" ".join(parts[:n])) in variables for n in range(1, len(parts)))
        or not _PYTHON_WORDS.isdisjoint(parts)
        or not joined.isidentifier()
    ):
        return words
    return joined


# A function whose arguments, up to the first text in quotes, hold no other call. It is
# looked for where a word begins: from each letter of a long name, the rest is read again
_TEXT_ARGUMENT = re.compile(r"(?<!\w)([^\W\d]\w*+)[ \t]*+\([^()']*+'")


def text_argument(text: str) -> str | None:
    """The function of ``text`` that gets a text in quotes (``GET DIRECT CONSTANTS('a.xls',
    'tab', 'B2')``, ``MESSAGE('done', 1)``), or None. An equation of moniac holds no text."""
    m = _TEXT_ARGUMENT.search(text) if "'" in text else None
    return None if m is None else m.group(1).replace("_", " ").strip() or m.group(1)


def called(text: str, end: int) -> bool:
    """Whether a parenthesis follows the place ``end`` of ``text``."""
    return _OPEN.match(text, end) is not None
