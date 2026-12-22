"""Modules: parts of a model whose variables are named under the module's name.

A structure that a model needs several times is written once, as a class with input
and output ports, and added under a name each time::

    class StockManagement(mn.Module):
        inputs = ("demand",)
        outputs = ("orders", "inventory")

        def build(self, demand, delay=2):
            inventory = self.stock("inventory", 12)
            ...
            return {"orders": orders}

    stage = StockManagement(m, "retailer", demand=incoming)
    stage.orders                      # the variable retailer.orders

The variables of a module are variables of the model like any other, named by a path
with dots (``retailer.orders``, and ``plant.line1.buffer`` for a module in a module);
generated code writes the path with two underscores. :func:`include_model` adds a whole
model as a module, and :func:`resolve` and :func:`shorten` are the rule by which a name
written inside a module finds its variable (LANG-MOD-3).
"""

from __future__ import annotations

import copy
import difflib
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import replace
from typing import TYPE_CHECKING, Any, cast

from .. import ir
from ..errors import ModelError
from ..i18n import msg
from ..ir.nodes import split_path
from .elements import Element, normalize_name
from .expr import element_ir, parse_ir, remember_ir
from .symbolic import Expr, Lookup, Variable

if TYPE_CHECKING:
    from .model import Model


def scopes(module: str) -> list[str]:
    """``module`` and the modules it is in, from the innermost to the model (``""``)."""
    out = [module]
    while out[-1]:
        out.append(split_path(out[-1])[0])
    return out


def resolve(name: str, module: str, known: Iterable[str]) -> str:
    """The variable that ``name`` means when it is written inside ``module``.

    The first part of ``name`` is looked up in ``module``, then in the module around it
    and so on up to the model; ``known`` holds the names of the model's elements and
    modules. A name that nothing defines stays as it is.
    """
    first = name.split(".", 1)[0]
    known = known if isinstance(known, (set, frozenset, dict)) else set(known)
    for scope in scopes(module):
        if (f"{scope}.{first}" if scope else first) in known:
            return f"{scope}.{name}" if scope else name
    return name


def shorten(name: str, module: str, known: Iterable[str]) -> str | None:
    """The shortest text that means the variable ``name`` inside ``module``, or None when
    a nearer variable of the same name hides it."""
    known = known if isinstance(known, (set, frozenset, dict)) else set(known)
    for scope in scopes(module):
        if scope and not name.startswith(scope + "."):
            continue
        short = name[len(scope) + 1 :] if scope else name
        if resolve(short, module, known) == name:
            return short
    return None


def rename(tree: ir.Expr, fn: Callable[[str], str]) -> ir.Expr:
    """``tree`` with every name of a variable or of a called lookup put through ``fn``."""

    def visit(node: ir.Expr) -> ir.Expr:
        if isinstance(node, ir.Name):
            return ir.Name(fn(node.id))
        if isinstance(node, ir.Call):
            return replace(node, func=fn(node.func))
        return node

    return ir.transform(tree, visit)


def rename_element(e: Element, name: str, fn: Callable[[str], str]) -> Element:
    """A copy of ``e`` called ``name``, with ``fn`` applied to every name it uses: in its
    equations, and as the ends of a flow and the flows of a stock."""

    trees: dict[str, ir.Expr] = {}

    def text(equation: str | None) -> str | None:
        if equation is None or equation == "":
            return equation
        # the tree that the whitelist let through, with other names: no text is read
        tree = rename(element_ir(e, equation), fn)
        out = str(tree)
        trees[out] = tree
        return out

    # a copy of the element that shares what cannot change: the texts and the trees
    new = copy.copy(e)
    new.__dict__.pop("_trees", None)
    for held in ("doc", "label", "value", "series", "points", "dims"):
        value = getattr(e, held)
        if value is not None and not isinstance(value, (str, int, float, tuple)):
            setattr(new, held, copy.deepcopy(value))
    new.name = name
    new.equation, new.net = text(e.equation), text(e.net)
    new.source = fn(e.source) if e.source else e.source
    new.target = fn(e.target) if e.target else e.target
    new.inflows = [fn(f) for f in e.inflows]
    new.outflows = [fn(f) for f in e.outflows]
    if e.cases:
        new.cases = {subs: text(eq) or "" for subs, eq in e.cases.items()}
    remember_ir(new, trees)
    return new


def local_name(name: str) -> str:
    """The name of a module or of a port: one name, without a dot or two underscores
    in a row, which join the parts of a path."""
    norm = normalize_name(name)
    if "." in norm or "__" in norm:
        raise ModelError(msg("module_bad_name", name=name))
    return norm


