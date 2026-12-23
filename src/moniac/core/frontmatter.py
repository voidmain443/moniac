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
from typing import TYPE_CHECKING, Any, cast

from ..errors import ModelError, ParseError, shown_text
from ..i18n import msg
from .dims import Dim, did_you_mean, key_subs
from .elements import Element, normalize_name
from .expr import is_signed_number, number_value
from .integrator import METHODS

if TYPE_CHECKING:
    from .model import Model

#: The settings that ``run`` of a thought experiment may give.
RUN_KEYS = ("start", "stop", "dt", "saveper", "method", "seed", "rng", "data")
#: The kinds of elements that a run takes values for (``Model.run(params)``).
INPUTS = ("const", "lookup", "data")
#: The name of the first run of an experiment, which no scenario can have.
BASELINE = "baseline"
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

    def __init__(
        self, model: Model, where: str, path: tuple, dims: Mapping[str, Dim] | None = None
    ):
        self.model, self.where, self.path = model, where, path
        # the dimensions of the model, asked once for everything that is read: the model
        # gives a copy each time, and a document may name thousands of elements
        self.dims = dims

    def space(self, e: Element) -> list[Dim]:
        """The dimensions of the element ``e``."""
        if self.dims is None:
            self.dims = self.model.dims
        return [self.dims[d] for d in e.dims or ()]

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

    def constant(self, name: object, *path: str) -> str:
        """The name of a constant."""

        def fits(e: Element) -> bool:
            return e.kind == "const"

        e, inside = self._element(name, path, fits, "spec_constant")
        if inside is not None:
            raise self.fail("spec_constant", path, name=shown_text(name), hint="")
        return e.name

    def changes(self, value: object, key: str) -> dict:
        """What a run changes, as ``Model.run(params)`` takes it: numbers for constants,
        for some elements of one and for data variables, and points for lookups."""
        out = {}
        for name, given in self.mapping(value, key).items():
            e, shown = self._input(name, key, name)
            read = self.points if e.kind == "lookup" else self.number
            out[shown] = read(given, key, name)
        return out

    def _input(self, name: object, *path: str) -> tuple[Element, str]:
        """The element that a run takes a value for, and its name with the elements."""

        def fits(e: Element) -> bool:
            return e.kind in INPUTS

        e, inside = self._element(name, path, fits, "spec_input")
        if inside is None:
            return e, e.name
        if e.kind != "const":
            raise self.fail("spec_input", path, name=shown_text(name), hint="")
        labels = tuple(x.strip().strip("\"'") for x in inside.split(","))
        try:
            key_subs(labels, self.space(e), e.name)
        except ModelError as exc:
            raise self.fail("spec_element", path, error=exc) from None
        return e, f"{e.name}[{','.join(labels)}]"

    def points(self, value: object, *path: str) -> list[list[int | float]]:
        """The points of a lookup: at least one pair of finite numbers (LANG-DEF-8)."""
        pairs = isinstance(value, (list, tuple)) and all(
            isinstance(p, (list, tuple)) and len(p) == 2 for p in value
        )
        if not pairs or not value:
            key, text = shown_text(path[-1]), shown_text(value)
            raise self.fail("spec_points", path, key=key, text=text)
        return [[self.number(x, *path) for x in p] for p in cast(Any, value)]

    def data(self, value: object, *path: str) -> dict[str, int | float]:
        """The numbers of data variables, as ``Model.run(data=...)`` takes them."""

        def fits(e: Element) -> bool:
            return e.kind == "data"

        out = {}
        for name, number in self.mapping(value, path[-1]).items():
            e, inside = self._element(name, (*path, name), fits, "spec_data")
            if inside is not None:
                raise self.fail("spec_data", (*path, name), name=shown_text(name), hint="")
            out[e.name] = self.number(number, *path, name)
        return out

    def variable(self, name: object, *path: str | int, whole: bool = True) -> str:
        """The name of a variable of a run, or of one of its elements. A variable with
        dimensions stands for all of its elements, unless ``whole`` is False."""

        def fits(e: Element) -> bool:
            return e.kind not in ("const", "lookup")

        e, inside = self._element(name, path, fits, "spec_variable")
        dims = self.space(e)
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


