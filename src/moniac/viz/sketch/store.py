"""Saved layouts: where the studio writes one, and the positions a diagram starts from."""

from __future__ import annotations

import math

_LAYOUT_BYTES = 5_000_000  # a layout of ten thousand variables takes a tenth of this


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
    file (``path``, by default :func:`layout_file`)."""
    import json
    from pathlib import Path

    out: dict[str, tuple[float, float]] = {}
    written = model.meta.get("layout")
    raw = dict(written) if isinstance(written, dict) else {}  # anything else is no layout
    file = Path(path or layout_file(model))
    try:
        # An ordinary file of a layout's size: a folder from someone else may hold a link
        # under this name, to a file that is not a layout or that never ends
        if file.is_file() and not file.is_symlink() and file.stat().st_size <= _LAYOUT_BYTES:
            data = json.loads(file.read_text(encoding="utf-8"))
            saved = data.get("positions") if isinstance(data, dict) else None
            if isinstance(saved, dict):
                raw.update(saved)
    except (OSError, ValueError):
        pass
    for name, xy in raw.items():
        try:
            x, y = float(xy[0]), float(xy[1])
        except (TypeError, ValueError, IndexError):
            continue
        if name in model.elements and math.isfinite(x) and math.isfinite(y):
            out[name] = (x, y)
    return out
