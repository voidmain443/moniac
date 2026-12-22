"""The model IR: a model, its simulation settings and its elements.

Every way of writing a model (the Python API, SD-Markdown, the Vensim reader) produces
this one form, and the compiler checks and runs it. The classes are frozen dataclasses:
build a new one with :func:`dataclasses.replace` to change a field.
"""

from __future__ import annotations

import itertools
import unicodedata
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from ..errors import ModelError
from ..i18n import msg
from .nodes import Expr, code_name, is_plain_label, measure

#: The most modules that a module may stand in, itself counted (LANG-MOD-8).
MAX_NESTING = 20
#: The most characters that the path of a module may have (LANG-MOD-8).
MAX_PATH = 200

#: The version of the IR and its JSON form. A reader accepts documents of the same major
#: version and an equal or lower minor version.
IR_VERSION = "0.2"

#: The kinds of element.
KINDS = ("stock", "flow", "aux", "const", "lookup", "data")

#: A text in one language, or by language code (``{"en": "Debt", "ko": "부채"}``).
Text = str | Mapping[str, str]


@dataclass(frozen=True, slots=True)
class Settings:
    """Simulation settings: the time grid and the integration method.

    Attributes
    ----------
    start:
        The first time.
    stop:
        The last time.
    dt:
        The time step.
    saveper:
        The interval between saved times; None saves every step.
    method:
        The integration method: ``"euler"``, ``"rk2"``, ``"rk4"``, or an adaptive
        SciPy method such as ``"rk45"``.
    time_unit:
        The unit of time (``"year"``), or None.
    """

    start: float = 0.0
    stop: float = 100.0
    dt: float = 1.0
    saveper: float | None = None
    method: str = "euler"
    time_unit: str | None = None


@dataclass(frozen=True, slots=True)
class DataRef:
    """The values of a ``data`` element that the model carries with it.

    A data element without a ``DataRef`` gets its values at run time
    (``m.run(data=...)``).

    Attributes
    ----------
    value:
        One value for every time, or None.
    points:
        ``(time, value)`` pairs, sorted by time and interpolated linearly in
        between; empty when ``value`` is given.
    """

    value: float | None = None
    points: tuple[tuple[float, float], ...] = ()


@dataclass(frozen=True, slots=True)
class Dimension:
    """A named dimension and its elements: ``region`` with ``seoul``, ``busan``, ``rest``.

    Attributes
    ----------
    name:
        The dimension's name, an identifier that no element of the model has.
    elements:
        The names of its elements, in order. Each is a text without commas, brackets,
        quotes or ``!``, such as ``"seoul"`` or ``"0-14"``.
    """

    name: str
    elements: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class Case:
    """One part of an element that is defined element by element.

    Attributes
    ----------
    subs:
        One subscript for each dimension of the element, in their order: an element of
        that dimension, or the dimension's name for all of its elements.
    equation:
        The equation of this part (for a stock, its initial value).
    """

    subs: tuple[str, ...]
    equation: Expr


@dataclass(frozen=True, slots=True)
class Module:
    """A module: a part of the model whose elements are named under its name.

    The elements of the module ``retailer`` are the elements of the model whose names
    start with ``retailer.``; a module inside it is ``retailer.returns``.

    Attributes
    ----------
    name:
        The module's path: its name, after the path of the module it is in and a dot.
    inputs:
        The names, inside the module, of its input ports: auxiliaries of the module
        whose equations are written in terms of what is outside it.
    outputs:
        The names, inside the module, of its output ports: the elements that the rest
        of the model is meant to read.
    doc:
        A description.
    """

    name: str
    inputs: tuple[str, ...] = ()
    outputs: tuple[str, ...] = ()
    doc: Text | None = None


def name_clash(names: Sequence[str]) -> tuple[str, str] | None:
    """The first two of ``names`` that are one name in a model, or None.

    A name is what it is after NFKC (LANG-LEX-5), and a member of a module shares the
    name that generated code gives it with nothing else: ``retailer.orders`` and
    ``retailer__orders`` are one name (LANG-MOD-5).
    """
    seen: dict[str, str] = {}
    for name in names:
        key = code_name(unicodedata.normalize("NFKC", str(name).strip()))
        if key in seen:
            return seen[key], str(name)
        seen[key] = str(name)
    return None


