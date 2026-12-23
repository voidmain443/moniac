"""Named dimensions: one definition for a family of variables.

A :class:`Dim` is a name with elements (``region`` with ``seoul``, ``busan``, ``rest``). A
variable with dimensions holds one value for every combination of their elements, and
equations combine such variables by the names of their dimensions, as xarray does::

    region = mn.Dim("region", ["seoul", "busan", "rest"])
    age = mn.Dim("age", ["0-14", "15-64", "65+"])
    pop = m.stock("population", 100, dims=(region, age))
    m.flow("deaths", pop * mortality, source=pop)       # mortality may have age alone
    m.aux("national", pop.sum(("region", "age")))

This module holds the class, the reading of values given by element (a pandas Series or
DataFrame, a dictionary, an array) and :class:`Space`, which works out the dimensions of
every expression of a model's IR and reports the ones that do not fit
(:class:`~moniac.DimensionError`). The compiler runs :func:`check_dims` on every model
that has dimensions; the code generator and the expansion of stateful functions use the
same :class:`Space`.
"""

from __future__ import annotations

import contextlib
import difflib
import itertools
import math
from collections.abc import Iterable, Iterator, Mapping, Sequence
from typing import Any, cast

import numpy as np
import pandas as pd

from .. import ir
from ..errors import DimensionError, EquationError, shown_text
from ..i18n import msg
from ..ir.model import subscript_text
from ..ir.nodes import is_label, label_text
from . import functions as F
from .elements import normalize_name
from .expr import reserved_kind

#: The functions that remove the dimensions marked with ``!`` in their argument.
REDUCERS = ("SUM", "PROD", "VMIN", "VMAX")
#: The most numbers that one expression may compute at a time: the product of the sizes
#: of the dimensions that meet in it, those that ``!`` marks included (SEM-DIM-7).
MAX_NUMBERS = 10_000_000
#: The most values that the variables of one model hold in all: a variable with
#: dimensions holds one for each combination of their elements, and the hidden elements
#: of stateful functions count as the variables do (SEM-DIM-8).
MAX_VALUES = 2_000_000
#: The most dimensions of one variable, and the most that meet in one expression
#: (SEM-DIM-9). An array of the oldest NumPy that moniac supports has at most 32
#: dimensions, and the runs of an ensemble add one in front.
MAX_DIMS = 16


@contextlib.contextmanager
def not_too_deep(error: type[Exception], message: str = "stack_deep") -> Iterator[None]:
    """Turn a ``RecursionError`` of the passes that call themselves for each level of an
    equation into ``error``: the caller's own stack was deep already, or the equation is
    a sum of hundreds of terms (``model_deep``, the words of :meth:`Model.run`)."""
    try:
        yield
    except RecursionError:
        raise error(msg(message)) from None


@contextlib.contextmanager
def compiling() -> Iterator[None]:
    """Turn what Python raises for the code of an equation that is too long or nested too
    deep into the :class:`~moniac.EquationError` of :meth:`Model.run`."""
    try:
        yield
    except (RecursionError, SyntaxError, MemoryError):
        raise EquationError(msg("model_deep")) from None


def shown_count(count: int) -> str:
    """``count`` as a message shows it: its digits, or a power of ten that it reaches
    when it is too long to print."""
    if count.bit_length() <= 64:
        return str(count)
    return f"1e{(count.bit_length() - 1) * 30103 // 100000}"


def check_dim_count(dims: Sequence[object], owner: str, meet: bool = False) -> None:
    """Refuse more than :data:`MAX_DIMS` dimensions: those of the variable ``owner``,
    or with ``meet`` those that meet in one expression of its equation (SEM-DIM-9).

    The question needs no product of sizes, so it is asked before the others: what
    follows it multiplies at most :data:`MAX_DIMS` sizes and makes arrays that NumPy
    can hold."""
    if len(dims) > MAX_DIMS:
        key = "dims_meet_too_many" if meet else "dims_too_many"
        raise DimensionError(msg(key, owner=owner, count=len(dims), limit=MAX_DIMS), name=owner)


