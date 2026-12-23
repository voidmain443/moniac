"""The thought experiments and the decision game of a model's front matter, checked.

:func:`read_experiments` (LANG-FM-3) and :func:`read_game` (LANG-FM-4) take what stands
under ``experiments`` and ``game`` in ``model.meta``, whoever wrote it: a document, a
saved IR or a program. They give it back with the names and numbers a run can use, or
raise a :class:`FrontMatterError` that names the experiment and the key.
"""

from __future__ import annotations

import datetime
import math
from collections.abc import Callable, Mapping
from typing import TYPE_CHECKING, Any

from ..errors import ModelError, ParseError, shown_text
from ..i18n import msg
from .dims import did_you_mean, key_subs
from .elements import Element, normalize_name
from .expr import is_signed_number, number_value
from .integrator import METHODS

if TYPE_CHECKING:
    from .model import Model

#: The settings that ``run`` of a thought experiment may give.
RUN_KEYS = ("start", "stop", "dt", "saveper", "method", "seed")
#: The keys of ``game``.
GAME_KEYS = ("decision", "switch", "observe", "period", "horizon", "score", "minimize")


class FrontMatterError(ParseError):
    """``path`` leads to what is wrong: ``("experiments", 0, "params", "rate")``."""

    def __init__(self, message: str, path: tuple = (), line: int | None = None):
        super().__init__(message, line)
        self.path = path


class _Reader:
    """Reads the values under one mapping of the front matter: ``where`` is what a message
    calls it, and ``path`` leads to it."""

    def __init__(self, model: Model, where: str, path: tuple):
        self.model, self.where, self.path = model, where, path

    def fail(self, message: str, path: tuple, /, **words: Any) -> FrontMatterError:
        return FrontMatterError(msg(message, where=self.where, **words), (*self.path, *path))

    def mapping(self, value: object, key: str) -> dict:
        if value is None:
            return {}
        if not isinstance(value, Mapping):
            raise self.fail("spec_mapping", (key,), key=key, text=shown_text(value))
        return dict(value)

    def number(self, value: object, *path: str) -> int | float:
        """A finite number, or text that is one (LANG-LEX-6)."""
        if isinstance(value, str) and is_signed_number(value):
            value = number_value(value)
        if hasattr(value, "item") and getattr(value, "ndim", None) == 0:  # a NumPy number
            value = value.item()  # type: ignore[union-attr]
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            try:
                if math.isfinite(value):
                    return value
            except OverflowError:  # a whole number too large for a double
                pass
        key = path[-1]
        raise self.fail("spec_number", path, key=shown_text(key), text=shown_text(value))

    def _element(self, name: object, path: tuple, fits: Callable[[Element], bool], message: str):
        """The element that ``name`` names, and the text in the brackets after it."""
        base, bracket, inside = str(name).strip().partition("[")
        try:
            found = self.model.elements.get(normalize_name(base))
        except ModelError:
            found = None
        whole = isinstance(name, str) and (not bracket or inside.endswith("]"))
        if not whole or found is None or not fits(found) or (bracket and not found.dims):
            pool = [e.name for e in self.model.elements.values() if fits(e)]
            hint = did_you_mean(shown_text(base), pool)
            raise self.fail(message, path, name=shown_text(name), hint=hint)
        return found, inside[:-1] if bracket else None

    def constant(self, name: object, *path: str, part: bool = True) -> str:
        """The name of a constant; with ``part``, or of some of its elements."""

        def fits(e: Element) -> bool:
            return e.kind == "const"

        e, inside = self._element(name, path, fits, "spec_constant")
        if inside is None:
            return e.name
        if not part:
            raise self.fail("spec_constant", path, name=shown_text(name), hint="")
        labels = tuple(x.strip().strip("\"'") for x in inside.split(","))
        try:
            key_subs(labels, [self.model.dims[d] for d in e.dims or ()], e.name)
        except ModelError as exc:
            raise self.fail("spec_element", path, error=exc) from None
        return f"{e.name}[{','.join(labels)}]"

    def variable(self, name: object, *path: str | int, whole: bool = True) -> str:
        """The name of a variable of a run, or of one of its elements. A variable with
        dimensions stands for all of its elements, unless ``whole`` is False."""

        def fits(e: Element) -> bool:
            return e.kind not in ("const", "lookup")

        e, inside = self._element(name, path, fits, "spec_variable")
        dims = [self.model.dims[d] for d in e.dims or ()]
        if inside is None and (whole or not dims):
            return e.name
        labels = [x.strip().strip("\"'") for x in (inside or "").split(",")]
        if len(labels) != len(dims) or any(x not in d.elements for x, d in zip(labels, dims)):
            example = f"{e.name}[{','.join(d.elements[0] for d in dims)}]"
            raise self.fail("spec_column", path, name=shown_text(name), example=example)
        return f"{e.name}[{','.join(labels)}]"

    def variables(self, value: object, key: str, whole: bool = True) -> list[str]:
        if value is None:
            return []
        if not isinstance(value, (list, tuple)):
            raise self.fail("spec_list", (key,), key=key, text=shown_text(value))
        return [self.variable(v, key, i, whole=whole) for i, v in enumerate(value)]


