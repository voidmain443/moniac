"""Built-in model library: literate Markdown models from SD and economics papers.

import moniac as mn
mn.library.catalog()          # table of models
m = mn.load("goodwin_cycle")  # same as mn.library.load(...)
m.experiments                 # thought experiments that come with it
"""

from __future__ import annotations

import difflib
from importlib import resources
from importlib.resources.abc import Traversable
from pathlib import Path
from typing import TYPE_CHECKING

import pandas as pd

from ..i18n import pick

if TYPE_CHECKING:
    from ..core.model import Model

__all__ = ["catalog", "load", "names", "path", "read"]


def _models() -> Traversable:
    # Read through importlib.resources, so the files are found however the package is
    # installed, as the studio finds its page.
    return resources.files(__name__).joinpath("models")


#: The folder of the model files (a path on the file system, as pip installs moniac).
MODELS_DIR = Path(str(_models()))


def names() -> list[str]:
    """Ids of the library models, sorted."""
    return sorted(p.name.removesuffix(".md") for p in _models().iterdir() if p.name.endswith(".md"))


def _file(name: str) -> Traversable:
    # One of the names of the library, and never a path: "../x" names no model
    name, known = str(name), names()
    if name not in known:
        options = difflib.get_close_matches(name, known, n=3, cutoff=0.5)
        hint = f" Did you mean {', '.join(options)}?" if options else ""
        raise KeyError(f"no library model '{name}'.{hint} Available: {', '.join(known)}")
    return _models().joinpath(f"{name}.md")


def path(name: str) -> Path:
    """Path of a library model file; suggests close names for a typo."""
    return Path(str(_file(name)))


def read(name: str) -> str:
    """The Markdown source of a library model."""
    return _file(name).read_text(encoding="utf-8")


def load(name: str) -> Model:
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
