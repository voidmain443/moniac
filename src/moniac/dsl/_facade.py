"""The methods of ``dsl`` objects that call ``viz``.

``dsl`` sits below ``viz`` in the layers, so its modules do not import ``viz``. The
drawing methods of :class:`~moniac.CLD` live here as a mixin; each does one lazy import
and one call. The import-linter contract in ``pyproject.toml`` allows these imports for
this module only.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, cast

if TYPE_CHECKING:
    from .cld import CLD


class CLDFacade:
    """Methods of :class:`~moniac.CLD` that call ``viz``."""

    def diagram(self, *, style: str = "sketch", positions=None, lang: str | None = None, **kwargs):
        """The diagram: variables on a circle with curved signed links and loop markers
        (``style="sketch"``, SVG), or Mermaid text (``style="mermaid"``).

        A diagram made from a model (``CLD.from_model``) shows each variable by its label
        in ``lang``, the current language when none is given.
        """
        from ..viz.diagram import draw_cld

        return draw_cld(cast("CLD", self), style=style, positions=positions, lang=lang, **kwargs)

    def _repr_markdown_(self) -> str:
        from ..viz.diagram import cld_markdown

        return cld_markdown(cast("CLD", self))

    def _repr_html_(self) -> str:
        from ..viz.diagram import cld_html

        return cld_html(cast("CLD", self))
