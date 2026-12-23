"""Saved layouts: where the studio writes one, and the positions a diagram starts from."""

from __future__ import annotations

from collections.abc import Mapping
from numbers import Real

from ...errors import shown_text
from ...i18n import msg

_LAYOUT_BYTES = 5_000_000  # a layout of ten thousand variables takes a tenth of this

#: The largest coordinate of a position, to each side of the origin (LANG-FM-5). The
#: largest diagram that moniac lays out itself, a circle of ten thousand variables,
#: reaches 340,000.
MAX_POSITION = 500_000


def position(value) -> tuple[float, float] | None:
    """``value`` as a position, or None when it is none (LANG-FM-5): a position is a pair
    of finite numbers from -:data:`MAX_POSITION` to :data:`MAX_POSITION`."""
    if isinstance(value, (str, bytes, Mapping, set, frozenset)):
        return None
    try:
        x, y = value
    except (TypeError, ValueError):
        return None
    for v in (x, y):
        # compared before it becomes a double: a whole number may be too large for one
        if isinstance(v, bool) or not isinstance(v, Real) or not abs(v) <= MAX_POSITION:
            return None
    return float(x), float(y)


def given_positions(positions) -> dict[str, tuple[float, float]]:
    """The ``positions`` that a program gives, checked: one that is no position is a
    ``ValueError`` that names the variable."""
    if positions is None:
        return {}
    if not isinstance(positions, Mapping):
        raise ValueError(msg("positions_type", text=shown_text(repr(positions))))
    out = {}
    for name, value in positions.items():
        xy = position(value)
        if xy is None:
            raise ValueError(bad_position(name, value))
        out[name] = xy
    return out


def bad_position(name, value, language: str | None = None) -> str:
    """The message for a value that is no position."""
    return msg(
        "position_bad",
        language=language,
        name=shown_text(name),
        limit=MAX_POSITION,
        text=shown_text(repr(value)),
    )


def layout_file(model):
    """Where the studio saves a model's layout: ``<model>.layout.json`` next to the model
    file, or in the working folder for a model from the built-in library.

    The place comes from :attr:`Model.path`, which only the file reader sets, never from
    the model's front matter; a model name is reduced to a plain file name first.
    """
    import re
    from pathlib import Path

    package = Path(__file__).resolve().parents[2]  # src/moniac
    path = getattr(model, "path", None)
    if path is not None:
        p = Path(path).resolve()
        if package not in p.parents:
            return p.with_name(p.stem + ".layout.json")
    stem = re.sub(r"[^\w.-]+", "_", str(model.name)).strip("._") or "model"
    return Path.cwd() / f"{stem}.layout.json"


def saved_positions(model, path=None) -> dict[str, tuple[float, float]]:
    """Positions from the model's front matter (``layout:``) and from its saved layout
    file (``path``, by default :func:`layout_file`). What is no position is left out."""
    import json
    from pathlib import Path

    tables = [model.meta.get("layout")]
    file = Path(path or layout_file(model))
    try:
        # An ordinary file of a layout's size: a folder from someone else may hold a link
        # under this name, to a file that is not a layout or that never ends
        if file.is_file() and not file.is_symlink() and file.stat().st_size <= _LAYOUT_BYTES:
            data = json.loads(file.read_text(encoding="utf-8"))
            tables.append(data.get("positions") if isinstance(data, dict) else None)
    except (OSError, ValueError, RecursionError):  # a file that does not read is no layout
        pass
    out: dict[str, tuple[float, float]] = {}
    for table in tables:  # the file after the front matter, so that it wins
        for name, value in table.items() if isinstance(table, dict) else ():
            xy = position(value) if name in model.elements else None
            if xy is not None:
                out[name] = xy
    return out
