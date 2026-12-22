"""The diagram a call returns."""

from __future__ import annotations

from .text import esc as _esc


class Sketch:
    """A diagram in system dynamics notation. Displays in Jupyter; saves as SVG or HTML."""

    def __init__(self, svg: str, title: str | None = None, positions=None, kind: str = "sfd"):
        self.svg = svg
        self.title = title
        self.positions = dict(positions or {})
        self.kind = kind

    def _repr_svg_(self) -> str:
        return self.svg

    def save(self, path) -> None:
        """Save as ``.svg`` or as a standalone ``.html`` page."""
        from pathlib import Path

        p = Path(path)
        if p.suffix.lower() in (".html", ".htm"):
            title = _esc(self.title or "moniac")
            text = (
                f"<!DOCTYPE html>\n<html><head><meta charset='utf-8'><title>{title}</title></head>"
                f"<body style='margin:24px'>\n{self.svg}\n</body></html>\n"
            )
        else:
            text = '<?xml version="1.0" encoding="UTF-8"?>\n' + self.svg + "\n"
        p.write_text(text, encoding="utf-8")

    def __repr__(self) -> str:
        return f"<Sketch {self.kind}: {self.title or ''} ({len(self.positions)} variables)>"