def check_values(
    count: int, have: int, owner: str, dims: Sequence[str], hidden: bool = False
) -> int:
    """``have + count``: the values that a model's variables hold once ``owner``, a
    variable over ``dims`` with ``count`` values, joins those that hold ``have``.

    Raises :class:`~moniac.DimensionError` when a model may not hold that many
    (SEM-DIM-8). ``count`` is the product of the sizes of ``dims``, so the question is
    asked before an array of the variable is made. With ``hidden``, the values are those
    of a hidden element that a stateful function of ``owner`` added. The number of
    ``dims`` is asked first (SEM-DIM-9)."""
    check_dim_count(dims, owner)
    if have + count > MAX_VALUES:
        raise DimensionError(
            msg(
                "values_too_many_hidden" if hidden else "values_too_many",
                owner=owner,
                count=shown_count(count),
                dims=subscript_text(dims),
                have=have,
                limit=MAX_VALUES,
            ),
            name=owner,
        )
    return have + count


class Labels(tuple):
    """The elements of a dimension, in order: a tuple that finds an element in one step,
    however many elements the dimension has."""

    def _places(self) -> dict[Any, int]:
        places = self.__dict__.get("places")
        if places is None:
            places = {}
            for place, label in enumerate(self):
                places.setdefault(label, place)
            self.__dict__["places"] = places
        return places

    def __contains__(self, label: object) -> bool:
        try:
            return label in self._places()
        except TypeError:  # a value that no table can hold is no element
            return False

    def index(self, label: Any, *span: Any) -> int:
        if span:
            return super().index(label, *span)
        try:
            return self._places()[label]
        except (KeyError, TypeError):
            raise ValueError(f"{label!r} is not an element") from None


#: Every function that reads the dimensions marked with ``!`` in its arguments.
MARKED = (*REDUCERS, "VECTOR_SELECT", *F.ALONG)


def clean_label(label: Any, dim: str = "?") -> str:
    """The name of an element of a dimension, as a model holds it: in the form NFKC, as a
    name is, and without blanks at its ends.

    A number becomes its text (``0`` is ``"0"``). Raises :class:`~moniac.DimensionError`
    for text that a model file could not write on its line and read back as it is, or
    that does not show what it holds: with a comma, a bracket, a quote, a backslash,
    one of ``! # ; : =``, two blanks in a row, or a character that is not a letter, a
    mark, a number, a punctuation mark or a symbol (a tab, a line break and a
    zero-width space are none).
    """
    if isinstance(label, (bool, np.bool_)) or not isinstance(label, (str, int, np.integer)):
        if not isinstance(label, (float, np.floating)) or float(label) != int(label):
            raise DimensionError(msg("dim_bad_label", label=label, dim=dim))
        label = int(label)
    text = label_text(label)
    if not is_label(text):
        raise DimensionError(msg("dim_bad_label", label=shown_text(text), dim=dim))
    return text


def shown_names(names: Iterable[str], most: int = 5) -> str:
    """The first ``most`` of ``names`` as a message lists them, each by
    :func:`shown_text`, and the number of the rest: a model can have thousands."""
    names = list(names)
    shown = ", ".join(map(shown_text, names[:most]))
    more = len(names) - most
    return shown if more <= 0 else msg("names_more", names=shown, count=more)


