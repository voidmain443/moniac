"""Causal loop diagrams (CLD) written as text — for thought experiments.

A CLD is the qualitative first step: which variables push which, and in
which direction. Write one link per line::

    interest_rate -> investment (-)
    investment -> income (+)
    income -> consumption (+)
    consumption -> income (+)
    income -> interest_rate (+, delay)

Polarity may be written ``(+)``, ``(-)``, ``+``, ``-`` or ``: +``. Add
``delay``, ``||`` or the Korean ``지연`` to mark a delay. Names may contain spaces
and may be Korean. Lines starting with ``#`` are comments.

:func:`cld` returns a :class:`CLD` that lists its loops (R = reinforcing,
B = balancing) and draws itself as a Mermaid diagram in Jupyter.
"""

from __future__ import annotations

import re

import pandas as pd

from ..errors import ParseError, shown_text
from ..i18n import msg
from ._facade import CLDFacade

_ARROW_RE = re.compile(r"->|→|⟶")
_DELAY_RE = re.compile(r"(?:\|\||delay|지연)\Z", re.IGNORECASE)
_SIGNS = "+-−±?"


def _split_arrow(line: str) -> tuple[str, str] | None:
    """What stands before and after the first arrow of ``line``, or None without one.

    An arrow is ``→``, ``⟶`` or any number of hyphens and a ``>``.
    """
    m = _ARROW_RE.search(line)
    if m is None:
        return None
    before = line[: m.start()]
    if m.group() == "->":
        before = before.rstrip("-")
    return before.strip(), line[m.end() :].strip()


def _split_mark(text: str) -> tuple[str, str | None, bool]:
    """The target of a link, the text of its polarity and whether a word marks a delay:
    ``("income", "+", True)`` for ``income (+) delay``.

    ``text`` is what follows the arrow, without blanks at its ends. The polarity is text
    in brackets, text after a colon or a sign after a blank, and the target ends where the
    first of them begins. Each is looked for from the end of the text or with one search,
    so a line takes time in proportion to its length, whatever stands in it.
    """
    word = _DELAY_RE.search(text[-5:])
    rest = text[: len(text) - len(word.group())].rstrip() if word else text
    # where the target ends, the polarity, and whether the word at the end is apart from it
    found: list[tuple[int, str | None, bool]] = [(len(rest), None, bool(word))]
    if rest.endswith(")"):
        start = rest.find("(", rest.rfind(")", 0, -1) + 1)
        if start >= 0:
            found.append((start, rest[start + 1 : -1], bool(word)))
    if len(rest) > 1 and rest[-1] in _SIGNS and rest[-2].isspace():
        found.append((len(rest) - 1, rest[-1], bool(word)))
    colon = text.find(":")
    if 0 <= colon < len(text) - 1:  # everything after the colon, a delay included
        found.append((colon, text[colon + 1 :].lstrip(), False))
    end, mark, delay = min(found, key=lambda f: f[0])
    return text[:end].rstrip(), mark, delay


def _polarity(text: str | None) -> tuple[str, bool]:
    if not text:
        return "+", False
    t = text.strip()
    delay = bool(re.search(r"\|\||delay|지연", t, re.IGNORECASE))
    t = t.replace("−", "-")
    if t.startswith("+/-") or t.startswith("±"):
        return "±", delay
    for ch in t:
        if ch in "+-?":
            return ch if ch != "?" else "?", delay
    return "+", delay


class CLD(CLDFacade):
    """A causal loop diagram: named variables joined by signed links."""

    def __init__(self, links: list[dict] | None = None, title: str | None = None):
        self.links: list[dict] = list(links or [])
        self.title = title
        self._label = None  # the label of a variable, when the diagram comes from a model

    @classmethod
    def from_text(cls, text: str, title: str | None = None) -> CLD:
        """Read a diagram from text; same as :func:`moniac.cld`."""
        from .parser import split_document

        front, numbered, cld_blocks, had_fences = split_document(text)
        if had_fences:
            numbered = [ln for block in cld_blocks for ln in block]
            if not numbered:
                raise ParseError(msg("parse_no_blocks").replace("sd", "cld"))
        links = []
        for line_no, raw in numbered:
            line = raw.split("#", 1)[0].strip()
            if not line:
                continue
            parts = _split_arrow(line)
            if parts is None:
                raise ParseError(
                    msg("parse_line", line=line_no, text=shown_text(raw)), line=line_no
                )
            src = parts[0]
            dst, mark, delay = _split_mark(parts[1])
            pol, d2 = _polarity(mark)
            if not src or not dst:
                raise ParseError(
                    msg("parse_line", line=line_no, text=shown_text(raw)), line=line_no
                )
            links.append({"source": src, "target": dst, "polarity": pol, "delayed": delay or d2})
        return cls(links, title=title or (front.get("title") if isinstance(front, dict) else None))

    @classmethod
    def from_model(cls, model, **kwargs) -> CLD:
        """The causal structure of a quantitative model (constants left out)."""
        table = model.links(**kwargs)
        keep = {n for n, e in model.elements.items() if e.kind in ("stock", "flow", "aux")}
        rows = [r for r in table.to_dict("records") if r["source"] in keep and r["target"] in keep]
        made = cls(rows, title=model.title)
        made._label = model.label
        return made

    def label(self, name: str, lang: str | None = None) -> str:
        """The text a drawing shows for a variable.

        In a diagram made from a model it is the label of the variable in ``lang`` (the
        current language when none is given), as in the stock-and-flow diagram. A diagram
        written as text shows its names. ``variables``, ``table()`` and ``loops()`` keep
        the names in either case.
        """
        return name if self._label is None else str(self._label(name, lang))

    # ------------------------------------------------------------------
    @property
    def variables(self) -> list[str]:
        """Variable names in the order they first appear."""
        ends = (n for link in self.links for n in (link["source"], link["target"]))
        return list(dict.fromkeys(ends))

    def table(self) -> pd.DataFrame:
        """The links: source, target, polarity and whether they are delayed."""
        return pd.DataFrame(self.links, columns=["source", "target", "polarity", "delayed"])

    def loops(self) -> pd.DataFrame:
        """Feedback loops with their polarity (R = reinforcing, B = balancing)."""
        from ..analysis.loops import loops_from_links

        frame = loops_from_links(self.table())
        if "stocks" in frame.columns:
            frame = frame.drop(columns=["stocks"])
        return frame

    def __repr__(self) -> str:
        return f"<CLD: {len(self.variables)} variables, {len(self.links)} links>"


def cld(text: str, title: str | None = None) -> CLD:
    """Read a causal loop diagram from text (see module docs for the syntax)."""
    return CLD.from_text(text, title=title)