def _experiment(model: Model, spec: object, i: int, dims: Mapping[str, Dim]) -> dict:
    read = _Reader(model, msg("where_experiment", name=str(i + 1)), ("experiments", i), dims)
    if not isinstance(spec, Mapping):
        raise read.fail("spec_experiment", (), text=shown_text(spec))
    out = dict(spec)
    name = _text(spec.get("id"))
    if not name:
        raise read.fail("spec_text", ("id",), key="id", text=shown_text(spec.get("id")))
    if name == BASELINE:
        raise read.fail("spec_id_baseline", ("id",), name=name)
    out["id"] = name
    read.where = msg("where_experiment", name=f"'{shown_text(name)}'")
    question = spec.get("question")
    parts = question.items() if isinstance(question, Mapping) else [("", question)]
    for code, text in parts:
        if question is not None and not (isinstance(code, str) and isinstance(text, str)):
            raise read.fail("spec_text", ("question",), key="question", text=shown_text(text))
    for key in ("params", "baseline"):
        if key in spec:
            out[key] = read.changes(spec[key], key)
    if "watch" in spec:
        out["watch"] = read.variables(spec["watch"], "watch")
    if "run" in spec:
        out["run"] = _run_settings(read, read.mapping(spec["run"], "run"))
    return out


def _run_settings(read: _Reader, given: dict) -> dict:
    out: dict = {}
    for key, value in given.items():
        if key not in RUN_KEYS:
            if _is_input(read.model, key):
                raise read.fail("spec_run_input", ("run", key), key=shown_text(key))
            known = ", ".join(RUN_KEYS)
            raise read.fail("spec_key", ("run", key), key=shown_text(key), names=known)
        if key == "method":
            if not isinstance(value, str) or value.lower() not in METHODS:
                error = msg("spec_method", text=shown_text(value), methods=", ".join(METHODS))
                raise read.fail("spec_element", ("run", key), error=error)
            out[key] = value.lower()
            continue
        if key == "data":
            out[key] = read.data(value, "run", key)
            continue
        out[key] = read.number(value, "run", key)
        if key in ("seed", "rng"):
            if out[key] != int(out[key]):
                raise read.fail("spec_whole", ("run", key), key=key, text=shown_text(value))
            out[key] = int(out[key])
    if out.get("seed", out.get("rng")) != out.get("rng", out.get("seed")):
        raise read.fail("spec_two_seeds", ("run", "rng"), seed=out["seed"], rng=out["rng"])
    return out


def _is_input(model: Model, key: object) -> bool:
    """Whether ``key`` names what belongs under ``params``, with or without brackets."""
    try:
        e = model.elements.get(normalize_name(str(key).partition("[")[0]))
    except ModelError:
        return False
    return e is not None and e.kind in INPUTS


def read_experiments(model: Model) -> list[dict]:
    """The thought experiments of ``model``, checked (LANG-FM-3)."""
    given = model.meta.get("experiments")
    if given is None:
        return []
    if not isinstance(given, (list, tuple)):
        read = _Reader(model, msg("where_front_matter"), ("experiments",))
        raise read.fail("spec_list", (), key="experiments", text=shown_text(given))
    out: dict[str, dict] = {}
    dims = model.dims  # once for all the experiments
    for i, spec in enumerate(given):
        read = _experiment(model, spec, i, dims)
        if read["id"] in out:
            error = msg("spec_same_id", name=shown_text(read["id"]))
            raise FrontMatterError(error, ("experiments", i, "id"))
        out[read["id"]] = read
    return list(out.values())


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
            out[key] = read.constant(out[key], key)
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
