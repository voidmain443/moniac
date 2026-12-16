"""The model IR: a model, its simulation settings and its elements.

Every way of writing a model (the Python API, SD-Markdown, the Vensim reader) produces
this one form, and the compiler checks and runs it. The classes are frozen dataclasses:
build a new one with :func:`dataclasses.replace` to change a field.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from dataclasses import dataclass, field
from typing import Any

from .nodes import Expr

#: The version of the IR and its JSON form. A reader accepts documents of the same major
#: version and an equal or lower minor version.
IR_VERSION = "0.1"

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
    owner: str | None = None

    @property
    def hidden(self) -> bool:
        """True for an element that a stateful function added (expanded IR only)."""
        return self.owner is not None

    def describe(self) -> str:
        """The element as one line of the moniac language (without unit or description)."""
        if self.kind == "stock":
            init = "0" if self.equation is None else str(self.equation)
            if self.rate is not None:
                return f"stock {self.name} = INTEG({self.rate}, {init})"
            return f"stock {self.name} = {init}"
        if self.kind == "flow":
            ends = f"{self.source or ''} -> {self.target or ''}".strip()
            return f"flow {self.name}: {ends} = {self.equation}"
        if self.kind == "const":
            text = f"{self.value!r}" if self.value is not None else str(self.equation)
            return f"const {self.name} = {text}"
        if self.kind == "lookup":
            pts = ", ".join(f"({x!r}, {y!r})" for x, y in self.points)
            return f"lookup {self.name} = {pts}"
        if self.kind == "data":
            if self.data is not None and self.data.value is not None:
                return f"data {self.name} = {self.data.value!r}"
            return f"data {self.name}"
        return f"aux {self.name} = {self.equation}"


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
    """

    name: str
    settings: Settings = field(default_factory=Settings)
    elements: tuple[Element, ...] = ()
    meta: Mapping[str, Any] = field(default_factory=dict)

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

        return dumps(self)

    @classmethod
    def from_json(cls, text: str) -> Model:
        """Read the JSON written by :meth:`to_json`."""
        from .jsonio import loads

        return loads(text)
