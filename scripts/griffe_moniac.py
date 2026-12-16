"""Griffe extension: moniac's docstrings as Markdown for the API pages.

mkdocs.yml and mkdocs.ko.yml load this file (``extensions`` of the mkdocstrings Python
handler). moniac's docstrings are numpy style with two reStructuredText habits that
Markdown does not know:

- roles such as ``:class:`~moniac.Model``` become links to the entry on the API pages,
  or plain code when the target has no entry there;
- a paragraph ending in ``::`` introduces an indented code block, which becomes a fenced
  Python block.

The numpy sections (``Parameters``, ``Returns`` ...) stay as they are; mkdocstrings
parses them after this extension runs.
"""

from __future__ import annotations

import re
from typing import Any

import griffe

ROLE = re.compile(r":(?:py:)?(?:class|func|meth|attr|mod|exc|data|obj):`(~?)([^`]+)`")
EXPLICIT = re.compile(r"(.+?)\s*<([^>]+)>")


def _target(obj: griffe.Object, name: str) -> str:
    """The identifier a role names, looked up from the object outwards."""
    if name.startswith("moniac."):
        return name
    scope: Any = obj
    while scope is not None:
        try:
            member = scope[name]
        except (KeyError, ValueError, griffe.AliasResolutionError, griffe.CyclicAliasError):
            scope = scope.parent
            continue
        try:
            return member.canonical_path
        except (griffe.AliasResolutionError, griffe.CyclicAliasError):
            return member.path
    return name if "." in name else f"moniac.{name}"


def roles(text: str, obj: griffe.Object) -> str:
    """Roles as optional cross-references: a link where the target has an entry."""

    def repl(match: re.Match) -> str:
        short, name = match[1], match[2]
        shown = name.rsplit(".", 1)[-1] if short else name
        if titled := EXPLICIT.fullmatch(name):  # :meth:`title <target>`
            shown, name = titled[1].strip(), titled[2]
        return f'<autoref optional identifier="{_target(obj, name)}"><code>{shown}</code></autoref>'

    return ROLE.sub(repl, text)


def literal_blocks(text: str) -> str:
    """``paragraph::`` and the indented block after it as a fenced Python block."""
    lines = text.splitlines()
    out: list[str] = []
    i = 0
    while i < len(lines):
        line = lines[i]
        if not line.rstrip().endswith("::"):
            out.append(line)
            i += 1
            continue
        head = line.rstrip()[:-1]
        if head.strip() != ":":
            out.append(head)
        i += 1
        while i < len(lines) and not lines[i].strip():
            i += 1
        indent = len(line) - len(line.lstrip())
        block: list[str] = []
        while i < len(lines) and (
            not lines[i].strip() or len(lines[i]) - len(lines[i].lstrip()) > indent
        ):
            block.append(lines[i])
            i += 1
        while block and not block[-1].strip():
            block.pop()
        if not block:
            continue
        cut = min(len(b) - len(b.lstrip()) for b in block if b.strip())
        pad = " " * indent
        out += ["", f"{pad}```python", *(pad + b[cut:] for b in block), f"{pad}```", ""]
    return "\n".join(out)


def _objects(obj: griffe.Object):
    yield obj
    for member in obj.members.values():
        if not member.is_alias:
            yield from _objects(member)


class MoniacDocstrings(griffe.Extension):
    """Rewrite every docstring once the package is loaded, so roles can name any member."""

    def on_package(self, *, pkg: griffe.Module, **kwargs: Any) -> None:
        if pkg.name != "moniac":
            return
        for obj in _objects(pkg):
            if obj.docstring is not None:
                obj.docstring.value = roles(literal_blocks(obj.docstring.value), obj)
