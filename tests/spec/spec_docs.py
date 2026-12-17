"""Helpers for the tests of the specification (``docs/en/spec/``).

The functions here follow the rules of the specification, written again from the text and
not taken from moniac: :func:`split_document` follows LANG-DOC-1 to LANG-DOC-6 and
:func:`logical_lines` follows LANG-LEX-1 to LANG-LEX-4. The tests compare them with
moniac's parser, and :func:`examples` collects every SD-Markdown example of the
documentation for the published grammar.
"""

from __future__ import annotations

import ast
import re
from collections.abc import Iterator
from dataclasses import dataclass
from functools import cache
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
SPEC_EN = ROOT / "docs" / "en" / "spec"
SPEC_KO = ROOT / "docs" / "ko" / "spec"
GRAMMAR = SPEC_EN / "sd-markdown.lark"

MODEL_INFO = {"sd", "moniac", "stockflow"}  # LANG-DOC-3
CLD_INFO = {"cld"}
DOCUMENT_INFO = {"markdown", "md"}  # an SD-Markdown document shown inside a page

FENCE = re.compile(r"^[ \t]{0,3}(`{3,}|~{3,})[ \t]*([^\s`]*)")


@cache
def grammar():
    """The published grammar, read with Lark (an optional dependency of the tests)."""
    import pytest

    lark = pytest.importorskip("lark")
    return lark.Lark(
        GRAMMAR.read_text(encoding="utf-8"),
        start=["line", "cld_line"],
        parser="earley",
        lexer="dynamic",
    )


@dataclass
class Document:
    """A document split by LANG-DOC-1 to LANG-DOC-6."""

    front: dict
    model: list[tuple[int, str]]  # (line number, text)
    cld: list[list[tuple[int, str]]]
    blocks: list[tuple[str, list[tuple[int, str]]]]  # every fenced block: (info, lines)
    fenced: bool


def split_document(text: str) -> Document:
    """Front matter, model code, diagram blocks and all fenced blocks of a document."""
    lines = text.splitlines()
    front: dict = {}
    start = 0
    first = next((i for i, line in enumerate(lines) if line.strip()), None)
    if first is not None and lines[first].strip() == "---":
        for j in range(first + 1, len(lines)):
            if lines[j].strip() in ("---", "..."):
                front = yaml.safe_load("\n".join(lines[first + 1 : j])) or {}
                start = j + 1
                break
    blocks: list[tuple[str, list[tuple[int, str]]]] = []
    info: str | None = None
    fence = ""
    body: list[tuple[int, str]] = []
    for i in range(start, len(lines)):
        m = FENCE.match(lines[i])
        if info is None:
            if m:
                fence, info, body = m.group(1), m.group(2).lower(), []
            continue
        if m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence) and not m.group(2):
            blocks.append((info, body))
            info = None
            continue
        body.append((i + 1, lines[i]))
    if info is not None:  # a block left open runs to the end of the document
        blocks.append((info, body))
    fenced = bool(blocks)
    if fenced:
        model = [line for kind, block in blocks if kind in MODEL_INFO for line in block]
    else:
        model = [(i + 1, lines[i]) for i in range(start, len(lines))]
    cld = [block for kind, block in blocks if kind in CLD_INFO]
    return Document(front, model, cld, blocks, fenced)


def logical_lines(numbered: list[tuple[int, str]]) -> Iterator[tuple[int, str, str | None]]:
    """``(first line number, logical line, documentation)`` by LANG-LEX-1 to LANG-LEX-4."""
    text, doc, first, depth = "", None, None, 0
    for number, raw in numbered:
        code, _, comment = raw.partition("#")
        comment = comment.strip() if "#" in raw else ""
        if not text and not code.strip():
            continue
        if first is None:
            first = number
        if comment and doc is None:
            doc = comment
        piece = code.rstrip()
        backslash = piece.endswith("\\")
        go_on = backslash or piece.endswith(",")
        if backslash:
            piece = piece[:-1]
        text = f"{text} {piece.strip()}" if text else piece.strip()
        depth += piece.count("(") + piece.count("[") - piece.count(")") - piece.count("]")
        if depth > 0 or go_on:
            continue
        yield first, text.strip(), doc
        text, doc, first, depth = "", None, None, 0
    if text.strip():
        yield first, text.strip(), doc