class Dim:
    """A named dimension: ``mn.Dim("region", ["seoul", "busan", "rest"])``.

    Pass it as ``dims=`` to :meth:`Model.stock <moniac.Model.stock>` and the other
    builder methods; the model remembers it (:attr:`Model.dims <moniac.Model.dims>`).
    Two dimensions are equal when they have the same name and the same elements in the
    same order.

    Attributes
    ----------
    name:
        The dimension's name: an identifier, as a variable's name.
    elements:
        The names of its elements, in order. Numbers become text (``0`` is ``"0"``).
    """

    __slots__ = ("elements", "name")

    def __init__(self, name: str, elements: Iterable[Any]):
        try:
            self.name = normalize_name(name)
        except Exception:
            raise DimensionError(msg("dim_bad_name", name=name)) from None
        if isinstance(elements, (str, bytes)):
            raise DimensionError(msg("dim_bad_label", label=elements, dim=self.name))
        labels = tuple(clean_label(e, self.name) for e in elements)
        if not labels:
            raise DimensionError(msg("dim_empty", dim=self.name))
        seen: set[str] = set()
        for label in labels:  # one pass: a dimension of a file may have many elements
            if label in seen:
                raise DimensionError(msg("dim_label_twice", dim=self.name, label=label))
            seen.add(label)
        self.elements = Labels(labels)

    def __len__(self) -> int:
        return len(self.elements)

    def __iter__(self):
        return iter(self.elements)

    def __contains__(self, label: object) -> bool:
        return label_text(label) in self.elements

    def index(self, label: Any) -> int:
        """The position of the element ``label``."""
        text = label_text(label)
        if text not in self.elements:
            raise DimensionError(
                msg(
                    "dim_no_label",
                    label=shown_text(text),
                    dim=self.name,
                    elements=shown_names(self.elements),
                )
            )
        return self.elements.index(text)

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Dim):
            return NotImplemented
        return self.name == other.name and self.elements == other.elements

    def __hash__(self) -> int:
        return hash((self.name, self.elements))

    def __repr__(self) -> str:
        shown = (
            list(self.elements)
            if len(self) <= 8
            else [*self.elements[:6], "...", self.elements[-1]]
        )
        return f"Dim({self.name!r}, [{', '.join(repr(e) if e != '...' else e for e in shown)}])"

    def to_ir(self) -> ir.Dimension:
        """The dimension as the model IR holds it."""
        return ir.Dimension(self.name, self.elements)


def dim_name(value: Any) -> str:
    """The name of a dimension given as a :class:`Dim` or as its name, which is what
    it is after NFKC, as every name is (LANG-LEX-5)."""
    if isinstance(value, Dim):
        return value.name
    if isinstance(value, str):
        return label_text(value)
    raise TypeError(msg("dim_type", what=type(value).__name__))


def dim_names(value: Any) -> tuple[str, ...]:
    """The names of the dimensions in ``dims=``: one dimension or several."""
    if value is None:
        return ()
    if isinstance(value, (Dim, str)):
        return (dim_name(value),)
    return tuple(dim_name(v) for v in value)


def did_you_mean(name: str, pool: Iterable[str]) -> str:
    """A "did you mean ...?" hint with up to three close matches of ``name`` in ``pool``.

    Empty when nothing is close. Error messages about unknown names end with it.
    """
    pool = list(pool)
    options = difflib.get_close_matches(name, pool, n=3, cutoff=0.6)
    if not options:
        options = [p for p in pool if p.lower() == name.lower()][:3]
    if not options:
        return ""
    return msg("did_you_mean", options=", ".join(f"'{shown_text(o)}'" for o in options))


# --------------------------------------------------------------------------
# values by element
# --------------------------------------------------------------------------


def _shape(dims: Sequence[Dim]) -> tuple[int, ...]:
    return tuple(len(d) for d in dims)


def _dims_text(dims: Sequence[Dim]) -> str:
    return subscript_text([d.name for d in dims])


def key_subs(key: Any, dims: Sequence[Dim], owner: str) -> tuple[str, ...]:
    """A key of a mapping by element as one subscript for each dimension of ``dims``.

    The key is an element or a tuple of elements, each of one dimension, in any order;
    a dimension without an element in the key stands for all of its elements and is
    written as its own name.
    """
    parts = key if isinstance(key, tuple) else (key,)
    subs = [d.name for d in dims]
    for part in parts:
        label = label_text(part)
        found = [i for i, d in enumerate(dims) if label in d.elements and subs[i] == d.name]
        if len(found) != 1:
            names = ", ".join(d.name for d in dims)
            if any(label in d.elements for d in dims):
                raise DimensionError(
                    msg(
                        "sub_ambiguous",
                        sub=label,
                        text=repr(key),
                        owner=owner,
                        var=owner,
                        dims=names,
                    ),
                    name=owner,
                )
            hint = did_you_mean(label, [x for d in dims for x in d.elements])
            raise DimensionError(
                msg("key_unknown", sub=label, owner=owner, dims=names, hint=hint), name=owner
            )
        subs[found[0]] = label
    return tuple(subs)


def _index(subs: Sequence[str], dims: Sequence[Dim]) -> tuple:
    return tuple(slice(None) if s == d.name else d.elements.index(s) for s, d in zip(subs, dims))


def _combo_text(position: Sequence[int], dims: Sequence[Dim]) -> str:
    return subscript_text([d.elements[i] for i, d in zip(position, dims)])


