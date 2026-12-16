"""The glossary: one English and one Korean term for every concept moniac teaches.

The terms live in ``glossary.yaml`` next to this module. :func:`glossary` finds one
by its id, its English or Korean name, or a synonym that moniac does not use::

    import moniac as mn

    mn.glossary("stock")     # both names and both definitions of one term
    mn.glossary("저량")       # the same term, by its Korean name
    mn.glossary("level")     # the same term again: "level" is a synonym to avoid
    mn.glossary()            # every term as a DataFrame

The documentation pages ``docs/en/glossary.md`` and ``docs/ko/glossary.md`` are
generated from the same file, and :mod:`moniac.llm` takes the terms for its prompts
from :func:`prompt_terms`.
"""

from __future__ import annotations

import difflib
import re
from dataclasses import dataclass, field
from functools import cache
from importlib import resources
from typing import TYPE_CHECKING, overload

if TYPE_CHECKING:
    import pandas as pd

__all__ = ["Section", "Term", "glossary", "lookup", "prompt_terms", "sections", "table", "terms"]

LANGS = ("en", "ko")


@dataclass(frozen=True)
class Section:
    """A group of terms, following one or more chapters of the textbook."""

    id: str
    title: dict[str, str] = field(compare=False)
    chapters: tuple[int, ...] = field(compare=False)
    terms: tuple[str, ...] = field(compare=False)


@dataclass(frozen=True)
class Term:
    """One concept with its English and Korean term and a definition in each language."""

    id: str
    en: str
    ko: str
    definitions: dict[str, str] = field(compare=False, repr=False)
    avoid: dict[str, tuple[str, ...]] = field(compare=False, repr=False)
    related: tuple[str, ...] = field(compare=False, repr=False)
    guide: int | None = field(compare=False, repr=False)
    section: str = field(compare=False, repr=False)

    def name(self, lang: str | None = None) -> str:
        """The term in ``lang`` (default: the current language)."""
        return self.ko if _lang(lang) == "ko" else self.en

    def definition(self, lang: str | None = None) -> str:
        """The definition in ``lang`` (default: the current language)."""
        return self.definitions[_lang(lang)]

    def _repr_markdown_(self) -> str:
        from .i18n import msg

        lang = _lang(None)
        lines = [
            f"**{self.en}** · **{self.ko}**",
            "",
            self.definitions["en"],
            "",
            self.definitions["ko"],
        ]
        if self.related:
            names = ", ".join(lookup(r).name(lang) for r in self.related)
            lines += ["", f"{msg('glossary_related', language=lang)}: {names}"]
        return "\n".join(lines)

    def __str__(self) -> str:
        return f"{self.en} / {self.ko}"

    def __repr__(self) -> str:
        width = 88
        lines = [str(self)]
        for lang in LANGS:
            lines += _wrap(f"{lang}: {self.definitions[lang]}", width, indent="    ")
        if self.related:
            lines.append("related: " + ", ".join(self.related))
        return "\n".join(lines)


def _wrap(text: str, width: int, indent: str) -> list[str]:
    import textwrap

    return textwrap.wrap(text, width, initial_indent="  ", subsequent_indent=indent)


def _lang(lang: str | None) -> str:
    from .i18n import get_lang

    code = (lang or get_lang())[:2].lower()
    return code if code in LANGS else "en"


def _key(text: str) -> str:
    """Lookup key: case, spaces, hyphens, underscores and apostrophes do not matter."""
    return re.sub(r"[\s\-_·'’]+", "", str(text).casefold())


@cache
def _load() -> tuple[tuple[Section, ...], dict[str, Term]]:
    import yaml

    text = resources.files(__package__).joinpath("glossary.yaml").read_text(encoding="utf-8")
    data = yaml.safe_load(text)
    found_sections, found_terms = [], {}
    for sec in data["sections"]:
        ids = []
        for t in sec["terms"]:
            avoid = t.get("avoid") or {}
            found_terms[t["id"]] = Term(
                id=t["id"],
                en=t["en"],
                ko=t["ko"],
                definitions={lang: " ".join(t["definition"][lang].split()) for lang in LANGS},
                avoid={lang: tuple(avoid.get(lang) or ()) for lang in LANGS},
                related=tuple(t.get("related") or ()),
                guide=t.get("guide"),
                section=sec["id"],
            )
            ids.append(t["id"])
        found_sections.append(
            Section(
                id=sec["id"],
                title=dict(sec["title"]),
                chapters=tuple(sec.get("chapters") or ()),
                terms=tuple(ids),
            )
        )
    return tuple(found_sections), found_terms


@cache
def _index() -> dict[str, str]:
    index: dict[str, str] = {}
    for t in terms():
        for name in (t.id, t.en, t.ko, *t.avoid["en"], *t.avoid["ko"]):
            index.setdefault(_key(name), t.id)
    return index


def sections() -> tuple[Section, ...]:
    """The sections of the glossary, in the order of the textbook."""
    return _load()[0]


def terms() -> list[Term]:
    """Every term, in glossary order (by section, then as listed)."""
    return list(_load()[1].values())


def lookup(term: str) -> Term:
    """The term with this id, English or Korean name, or synonym to avoid.

    Case, spaces and hyphens do not matter. An unknown term raises :class:`KeyError`
    that suggests close matches.
    """
    found = _index().get(_key(term))
    if found is not None:
        return _load()[1][found]
    from .i18n import msg

    names = sorted({n for t in terms() for n in (t.en, t.ko)})
    options = difflib.get_close_matches(str(term), names, n=3, cutoff=0.6)
    hint = msg("did_you_mean", options=", ".join(f"'{o}'" for o in options)) if options else ""
    raise KeyError(msg("glossary_unknown", term=term, hint=hint))


def table(lang: str | None = None) -> pd.DataFrame:
    """Every term as a DataFrame indexed by id, with the definition in ``lang``."""
    import pandas as pd

    lang = _lang(lang)
    rows = [
        {
            "id": t.id,
            "en": t.en,
            "ko": t.ko,
            "definition": t.definition(lang),
            "related": list(t.related),
            "guide": t.guide,
        }
        for t in terms()
    ]
    return pd.DataFrame(rows).set_index("id")


@overload
def glossary(term: str, *, lang: str | None = None) -> Term: ...
@overload
def glossary(term: None = None, *, lang: str | None = None) -> pd.DataFrame: ...
def glossary(term: str | None = None, *, lang: str | None = None) -> Term | pd.DataFrame:
    """Look up a system dynamics term in English and Korean (``mn.glossary``).

    ``mn.glossary("stock")`` returns the :class:`Term`: its English and Korean names
    and a definition in each language. The term can be given by its id, by either
    name or by a synonym to avoid (``"level"`` and ``"레벨"`` find the stock).
    Without an argument it returns every term as a DataFrame, with the definitions
    in ``lang`` (default: the current language).
    """
    if term is None:
        return table(lang)
    return lookup(term)


def prompt_terms(lang: str | None = None) -> str:
    """The standard terms and the synonyms to avoid, as lines for an LLM prompt.

    One line per term that has synonyms to avoid in ``lang``: ``- stock: level,
    state variable``, or in Korean ``- 저량(stock): 레벨, 스톡, ...``.
    """
    lang = _lang(lang)
    lines = []
    for t in terms():
        words = t.avoid[lang]
        if not words:
            continue
        if lang == "ko":
            lines.append(f"- {t.ko}({t.en}): {', '.join(words)}")
        else:
            lines.append(f"- {t.en}: {', '.join(words)}")
    return "\n".join(lines)
