"""What a reader was given: the path of a file, or the text of a model.

A model is text that people share, and text must not be able to name a file to read. So
whether a string is a path or text never depends on the files that exist: each reader
says what the text of its format looks like, anything else is a path, and ``text=``
is text whatever it holds.
"""

from __future__ import annotations

import errno
from collections.abc import Callable
from pathlib import Path

from ..i18n import msg

NOT_GIVEN = object()


def read_source(
    path_or_text,
    text,
    *,
    reader: str,
    is_text: Callable[[str], bool],
    no_file: str,
) -> tuple[str | bytes, Path | None]:
    """The text of the model and None, or the bytes of a file and its path.

    ``reader`` is the name of the function for its error messages, ``is_text`` says
    whether a string is the text of a model, and ``no_file`` is the message for a path
    without a file. Bytes are the contents of a file that the caller has read already.
    """
    if text is not None:
        if path_or_text is not NOT_GIVEN:
            raise TypeError(f"{reader}() takes a path or text=, not both")
        return text if isinstance(text, bytes) else str(text), None
    if path_or_text is NOT_GIVEN:
        raise TypeError(f"{reader}() needs the path of a file or text=")
    if isinstance(path_or_text, bytes):
        return path_or_text, None
    if isinstance(path_or_text, str) and is_text(path_or_text):
        return path_or_text, None
    path = Path(path_or_text)
    try:
        return path.read_bytes(), path
    except (OSError, ValueError) as exc:
        # no such file, or a name that no file can have (too long, a zero byte): this is
        # what one line of model text looks like, so the message says how to pass text
        missing = isinstance(exc, (FileNotFoundError, ValueError)) or exc.errno in (
            errno.ENAMETOOLONG,
            errno.EINVAL,
        )
        if not missing:
            raise
        shown = str(path_or_text)
        shown = shown if len(shown) <= 80 else shown[:77] + "..."
        raise FileNotFoundError(msg(no_file, path=shown)) from None