def text_size(*texts: object) -> int:
    """The characters of texts that an element or a module carries, such as a unit, a
    description or the name of a port: each a text, a mapping from a language to a
    text, or None."""
    total = 0
    for text in texts:
        if isinstance(text, str):
            total += len(text)
        elif isinstance(text, Mapping):
            total += sum(len(v) for v in text.values() if isinstance(v, str))
    return total


def check_module_path(outer: str, name: str) -> None:
    """Raise :class:`ModelError` for a module ``name`` inside the module ``outer``
    (``""`` for the model) that would stand more than :data:`MAX_NESTING` modules deep
    or whose path would have more than :data:`MAX_PATH` characters (LANG-MOD-8).

    The path of a module stands in the path of every element and module inside it and
    in every name that an equation there writes, so what a model costs grows with the
    length of the path times those numbers. The path is not made to check it.
    """
    length = len(outer) + 1 + len(name) if outer else len(name)
    depth = outer.count(".") + 2 + name.count(".") if outer else 1 + name.count(".")
    if depth <= MAX_NESTING and length <= MAX_PATH:
        return
    shown = f"{outer[:61]}.{name[:61]}" if outer else name[:61]
    shown = shown if len(shown) <= 60 else shown[:57] + "..."
    if depth > MAX_NESTING:
        raise ModelError(msg("module_deep", module=shown, limit=MAX_NESTING))
    raise ModelError(msg("module_long", module=shown, limit=MAX_PATH, length=length))


def path_clash(modules: Sequence[str], elements: Sequence[str]) -> tuple[str, str] | None:
    """The path of a module and another name, of a module or of an element, that
    generated code would write alike (``plant.line1`` and ``plant__line1``), or None.
    Two that are spelled alike are left to the checks that name what they are."""
    seen: dict[str, str] = {}
    for name in (*modules, *elements):
        key = code_name(unicodedata.normalize("NFKC", str(name).strip()))
        first = seen.setdefault(key, str(name))
        if first != str(name) and ("." in first or "." in str(name)):
            return first, str(name)
    return None


def subscript_text(subs: Sequence[str], marked: Sequence[str] = ()) -> str:
    """Subscripts as SD-Markdown writes them: ``[seoul, "0-14"]`` (empty for none)."""
    if not subs:
        return ""
    parts = [(s if is_plain_label(s) else f'"{s}"') + ("!" if s in marked else "") for s in subs]
    return "[" + ", ".join(parts) + "]"


def column_names(name: str, shape_elements: Sequence[Sequence[str]]) -> list[str]:
    """The names of a variable's values in a result table: ``population[seoul,0-14]``.

    ``shape_elements`` holds the elements of each of the variable's dimensions; the last
    dimension changes fastest. A variable without dimensions keeps its name.
    """
    if not shape_elements:
        return [name]
    return [f"{name}[{','.join(combo)}]" for combo in itertools.product(*shape_elements)]