class Module:
    """A part of a model with ports, added under a name: ``StockManagement(m, "retailer")``.

    Subclass it, list the ``inputs`` and ``outputs``, and write :meth:`build`, which
    adds the module's variables with ``self.stock``, ``self.flow``, ``self.aux``,
    ``self.const``, ``self.lookup`` and ``self.data``, the methods of
    :class:`~moniac.Model` under the module's name. Every input is a keyword argument
    of the module: an expression of the model outside it, which becomes an auxiliary of
    the module and is handed to :meth:`build` as a variable. Other keyword arguments
    reach :meth:`build` as they are.

    The first argument is the model, or another module to put this one inside it
    (``plant.line1``). ``m.modules`` lists the modules of a model, and those of a model
    read from a file are plain ``Module`` objects.

    Attributes
    ----------
    model:
        The :class:`~moniac.Model` the module belongs to.
    path:
        The module's name with the modules it is in: ``plant.line1``.
    inputs:
        The names of its input ports.
    outputs:
        The names of its output ports.
    """

    inputs: tuple[str, ...] = ()
    outputs: tuple[str, ...] = ()

    def __init__(self, parent: Model | Module, name: str, /, **arguments: Any):
        outer = parent if isinstance(parent, Module) else None
        self.model: Model = outer.model if outer is not None else parent  # type: ignore[assignment]
        local = local_name(name)
        self.path = f"{outer.path}.{local}" if outer is not None else local
        inputs = tuple(local_name(p) for p in type(self).inputs)
        outputs = tuple(local_name(p) for p in type(self).outputs)
        doc = (type(self).__doc__ or "").strip() if type(self) is not Module else ""
        self.model.add_module(self.path, inputs=inputs, doc=doc.split("\n\n")[0] or None)
        ports: dict[str, Any] = {}
        for port in inputs:
            if port not in arguments:
                raise ModelError(msg("module_input_missing", module=self.path, port=port))
            ports[port] = self.model.aux(f"{self.path}.{port}", arguments.pop(port))
        built = self.build(**ports, **arguments) or {}
        for port in outputs:
            made = built.get(port)
            member = f"{self.path}.{port}"
            if made is not None and not (isinstance(made, (Variable, Lookup)) and made == member):
                self.model.aux(member, made)
            elif member not in self.model.elements:
                raise ModelError(msg("module_output_missing", module=self.path, port=port))
        self.model.add_module(self.path, inputs=inputs, outputs=outputs, replace=True)
        self.inputs, self.outputs = inputs, outputs

    @classmethod
    def of(cls, model: Model, path: str) -> Module:
        """The module ``path`` of ``model``, which is there already (``m.modules``)."""
        module = object.__new__(Module)
        module.model, module.path = model, path
        record = model.module_records[path]
        module.inputs, module.outputs = record.inputs, record.outputs
        return module

    def build(self, **arguments: Any) -> Mapping[str, Any] | None:
        """Add the module's variables; return the outputs by name.

        An output may be any expression; it becomes an auxiliary of the module under
        the output's name. An output left out of the result is the variable of that
        name that the method added.
        """
        return None

    # the record of the module -------------------------------------------------
    @property
    def name(self) -> str:
        """The module's own name: ``line1`` for ``plant.line1``."""
        return split_path(self.path)[1]

    @property
    def record(self) -> ir.Module:
        """The module as the IR holds it: its path, ports and description."""
        return self.model.module_records[self.path]

    @property
    def doc(self) -> Any:
        """The module's description."""
        return self.record.doc

    @property
    def members(self) -> list[str]:
        """The names of the module's variables, those of the modules inside it included."""
        prefix = self.path + "."
        return [n for n in self.model.elements if n.startswith(prefix)]

    @property
    def modules(self) -> dict[str, Module]:
        """The modules directly inside this one, by their own name."""
        prefix = self.path + "."
        return {
            p[len(prefix) :]: Module.of(self.model, p)
            for p in self.model.module_records
            if p.startswith(prefix) and "." not in p[len(prefix) :]
        }

    def __getitem__(self, name: str) -> Variable | Lookup | Module:
        """The variable or the module called ``name`` inside this module."""
        full = f"{self.path}.{name}"
        if full in self.model.module_records:
            return Module.of(self.model, full)
        if full in self.model.elements:
            return cast("Variable | Lookup", self.model[full])
        prefix = self.path + "."
        local = [n[len(prefix) :] for n in (*self.model.elements, *self.model.module_records)]
        options = difflib.get_close_matches(name, local, n=3, cutoff=0.6)
        hint = msg("did_you_mean", options=", ".join(map(repr, options))) if options else ""
        raise KeyError(msg("module_no_member", module=self.path, name=name, hint=hint))

    def __getattr__(self, name: str):
        if name.startswith("_") or "path" not in self.__dict__:
            raise AttributeError(name)
        try:
            return self[name]
        except KeyError as exc:
            raise AttributeError(exc.args[0]) from None

    __iter__ = None  # a module is no sequence, though it has members by name

    def __contains__(self, name: object) -> bool:
        full = f"{self.path}.{name}"
        return full in self.model.elements or full in self.model.module_records

    def __dir__(self):
        prefix = self.path + "."
        return [*super().__dir__(), *(n[len(prefix) :] for n in self.members if "." not in n)]

    def __repr__(self) -> str:
        ports = f"in: {', '.join(self.inputs) or '-'}; out: {', '.join(self.outputs) or '-'}"
        return f"<Module {self.path} ({ports}; {len(self.members)} variables)>"

    # builders: the methods of Model, under the module's name ------------------------
    def _text(self, value):
        """An equation given as text reads its names as a line of the module does
        (LANG-MOD-3), among the variables the module has so far."""
        if isinstance(value, Mapping) and not isinstance(value, Expr):
            return {k: self._text(v) for k, v in value.items()}
        if not isinstance(value, str) or isinstance(value, (Expr, Lookup)):
            return value
        known = {*self.model.elements, *self.model.module_records}
        tree = parse_ir(value, self.path)
        return str(rename(tree, lambda n: resolve(n, self.path, known)))

    def _ref(self, value):
        """A stock or a flow given by name: the module's own, when it has one."""
        if value is None or isinstance(value, (Variable, Lookup)):
            return value
        return resolve(str(value), self.path, {*self.model.elements, *self.model.module_records})

    def stock(self, name: str, initial: Any = 0.0, **options: Any) -> Variable:
        """Add a stock of the module; as :meth:`moniac.Model.stock`."""
        for key in ("inflows", "outflows"):
            if key in options:
                options[key] = [self._ref(f) for f in options[key]]
        if options.get("net") is not None:
            options["net"] = self._text(options["net"])
        return self.model.stock(f"{self.path}.{name}", self._text(initial), **options)

    def flow(self, name: str, equation: Any, **options: Any) -> Variable:
        """Add a flow of the module; as :meth:`moniac.Model.flow`."""
        for key in ("source", "target"):
            if key in options:
                options[key] = self._ref(options[key])
        return self.model.flow(f"{self.path}.{name}", self._text(equation), **options)

    def aux(self, name: str, equation: Any, **options: Any) -> Variable:
        """Add an auxiliary of the module; as :meth:`moniac.Model.aux`."""
        return self.model.aux(f"{self.path}.{name}", self._text(equation), **options)

    def const(self, name: str, value: Any, **options: Any) -> Variable:
        """Add a constant of the module; as :meth:`moniac.Model.const`."""
        return self.model.const(f"{self.path}.{name}", self._text(value), **options)

    def lookup(self, name: str, points: Any = None, **options: Any) -> Lookup:
        """Add a lookup of the module; as :meth:`moniac.Model.lookup`."""
        return self.model.lookup(f"{self.path}.{name}", points, **options)

    def data(self, name: str, series: Any = None, **options: Any) -> Variable:
        """Add a data variable of the module; as :meth:`moniac.Model.data`."""
        return self.model.data(f"{self.path}.{name}", series, **options)


