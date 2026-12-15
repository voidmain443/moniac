"""The :class:`Model` class: build, inspect and run a system dynamics model."""

from __future__ import annotations

import copy
import difflib
import html
import math
import numbers
import warnings
from collections.abc import Callable, Iterable, Mapping
from pathlib import Path

import numpy as np
import pandas as pd

from ..errors import ModelError, SimulationError, SimulationWarning
from ..i18n import get_lang, label, msg, pick
from . import functions as F
from .compiler import CompiledModel
from .elements import Element, normalize_name
from .expr import is_number
from .integrator import ADAPTIVE, METHODS, integrate, integrate_adaptive
from .results import Ensemble
from .symbolic import Expr, Lookup, Variable, as_name, functions_used

Number = int | float

#: Keyword arguments of :meth:`Model.run` that are not constants.
RUN_OPTIONS = (
    "params",
    "start",
    "stop",
    "dt",
    "saveper",
    "method",
    "seed",
    "data",
    "include_constants",
    "replicates",
)


def _equation_text(value) -> str:
    """Equation text for a number, an :class:`Expr` or a string."""
    if isinstance(value, (bool, np.bool_)):
        raise ModelError("booleans are not valid equations")
    if isinstance(value, Expr):
        return str(value)
    if isinstance(value, Lookup):
        raise TypeError(msg("lookup_value", name=value.name))
    if isinstance(value, np.ndarray) and value.ndim == 0:
        value = value.item()
    if isinstance(value, numbers.Integral):
        return str(int(value))
    if isinstance(value, numbers.Real):
        return repr(float(value))
    if isinstance(value, (np.ndarray, list, tuple)):
        raise TypeError(msg("expr_array"))
    return str(value).strip()


def _name(value) -> str:
    """Element name from a string or a variable."""
    return normalize_name(as_name(value))