@dataclass(frozen=True)
class Element:
    """One named element of a model.

    Which fields apply depends on ``kind``:

    ========  ====================================================================
    kind      fields
    ========  ====================================================================
    stock     ``equation`` (initial value), ``rate`` (net rate, written as
              ``INTEG(rate, initial)``) or the flows that name the stock;
              ``inflows`` and ``outflows`` attach flows from the stock's side
    flow      ``equation``, ``source`` and ``target`` (the stocks it drains and fills)
    aux       ``equation``
    const     ``value`` (a number) or ``equation`` (an expression of constants)
    lookup    ``points`` and ``extrapolate``
    data      ``data``
    ========  ====================================================================

    An element with ``dims`` holds one value for every combination of the elements of
    its dimensions. Its ``equation`` is then computed for all of them at once; in its
    place, ``values`` gives a constant or the initial value of a stock as numbers, and
    ``cases`` gives an equation for each part.

    Attributes
    ----------
    name:
        The element's name, unique in the model.
    kind:
        One of :data:`KINDS`.
    equation:
        The equation, the initial value of a stock, or the expression of a
        computed constant.
    rate:
        A stock's net rate of change, when it is given directly.
    value:
        A constant's value.
    unit:
        The unit as written (``"people/year"``), or None.
    doc:
        A description.
    label:
        A display label.
    source:
        The stock a flow drains; None for a flow from outside the model.
    target:
        The stock a flow fills; None for a flow that leaves the model.
    inflows:
        Flows that fill this stock, named from the stock's side.
    outflows:
        Flows that drain this stock, named from the stock's side.
    points:
        A lookup's ``(x, y)`` points.
    extrapolate:
        Whether a lookup extends its first and last segments beyond its
        points (otherwise it holds the end values).
    data:
        The values of a data element that come with the model.
    dims:
        The names of the element's dimensions; empty for a single value.
    values:
        For a constant or a stock with dimensions: its value, or initial value, for
        every combination of elements, the last dimension changing fastest.
    cases:
        For an element with dimensions that is defined part by part: the equation of
        each part, in place of ``equation``.
    owner:
        In the expanded IR only: for an element that a stateful function added,
        the element whose equation called the function. None for the model's own
        elements.
    """

    name: str
    kind: str
    equation: Expr | None = None
    rate: Expr | None = None
    value: float | None = None
    unit: str | None = None
    doc: Text | None = None
    label: Text | None = None
    source: str | None = None
    target: str | None = None
    inflows: tuple[str, ...] = ()
    outflows: tuple[str, ...] = ()
    points: tuple[tuple[float, float], ...] = ()
    extrapolate: bool = False
    data: DataRef | None = None
    dims: tuple[str, ...] = ()
    values: tuple[float, ...] = ()
    cases: tuple[Case, ...] = ()
    owner: str | None = None

    @property
    def hidden(self) -> bool:
        """True for an element that a stateful function added (expanded IR only)."""
        return self.owner is not None

    def equations(self) -> list[Expr]:
        """Every expression that defines the element's value: its ``equation`` or the
        equations of its ``cases`` (for a stock the initial value), then its ``rate``."""
        out = [c.equation for c in self.cases]
        if self.equation is not None:
            out.append(self.equation)
        if self.rate is not None:
            out.append(self.rate)
        return out

    def measure(self) -> tuple[int, int, int]:
        """The size of what a copy of the element writes besides its own name: the
        nodes of its equations with the points of a lookup and the values of an array;
        the names of other elements, in the equations and as the ends of a flow and the
        flows of a stock; and the characters of those names, of the subscripts and the
        numbers of the equations (:func:`moniac.ir.measure`), of the unit, the
        description, the label and the dimensions."""
        ends = [n for n in (self.source, self.target, *self.inflows, *self.outflows) if n]
        nodes, named = len(self.points) + len(self.values), len(ends)
        letters = text_size(self.unit, self.doc, self.label, *self.dims, *ends)
        letters += sum(len(s) for case in self.cases for s in case.subs)
        for tree in self.equations():
            a, b, c = measure(tree)
            nodes, named, letters = nodes + a, named + b, letters + c
        return nodes, named, letters

    def _values_text(self) -> str:
        return ", ".join(repr(v) for v in self.values)

    def describe(self) -> str:
        """The element as one line of the moniac language (without unit or description).

        An element defined part by part gives one line for each part.
        """
        if self.cases:
            lines = []
            for case in self.cases:
                head = f"{self.kind} {self.name}{subscript_text(case.subs)}"
                if self.kind == "flow":
                    head += f": {self.source or ''} -> {self.target or ''}".rstrip()
                lines.append(f"{head} = {case.equation}")
            return "\n".join(lines)
        name = self.name + subscript_text(self.dims)
        if self.kind == "stock":
            init = "0" if self.equation is None else str(self.equation)
            if self.values:
                init = self._values_text()
            if self.rate is not None:
                return f"stock {name} = INTEG({self.rate}, {init})"
            return f"stock {name} = {init}"
        if self.kind == "flow":
            ends = f"{self.source or ''} -> {self.target or ''}".strip()
            return f"flow {name}: {ends} = {self.equation}"
        if self.kind == "const":
            if self.values:
                text = self._values_text()
            else:
                text = f"{self.value!r}" if self.value is not None else str(self.equation)
            return f"const {name} = {text}"
        if self.kind == "lookup":
            pts = ", ".join(f"({x!r}, {y!r})" for x, y in self.points)
            return f"lookup {self.name} = {pts}"
        if self.kind == "data":
            if self.data is not None and self.data.value is not None:
                return f"data {self.name} = {self.data.value!r}"
            return f"data {self.name}"
        return f"aux {name} = {self.equation}"