def _text(value: object) -> str | None:
    """An ``id`` as text: a whole number and a date of YAML are the text Python gives them."""
    if isinstance(value, str):
        return value
    if isinstance(value, (int, datetime.date)) and not isinstance(value, bool):
        return str(value)
    return None


def _experiment(model: Model, spec: object, i: int) -> dict:
    read = _Reader(model, msg("where_experiment", name=str(i + 1)), ("experiments", i))
    if not isinstance(spec, Mapping):
        raise read.fail("spec_experiment", (), text=shown_text(spec))
    out = dict(spec)
    name = _text(spec.get("id"))
    if not name:
        raise read.fail("spec_text", ("id",), key="id", text=shown_text(spec.get("id")))
    out["id"] = name
    read.where = msg("where_experiment", name=f"'{shown_text(name)}'")
    question = spec.get("question")
    parts = question.items() if isinstance(question, Mapping) else [("", question)]
    for code, text in parts:
        if question is not None and not (isinstance(code, str) and isinstance(text, str)):
            raise read.fail("spec_text", ("question",), key="question", text=shown_text(text))
    for key in ("params", "baseline"):
        if key in spec:
            given = read.mapping(spec[key], key)
            out[key] = {read.constant(n, key, n): read.number(v, key, n) for n, v in given.items()}
    if "watch" in spec:
        out["watch"] = read.variables(spec["watch"], "watch")
    if "run" in spec:
        out["run"] = _run_settings(read, read.mapping(spec["run"], "run"))
    return out


def _run_settings(read: _Reader, given: dict) -> dict:
    out: dict = {}
    for key, value in given.items():
        if key not in RUN_KEYS:
            known = ", ".join(RUN_KEYS)
            raise read.fail("spec_key", ("run", key), key=shown_text(key), names=known)
        if key == "method":
            if not isinstance(value, str) or value.lower() not in METHODS:
                error = msg("spec_method", text=shown_text(value), methods=", ".join(METHODS))
                raise read.fail("spec_element", ("run", key), error=error)
            out[key] = value.lower()
            continue
        out[key] = read.number(value, "run", key)
        if key == "seed" and out[key] != int(out[key]):
            raise read.fail("spec_whole", ("run", key), key=key, text=shown_text(value))
        if key == "seed":
            out[key] = int(out[key])
    return out


def read_experiments(model: Model) -> list[dict]:
    """The thought experiments of ``model``, checked (LANG-FM-3)."""
    given = model.meta.get("experiments")
    if given is None:
        return []
    if not isinstance(given, (list, tuple)):
        read = _Reader(model, msg("where_front_matter"), ("experiments",))
        raise read.fail("spec_list", (), key="experiments", text=shown_text(given))
    return [_experiment(model, spec, i) for i, spec in enumerate(given)]


def read_game(model: Model) -> dict:
    """The decision game of ``model``, checked (LANG-FM-4); empty when it has none."""
    given = model.meta.get("game")
    if given is None:
        return {}
    if not isinstance(given, Mapping):
        read = _Reader(model, msg("where_front_matter"), ("game",))
        raise read.fail("spec_mapping", (), key="game", text=shown_text(given))
    read = _Reader(model, msg("where_game"), ("game",))
    for key in given:
        if key not in GAME_KEYS:
            raise read.fail("spec_key", (key,), key=shown_text(key), names=", ".join(GAME_KEYS))
    out = {k: v for k, v in given.items() if v is not None}
    if "decision" not in out:
        raise read.fail("spec_missing", (), key="decision")
    for key in ("decision", "switch"):
        if key in out:
            out[key] = read.constant(out[key], key, part=False)
    if "observe" in out:
        out["observe"] = read.variables(out["observe"], "observe", whole=False)
    if "score" in out:
        out["score"] = read.variable(out["score"], "score", whole=False)
    for key in ("period", "horizon"):
        if key in out:
            out[key] = read.number(out[key], key)
    if out.get("period", 1) <= 0:
        raise read.fail("spec_positive", ("period",), key="period", text=shown_text(out["period"]))
    if not isinstance(out.get("minimize", True), bool):
        text = shown_text(out["minimize"])
        raise read.fail("spec_bool", ("minimize",), key="minimize", text=text)
    return out
