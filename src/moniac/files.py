"""Reading the text of a model file that moniac wrote or that a person typed."""

from __future__ import annotations

from pathlib import Path

from .errors import ParseError
from .i18n import msg


def read_utf8(path: Path) -> str:
    """The text of the file ``path``, which is in UTF-8, with or without the mark of the
    encoding at its start. Bytes that are no UTF-8 are a :class:`~moniac.ParseError` that
    names the file."""
    try:
        text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        raise ParseError(msg("not_utf8", path=str(path))) from None
    return text.removeprefix("\ufeff")
