"""Text in a diagram: the width of a label, its lines, and numbers and names as SVG text."""

from __future__ import annotations

import html


def text_width(text, size: float = 12.0) -> float:
    """Approximate width of ``text`` in pixels; Hangul and CJK are about one em wide."""
    w = 0.0
    for ch in str(text):
        o = ord(ch)
        if 0x1100 <= o <= 0x11FF or 0x3130 <= o <= 0x318F or 0xAC00 <= o <= 0xD7A3:
            w += 0.94
        elif 0x2E80 <= o <= 0x9FFF:
            w += 1.0
        elif ch in " .,:;'|!il()[]":
            w += 0.32
        elif ch.isupper() or ch in "mwMW@%&":
            w += 0.72
        else:
            w += 0.56
    return w * size


def wrap(text, width: float = 118.0, size: float = 12.0) -> list[str]:
    """Split a label into at most three lines no wider than ``width``."""
    words = str(text).split()
    if not words:
        return [str(text)]
    lines: list[str] = []
    cur = ""
    for word in words:
        trial = f"{cur} {word}".strip()
        if cur and text_width(trial, size) > width:
            lines.append(cur)
            cur = word
        else:
            cur = trial
    lines.append(cur)
    if len(lines) > 3:
        lines = lines[:2] + [" ".join(lines[2:])]
    return lines


def display_label(model, name: str, lang: str | None = None) -> str:
    """The label shown in a diagram: the model's label, or the name with spaces."""
    text = model.label(name, lang) if model is not None else name
    return text.replace("_", " ") if text == name else text


def esc(text) -> str:
    """``text`` escaped for SVG text and attribute values."""
    return html.escape(str(text), quote=True)


def num(v: float) -> str:
    """A coordinate as SVG text: one decimal, without trailing zeros."""
    return f"{v:.1f}".rstrip("0").rstrip(".") if abs(v) < 1e6 else f"{v:.0f}"