@dataclass(frozen=True)
class Macro:
    """A macro: a function that the model defines, with elements of its own.

    Every call of the macro gets its own copy of the elements, as a call of ``SMOOTH``
    gets its own hidden stock.

    Attributes
    ----------
    name:
        The macro's name, which equations call.
    params:
        The names of its parameters, in order.
    elements:
        Its own elements: stocks, flows, auxiliaries and constants, whose equations use
        the parameters, each other and the reserved names.
    result:
        The expression that a call of the macro stands for.
    doc:
        A description.
    """

    name: str
    params: tuple[str, ...] = ()
    elements: tuple[Element, ...] = ()
    result: Expr | None = None
    doc: Text | None = None


@dataclass(frozen=True)
class Model:
    """The IR of a model: its name, settings, metadata and elements.

    ``m.to_ir()`` gives it for a :class:`moniac.Model`, :func:`moniac.from_ir` turns it back
    into one, and :meth:`to_json` and :meth:`from_json` write and read it.

    Attributes
    ----------
    name:
        The model's name.
    settings:
        The simulation settings.
    elements:
        The elements, in the order they were defined. The order sets the order
        of the columns of a run; it does not change the results.
    meta:
        Further information as JSON values: the front matter of a model file
        (title, description, labels, references, thought experiments) without the
        keys that ``name`` and ``settings`` hold.
    dims:
        The model's named dimensions, in the order they were defined.
    modules:
        The model's modules, each after the module it is in.
    macros:
        The macros that the model defines.
    """

    name: str
    settings: Settings = field(default_factory=Settings)
    elements: tuple[Element, ...] = ()
    meta: Mapping[str, Any] = field(default_factory=dict)
    dims: tuple[Dimension, ...] = ()
    modules: tuple[Module, ...] = ()
    macros: tuple[Macro, ...] = ()

    def module(self, name: str) -> Module:
        """The module called ``name`` (a path such as ``plant.line1``)."""
        for m in self.modules:
            if m.name == name:
                return m
        raise KeyError(name)

    def macro(self, name: str) -> Macro:
        """The macro called ``name``."""
        for m in self.macros:
            if m.name == name:
                return m
        raise KeyError(name)

    def dimension(self, name: str) -> Dimension:
        """The dimension called ``name``."""
        for d in self.dims:
            if d.name == name:
                return d
        raise KeyError(name)

    def __iter__(self) -> Iterator[Element]:
        return iter(self.elements)

    def __len__(self) -> int:
        return len(self.elements)

    def __contains__(self, name: object) -> bool:
        return any(e.name == name for e in self.elements)

    def __getitem__(self, name: str) -> Element:
        """The element called ``name``."""
        for e in self.elements:
            if e.name == name:
                return e
        raise KeyError(name)

    def names(self, kind: str | None = None) -> list[str]:
        """Element names, optionally of one kind."""
        return [e.name for e in self.elements if kind is None or e.kind == kind]

    def to_json(self) -> str:
        """The IR as JSON text: sorted keys, two-space indents, one line per equation.

        The text carries ``"moniac_ir": IR_VERSION``. Numbers are written in Python's
        shortest round-trip form, which is the same on every platform, and fields that
        hold their default value are left out, so the text of a model changes only where
        the model does.
        """
        from .jsonio import dumps

        try:
            return dumps(self)
        except RecursionError:  # the caller's own stack was deep already
            raise ModelError(msg("stack_deep")) from None

    @classmethod
    def from_json(cls, text: str) -> Model:
        """Read the JSON written by :meth:`to_json`."""
        from .jsonio import loads

        return loads(text)
