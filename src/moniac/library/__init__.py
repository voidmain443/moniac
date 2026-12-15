"""Built-in model library: literate Markdown models from SD and economics papers.

import moniac as mn
mn.library.catalog()          # table of models
m = mn.load("goodwin_cycle")  # same as mn.library.load(...)
m.experiments                 # thought experiments that come with it
"""

from __future__ import annotations

import difflib
from pathlib import Path

import pandas as pd

from ..i18n import pick

__all__ = ["catalog", "load", "names", "path", "read"]

MODELS_DIR = Path(__file__).parent / "models"


def names() -> list[str]:
    """Ids of the library models, sorted."""
    return sorted(p.stem for p in MODELS_DIR.glob("*.md"))


def path(name: str) -> Path:
    """Path of a library model file; suggests close names for a typo."""
    p = MODELS_DIR / f"{name}.md"
    if not p.exists():
        options = difflib.get_close_matches(name, names(), n=3, cutoff=0.5)
        hint = f" Did you mean {', '.join(options)}?" if options else ""
        raise KeyError(f"no library model '{name}'.{hint} Available: {', '.join(names())}")
    return p


def read(name: str) -> str:
    """The Markdown source of a library model."""
    return path(name).read_text(encoding="utf-8")


def load(name: str):
    """A library model as a :class:`~moniac.Model` (also ``mn.load(name)``)."""
    from ..dsl.parser import parse_file

    return parse_file(path(name))


def catalog(lang: str | None = None) -> pd.DataFrame:
    """One row per library model: title, domain, behaviour pattern and reference."""
    rows = []
    for n in names():
        m = load(n)
        refs = m.meta.get("references") or m.meta.get("reference") or []
        if isinstance(refs, str):
            refs = [refs]
        rows.append(
            {
                "id": n,
                "title": pick(m.meta.get("title"), lang) or n,
                "domain": ", ".join(m.meta.get("domain") or []),
                "pattern": pick(m.meta.get("pattern"), lang) or "",
                "stocks": len(m.stocks),
                "experiments": len(m.experiments),
                "reference": refs[0] if refs else "",
            }
        )
    return pd.DataFrame(rows).set_index("id")