def cld_lines(numbered: list[tuple[int, str]]) -> Iterator[tuple[int, str]]:
    """The lines of a causal loop diagram without comments and blank lines (LANG-CLD-1)."""
    for number, raw in numbered:
        line = raw.split("#", 1)[0].strip()
        if line:
            yield number, line


def diagram_lines(text: str) -> list[tuple[int, str]]:
    """The diagram code of a document (LANG-CLD-1): its ``cld`` blocks, or the whole text
    after the front matter when it has no fenced block."""
    doc = split_document(text)
    numbered = [line for block in doc.cld for line in block] if doc.fenced else doc.model
    return list(cld_lines(numbered))


# --------------------------------------------------------------------------
# the examples of the documentation
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class Example:
    """One SD-Markdown example: a document (or model code) or a causal loop diagram."""

    where: str
    kind: str  # "document" or "cld"
    text: str


def pages() -> list[Path]:
    """The documentation pages: docs/en and docs/ko (the generated notebook pages left
    out), README.md and README.ko.md. The blueprint (plans for later versions) is not
    documentation of version 0.1."""
    out = [ROOT / "README.md", ROOT / "README.ko.md"]
    for lang in ("en", "ko"):
        for path in sorted((ROOT / "docs" / lang).rglob("*.md")):
            if path.relative_to(ROOT / "docs" / lang).parts[0] != "guides":
                out.append(path)
    return out


def model_files() -> list[Path]:
    """Model files: the library and the example models."""
    return sorted((ROOT / "src" / "moniac" / "library" / "models").glob("*.md")) + sorted(
        (ROOT / "examples").glob("*.md")
    )


def _inside_try(tree: ast.AST) -> set[int]:
    inside: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Try):
            for part in node.body:
                inside.update(id(n) for n in ast.walk(part))
    return inside


def _python_examples(code: str, where: str) -> Iterator[Example]:
    """Strings given to ``mn.parse`` and ``mn.cld`` (examples of errors, in ``try``, are
    left out)."""
    tree = ast.parse(code)
    skip = _inside_try(tree)
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call) or id(node) in skip or not node.args:
            continue
        func = node.func
        name = func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", "")
        arg = node.args[0]
        if (
            name in ("parse", "cld")
            and isinstance(arg, ast.Constant)
            and isinstance(arg.value, str)
        ):
            yield Example(where, "document" if name == "parse" else "cld", arg.value)


def _magic_examples(lines: list[str], where: str) -> Iterator[Example]:
    """The body of a ``%%sd`` or ``%%cld`` cell shown in a text block."""
    for i, line in enumerate(lines):
        if line.startswith("%%sd") or line.startswith("%%cld"):
            kind = "document" if line.startswith("%%sd") else "cld"
            yield Example(where, kind, "\n".join(lines[i + 1 :]))


def _page_examples(text: str, where: str) -> Iterator[Example]:
    for info, block in split_document(text).blocks:
        body = "\n".join(line for _, line in block)
        at = f"{where}:{block[0][0] if block else 0}"
        if info in MODEL_INFO:
            yield Example(at, "document", body)
        elif info in CLD_INFO:
            yield Example(at, "cld", body)
        elif info in DOCUMENT_INFO:
            yield Example(at, "document", body)
        elif info == "python":
            yield from _python_examples(body, at)
        elif info == "text":
            yield from _magic_examples([line for _, line in block], at)


def examples() -> list[Example]:
    """Every SD-Markdown example of the documentation and every model file (LANG-GRAM-1)."""
    out: list[Example] = []
    for path in pages():
        where = path.relative_to(ROOT).as_posix()  # with / on every platform
        out.extend(_page_examples(path.read_text(encoding="utf-8"), where))
    for path in model_files():
        where = path.relative_to(ROOT).as_posix()
        out.append(Example(where, "document", path.read_text(encoding="utf-8")))
    return out