def _fill_from_mapping(
    out: np.ndarray, seen: np.ndarray, items: Mapping, dims: Sequence[Dim], owner: str
) -> None:
    for key, value in items.items():
        index = _index(key_subs(key, dims, owner), dims)
        if isinstance(value, (bool, np.bool_)) or np.ndim(value) != 0:
            raise DimensionError(msg("values_number", owner=owner, value=repr(value)), name=owner)
        out[index] = float(value)
        seen[index] += 1


def _series_mapping(series: pd.Series, dims: Sequence[Dim], owner: str) -> dict:
    index = series.index
    names = [d.name for d in dims]
    given = [label_text(n) if isinstance(n, str) else n for n in index.names]
    if index.nlevels != len(dims):
        raise DimensionError(
            msg("values_levels", owner=owner, got=index.nlevels, dims=_dims_text(dims)), name=owner
        )
    if index.nlevels > 1 and set(given) == set(names) and given != names:
        series = series.reorder_levels([given.index(n) for n in names])
    out = {}
    for key, value in series.items():
        if pd.isna(value):
            continue
        out[key if isinstance(key, tuple) else (key,)] = value
    return out


def _table_series(table: pd.DataFrame, dims: Sequence[Dim]) -> pd.Series:
    """A DataFrame as a Series over its row and column levels, rows first."""
    names = [d.name for d in dims]
    given = [*table.index.names, *table.columns.names]
    given = [label_text(n) if isinstance(n, str) else n for n in given]
    if set(given) != set(names) and len(dims) == 2:
        # no names on the axes: rows are the first dimension unless the labels say otherwise
        rows = {label_text(x) for x in table.index}
        if rows <= set(dims[1].elements) and not rows <= set(dims[0].elements):
            table = table.T
        table = table.rename_axis(index=names[0], columns=names[1])
    # index levels first, then the column levels
    return cast(pd.Series, table.T.unstack())


def as_values(value: Any, dims: Sequence[Dim], owner: str, base: np.ndarray | None = None) -> Any:
    """The value of a constant, or the initial value of a stock, with dimensions.

    ``value`` is a number (returned as a float: it holds for every element), a pandas
    Series or DataFrame whose index levels carry the dimension names (without names,
    the levels are taken in the order of ``dims``), a dictionary from element (or tuple
    of elements) to number, or an array or nested list in the order of ``dims``. Returns
    an array of the shape of ``dims``. Every element must get a value, unless ``base``
    gives the values of the others (as for an override in :meth:`Model.run`).
    """
    if isinstance(value, np.ndarray) and value.ndim == 0:
        value = value.item()
    if isinstance(value, (int, float, np.integer, np.floating)) and not isinstance(value, bool):
        return float(value)
    shape = _shape(dims)
    check_values(math.prod(shape), 0, owner, [d.name for d in dims])
    if isinstance(value, pd.DataFrame):
        value = _table_series(value, dims)
    if isinstance(value, pd.Series):
        value = _series_mapping(value, dims, owner)
    if isinstance(value, Mapping):
        out = np.full(shape, np.nan) if base is None else np.array(base, dtype=float)
        seen = np.zeros(shape, dtype=int)
        _fill_from_mapping(out, seen, value, dims, owner)
        if base is None and not seen.all():
            missing = np.argwhere(seen == 0)[0]
            raise DimensionError(
                msg("values_missing", owner=owner, text=_combo_text(missing, dims)), name=owner
            )
        return out
    try:
        arr = np.array(value, dtype=float)
    except (TypeError, ValueError):
        raise DimensionError(
            msg("values_number", owner=owner, value=repr(value)), name=owner
        ) from None
    if arr.shape != shape:
        raise DimensionError(
            msg("values_shape", owner=owner, got=arr.shape, dims=_dims_text(dims), expected=shape),
            name=owner,
        )
    return arr


# --------------------------------------------------------------------------
# the dimensions of expressions
# --------------------------------------------------------------------------


def union(*groups: Sequence[str]) -> tuple[str, ...]:
    """The dimensions of several operands together, each once, in the order met."""
    out: dict[str, None] = {}
    for group in groups:
        for d in group:
            out.setdefault(d)
    return tuple(out)