class Model:
    """A system dynamics model.

    Build it in Python: every builder method returns a :class:`~moniac.Variable`, and
    Python operators on variables write the equations::

        m = mn.Model("population", stop=100, dt=0.25, time_unit="year")
        population = m.stock("population", 1000, unit="people")
        birth_rate = m.const("birth_rate", 0.03, unit="1/year")
        lifetime = m.const("lifetime", 70, unit="year")
        m.flow("births", population * birth_rate, target=population, unit="people/year")
        m.flow("deaths", population / lifetime, source=population, unit="people/year")
        df = m.run()

    A model read from a file (:func:`moniac.load`) or from text (:func:`moniac.parse`)
    is the same object; ``m["population"]`` or ``m.population`` gives its variables.
    Iterating over a model gives its variables in the order they were defined.
    """

    def __init__(
        self,
        name: str = "model",
        *,
        start: Number = 0.0,
        stop: Number = 100.0,
        dt: Number = 1.0,
        saveper: Number | None = None,
        method: str = "euler",
        time_unit: str | None = None,
        title: str | dict | None = None,
        description: str | dict | None = None,
        meta: dict | None = None,
    ):
        self.name = name
        self.start = float(start)
        self.stop = float(stop)
        self.dt = float(dt)
        self.saveper = None if saveper is None else float(saveper)
        self.method = method
        self.time_unit = time_unit
        self.meta: dict = dict(meta or {})
        # The file the model was read from, if any. Kept apart from ``meta`` (the front
        # matter) so a model file cannot point it somewhere else.
        self.path: Path | None = None
        if title is not None:
            self.meta["title"] = title
        if description is not None:
            self.meta["description"] = description
        self._elements: dict[str, Element] = {}
        self._functions: dict = {}
        self._compiled: CompiledModel | None = None

    # ------------------------------------------------------------------
    # construction
    # ------------------------------------------------------------------
    def _put(self, element: Element, *values) -> Model:
        element.name = normalize_name(element.name)
        self._functions.update(functions_used(values))
        self._elements[element.name] = element
        self._compiled = None
        return self

    def _handle(self, name: str) -> Variable | Lookup:
        if self._elements[name].kind == "lookup":
            return Lookup(self, name)
        return Variable(self, name)

    def add(self, element: Element) -> Variable | Lookup:
        """Add a ready-made :class:`Element` (replaces one with the same name)."""
        self._put(element)
        return self._handle(element.name)

    def stock(
        self,
        name: str,
        initial: Number | Expr | str = 0.0,
        *,
        unit: str | None = None,
        doc: str | None = None,
        inflows: Iterable[str | Variable] = (),
        outflows: Iterable[str | Variable] = (),
        net: Expr | str | None = None,
        label: str | dict | None = None,
    ) -> Variable:
        """Add a stock (level) and return it.

        ``initial`` is a number or an expression of constants. The stock changes by
        the flows that name it as ``target`` (inflows) or ``source`` (outflows);
        ``inflows=``/``outflows=`` attach flows from this side instead. ``net=``
        gives the rate of change directly, like Vensim ``INTEG(net, initial)``.
        """
        self._put(
            Element(
                name,
                "stock",
                equation=_equation_text(initial),
                unit=unit,
                doc=doc,
                inflows=[_name(f) for f in inflows],
                outflows=[_name(f) for f in outflows],
                net=None if net is None else _equation_text(net),
                label=label,
            ),
            initial,
            net,
        )
        return self._handle(normalize_name(name))

    def flow(
        self,
        name: str,
        equation: Number | Expr | str,
        *,
        source: str | Variable | None = None,
        target: str | Variable | None = None,
        unit: str | None = None,
        doc: str | None = None,
        label: str | dict | None = None,
    ) -> Variable:
        """Add a flow from the stock ``source`` to the stock ``target`` and return it.

        Leave ``source`` out for a flow that comes from outside the model and
        ``target`` out for one that leaves it.
        """
        self._put(
            Element(
                name,
                "flow",
                equation=_equation_text(equation),
                source=_name(source) if source is not None else None,
                target=_name(target) if target is not None else None,
                unit=unit,
                doc=doc,
                label=label,
            ),
            equation,
        )
        return self._handle(normalize_name(name))

    def aux(
        self,
        name: str,
        equation: Number | Expr | str,
        *,
        unit: str | None = None,
        doc: str | None = None,
        label: str | dict | None = None,
    ) -> Variable:
        """Add an auxiliary variable, computed from other variables at every step, and return it."""
        self._put(
            Element(
                name, "aux", equation=_equation_text(equation), unit=unit, doc=doc, label=label
            ),
            equation,
        )
        return self._handle(normalize_name(name))

    def const(
        self,
        name: str,
        value: Number | Expr | str,
        *,
        unit: str | None = None,
        doc: str | None = None,
        label: str | dict | None = None,
    ) -> Variable:
        """Add a constant (parameter) and return it.

        ``value`` is a number, or an expression of other constants that is computed
        again whenever they change.
        """
        text = _equation_text(value)
        if is_number(text):
            element = Element(name, "const", value=float(text), unit=unit, doc=doc, label=label)
        else:
            element = Element(name, "const", equation=text, unit=unit, doc=doc, label=label)
        self._put(element, value)
        return self._handle(normalize_name(name))

    def lookup(
        self,
        name: str,
        points=None,
        *,
        x=None,
        y=None,
        unit: str | None = None,
        doc: str | None = None,
        extrapolate: bool = False,
        label: str | dict | None = None,
    ) -> Lookup:
        """Add a table function and return it; call the result to use it in an equation.

        Give the points as ``[(x1, y1), (x2, y2), ...]``, as ``x=`` and ``y=``
        sequences, or as a pandas Series (index = x). Between points the output is
        interpolated linearly; outside them it is held flat unless ``extrapolate=True``.
        """
        from .symbolic import _points

        if points is None and x is None:
            raise TypeError(msg("lookup_empty"))
        pts = tuple(_points(points, None) if points is not None else _points(x, y))
        self._put(
            Element(
                name, "lookup", points=pts, unit=unit, doc=doc, extrapolate=extrapolate, label=label
            )
        )
        return self._handle(normalize_name(name))

    def data(
        self,
        name: str,
        series=None,
        *,
        unit: str | None = None,
        doc: str | None = None,
        label: str | dict | None = None,
    ) -> Variable:
        """Add an input read from a time series (a pandas Series, interpolated in time).

        Leave ``series`` out to supply it later with ``run(data=...)``.
        """
        self._put(Element(name, "data", series=series, unit=unit, doc=doc, label=label))
        return self._handle(normalize_name(name))

    def remove(self, name: str | Variable) -> Model:
        """Delete a variable."""
        del self._elements[_name(name)]
        self._compiled = None
        return self

    def set(self, values: Mapping | None = None, /, **kwargs) -> Model:
        """Change the default value of constants: ``m.set(birth_rate=0.04)``.

        A number replaces the value; an expression of other constants makes the
        constant a computed one. Keys of ``values`` may be variables.
        """
        for raw, value in {**dict(values or {}), **kwargs}.items():
            name = _name(raw)
            e = self._elements.get(name)
            if e is None or e.kind != "const":
                raise ModelError(msg("unknown_param", name=name, hint=""))
            self._functions.update(functions_used([value]))
            text = _equation_text(value)
            if not is_number(text):
                e.value, e.equation = None, text
                self._compiled = None
            else:
                if e.value is None:
                    self._compiled = None
                e.value, e.equation = float(text), None
        return self

    def copy(self, name: str | None = None) -> Model:
        """Independent copy of the model (optionally renamed)."""
        new = copy.copy(self)
        new._elements = {k: copy.deepcopy(v) for k, v in self._elements.items()}
        new._functions = dict(self._functions)
        new.meta = copy.deepcopy(self.meta)
        new._compiled = None
        if name:
            new.name = name
        return new

    # ------------------------------------------------------------------
    # inspection
    # ------------------------------------------------------------------
    @property
    def elements(self) -> dict[str, Element]:
        """Every element by name, in the order they were defined."""
        return self._elements

    def __getitem__(self, key):
        """The variable called ``key``; a tuple of names gives a tuple of variables."""
        if isinstance(key, tuple):
            return tuple(self[k] for k in key)
        name = as_name(key)
        if name not in self._elements:
            options = difflib.get_close_matches(name, list(self._elements), n=3, cutoff=0.6)
            hint = msg("did_you_mean", options=", ".join(repr(o) for o in options))
            raise KeyError(msg("no_variable", name=name, hint=hint if options else ""))
        return self._handle(name)

    def __getattr__(self, name: str):
        # Variables are also attributes (``m.population``), as columns are in pandas.
        # Methods and settings win when a name is both.
        elements = self.__dict__.get("_elements")
        if name.startswith("_") or elements is None or name not in elements:
            raise AttributeError(f"{type(self).__name__!r} object has no attribute {name!r}")
        return self._handle(name)

    def __dir__(self):
        return [*super().__dir__(), *(n for n in self._elements if n.isidentifier())]

    def __contains__(self, name) -> bool:
        try:
            return as_name(name) in self._elements
        except TypeError:
            return False

    def __iter__(self):
        return (self._handle(n) for n in list(self._elements))

    def __len__(self) -> int:
        return len(self._elements)

    @property
    def functions(self) -> dict:
        """Python functions (:class:`~moniac.vectorize`) the equations call, by name."""
        return dict(self._functions)

    def names(self, kind: str | None = None) -> list[str]:
        """Element names, optionally of one kind: ``"stock"``, ``"flow"``, ``"aux"``,
        ``"const"``, ``"lookup"`` or ``"data"``."""
        return [n for n, e in self._elements.items() if kind is None or e.kind == kind]

    @property
    def stocks(self) -> list[str]:
        """Names of the stocks."""
        return self.names("stock")

    @property
    def flows(self) -> list[str]:
        """Names of the flows."""
        return self.names("flow")

    @property
    def auxiliaries(self) -> list[str]:
        """Names of the auxiliary variables."""
        return self.names("aux")

    @property
    def constants(self) -> list[str]:
        """Names of the constants."""
        return self.names("const")

    @property
    def lookup_names(self) -> list[str]:
        """Names of the table functions."""
        return self.names("lookup")

    @property
    def params(self) -> dict[str, float]:
        """Current constant values (computed constants are evaluated)."""
        out: dict[str, float] = {}
        for n, e in self._elements.items():
            if e.kind == "const" and e.value is not None:
                out[n] = e.value
        if any(e.kind == "const" and e.value is None for e in self._elements.values()):
            comp = self.compiled
            env = {**out}
            for name in comp.const_order:
                code = comp.code(comp.nodes[name].expr)
                ns = comp.namespace()
                ns.update({"v_" + k: v for k, v in env.items()})
                ns.update(
                    {
                        "_DT": self.dt,
                        "_T0": self.start,
                        "_T1": self.stop,
                        "_PI": math.pi,
                        "_SAVEPER": self.saveper or self.dt,
                    }
                )
                env[name] = float(eval(code, ns))  # noqa: S307 - code generated from a checked AST
                out[name] = env[name]
        return out

    @property
    def units(self) -> dict[str, str]:
        """Unit of every element that has one."""
        return {n: e.unit for n, e in self._elements.items() if e.unit}

    @property
    def title(self) -> str:
        """Title from the front matter in the current language, else the name."""
        return pick(self.meta.get("title")) or self.name

    @property
    def description(self) -> str | None:
        """Description from the front matter in the current language."""
        return pick(self.meta.get("description") or self.meta.get("summary"))

    def label(self, name: str, lang: str | None = None) -> str:
        """Display label for a variable in the current language."""
        lang = lang or get_lang()
        e = self._elements.get(name)
        if e is not None and e.label:
            got = pick(e.label, lang)
            if got:
                return got
        labels = self.meta.get("labels") or {}
        table = labels.get(lang) or {}
        return table.get(name, name)

    @property
    def compiled(self) -> CompiledModel:
        """The compiled form the integrators run (built on first use)."""
        if self._compiled is None:
            self._compiled = CompiledModel(self)
        return self._compiled

    def source(self) -> str:
        """The Python code generated for this model (for learning and debugging)."""
        comp = self.compiled
        comp.factory(frozenset())
        return comp.sources[frozenset()]

    def variables(self) -> pd.DataFrame:
        """Table of all elements: kind, equation, unit and description."""
        rows = []
        for e in self._elements.values():
            eq = e.describe()
            if e.kind == "flow":
                arrow = f"{e.source or '☁'} → {e.target or '☁'}"
                eq = f"[{arrow}] {eq}"
            rows.append(
                {
                    "name": e.name,
                    "kind": e.kind,
                    "equation": eq,
                    "unit": e.unit or "",
                    "doc": pick(e.doc) or "",
                }
            )
        return pd.DataFrame(rows, columns=["name", "kind", "equation", "unit", "doc"]).set_index(
            "name"
        )

    def summary(self) -> str:
        """One line with the number of stocks, flows, auxiliaries and constants."""
        return msg(
            "model_summary",
            stocks=len(self.stocks),
            flows=len(self.flows),
            aux=len(self.auxiliaries),
            consts=len(self.constants),
        )

    def __repr__(self) -> str:
        return f"<Model {self.name!r}: {self.summary()}>"

    def _repr_html_(self) -> str:
        table = self.variables()
        table["kind"] = [label(k) for k in table["kind"]]
        table = table.rename(columns={c: label(c) for c in ("kind", "equation", "unit", "doc")})
        desc = self.description
        settings = f"{self.start:g} → {self.stop:g}, dt={self.dt:g}, {self.method}" + (
            f", {self.time_unit}" if self.time_unit else ""
        )
        parts = [
            f"<div><p><b>{html.escape(self.title)}</b> — {html.escape(self.summary())}<br>",
            f"<small>{html.escape(settings)}</small></p>",
        ]
        if desc:
            parts.append(f"<p>{html.escape(desc)}</p>")
        parts.append(table.to_html(escape=True))
        parts.append("</div>")
        return "".join(parts)

    # ------------------------------------------------------------------
    # text formats
    # ------------------------------------------------------------------
    @classmethod
    def from_text(cls, text: str, name: str | None = None) -> Model:
        """Same as :func:`moniac.parse`."""
        from ..dsl.parser import parse

        return parse(text, name=name)

    @classmethod
    def from_file(cls, path) -> Model:
        """Same as :func:`moniac.parse_file`."""
        from ..dsl.parser import parse_file

        return parse_file(path)

    def to_text(self) -> str:
        """The model in the moniac language (equations only)."""
        from ..dsl.writer import to_text

        return to_text(self)

    def to_markdown(self) -> str:
        """A literate Markdown document with front matter and an ``sd`` block."""
        from ..dsl.writer import to_markdown

        return to_markdown(self)

    def save(self, path) -> None:
        """Save as a Markdown model file (``.md``).

        A model whose equations call Python functions (:class:`~moniac.vectorize`)
        cannot be saved, because a model file holds no Python code.
        """
        if self._functions:
            raise ModelError(msg("function_save", names=", ".join(sorted(self._functions))))
        Path(path).write_text(self.to_markdown(), encoding="utf-8")

    # ------------------------------------------------------------------
    # running
    # ------------------------------------------------------------------
    def _resolve_time(self, start, stop, dt, saveper):
        t0 = self.start if start is None else float(start)
        t1 = self.stop if stop is None else float(stop)
        step = self.dt if dt is None else float(dt)
        if not (step > 0 and t1 > t0 and math.isfinite(t0) and math.isfinite(t1)):
            raise SimulationError(msg("bad_time", start=t0, stop=t1, dt=step))
        save = (
            saveper if saveper is not None else (self.saveper if self.saveper is not None else step)
        )
        save = max(float(save), step)
        return t0, t1, step, save

    def _inputs(self, params: Mapping | None, data) -> tuple[dict, dict, dict, int | None, dict]:
        comp = self.compiled
        values: dict[str, object] = {}
        for n, e in self._elements.items():
            if e.kind == "const" and e.value is not None:
                values[n] = np.float64(e.value)
        dynamic: dict[str, Callable] = {}
        lookups = dict(comp.lookups)
        sizes: dict[str, int] = {}
        varied: dict[str, np.ndarray] = {}
        for raw_name, val in (params or {}).items():
            name = normalize_name(as_name(raw_name))
            e = self._elements.get(name)
            if e is None or e.kind not in ("const", "lookup", "data"):
                hint = comp._hint(
                    name,
                    self.names("const") + self.lookup_names + self.names("data") + [*RUN_OPTIONS],
                )
                raise ModelError(msg("unknown_param", name=name, hint=hint))
            if e.kind == "lookup":
                lookups[name] = (
                    val if isinstance(val, F.LookupTable) else F.LookupTable(val, e.extrapolate)
                )
            elif e.kind == "data":
                dynamic[name] = _time_function(val, name)
            elif isinstance(val, pd.Series) or (callable(val) and not isinstance(val, np.ndarray)):
                dynamic[name] = _time_function(val, name)
            elif isinstance(val, (list, tuple, np.ndarray)):
                arr = np.asarray(val, dtype=float).ravel()
                sizes[name] = len(arr)
                values[name] = arr
                varied[name] = arr
            else:
                values[name] = np.float64(val)
        frame = None
        if data is not None:
            frame = data if isinstance(data, Mapping) else {c: data[c] for c in data.columns}
        for n, e in self._elements.items():
            if e.kind != "data" or n in dynamic:
                continue
            if frame is not None and n in frame:
                dynamic[n] = _time_function(frame[n], n)
            elif e.series is not None:
                dynamic[n] = _time_function(e.series, n)
            else:
                raise SimulationError(msg("missing_data", name=n))
        size = None
        if sizes:
            distinct = set(sizes.values())
            if len(distinct) != 1:
                raise ModelError(msg("ensemble_size", sizes=sizes))
            size = distinct.pop()
        return values, dynamic, lookups, size, varied

    def run(
        self,
        params: Mapping | None = None,
        *,
        start: Number | None = None,
        stop: Number | None = None,
        dt: Number | None = None,
        saveper: Number | None = None,
        method: str | None = None,
        seed: int | None = 0,
        data=None,
        include_constants: bool = False,
        replicates: int | None = None,
        **overrides,
    ):
        """Simulate the model.

        ``m.run(saving_rate=0.3)`` runs with one constant changed, so a ``for`` loop
        over values is a sweep; an array value (``saving_rate=np.linspace(0.1, 0.4, 7)``)
        runs all of them at once and returns an :class:`Ensemble`.

        Parameters
        ----------
        params:
            Overrides for constants, lookups and data variables, keyed by name or by
            variable. A number replaces a constant; a list or array runs an
            *ensemble* (one run per value, all in one vectorised pass); a
            :class:`pandas.Series` or a function of time makes the constant
            time-varying.
        start, stop, dt, saveper, method:
            Override the model's time settings. ``method`` is ``"euler"``,
            ``"rk2"`` or ``"rk4"``.
        seed:
            Seed for random functions (runs with the same seed are identical).
        data:
            A DataFrame or dict of Series for ``data`` variables.
        include_constants:
            Add a column for every constant to a single run's table (the
            values are also in ``df.attrs["params"]``).
        replicates:
            Run this many copies at once (useful with random functions, which
            then draw independently for every copy). Returns an Ensemble.
        **overrides:
            Constants by name, the same as ``params`` (``m.run(saving_rate=0.3)``).
            A constant whose name is one of the options above goes in ``params``.

        Returns
        -------
        pandas.DataFrame for a single run, :class:`Ensemble` when any parameter
        is an array.
        """
        t0, t1, step, save = self._resolve_time(start, stop, dt, saveper)
        method = (method or self.method or "euler").lower()
        if method not in METHODS:
            raise SimulationError(f"unknown method {method!r}; use one of {METHODS}")
        if overrides:
            params = {**{as_name(k): v for k, v in (params or {}).items()}, **overrides}
        values, dynamic, lookups, size, varied = self._inputs(params, data)
        if replicates is not None:
            if size is not None and size != int(replicates):
                raise ModelError(
                    msg(
                        "ensemble_size",
                        sizes={"replicates": replicates, **{k: len(v) for k, v in varied.items()}},
                    )
                )
            size = int(replicates)
        comp = self.compiled
        ctx = F.RunContext(t0, t1, step, seed=seed, size=size)
        ctx.saveper = save
        factory = comp.factory(frozenset(dynamic))
        init, ev = factory(values, lookups, dynamic, ctx)
        if method in ADAPTIVE:
            blockers = comp.step_features(frozenset(dynamic))
            if blockers:
                raise SimulationError(
                    f"method {method!r} cannot run a model with {', '.join(blockers)}; use euler, rk2 or rk4"
                )
            ctx.half_dt = 1e-9 * max(1.0, abs(t1 - t0))
            times, out = integrate_adaptive(
                init, ev, ctx, len(comp.stock_names), len(comp.record_names), method
            )
        else:
            times, out = integrate(
                init, ev, ctx, len(comp.stock_names), len(comp.record_names), method
            )
        meta = {
            "model": self.name,
            "time_unit": self.time_unit,
            "units": self.units,
            "kinds": {n: self._elements[n].kind for n in comp.record_names},
            # constants too, so a chart of runs that vary a constant can name it
            "labels": {n: self.label(n) for n in (*comp.record_names, *self._elements)},
            "method": method,
            "dt": step,
        }
        self._warn_nonfinite(times, out, comp.record_names)
        if size is None:
            df = pd.DataFrame(
                out, index=pd.Index(times, name="time"), columns=list(comp.record_names)
            )
            if include_constants:
                for n, v in values.items():
                    df[n] = float(v)
            df.attrs.update(meta)
            df.attrs["params"] = {k: float(v) for k, v in values.items() if np.ndim(v) == 0}
            return df
        params_frame = pd.DataFrame(varied) if varied else pd.DataFrame(index=pd.RangeIndex(size))
        return Ensemble(times, comp.record_names, out, params_frame, meta)

    @staticmethod
    def _warn_nonfinite(times, out, names) -> None:
        bad = ~np.isfinite(out)
        if not bad.any():
            return
        idx = np.argwhere(bad)[0]
        warnings.warn(
            msg("nonfinite", name=names[idx[1]], time=f"{times[idx[0]]:g}"),
            SimulationWarning,
            stacklevel=3,
        )

    # ------------------------------------------------------------------
    # analysis shortcuts
    # ------------------------------------------------------------------
    def check(self, units: bool = True):
        """Structural and unit checks; returns a list of issues (empty is good)."""
        from .units import check_model

        _ = self.compiled  # structural errors raise here
        return check_model(self) if units else []

    def loops(self, **kwargs) -> pd.DataFrame:
        """Feedback loops with their polarity (R = reinforcing, B = balancing)."""
        from ..analysis.loops import loops

        return loops(self, **kwargs)

    def links(self, **kwargs) -> pd.DataFrame:
        """Causal links with their polarity."""
        from ..analysis.loops import links

        return links(self, **kwargs)

    def diagram(
        self,
        kind: str = "sfd",
        *,
        style: str = "sketch",
        run=None,
        baseline=None,
        positions=None,
        lang: str | None = None,
        **kwargs,
    ):
        """Stock-and-flow (``"sfd"``) or causal loop (``"cld"``) diagram.

        The default ``style="sketch"`` draws the model in system dynamics notation as
        SVG: stocks as boxes, flows as pipes with valves, curved links marked with
        their polarity, and R/B markers for the feedback loops. ``run=`` (a result,
        or ``True`` to run the model) puts a small graph of each variable's behaviour
        into the diagram and ``baseline=`` adds a second run in grey. A layout saved
        from :meth:`studio` is used when there is one. ``style="mermaid"`` gives the
        Mermaid text diagram (``direction=``, ``constants=``, ``polarity=``).
        """
        if style == "mermaid":
            from ..viz.diagram import model_diagram

            return model_diagram(self, kind=kind, **kwargs)
        if style != "sketch":
            raise ValueError(f"style must be 'sketch' or 'mermaid', not {style!r}")
        from ..viz.sketch import cld_sketch, sketch

        if kind == "cld":
            from ..dsl.cld import CLD

            return cld_sketch(CLD.from_model(self), positions=positions)
        if kind != "sfd":
            raise ValueError(f"kind must be 'sfd' or 'cld', not {kind!r}")
        if run is True:
            run = self.run()
        if baseline is True:
            baseline = self.run()
        return sketch(self, run=run, baseline=baseline, positions=positions, lang=lang, **kwargs)

    def studio(
        self,
        *,
        port: int | None = None,
        open_browser: bool = True,
        lang: str | None = None,
        **kwargs,
    ):
        """Open the model in moniac studio, a page served from this computer.

        The page shows the stock-and-flow diagram with a slider on every constant
        and a small graph in every variable; moving a slider re-runs the model at
        once, and a time player fills the stocks and runs the flows. Returns the
        running :class:`moniac.viz.studio.Studio`: ``.url`` is its address,
        ``.show()`` embeds it in a local notebook and ``.stop()`` ends it. Other
        keywords go to :meth:`run`.
        """
        from ..viz.studio import studio

        return studio(self, port=port, open_browser=open_browser, lang=lang, **kwargs)

    def equilibrium(self, **kwargs):
        """Find a steady state and classify its stability."""
        from ..analysis.equilibrium import equilibrium

        return equilibrium(self, **kwargs)

    def sweep(self, param: str | Variable, values, **kwargs) -> Ensemble:
        """Run once per value of ``param`` (vectorised)."""
        from ..analysis.sensitivity import sweep

        return sweep(self, as_name(param), values, **kwargs)

    def monte_carlo(self, dists: Mapping | None = None, n: int = 200, **kwargs) -> Ensemble:
        """Monte Carlo runs with parameters drawn from ``dists``."""
        from ..analysis.sensitivity import monte_carlo

        return monte_carlo(self, dists, n=n, **kwargs)

    def explore(self, params=None, watch=None, **kwargs):
        """Sliders for constants that re-run the model and redraw it (Jupyter).

        ``params`` names the constants to put on sliders (default: every constant
        with a number value, up to 12) and ``watch`` the variables to draw
        (default: the stocks, up to 4). ``ranges={"name": (min, max)}`` overrides
        a slider's range; other keywords go to :meth:`run`. The run with the
        default values stays on the chart in grey. See
        :class:`moniac.viz.explore.Explorer`.
        """
        from ..viz.explore import Explorer

        return Explorer(self, params, watch, **kwargs)

    def simulator(self, **kwargs):
        """Step-by-step simulator for interactive use and decision games."""
        from ..experiment.simulator import Simulator

        return Simulator(self, **kwargs)

    @property
    def experiments(self) -> list[dict]:
        """Thought experiments shipped with the model (from its front matter)."""
        return list(self.meta.get("experiments") or [])

    def experiment(self, id: str | None = None, **run_kwargs):
        """Run a thought experiment from the model file: baseline vs. scenario."""
        from ..experiment.scenarios import run_thought_experiment

        return run_thought_experiment(self, id, **run_kwargs)


def _time_function(value, name: str) -> Callable:
    """Turn a Series, DataFrame column, (times, values) pair, number or callable into f(t)."""
    from ..data.timeutil import time_values

    if isinstance(value, F.TimeSeriesInput):
        return value
    if isinstance(value, pd.DataFrame):
        if value.shape[1] != 1:
            raise ModelError(f"data for '{name}' must be a single column")
        value = value.iloc[:, 0]
    if isinstance(value, pd.Series):
        return F.TimeSeriesInput(time_values(value.index), value.to_numpy(dtype=float), name)
    if isinstance(value, tuple) and len(value) == 2:
        return F.TimeSeriesInput(value[0], value[1], name)
    if isinstance(value, (int, float, np.floating)):
        v = float(value)
        return lambda t: v
    if callable(value):
        return value
    raise ModelError(f"cannot use {type(value).__name__} as a time series for '{name}'")
