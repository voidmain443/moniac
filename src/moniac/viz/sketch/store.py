"""Saved layouts: where the studio writes one, and the positions a diagram starts from."""

from __future__ import annotations

import math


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
    raw = model.meta.get("layout") or {}
    try:
        data = json.loads(Path(path or layout_file(model)).read_text(encoding="utf-8"))
        raw = {**raw, **(data.get("positions") or {})}
    except (OSError, ValueError, AttributeError):
        pass
    for name, xy in raw.items():
        try:
            x, y = float(xy[0]), float(xy[1])
        except (TypeError, ValueError, IndexError):
            continue
        if name in model.elements and math.isfinite(x) and math.isfinite(y):
            out[name] = (x, y)
    return out
