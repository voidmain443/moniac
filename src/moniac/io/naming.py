"""Names of other tools as moniac identifiers.

Vensim and XMILE names may hold blanks and punctuation and ignore case; a moniac name is
an identifier. The readers keep a name as written where they can (``Teacup Temperature``
becomes ``Teacup_Temperature``) and number the names that would otherwise collide.
"""

from __future__ import annotations

import keyword
import re
import unicodedata

from .. import ir
from ..core import functions as F
from ..core.expr import reserved_kind

_FUNCTIONS = frozenset(name.upper() for name in (*F.BUILTINS, *F.PUBLIC_FUNCTIONS))


def is_function(name: str, translated: frozenset[str] = frozenset()) -> bool:
    """Whether ``name`` is, in any case, the name of a function of moniac or one of
    ``translated``, the functions that a reader translates. A call of such a name in a
    file means the function, so no table function that a reader names may have it
    (FN-CALL-1)."""
    return name.upper() in _FUNCTIONS or name.upper() in translated


class Used(set):
    """The identifiers given so far, in lower case, with the next number to try for each
    name: many names of one file can ask for the same identifier."""

    def __init__(self) -> None:
        super().__init__()
        self.next: dict[str, int] = {}


def canonical(name: str) -> str:
    """The form in which two names of a file are the same name.

    Case, quotes around the name, and the difference between blanks, line breaks
    (also written ``\\n``) and underscores do not count.
    """
    text = name.strip()
    if len(text) >= 2 and text[0] == text[-1] == '"':
        text = text[1:-1]
    text = text.replace("\\n", " ").replace("\\\\", "\\").replace('\\"', '"')
    return re.sub(r"[\s_]+", " ", text).strip().casefold()


def identifier(name: str, used: set[str], translated: frozenset[str] | None = None) -> str:
    """A moniac identifier for ``name`` that is not in ``used`` (compared without case).

    Characters that an identifier cannot hold become underscores; a name that starts with
    a digit gets ``v_`` in front; a Python keyword or a reserved name of moniac (``time``,
    ``dt``) gets an underscore at the end. With ``translated``, the names of the functions
    that the reader translates, the identifier is for a table function: a model calls
    its table before the function of the same name (FN-CALL-1), so the name of a function
    of moniac or of ``translated``, in any case, gets an underscore at the end as well.
    The result is added to ``used``.
    """
    text = name.strip().strip('"').replace("\\n", " ")
    base = re.sub(r"\W+", "_", unicodedata.normalize("NFKC", text))
    # a character that the pattern takes for part of a word and a name cannot hold, such
    # as the Tamil number ten: an underscore as well
    base = "".join(c if ("a" + c).isidentifier() else "_" for c in base).strip("_") or "var"
    if base[0].isdigit():
        base = "v_" + base
    if base.startswith("__"):
        base = base.lstrip("_") or "var"
    if keyword.iskeyword(base) or reserved_kind(base) is not None or not base.isidentifier():
        base = base + "_"
    if translated is not None and is_function(base, translated):
        base = base + "_"
    counts = used.next if isinstance(used, Used) else {}
    ident, i = base, counts.get(base.lower(), 2)
    while ident.lower() in used:
        ident, i = f"{base}_{i}", i + 1
    counts[base.lower()] = i
    used.add(ident.lower())
    return ident


def dotted(element: ir.Element) -> str | None:
    """A name with a dot in the equations of ``element``, or None.

    In moniac a dot in a name is the path of a variable of a module
    (``retailer.orders``). A file of another tool has no modules of moniac, so a reader
    never gives a model such a name: the names of a file become identifiers
    (:func:`identifier`), and an equation that still holds a name or a function with a
    dot is left out with an entry in the report.
    """
    trees = [element.equation, element.rate, *(case.equation for case in element.cases)]
    for tree in trees:
        if tree is None:
            continue
        for node in ir.walk(tree):
            if isinstance(node, ir.Name) and "." in node.id:
                return node.id
            if isinstance(node, ir.Call) and "." in node.func:
                return node.func
    return None
