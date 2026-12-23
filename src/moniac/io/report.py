"""The import report: what a reader skipped, changed or ignored.

``mn.read_xmile`` and ``mn.read_vensim`` record every place where the model they return
differs from the file, in ``model.meta["import"]``::

    m = mn.read_xmile("model.stmx")
    for entry in m.meta["import"]["entries"]:
        print(entry["action"], entry["where"], mn.i18n.pick(entry["message"]))

The report is plain data (it is saved with the model): ``format`` (``"xmile"`` or
``"vensim"``) and ``entries``, a list of dictionaries with

``action``
    ``"skipped"``: a part of the model that moniac cannot represent was left out, so the
    model may compute something else than the file, or may not run. ``"changed"``: the
    part was rewritten with the same meaning (a name made into an identifier, a
    non-negative flow written with ``MAX``). ``"ignored"``: presentation that is not part
    of the model, such as the diagram layout.
``what``
    A short code for the construct (``"array"``, ``"module"``, ``"non_negative_outflow"``).
``where``
    The place in the file: ``"line 12"`` for Vensim, an XML path for XMILE.
``name``
    The element concerned, as the file names it, or None. A name of more than 400
    characters, the most that a message shows of a name, is shortened (:func:`kept`).
``message``
    One sentence, in English and Korean.

With ``strict=True`` a reader raises :class:`~moniac.ParseError` when the report has a
``"skipped"`` entry.
"""

from __future__ import annotations

from typing import Any

from ..core.dims import shown_text
from ..errors import ParseError
from ..i18n import LONGEST_VALUE, MESSAGES, msg, pick

#: The actions of a report entry.
ACTIONS = ("skipped", "changed", "ignored")


def kept(name: str) -> str:
    """``name`` as an entry of the report and a path of the XMILE reader keep it: whole up
    to :data:`~moniac.i18n.LONGEST_VALUE` characters, the most that a message shows of a
    name, and shortened beyond. A file can repeat one long name in many entries and
    paths, which would otherwise hold the whole name as many times."""
    return name if len(name) <= LONGEST_VALUE else shown_text(name, LONGEST_VALUE)


class ImportReport:
    """Collects the entries of one import (see the module's description)."""

    def __init__(self, format: str, *, strict: bool = False):
        self.format = format
        self.strict = strict
        self.entries: list[dict[str, Any]] = []

    def add(self, action: str, what: str, where: str, name: str | None = None, **params) -> None:
        """Record one entry; its message is ``import_<what>`` of :mod:`moniac.i18n`."""
        key = f"import_{what}"
        shown = "" if name is None else name
        message = {lang: msg(key, language=lang, name=shown, **params) for lang in MESSAGES[key]}
        kept_name = None if name is None else kept(name)
        self.entries.append(
            {"action": action, "what": what, "where": where, "name": kept_name, "message": message}
        )

    def skipped(self, what: str, where: str, name: str | None = None, **params) -> None:
        """A part of the model that was left out."""
        self.add("skipped", what, where, name, **params)

    def changed(self, what: str, where: str, name: str | None = None, **params) -> None:
        """A part that was rewritten with the same meaning."""
        self.add("changed", what, where, name, **params)

    def ignored(self, what: str, where: str, name: str | None = None, **params) -> None:
        """Presentation that is not part of the model."""
        self.add("ignored", what, where, name, **params)

    def check(self) -> None:
        """Raise :class:`~moniac.ParseError` when ``strict`` and something was skipped."""
        if not self.strict:
            return
        lost = [e for e in self.entries if e["action"] == "skipped"]
        if lost:
            # an entry holds a name of up to 400 characters and the place in the file; the
            # error shows the first entries, each shortened, and says how many more there are
            shown = [f"{shown_text(e['where'])}: {shown_text(msg_text(e), 250)}" for e in lost[:3]]
            if len(lost) > len(shown):
                shown.append(msg("import_strict_more", count=len(lost) - len(shown)))
            raise ParseError(msg("import_strict", count=len(lost), details="; ".join(shown)))

    def as_meta(self) -> dict[str, Any]:
        """The report as the value of ``model.meta["import"]``."""
        return {"format": self.format, "entries": [dict(e) for e in self.entries]}


def msg_text(entry: dict[str, Any]) -> str:
    """The message of a report entry in the current language."""
    return pick(entry["message"]) or ""