def _take_labels(model: Model, path: str, source: Model) -> None:
    """Put the labels that the front matter of ``source`` gives its variables into the
    front matter of ``model``, under the names the variables have there."""
    labels = source.meta.get("labels")
    if not isinstance(labels, dict):
        return
    for lang, table in labels.items():
        if not isinstance(table, dict):
            continue
        ours = model.meta.setdefault("labels", {})
        if not isinstance(ours, dict) or not isinstance(ours.setdefault(lang, {}), dict):
            return
        for name, text in table.items():
            if name in source.elements:
                ours[lang].setdefault(f"{path}.{name}", text)


def include_model(
    model: Model, path: str, source: Model, bindings: Mapping[str, Any] | None = None
) -> Module:
    """Add the model ``source`` to ``model`` as the module ``path``.

    Every element of ``source`` becomes an element of the module, with the names in its
    equations pointing at the copies; its modules become modules of the module, and its
    dimensions and macros join those of ``model``. Each of ``bindings`` replaces a
    constant or an auxiliary of ``source`` with an auxiliary whose equation is the
    binding, an expression of ``model``; these are the inputs of the module. The
    settings of ``source`` are not used: the module runs with those of ``model``.
    """
    parent, local = split_path(path)
    path = f"{parent}.{local_name(local)}" if parent else local_name(local)

    def kind_of(name: str):
        e = source.elements.get(name)
        return (None if e is None else e.kind), list(source.elements)

    bound = _bound(path, bindings, kind_of)
    heads = {n.split(".", 1)[0] for n in (*source.elements, *source.module_records)}

    def prefixed(name: str) -> str:
        return f"{path}.{name}" if name.split(".", 1)[0] in heads else name

    ir.model.check_module_path("", path)  # LANG-MOD-8, before the model changes
    for inner in source.module_records:
        ir.model.check_module_path(path, inner)
    for dim in source.dims.values():
        model.dim(dim)
    for macro in source.macro_records.values():
        known = model.macro_records.get(macro.name)
        if known is not None and known != macro:
            raise ModelError(msg("macro_twice", name=macro.name))
        model.add_macro(macro)
    inputs = tuple(n for n in bound if "." not in n)
    model.add_module(path, inputs=inputs)
    for record in source.module_records.values():
        model.add_module(
            f"{path}.{record.name}", inputs=record.inputs, outputs=record.outputs, doc=record.doc
        )
    for name, e in source.elements.items():
        new = rename_element(e, f"{path}.{name}", prefixed)
        new.line = None
        if new.dims is None and source.dims:
            new.dims = source.dims_of(name)
        if name in bound:
            model.aux(new.name, bound[name], unit=new.unit, doc=new.doc, label=new.label)
            if new.dims:
                model.elements[new.name].dims = new.dims
            continue
        model.add(new)
    _take_labels(model, path, source)
    model.absorb_functions(source)
    return Module.of(model, path)


