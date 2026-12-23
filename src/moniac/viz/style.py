"""Colours, fonts and axis styling shared by all moniac charts.

The categorical palette is a colour-vision-deficiency-checked order of eight
hues; series take slots in order. Past eight lines a colour comes back with another
line style, so that no two lines of a chart look the same (:func:`line_look`), and
past :data:`MAX_LINES` a chart shows the first ones and says so. Text uses neutral inks, never series
colours.
"""

from __future__ import annotations

import warnings
from pathlib import Path

PALETTE = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
#: Solid, dashed and dotted: the line styles that tell lines of one colour apart.
LINE_STYLES = ["-", (0, (5, 2.2)), (0, (1.2, 1.6))]
#: The most lines that one axis shows: every colour in every line style.
MAX_LINES = len(PALETTE) * len(LINE_STYLES)
INK = "#191919"
INK_SECONDARY = "#666666"
GRID = "#e7e7e7"
AXIS = "#c2c2c2"
SURFACE = "#ffffff"
STATUS_CRITICAL = "#dc3c3d"


def line_look(i: int) -> dict:
    """The colour and the line style of the ``i``-th line of a chart, counted from 0 and
    below :data:`MAX_LINES`: the eight colours as solid lines, then dashed, then dotted."""
    style = LINE_STYLES[i // len(PALETTE)]
    cap = {"solid_capstyle": "round"} if style == "-" else {"dash_capstyle": "butt"}
    return {"color": PALETTE[i % len(PALETTE)], "linestyle": style, **cap}


KOREAN_FONTS = [
    "AppleGothic",
    "Apple SD Gothic Neo",
    "Malgun Gothic",
    "NanumGothic",
    "NanumBarunGothic",
    "Noto Sans KR",
    "Noto Sans CJK KR",
    "Noto Sans CJK JP",
    "Source Han Sans KR",
    "UnDotum",
    "Baekmuk Gulim",
]

_font_checked = False
_warned = False


def has_hangul(*texts) -> bool:
    for t in texts:
        if t is None:
            continue
        for ch in str(t):
            o = ord(ch)
            if 0xAC00 <= o <= 0xD7A3 or 0x1100 <= o <= 0x11FF or 0x3130 <= o <= 0x318F:
                return True
    return False


def _font_has_hangul(path: str) -> bool:
    try:
        from matplotlib.ft2font import FT2Font

        return 0xAC00 in FT2Font(path).get_charmap()
    except Exception:  # pragma: no cover - font loading problems
        return False


#: Font files that come with the package. A wheel from PyPI has none; the wheel of the
#: JupyterLite site carries one Korean font (``scripts/build_docs.py`` adds it), because
#: a browser kernel has no installed fonts.
SHIPPED_FONTS = Path(__file__).parent / "fonts"
_shipped: str | None = None


def shipped_font() -> str | None:
    """Register the font files in ``moniac/viz/fonts`` with matplotlib, once.

    Returns the family of the first one with Hangul glyphs, or None when the package
    carries no font.
    """
    global _shipped
    if _shipped is None:
        from matplotlib import font_manager

        _shipped = ""
        files = sorted(SHIPPED_FONTS.glob("*.[ot]tf")) if SHIPPED_FONTS.is_dir() else []
        for path in files:
            font_manager.fontManager.addfont(str(path))
            if not _shipped and _font_has_hangul(str(path)):
                _shipped = font_manager.FontProperties(fname=str(path)).get_name()
    return _shipped or None


def use_korean_font(font: str | None = None) -> str | None:
    """Make matplotlib draw Korean text.

    ``font`` may be a font family name or a path to a ``.ttf``/``.otf`` file.
    Without an argument the first installed Korean font is used. Returns the
    family name, or None if no Korean font was found.
    """
    import matplotlib as mpl
    from matplotlib import font_manager

    global _font_checked
    family = None
    if font and (font.endswith((".ttf", ".otf", ".ttc"))):
        font_manager.fontManager.addfont(font)
        family = font_manager.FontProperties(fname=font).get_name()
    elif font:
        family = font
    else:
        family = korean_font()
    if family is None:
        return None
    current = list(mpl.rcParams.get("font.family", []))
    mpl.rcParams["font.family"] = [family] + [f for f in current if f != family]
    mpl.rcParams["axes.unicode_minus"] = False
    _font_checked = True
    return family


_fallback: str | None = None


def korean_font() -> str | None:
    """The first installed font family with Hangul glyphs, or None.

    Where no Korean font is installed, as in a browser kernel, the font that comes with
    the package is used (see :func:`shipped_font`).
    """
    from matplotlib import font_manager

    shipped = shipped_font()
    names = {f.name for f in font_manager.fontManager.ttflist}
    return next((f for f in KOREAN_FONTS if f in names), None) or shipped


def ensure_font(*texts) -> None:
    """Let every chart draw Hangul.

    A Korean font, when one is installed, is appended to ``font.family`` as a
    fallback: Latin text keeps the user's font and Hangul glyphs come from the
    Korean font. Warns once if Hangul is needed and no Korean font exists.
    """
    global _fallback, _warned
    import matplotlib as mpl

    if _fallback is None:
        _fallback = korean_font() or ""
    family = list(mpl.rcParams.get("font.family", []))
    if _fallback and _fallback not in family:
        mpl.rcParams["font.family"] = family + [_fallback]
    if not _fallback and has_hangul(*texts) and not _warned and not _font_checked:
        from ..i18n import msg

        warnings.warn(msg("font_missing"), stacklevel=3)
        _warned = True


def sync_fonts(fig) -> None:
    """Give text created before :func:`ensure_font` (e.g. by ``plt.subplots``) the fallback."""
    import matplotlib as mpl
    from matplotlib.text import Text

    family = list(mpl.rcParams.get("font.family", []))
    if not _fallback:
        return
    for text in fig.findobj(Text):
        current = text.get_fontfamily()
        if _fallback not in current and has_hangul(text.get_text()):
            text.set_fontfamily(list(current) + [_fallback] if current else family)


def style_axes(ax) -> None:
    """Recessive axes: hairline horizontal grid, light baseline, grey tick labels."""
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(AXIS)
        ax.spines[side].set_linewidth(1)
    ax.tick_params(colors=INK_SECONDARY, labelcolor=INK_SECONDARY, length=0, pad=6)
    ax.grid(axis="y", color=GRID, linewidth=1, linestyle="-")
    ax.grid(axis="x", visible=False)
    ax.set_axisbelow(True)
    ax.title.set_color(INK)
    ax.xaxis.label.set_color(INK_SECONDARY)
    ax.yaxis.label.set_color(INK_SECONDARY)
    _readable_numbers(ax)


def _readable_numbers(ax) -> None:
    """Large or tiny values get SI prefixes (25M, 3k) instead of a '1e7' offset."""
    from matplotlib.ticker import EngFormatter

    lo, hi = ax.get_ylim()
    top = max(abs(lo), abs(hi))
    if top >= 1e5:
        ax.yaxis.set_major_formatter(EngFormatter(sep=""))
    else:
        ax.ticklabel_format(axis="y", style="plain", useOffset=False)