class Space:
    """The dimensions of a model and of each of its elements.

    Attributes
    ----------
    labels:
        The elements of every dimension, by the dimension's name.
    of:
        The dimensions of every element, by the element's name. The expansion of
        stateful functions adds its hidden elements.
    lookups:
        The names of the model's lookups, whose calls are not built-in functions.
    """

    def __init__(
        self,
        dims: Iterable[ir.Dimension],
        of: Mapping[str, tuple[str, ...]],
        lookups: Iterable[str] = (),
    ):
        self.labels: dict[str, tuple[str, ...]] = {d.name: Labels(d.elements) for d in dims}
        self.of: dict[str, tuple[str, ...]] = dict(of)
        self.lookups = set(lookups)

    @classmethod
    def of_model(cls, model: ir.Model) -> Space:
        """The space of an IR: its dimensions and the declared dimensions of its elements."""
        lookups = [e.name for e in model.elements if e.kind == "lookup"]
        return cls(model.dims, {e.name: e.dims for e in model.elements}, lookups)

    def __bool__(self) -> bool:
        return bool(self.labels)

    def shape(self, dims: Sequence[str]) -> tuple[int, ...]:
        """The number of elements of each of ``dims``."""
        return tuple(len(self.labels[d]) for d in dims)

    def size(self, dims: Sequence[str]) -> int:
        """The number of values of a variable with ``dims``, as an exact whole number."""
        return math.prod(self.shape(dims))

    def elements(self, dims: Sequence[str]) -> list[tuple[str, ...]]:
        """The elements of each of ``dims``."""
        return [self.labels[d] for d in dims]

    def columns(self, name: str) -> list[str]:
        """The names of the values of ``name`` in a result table."""
        return ir.column_names(name, self.elements(self.of.get(name, ())))

    # ------------------------------------------------------------------
    def resolve(
        self, node: ir.Subscript, owner: str
    ) -> tuple[tuple[int | None, ...], tuple[str, ...], tuple[str, ...]]:
        """What the subscripts of ``node`` select from its variable.

        Returns ``(index, dims, marked)``: for each dimension of the variable the
        position of the selected element or None when the dimension stays, the
        dimensions that stay, and those marked with ``!``.
        """
        var = node.value.id
        have = self.of.get(var, ())
        text = str(node)
        if not have:
            raise DimensionError(msg("sub_no_dims", var=var, owner=owner, text=text), name=owner)
        index: dict[str, int | None] = dict.fromkeys(have)
        named: set[str] = set()
        for sub in node.subs:
            if sub in index:
                if sub in named or index[sub] is not None:
                    raise DimensionError(
                        msg("sub_twice", text=text, owner=owner, dim=sub), name=owner
                    )
                named.add(sub)
                continue
            found = [d for d in have if sub in self.labels[d]]
            if sub in node.reduce and found:
                raise DimensionError(
                    msg("sub_mark_element", text=text, owner=owner, sub=sub), name=owner
                )
            if not found:
                pool = [*have, *(x for d in have for x in self.labels[d])]
                raise DimensionError(
                    msg(
                        "sub_unknown",
                        sub=sub,
                        text=text,
                        owner=owner,
                        var=var,
                        dims=", ".join(have),
                        hint=did_you_mean(sub, pool),
                    ),
                    name=owner,
                )
            if len(found) > 1:
                raise DimensionError(
                    msg(
                        "sub_ambiguous",
                        sub=sub,
                        text=text,
                        owner=owner,
                        var=var,
                        dims=", ".join(found),
                    ),
                    name=owner,
                )
            d = found[0]
            if d in named or index[d] is not None:
                raise DimensionError(msg("sub_twice", text=text, owner=owner, dim=d), name=owner)
            index[d] = self.labels[d].index(sub)
        stay = tuple(d for d in have if index[d] is None)
        return tuple(index[d] for d in have), stay, tuple(node.reduce)

    def infer(self, expr: ir.Expr, owner: str, context: Sequence[str] = ()) -> tuple[str, ...]:
        """The dimensions of ``expr``, in the order its operands bring them.

        ``context`` are the dimensions of the element whose equation ``expr`` is: a
        random function written there draws for each of their elements. Raises
        :class:`~moniac.DimensionError` for a subscript that does not fit its variable,
        a ``!`` outside ``SUM``, ``PROD``, ``VMIN`` and ``VMAX``, and one of these
        functions without a ``!``.
        """
        return self._infer(expr, owner, None, tuple(context))

    def _infer(
        self, expr: ir.Expr, owner: str, marks: set[str] | None, context: tuple[str, ...]
    ) -> tuple[str, ...]:
        if isinstance(expr, ir.Name):
            if expr.id in self.labels and expr.id not in self.of and not reserved_kind(expr.id):
                raise DimensionError(msg("dim_as_value", name=expr.id, owner=owner), name=owner)
            return self.of.get(expr.id, ())
        if isinstance(expr, ir.Subscript):
            if expr.value.id not in self.of and not reserved_kind(expr.value.id):
                return ()  # an undefined name: the name check reports it
            _, stay, marked = self.resolve(expr, owner)
            if marked and marks is None:
                raise DimensionError(
                    msg("mark_outside", dim=marked[0], owner=owner, text=str(expr)), name=owner
                )
            if marks is not None:
                marks.update(marked)
            return stay
        if isinstance(expr, ir.Call):
            return self._call(expr, owner, marks, context)
        if isinstance(expr, (ir.Number, ir.Points)):
            return ()
        return union(*(self._infer(c, owner, marks, context) for c in expr.children()))

    def _call(
        self, call: ir.Call, owner: str, marks: set[str] | None, context: tuple[str, ...]
    ) -> tuple[str, ...]:
        up = None if call.func in self.lookups else F.canonical(call.func)
        if up in REDUCERS:
            inner: set[str] = set()
            dims = union(*(self._infer(a, owner, inner, ()) for a in call.args))
            if not inner:
                raise DimensionError(msg("reduce_no_mark", func=up, owner=owner), name=owner)
            self.check_numbers(dims, owner)
            return tuple(d for d in dims if d not in inner)
        if up == "ELMCOUNT":
            arg = call.args[0] if len(call.args) == 1 else None
            if not isinstance(arg, ir.Name) or arg.id not in self.labels:
                raise DimensionError(msg("elmcount_arg", owner=owner), name=owner)
            return ()
        if up == "VECTOR_SELECT":
            return self._selection(call, owner, marks, context)
        if up in F.ALONG:
            return self.along(call, owner, marks, context)[1]
        kind = F.BUILTINS[up].kind if up is not None else "pure"
        if kind in ("table", "data"):  # the first argument names a lookup or a series
            return union(*(self._infer(a, owner, marks, context) for a in call.args[1:]))
        if kind in ("stateful", "special"):
            marks = None  # a function with memory is computed apart: no ! reaches through it
        dims = union(*(self._infer(a, owner, marks, context) for a in call.args))
        if kind == "random" or up == "PINK_NOISE":
            dims = union(context, dims)
        return dims

    def _selection(
        self, call: ir.Call, owner: str, marks: set[str] | None, context: tuple[str, ...]
    ) -> tuple[str, ...]:
        """The dimensions of a ``VECTOR_SELECT``: those of the selection and the values
        without the marked ones."""
        inner: set[str] = set()
        dims = union(*(self._infer(a, owner, inner, ()) for a in call.args[:2]))
        if not inner:
            raise DimensionError(
                msg("reduce_no_mark", func="VECTOR_SELECT", owner=owner), name=owner
            )
        self.check_numbers(dims, owner)
        stay = tuple(d for d in dims if d not in inner)
        for arg in call.args[2:]:
            extra = [d for d in self._infer(arg, owner, marks, context) if d not in stay]
            if extra:
                raise DimensionError(
                    msg("select_dims", owner=owner, arg=str(arg), extra=_names_text(extra)),
                    name=owner,
                )
        return stay

    def along(
        self,
        call: ir.Call,
        owner: str,
        marks: set[str] | None = None,
        context: tuple[str, ...] = (),
    ) -> tuple[str, tuple[str, ...]]:
        """The dimension that a function of :data:`F.ALONG` works along, and the
        dimensions of its result.

        The dimension is the one marked with ``!`` in the first argument (for
        ``ALLOCATE_BY_PRIORITY`` in the requests or the priorities), or the only
        dimension of the first argument.
        """
        up = call.func.upper()
        allocate = up == "ALLOCATE_BY_PRIORITY"
        inner: set[str] = set()
        first = [self._infer(a, owner, inner, ()) for a in call.args[: 2 if allocate else 1]]
        rest = call.args[-2:] if allocate else call.args[1:]
        if allocate and len(call.args) == 5:
            self._infer(call.args[2], owner, None, context)  # the size: checked, not used
        others = [self._infer(a, owner, marks, context) for a in rest]
        if len(inner) == 1:
            dim = next(iter(inner))
        elif not inner and len(first[0]) == 1:
            dim = first[0][0]
        else:
            raise DimensionError(msg("along_dim", func=up, owner=owner), name=owner)
        for arg, dims in zip(rest, others):
            if allocate and dim in dims:
                raise DimensionError(
                    msg("allocate_dims", owner=owner, arg=str(arg), dim=dim), name=owner
                )
        self.check_numbers(union(*first, *others, (dim,)), owner)
        return dim, union(*first, *others)

    def check_numbers(self, dims: Sequence[str], owner: str) -> None:
        """Refuse an expression that computes more than :data:`MAX_NUMBERS` numbers at a
        time, or that brings more than :data:`MAX_DIMS` dimensions together (SEM-DIM-7,
        SEM-DIM-9). The count comes from the sizes of ``dims``, before any array is made."""
        check_dim_count(dims, owner, meet=True)
        count = math.prod(len(self.labels[d]) for d in dims if d in self.labels)
        if count > MAX_NUMBERS:
            raise DimensionError(
                msg(
                    "numbers_too_many",
                    owner=owner,
                    dims=subscript_text(dims),
                    count=shown_count(count),
                    limit=MAX_NUMBERS,
                ),
                name=owner,
            )

    def check_values(self, elements: Iterable[ir.Element]) -> None:
        """Refuse a model whose variables with dimensions hold more values in all than
        :data:`MAX_VALUES` (SEM-DIM-8). The count comes from the sizes of the dimensions
        of ``elements``, before an array or a column of any of them is made."""
        have = 0
        for e in elements:
            dims = self.of.get(e.name, e.dims)
            if dims:
                have = check_values(self.size(dims), have, e.owner or e.name, dims, e.hidden)

    # ------------------------------------------------------------------
    def case_index(self, name: str, subs: Sequence[str]) -> tuple:
        """The part of ``name`` that the subscripts of a case select, as an array index."""
        dims = self.of[name]
        if len(subs) != len(dims):
            raise DimensionError(
                msg("case_count", owner=name, text=subscript_text(subs), dims=subscript_text(dims)),
                name=name,
            )
        out: list[Any] = []
        for sub, d in zip(subs, dims):
            if sub == d:
                out.append(slice(None))
            elif sub in self.labels[d]:
                out.append(self.labels[d].index(sub))
            else:
                hint = did_you_mean(sub, [d, *self.labels[d]])
                raise DimensionError(
                    msg("case_unknown", sub=sub, dim=d, owner=name, hint=hint), name=name
                )
        return tuple(out)

    def case_dims(self, name: str, subs: Sequence[str]) -> tuple[str, ...]:
        """The dimensions that stay in a case of ``name``."""
        return tuple(d for sub, d in zip(subs, self.of[name]) if sub == d)


