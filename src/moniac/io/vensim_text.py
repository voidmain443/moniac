"""The text of Vensim macros: the line that opens one, and names as Vensim writes them."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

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
_HEADER = re.compile(rf'(\s*{QUOTED}\s*|[^()"{{}}~|]*)\(((?:{QUOTED}|[^()"{{}}~|])*)\)', re.DOTALL)
OPERATOR = r":\s*(?:AND|OR|NOT|NA)\s*:"
_OPEN = re.compile(r"\s*\(")
_PIECE = re.compile(rf"{QUOTED}|[^\"]", re.DOTALL)
# A name that Vensim reads without quotes, in the form of canonical()
PLAIN_NAME = re.compile(r"[^\W\d][\w$']*+(?: [\w$']++)*+")
# Vensim writes these two with a blank before the N; moniac's names are DELAYN and SMOOTHN
_ORDER_N = re.compile(r"(?<![\w\"])(DELAY|SMOOTH)[ \t]+N(?=[ \t]*\()", re.IGNORECASE)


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


def split_outside(text: str, separator: str) -> list[str]:
    """``text`` cut at every ``separator`` outside quotes and square brackets."""
    parts: list[list[str]] = [[]]
    depth = 0
    for m in _PIECE.finditer(text):
        piece = m.group()
        depth += (piece == "[") - (piece == "]")
        if piece == separator and depth == 0:
            parts.append([])
        else:
            parts[-1].append(piece)
    return ["".join(p) for p in parts]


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
    sides = split_outside(body, ":")
    if not name or len(sides) > 2:
        raise wrong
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


def check_plain(name: str, line: int) -> None:
    """Refuse a name without quotes that no equation could write."""
    if not name.startswith('"') and not PLAIN_NAME.fullmatch(canonical(name)):
        raise ParseError(msg("vensim_name_quotes", line=line, name=shown_text(name)), line)


def called(text: str, end: int) -> bool:
    """Whether a parenthesis follows the place ``end`` of ``text``."""
    return _OPEN.match(text, end) is not None
