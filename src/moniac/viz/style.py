"""Colours, fonts and axis styling shared by all moniac charts.

The categorical palette is a colour-vision-deficiency-checked order of eight
hues; series take slots in order and are never cycled (past eight series the
plot switches to small multiples). Text uses neutral inks, never series
colours.
"""

from __future__ import annotations

import warnings

PALETTE = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
INK = "#191919"
INK_SECONDARY = "#666666"
GRID = "#e7e7e7"
AXIS = "#c2c2c2"
SURFACE = "#ffffff"
STATUS_CRITICAL = "#dc3c3d"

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
        names = {f.name for f in font_manager.fontManager.ttflist}
        family = next((f for f in KOREAN_FONTS if f in names), None)
    if family is None:
        return None
    current = list(mpl.rcParams.get("font.family", []))
    mpl.rcParams["font.family"] = [family] + [f for f in current if f != family]
    mpl.rcParams["axes.unicode_minus"] = False
    _font_checked = True
    return family


_fallback: str | None = None


def korean_font() -> str | None:
    """The first installed font family with Hangul glyphs, or None."""
    from matplotlib import font_manager

    names = {f.name for f in font_manager.fontManager.ttflist}
    return next((f for f in KOREAN_FONTS if f in names), None)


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