def _names_text(dims: Iterable[str]) -> str:
    return ", ".join(f"'{d}'" for d in dims)


def _check_registry(model: ir.Model) -> None:
    elements = {e.name for e in model.elements}
    seen: dict[str, ir.Dimension] = {}
    for d in model.dims:
        Dim(d.name, d.elements)  # the name and the elements are well formed
        if d.name in seen:
            raise DimensionError(msg("dim_redefined", dim=d.name))
        if d.name in elements:
            raise DimensionError(msg("dim_name_clash", name=d.name))
        seen[d.name] = d
    for d in model.dims:
        for label in d.elements:
            if label in seen:
                raise DimensionError(msg("dim_label_clash", label=label, dim=d.name))


def _check_declared(e: ir.Element, space: Space) -> None:
    check_dim_count(e.dims, e.name)
    for i, d in enumerate(e.dims):
        if d not in space.labels:
            hint = did_you_mean(d, space.labels)
            raise DimensionError(msg("dim_unknown", owner=e.name, dim=d, hint=hint), name=e.name)
        if d in e.dims[:i]:
            raise DimensionError(msg("dim_twice", owner=e.name, dim=d), name=e.name)
    if e.dims and e.kind in ("lookup", "data"):
        raise DimensionError(msg("dim_not_allowed", owner=e.name, kind=e.kind), name=e.name)
    if (e.values or e.cases) and not e.dims:
        raise DimensionError(msg("dims_needed", owner=e.name), name=e.name)
    if e.values and len(e.values) != space.size(e.dims):
        raise DimensionError(
            msg(
                "values_count",
                owner=e.name,
                expected=shown_count(space.size(e.dims)),
                dims=subscript_text(e.dims),
                got=len(e.values),
            ),
            name=e.name,
        )