def _bound(module: str, bindings: Mapping[str, Any] | None, kind_of: Callable) -> dict[str, Any]:
    """``bindings`` by normalised name, after checking that each names a constant or an
    auxiliary; ``kind_of`` gives the kind of a member, or None when there is none."""
    bound = {normalize_name(str(k)): v for k, v in (bindings or {}).items()}
    for name in bound:
        kind, names = kind_of(name)
        if kind is None:
            options = difflib.get_close_matches(name, names, n=3, cutoff=0.6)
            hint = msg("did_you_mean", options=", ".join(map(repr, options)))
            raise ModelError(
                msg("module_no_member", module=module, name=name, hint=hint if options else "")
            )
        if kind not in ("const", "aux"):
            raise ModelError(msg("module_bind", module=module, name=name, kind=kind))
    return bound


def not_inside(source: str, path: str) -> None:
    """Raise :class:`ModelError` when the module ``path`` would stand inside the module
    ``source`` of which it is a copy: a module cannot hold a copy of itself (LANG-MOD-8)."""
    if path == source or path.startswith(source + "."):
        raise ModelError(msg("module_holds_itself", module=path, source=source))


def copy_module(
    model: Model,
    source: str,
    path: str,
    bindings: Mapping[str, Any] | None = None,
    *,
    names: Sequence[str] | None = None,
    modules: Sequence[str] | None = None,
) -> Module:
    """Add a copy of the module ``source`` of ``model`` as the module ``path``.

    The copy has the elements, the modules and the ports of ``source``; a name that
    pointed into ``source`` points into the copy, and every other name stays. Each of
    ``bindings`` replaces a constant or an auxiliary of the copy with an auxiliary whose
    equation is the binding, which becomes an input. ``names`` and ``modules`` are the
    elements and the modules of ``source`` as it writes them, for a caller that knows
    them: without them every element of the model is looked at.
    """
    parent, local = split_path(path)
    path = f"{parent}.{local_name(local)}" if parent else local_name(local)
    not_inside(source, path)
    prefix = source + "."

    def moved(name: str) -> str:
        return path + name[len(source) :] if name.startswith(prefix) else name

    if names is None:
        members = [n for n in model.elements if n.startswith(prefix)]
    else:
        members = [prefix + n for n in names]
    local_names = [n[len(prefix) :] for n in members]

    def kind_of(name: str):
        e = model.elements.get(prefix + name)
        return (None if e is None else e.kind), local_names

    bound = _bound(path, bindings, kind_of)
    record = model.module_records[source]
    inputs = [*record.inputs, *(n for n in bound if "." not in n and n not in record.inputs)]
    if modules is None:
        nested = [r for p, r in model.module_records.items() if p.startswith(prefix)]
    else:
        nested = [model.module_records[prefix + m] for m in modules]
    model.add_module(path, inputs=inputs, outputs=record.outputs, doc=record.doc)
    for r in nested:
        model.add_module(moved(r.name), inputs=r.inputs, outputs=r.outputs, doc=r.doc)
    for name in members:
        e = model.elements[name]
        short = name[len(prefix) :]
        if short in bound:
            model.aux(moved(name), bound[short], unit=e.unit, doc=e.doc, label=e.label)
            if e.dims:
                model.elements[moved(name)].dims = e.dims
        else:
            new = rename_element(e, moved(name), moved)
            new.line = None
            model.add(new)
    return Module.of(model, path)