def _fits(
    expr: ir.Expr, owner: str, have: Sequence[str], space: Space, full: Sequence[str]
) -> None:
    got = space.infer(expr, owner, have)
    space.check_numbers(union(got, full), owner)
    extra = [d for d in got if d not in have]
    if extra:
        raise DimensionError(
            msg(
                "dim_mismatch",
                owner=owner,
                extra=_names_text(extra),
                have=subscript_text(have) or msg("dim_none"),
            ),
            name=owner,
        )


def _check_cases(e: ir.Element, space: Space) -> None:
    count = np.zeros(space.shape(e.dims), dtype=int)
    for case in e.cases:
        count[space.case_index(e.name, case.subs)] += 1
        _fits(case.equation, e.name, space.case_dims(e.name, case.subs), space, e.dims)
    for bad, key in ((count == 0, "cases_missing"), (count > 1, "cases_twice")):
        if bad.any():
            position = np.argwhere(bad)[0]
            labels = [space.labels[d][i] for d, i in zip(e.dims, position)]
            raise DimensionError(
                msg(key, owner=e.name, text=e.name + subscript_text(labels)), name=e.name
            )


def check_dims(model: ir.Model, space: Space | None = None) -> Space:
    """Check the dimensions of ``model`` and return its :class:`Space`.

    Raises :class:`~moniac.DimensionError`, which names the element, for an unknown
    dimension or element, an equation with a dimension its variable does not have, a
    flow with a dimension its stock does not have, values or cases that do not cover
    the elements exactly once, and a lookup or data variable with dimensions.
    """
    space = space or Space.of_model(model)
    if not model.dims:
        for e in model.elements:
            if e.dims:
                _check_declared(e, space)
            if e.values or e.cases:
                raise DimensionError(msg("dims_needed", owner=e.name), name=e.name)
        for e in model.elements:
            for t in e.equations():
                for call in ir.calls(t):
                    up = None if call.func in space.lookups else F.canonical(call.func)
                    if up == "VECTOR_SELECT" or up in REDUCERS or up in F.ALONG:
                        raise DimensionError(
                            msg("array_no_dims", func=up, owner=e.name), name=e.name
                        )
        if not any(
            isinstance(n, ir.Subscript)
            for e in model.elements
            for t in e.equations()
            for n in ir.walk(t)
        ):
            return space
    _check_registry(model)
    by_name = {e.name: e for e in model.elements}
    for e in model.elements:
        _check_declared(e, space)
    space.check_values(model.elements)  # before an array of the shape of a variable
    for e in model.elements:
        if e.cases:
            _check_cases(e, space)
        if e.equation is not None:
            _fits(e.equation, e.name, e.dims, space, e.dims)
        if e.rate is not None:
            _fits(e.rate, e.name, e.dims, space, e.dims)
        if e.kind == "flow":
            for end in (e.source, e.target):
                stock = by_name.get(end) if end else None
                _flow_fits(e, stock)
        if e.kind == "stock":
            for f in (*e.inflows, *e.outflows):
                _flow_fits(by_name.get(f), e)
    return space


def _flow_fits(flow: ir.Element | None, stock: ir.Element | None) -> None:
    if flow is None or stock is None:
        return
    extra = [d for d in flow.dims if d not in stock.dims]
    if extra:
        raise DimensionError(
            msg("flow_dims", flow=flow.name, stock=stock.name, extra=_names_text(extra)),
            name=flow.name,
        )


def combinations(space: Space, dims: Sequence[str]) -> Iterable[tuple[str, ...]]:
    """Every combination of the elements of ``dims``, the last dimension changing fastest."""
    return itertools.product(*space.elements(dims))
