"""Macros of Vensim models: ``:MACRO: NAME(in1, in2 : out1)`` ... ``:END OF MACRO:``.

A macro of the file becomes a macro of the model (:class:`moniac.ir.Macro`), and a call of
it in an equation a call of that macro. Where Vensim's macros and moniac's differ, the
reader maps one onto the other:

* **Outputs.** A macro of moniac returns one value. Vensim's returns the variable with the
  name of the macro, and gives each output after the colon to a variable that the call
  names: ``y = NAME(a, b : x)``. The reader makes one macro more for each output, with the
  same elements and that output as its result, and writes the call as two equations,
  ``y = NAME(a, b)`` and ``x = NAME_out1(a, b)``. The copies hold the same numbers, except
  where a random function draws in the macro or in an argument; such a macro or call is
  left out.
* **Names outside the macro.** ``Time$`` and the other time settings are the reserved names
  of moniac. Any other ``name$`` becomes one more parameter, which every call fills with
  the variable of the model, since a macro of moniac reads nothing else of the model
  (LANG-MACRO-1). A macro that calls such a macro takes the parameter as well.
* **Tables.** A macro of moniac holds no lookup. A lookup of the macro is the same for every
  call, so it becomes a lookup of the model and reaches the macro in the same way.
* **Names.** A name followed by ``(`` means the macro of the file before a function of that
  name, as it does for a table; a macro never gets the name of a function (FN-CALL-1).

A macro with subscripts, or with something else that moniac's macros cannot hold, is left
out with an entry in the report, and so is every variable and macro that calls it.

What a call means is decided once, where its name is read (:meth:`Macros.target`,
:meth:`Macros.resolve`), and is remembered with the identifier that is written for it. No
name that a macro gives a thing of its own is the identifier of a macro.

A file is untrusted input. The number of macros, of their parameters and the depth of
their calls have limits, and what the reader writes more than once (the arguments of a
call with outputs, everything in a macro with outputs, the names of added parameters)
is counted before it is written: its characters in the budget of the file
(:data:`moniac.io.arrays.MAX_WRITTEN_TEXT`), its names, numbers and operators against
:data:`MAX_OUTPUT_NODES`.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING, Any

from .. import ir
from ..core import functions as F
from ..core.dims import REDUCERS, shown_text
from ..core.expr import number_value, read_points
from ..core.macros import MAX_DEPTH, check_macros
from ..errors import MoniacError, ParseError
from ..i18n import msg
from . import arrays
from .naming import Used, canonical, dotted, identifier
from .vensim_arrays import Skip, is_vensim_number, split_name
from .vensim_text import (
    MAX_MACRO_PARAMS,
    OPERATOR,
    QUOTED,
    READER_FUNCTIONS,
    WORDS,
    Directive,
    called,
    check_plain,
    function_name,
    has_brackets,
    spelled,
    split_outside,
    too_many_parameters,
)

if TYPE_CHECKING:
    from .vensim import Definition, Reader

#: The most macros that the reader makes from one file, one for each output included.
MAX_MACROS = 1000
#: The most variables, names, numbers and operators that the reader writes for macros
#: beyond those of the file: in the copies of macros that it makes for outputs, in the
#: arguments repeated for them, and the arguments that it adds to calls.
MAX_OUTPUT_NODES = 300_000

_SCAN = re.compile(rf"{QUOTED}|{OPERATOR}|{WORDS}|[(),:\[\]]", re.IGNORECASE)
_TOKEN = re.compile(rf"{QUOTED}|{OPERATOR}|{WORDS}", re.IGNORECASE)
_WORDS = re.compile(WORDS)
_WHOLE_NAME = re.compile(QUOTED)
# What may be a node of an equation: a name, a number or a character of an operator
_NODE = re.compile(rf"{QUOTED}|{WORDS}|[^\s(),]")
_NUMBER = re.compile(r"[0-9][0-9_]*(?:[eE][0-9]*)?")
#: Vensim's names of the time and its settings, by moniac's reserved names.
_RESERVED = {
    "time": "time",
    "time step": "time_step",
    "initial time": "initial_time",
    "final time": "final_time",
    "saveper": "saveper",
}
_RANDOM = {n for n, b in F.BUILTINS.items() if b.kind == "random"} | {"PINK_NOISE"}
#: Functions over a subscript, which a macro without subscripts cannot call.
_OVER_DIMENSIONS = {*REDUCERS, *F.ALONG, "ELMCOUNT", "VECTOR_SELECT"}


class _Local(Used):
    """The identifiers given in one macro, apart from those of all macros of the file."""

    def __init__(self, macros: set[str]):
        super().__init__()
        self.macros = macros

    def __contains__(self, ident: object) -> bool:
        return ident in self.macros or super().__contains__(ident)


@dataclass
class Macro:
    """One macro of the file."""

    name: str  # as written
    key: str
    line: int
    ins: tuple[str, ...]  # canonical names, as those below
    outs: tuple[str, ...]
    written: dict[str, str]  # the names of the header as the file has them
    defs: list[Definition] = field(default_factory=list)
    skip: Skip | None = None
    ident: str = ""
    out_idents: list[str] = field(default_factory=list)
    used: Used = field(default_factory=Used)
    names: dict[str, str] = field(default_factory=dict)  # parameters and elements
    tables: dict[str, str] = field(default_factory=dict)  # its lookups -> names in the model
    calls: dict[str, None] = field(default_factory=dict)  # keys of the macros it calls
    # the calls of macros in its equations: the identifier written there -> the macro
    callees: dict[str, Macro] = field(default_factory=dict)
    extras: dict[str, ir.Name] = field(default_factory=dict)  # name in the model -> parameter
    elements: list[tuple[ir.Element, Definition]] = field(default_factory=list)
    random: bool = False
    cost: int = 0  # of one copy, as MAX_WRITTEN counts


def _bare(name: str) -> str:
    """A name without the quotes around it."""
    return name.strip().strip('"')


def _identifier(name: str, used: Used, table: bool = False) -> str:
    """An identifier as :func:`moniac.io.naming.identifier` gives it, without the two
    underscores in a row that no name of a macro may have (LANG-MACRO-1)."""
    text = unicodedata.normalize("NFKC", name)
    text = "".join(c if ("a" + c).isidentifier() else "_" for c in text)
    translated = READER_FUNCTIONS if table else None
    ident = identifier(re.sub(r"_+", "_", text), used, translated)
    while "__" in ident:  # a second "class_" would be "class__2"
        ident = identifier(ident.replace("__", "_"), used, translated)
    return ident


def _long(name: str) -> int:
    """What ``name`` costs in the budget of characters each time that it is written."""
    return max(0, len(name) - arrays.NAME_FREE)


def _has_marks(tree: ir.Expr) -> bool:
    """Whether ``tree`` has a subscript with ``!`` that a function around it removes."""
    stack = [tree]
    while stack:
        node = stack.pop()
        if isinstance(node, ir.Subscript):
            if node.reduce:
                return True
        elif not (isinstance(node, ir.Call) and node.func.upper() in _OVER_DIMENSIONS):
            stack.extend(node.children())
    return False


class Macros:
    """The macros of one file, and the calls of them."""

    def __init__(self, reader: Reader):
        self.reader = reader
        self.report = reader.report
        self.by_key: dict[str, Macro] = {}
        self.by_ident: dict[str, Macro] = {}
        self.callees: dict[str, Macro] = {}  # as Macro.callees, for the model's equations
        self.outputs: list[tuple[Macro, int]] = []  # the calls of outputs, by their number
        self.open: Macro | None = None
        self.made = 0  # the macros of the model, those for outputs included
        self.nodes = 0  # the nodes and elements written beyond those of the file
        self.model_names: dict[str, ir.Name] = {}
        self.at: Definition | None = None  # the equation of a macro being read

    # ---- limits ---------------------------------------------------------
    def write(self, characters: int, line: int) -> None:
        """``characters`` more to be written beyond the text of the file."""
        budget, limit = self.reader.arrays.budget, arrays.MAX_WRITTEN_TEXT
        budget.text += characters
        if budget.text > limit:
            raise ParseError(msg("vensim_macro_text", line=line, limit=limit), line)

    def write_nodes(self, count: int, macro: Macro, line: int) -> None:
        """``count`` more names, numbers, operators and variables to be written for
        ``macro``."""
        self.nodes += count
        if self.nodes > MAX_OUTPUT_NODES:
            name = shown_text(macro.name)
            raise ParseError(
                msg("vensim_macro_nodes", line=line, name=name, limit=MAX_OUTPUT_NODES), line
            )

    def parameters(self, count: int, macro: str, line: int) -> None:
        if count > MAX_MACRO_PARAMS:
            raise too_many_parameters(macro, line)

    # ---- the blocks of the file -----------------------------------------
    def directive(self, d: Directive, line: int) -> None:
        """Open or close the block of a macro."""
        if d.end:
            if self.open is None:
                raise ParseError(msg("vensim_macro_no_start", line=line), line)
            self.open = None
            return
        if self.open is not None:
            outer = shown_text(self.open.name)
            raise ParseError(msg("vensim_macro_nested", line=line, name=outer), line)
        self.parameters(len(d.ins) + len(d.outs), d.name, line)
        self.made += 1 + len(d.outs)
        if self.made > MAX_MACROS:
            raise ParseError(msg("vensim_macro_count", line=line, limit=MAX_MACROS), line)
        key = canonical(d.name)
        names = (key, *d.ins, *d.outs)
        twice = d.name if key in self.by_key else None
        twice = twice or next((n for i, n in enumerate(names) if n in names[:i]), None)
        if twice is not None:
            raise ParseError(msg("vensim_duplicate", line=line, name=shown_text(twice)), line)
        self.open = self.by_key[key] = Macro(d.name, key, line, d.ins, d.outs, d.written)
        if d.subscripts:
            self.open.skip = Skip("macro_subscript")

    def finish(self) -> None:
        """After the whole file was read: write the calls with outputs as equations."""
        if self.open is not None:
            name = shown_text(self.open.name)
            raise ParseError(
                msg("vensim_macro_open", line=self.open.line, name=name), self.open.line
            )
        if not self.by_key:
            return
        self.reader.defs = list(self.with_outputs(self.reader.defs))
        for macro in self.by_key.values():
            macro.defs = list(self.with_outputs(macro.defs, macro))

    def with_outputs(
        self, defs: Iterable[Definition], caller: Macro | None = None
    ) -> Iterator[Definition]:
        """``defs``, and after each one the equations of the outputs that its calls name.
        ``caller`` is the macro that holds them."""
        for d in defs:
            if d.kind != "eq":
                yield d
                continue
            made: list[Definition] = []
            yield replace(d, body=self.given(d, made, caller))
            yield from made

    def has_call(self, text: str) -> bool:
        """Whether ``text`` calls a macro. Nothing is kept for the names that call none:
        most equations have no call."""
        return any(
            called(text, m.end()) and canonical(m.group()) in self.by_key
            for m in _TOKEN.finditer(text)
        )

    def check_input(self, macro: Macro, caller: Macro | None, line: int) -> None:
        """Refuse a call of ``macro`` in ``caller`` that could mean an input of the same
        name as well."""
        if caller is not None and macro.key in caller.ins:
            name, owner = shown_text(caller.written[macro.key]), shown_text(caller.name)
            raise ParseError(
                msg("vensim_macro_input", line=caller.line, name=name, macro=owner), caller.line
            )

    def given(self, d: Definition, made: list[Definition], caller: Macro | None) -> str:
        """The right side of ``d`` without the outputs that its calls name, for each of
        which an equation is added to ``made``."""
        # without the ranges of lookups: a quote in one is no quote around a name
        body = self.reader.without_ranges(d.body)
        if not self.has_call(body):
            return d.body
        out: list[str] = []
        # for every open parenthesis: the macro it belongs to, its place in ``out`` and
        # the place of the colon
        frames: list[tuple[Macro | None, int, list[int]]] = []
        last: Macro | None = None
        pos = 0
        for m in _SCAN.finditer(body):
            gap, token, pos = body[pos : m.start()], m.group(), m.end()
            out.append(gap)
            if gap.strip():
                last = None
            if token == ":" and frames and frames[-1][0] is not None and not frames[-1][2]:
                frames[-1][2].append(len(out))
                continue
            if token == ")" and frames:
                macro, start, colon = frames.pop()
                if macro is not None:
                    self.outputs_of(d, macro, out, start, colon, made)
            out.append(token)
            if token == "(":
                if last is not None:
                    self.check_input(last, caller, d.line)
                frames.append((last, len(out), []))
            last = None if token in "(),:[]" else self.by_key.get(canonical(token))
        out.append(body[pos:])
        return "".join(out)

    def outputs_of(
        self,
        d: Definition,
        macro: Macro,
        out: list[str],
        start: int,
        colon: list[int],
        made: list[Definition],
    ) -> None:
        """Take the outputs of one call from the end of ``out``, which holds the text of
        the call from ``start`` on."""
        wrong = ParseError(msg("vensim_equation", line=d.line, text=shown_text(d.body)), d.line)
        try:
            names = split_outside("".join(out[colon[0] :]), ",") if colon else []
        except ValueError:  # a quote that closes nothing
            raise wrong from None
        if len(names) != len(macro.outs):
            raise ParseError(
                msg(
                    "vensim_macro_outputs",
                    line=d.line,
                    name=shown_text(macro.name),
                    expected=len(macro.outs),
                    got=len(names),
                ),
                d.line,
            )
        if not colon:
            return
        del out[colon[0] :]
        args = "".join(out[start:])
        self.write(len(names) * len(args), d.line)
        self.write_nodes(len(names) * sum(1 for _ in _NODE.finditer(args)), macro, d.line)
        for k, text in enumerate(names):
            name, subs, excepts = split_name(text.strip(), d.line)
            whole = not name.startswith('"') or _WHOLE_NAME.fullmatch(name)
            if not canonical(name) or not whole or excepts or (d.excepts and subs != d.subs):
                raise wrong
            if canonical(name) in _RESERVED:  # the settings of the file are read already
                shown = shown_text(_bare(name))
                raise ParseError(msg("vensim_macro_setting", line=d.line, name=shown), d.line)
            # a name in quotes that no file can write: none has the character U+0000
            body = f'"\0{len(self.outputs)}"({args})'
            self.outputs.append((macro, k))
            made.append(replace(d, name=name, body=body, unit=None, doc=None, subs=subs))

    # ---- names ----------------------------------------------------------
    def name(self, used: Used) -> None:
        """Give every macro its name in the model; ``used`` holds the model's names."""
        for macro in self.by_key.values():
            table = self.reader.groups.get(macro.key)
            if table is not None and table[0].kind == "lookup":  # a call could mean either
                line = max(macro.line, table[0].line)
                raise ParseError(
                    msg("vensim_duplicate", line=line, name=shown_text(macro.name)), line
                )
            macro.ident = _identifier(macro.name, used, table=True)
            self.by_ident[macro.ident] = macro
            for key in macro.outs:
                ident = _identifier(f"{macro.ident} {_bare(macro.written[key])}", used, table=True)
                self.write(_long(ident), macro.line)
                macro.out_idents.append(ident)
                self.by_ident[ident] = macro
        taken = {ident.lower() for ident in self.by_ident}
        for macro in self.by_key.values():
            macro.used = _Local(taken)

    def target(self, name: str, line: int, caller: Macro | None = None) -> str | None:
        """The macro of the model that ``name``, followed by a parenthesis in an equation
        of ``caller`` or of the model, calls. The answer is remembered for the call."""
        key = canonical(name)
        if key.startswith("\0"):  # the form of outputs_of()
            number = key[1:]
            if not (number.isascii() and number.isdigit() and len(number) < 10):
                raise self.unknown(name, line)
            if int(number) >= len(self.outputs):
                raise self.unknown(name, line)
            macro, k = self.outputs[int(number)]
            ident = macro.out_idents[k]
        elif key in self.by_key:
            macro = self.by_key[key]
            self.check_input(macro, caller, line)
            ident = macro.ident
        else:
            return None
        (self.callees if caller is None else caller.callees)[ident] = macro
        if caller is not None:
            caller.calls[macro.key] = None
        return ident

    def rename_calls(self, text: str, rest: Callable[[str], str], line: int) -> str:
        """``text``, which has no name in quotes, with the calls of macros written with
        their names in the model and ``rest`` applied to the text between them."""
        if not self.by_key:
            return rest(text)
        out, pos = [], 0
        for m in _WORDS.finditer(text):
            if not called(text, m.end()):
                continue
            ident = self.target(m.group(), line)
            if ident is None:
                known = canonical(m.group()) in self.reader.idents
                if not known and unicodedata.normalize("NFKC", m.group()) in self.by_ident:
                    # the reader's name for a macro that the file calls something else
                    name = shown_text(m.group())
                    raise ParseError(msg("vensim_macro_call", line=line, name=name), line)
                continue
            out += [rest(text[pos : m.start()]), ident]
            pos = m.end()
        out.append(rest(text[pos:]))
        return "".join(out)

    def quoted(self, name: str, text: str, end: int, line: int) -> str | None:
        """The macro that ``name``, in quotes in front of the place ``end`` of ``text``,
        calls."""
        return self.target(name, line) if self.by_key and called(text, end) else None

    @staticmethod
    def unknown(name: str, line: int) -> ParseError:
        return ParseError(msg("vensim_macro_name", line=line, name=shown_text(name)), line)

    # ---- calls ----------------------------------------------------------
    def call(self, node: ir.Call, line: int, caller: Macro | None = None) -> ir.Call:
        """``node`` with the arguments for the parameters that the reader added to the
        macro it calls; any other call as it is."""
        macro = (self.callees if caller is None else caller.callees).get(node.func)
        if macro is None:
            return node
        if macro.skip is not None:
            raise Skip("macro_call", text=macro.name)
        if len(node.args) != len(macro.ins):
            raise ParseError(
                msg(
                    "vensim_macro_arity",
                    line=line,
                    name=shown_text(macro.name),
                    expected=len(macro.ins),
                    got=len(node.args),
                ),
                line,
            )
        if macro.outs and any(self.draws(arg, caller) for arg in node.args):
            raise Skip("macro_random_argument", text=macro.name)
        if any(_has_marks(arg) for arg in node.args):
            raise Skip("macro_sum", text=macro.name)
        if not macro.extras:
            return node
        names = self.model_names if caller is None else caller.extras
        self.write_nodes(len(macro.extras), macro, line)
        added = tuple(names[n] for n in macro.extras)
        self.write(sum(_long(n.id) for n in added), line)
        return replace(node, args=node.args + added)

    def calls_macro(self, tree: ir.Expr, caller: Macro | None = None) -> bool:
        callees = self.callees if caller is None else caller.callees
        return bool(callees) and any(c.func in callees for c in ir.calls(tree))

    def draws(self, tree: ir.Expr, caller: Macro | None = None) -> bool:
        """Whether a random function is called in ``tree``, an equation of ``caller`` or
        of the model, also inside a macro."""
        callees = self.callees if caller is None else caller.callees
        return any(
            callees[c.func].random if c.func in callees else F.canonical(c.func) in _RANDOM
            for c in ir.calls(tree)
        )

    # ---- the definitions of the macros ----------------------------------
    def read(self) -> None:
        """Read every macro: first each on its own, then those that are called before
        those that call them."""
        for macro in self.by_key.values():
            if macro.skip is None:
                self.attempt(macro, self.body)
            else:  # subscripts in its header, or a subscript range in the block
                self.left_out(macro)
        for macro in self.order():
            called = next((m for m in map(self.by_key.get, macro.calls) if m and m.skip), None)
            if macro.skip is None and called is not None:
                macro.skip = Skip("macro_call", text=called.name)
                self.left_out(macro)
            if macro.skip is None:
                self.attempt(macro, self.connect)
            if macro.skip is None:  # those that it calls have their cost already
                own = [t for e, _ in macro.elements for t in e.equations()]
                inside = sum(self.weigh(t, macro) + arrays.PART_COST for t in own)
                macro.cost = min(inside, arrays.MAX_WRITTEN)

    def cost(self, func: str) -> int | None:
        """What one copy of the macro that the model calls ``func`` costs."""
        macro = self.callees.get(func)
        return None if macro is None else macro.cost

    def weigh(self, tree: ir.Expr, macro: Macro) -> int:
        def cost(func: str) -> int | None:
            called = macro.callees.get(func)
            return None if called is None else called.cost

        return arrays.weight(tree, self.reader.order, cost)

    def attempt(self, macro: Macro, step: Callable[[Macro], None]) -> None:
        self.at = None
        try:
            step(macro)
        except Skip as skip:
            macro.skip = skip
            self.left_out(macro, self.at)

    def left_out(self, macro: Macro, d: Definition | None = None) -> None:
        """The entries for ``macro``, which was left out: the reason, which names the
        variable ``d`` of the macro when it lies there, and then the macro."""
        assert macro.skip is not None
        at, name = (macro.line, macro.name) if d is None else (d.line, d.name)
        self.write(_long(name) + _long(macro.name), macro.line)
        self.report.skipped(macro.skip.what, f"line {at}", _bare(name), **macro.skip.params)
        if d is not None:
            shown = _bare(macro.name)
            self.report.skipped("macro_left_out", f"line {macro.line}", shown, text=_bare(d.name))

    def order(self) -> list[Macro]:
        """The macros, each after those that it calls. A macro that calls itself and
        calls nested deeper than the model allows (SEM-MACRO-3) are errors."""
        depth: dict[str, int] = {}
        out: list[Macro] = []
        for start in self.by_key:
            stack = [(start, False)]
            path: dict[str, None] = {}
            while stack:
                key, done = stack.pop()
                macro = self.by_key[key]
                if done:
                    del path[key]
                    depth[key] = 1 + max((depth[k] for k in macro.calls), default=0)
                    if depth[key] > MAX_DEPTH:
                        raise ParseError(
                            msg(
                                "vensim_macro_depth",
                                line=macro.line,
                                name=shown_text(macro.name),
                                limit=MAX_DEPTH,
                            ),
                            macro.line,
                        )
                    out.append(macro)
                elif key in path:
                    raise ParseError(
                        msg("vensim_macro_cycle", line=macro.line, name=shown_text(macro.name)),
                        macro.line,
                    )
                elif key not in depth:
                    path[key] = None
                    stack.append((key, True))
                    stack.extend((k, False) for k in macro.calls if k not in depth)
        return out

    def body(self, macro: Macro) -> None:
        """The elements of ``macro`` with its names as identifiers."""
        for d in macro.defs:  # before any name is asked: a part of a variable is no name
            if d.subs is not None or (d.kind == "lookup" and has_brackets(d.name)):
                self.at = d
                raise Skip("macro_subscript")
        for key in macro.ins:  # never the name of a function: the macro may call it
            macro.names[key] = _identifier(_bare(macro.written[key]), macro.used, table=True)
        for d in macro.defs:
            key = canonical(d.name)
            check_plain(d.name, d.line)
            # a call of a table with the name of a macro could mean either
            twice = d.kind == "lookup" and key in self.by_key
            if twice or key in macro.names or key in macro.tables:
                raise ParseError(
                    msg("vensim_duplicate", line=d.line, name=shown_text(d.name)), d.line
                )
            if d.kind == "lookup":
                name = f"{macro.ident} {_bare(d.name)}"
                macro.tables[key] = _identifier(name, self.reader.used, table=True)
                self.write(_long(macro.tables[key]), d.line)
                self.reader.arrays.variables.add(macro.tables[key])
            else:
                name = "result" if key == macro.key else _bare(d.name)
                macro.names[key] = _identifier(name, macro.used)
        for key in (macro.key, *macro.outs):
            if key not in macro.names:
                name = shown_text(macro.name if key == macro.key else key)
                raise ParseError(
                    msg(
                        "vensim_macro_undefined",
                        line=macro.line,
                        macro=shown_text(macro.name),
                        name=name,
                    ),
                    macro.line,
                )
        for d in macro.defs:
            self.at = d
            if d.kind == "eq":
                macro.elements.append((self.element(macro, d), d))

    def element(self, macro: Macro, d: Definition) -> ir.Element:
        reader, name = self.reader, macro.names[canonical(d.name)]
        common: dict[str, Any] = {"unit": d.unit or None, "doc": d.doc or None}
        body = reader.without_ranges(d.body)
        if has_brackets(body):
            raise Skip("macro_subscript")
        if d.body.isascii() and is_vensim_number(d.body):
            return ir.Element(name, "const", value=number_value(d.body), **common)
        text = self.local(macro, body, d.line)
        reader.check_vensim(text, d)
        shown = shown_text(_bare(d.name))
        try:
            integ = reader.integ(text, shown, d, macro)
            if integ is not None:
                element = ir.Element(name, "stock", equation=integ[1], rate=integ[0], **common)
            else:
                tree = reader.expression(text, shown, d, macro)
                element = ir.Element(name, "aux", equation=tree, **common)
        except ParseError:
            raise
        except MoniacError as exc:
            raise self.error(macro, str(exc), d.line) from None
        for tree in element.equations():
            if any(c.func.upper() in _OVER_DIMENSIONS for c in ir.calls(tree)):
                raise Skip("macro_subscript")
            self.check_order(macro, tree)
        if (path := dotted(element)) is not None:
            raise Skip("dotted_name", text=path)
        return element

    def check_order(self, macro: Macro, tree: ir.Expr) -> None:
        """Leave out a macro whose ``DELAY N`` or ``SMOOTH N`` takes its order from a
        variable of the macro. A copy computes the constants of a macro as auxiliaries
        (SEM-MACRO-2), and the order has to be known before the run."""
        own: set[str] | None = None
        for call in ir.calls(tree):
            func = call.func.upper()
            if func in ("DELAYN", "SMOOTHN") and len(call.args) == 4:
                if own is None:
                    own = {macro.names[k] for k in macro.names if k not in macro.ins}
                names = {n.id for n in ir.walk(call.args[3]) if isinstance(n, ir.Name)}
                if names & own:
                    raise Skip("macro_order", text=func.removesuffix("N") + " N", macro=macro.name)

    @staticmethod
    def error(macro: Macro, text: str, line: int) -> ParseError:
        name = shown_text(macro.name)
        return ParseError(msg("vensim_macro_error", line=line, macro=name, error=text), line)

    def local(self, macro: Macro, text: str, line: int) -> str:
        """``text``, an equation of ``macro``, with every name written as the model has
        it. A name that means nothing in the macro is an error here: left as it is, it
        could be the identifier of something else."""
        out, pos = [], 0
        for m in _TOKEN.finditer(text):
            out.append(text[pos : m.start()])
            out.append(self.resolve(macro, m.group(), called(text, m.end()), line))
            pos = m.end()
        out.append(text[pos:])
        return "".join(out)

    def resolve(self, macro: Macro, token: str, called: bool, line: int) -> str:
        """One name, operator or number of an equation of ``macro``, as the model has it."""
        if token[0] == ":" or (not called and _NUMBER.fullmatch(token)):
            return token
        key = canonical(token)
        if called:
            function = function_name(spelled(token + "(")[:-1]).replace(" ", "_").upper()
            known = function in F.PUBLIC_FUNCTIONS or function == "GAME"
            if key in macro.ins and key not in self.by_key:  # else target() refuses it
                if known:  # the function, or a table that the call gives?
                    raise Skip("macro_parameter_function", text=token)
                return macro.names[key]
            if (ident := self.target(token, line, macro)) is not None:
                return ident
            if known and key not in macro.tables and token[0] != '"':
                if self.at is not None:
                    # "not (x)" is no NOT(x). The name is asked as an equation of the
                    # model has it then, joined: "if then else" is no "if" of Python
                    self.reader.check_vensim(spelled(token + "(")[:-1], self.at)
                return function
        elif key in macro.names:
            return macro.names[key]
        if key in macro.tables:
            return self.extra(macro, macro.tables[key], line).id
        if token[-1] == "$":
            return self.outside(macro, token[:-1], line)
        if not called and token[0] != '"' and (key in _RESERVED or token in ("PI", "INF")):
            return _RESERVED.get(key, token)
        if key in self.reader.arrays.ranges or key in self.reader.arrays.labels:
            raise Skip("macro_subscript")
        if self.at is not None:
            self.reader.check_vensim(token, self.at)  # "1 if x else 2" is one run of words
        raise self.unknown(token, line)

    def outside(self, macro: Macro, name: str, line: int) -> str:
        """The name in ``macro`` of ``name$``, a variable of the model."""
        key, reader = canonical(name), self.reader
        defs = reader.groups.get(key)
        if defs is None:
            if key in _RESERVED:
                return _RESERVED[key]
            if key in reader.arrays.ranges or key in reader.arrays.labels:
                raise Skip("macro_outside", text=name)
            raise self.unknown(name + "$", line)
        if defs[0].subs is not None:
            raise Skip("macro_outside", text=name)
        return self.extra(macro, reader.idents[key], line).id

    def extra(self, macro: Macro, name: str, line: int) -> ir.Name:
        """The parameter of ``macro`` that every call fills with ``name`` of the model."""
        if name not in macro.extras:
            self.parameters(len(macro.ins) + len(macro.extras) + 1, macro.name, macro.line)
            macro.extras[name] = ir.Name(_identifier(name, macro.used, table=True))
            self.write(_long(macro.extras[name].id), line)
            self.model_names.setdefault(name, ir.Name(name))
        return macro.extras[name]

    def connect(self, macro: Macro) -> None:
        """Give the calls in ``macro`` the parameters that the reader added to the macros
        they call, which are read already."""
        for key in macro.calls:
            for name in self.by_key[key].extras:
                self.extra(macro, name, macro.line)
        for i, (e, d) in enumerate(macro.elements):
            self.at = d
            new = [self.connected(macro, tree, d.line) for tree in (e.equation, e.rate)]
            macro.elements[i] = (replace(e, equation=new[0], rate=new[1]), d)
        self.at = None
        if macro.outs and macro.random:
            raise Skip("macro_random")

    def connected(self, macro: Macro, tree: ir.Expr | None, line: int) -> ir.Expr | None:
        """``tree``, an equation of ``macro``, with its calls of macros completed."""
        if tree is None:
            return None

        def call(node: ir.Expr) -> ir.Expr:
            return self.call(node, line, macro) if isinstance(node, ir.Call) else node

        out = ir.transform(tree, call)
        macro.random = macro.random or self.draws(out, macro)
        return out

    # ---- the result -----------------------------------------------------
    def tables(self) -> Iterator[ir.Element]:
        """The lookups of the macros, as lookups of the model."""
        for macro in self.by_key.values():
            for d in macro.defs:
                if d.kind != "lookup" or macro.skip is not None:
                    continue
                strange = any(c == "_" or c.isdecimal() and not c.isascii() for c in d.body)
                points = None if strange else read_points(self.reader.without_ranges(d.body))
                if points is None:
                    raise ParseError(
                        msg("vensim_lookup", line=d.line, name=shown_text(d.name)), d.line
                    )
                name = macro.tables[canonical(d.name)]
                self.report.changed("macro_table", f"line {d.line}", d.name, ident=name)
                yield ir.Element(
                    name, "lookup", points=points, unit=d.unit or None, doc=d.doc or None
                )

    def models(self) -> Iterator[ir.Macro]:
        """The macros of the model: each macro of the file, and one more for each of its
        outputs."""
        for macro in self.by_key.values():
            where = f"line {macro.line}"
            if macro.skip is not None:
                continue
            own = set(macro.tables.values())
            added = [n for n in macro.extras if n not in own]
            if added:  # one entry, however many: a file can have 100,000 of them
                self.write(3 * _long(macro.name) + 2 * sum(map(_long, added)), macro.line)
                self.report.changed("macro_parameter", where, macro.name, text=", ".join(added))
            if macro.ident != macro.name:
                self.report.changed("name", where, _bare(macro.name), ident=macro.ident)
            params = (*(macro.names[k] for k in macro.ins), *(n.id for n in macro.extras.values()))
            elements = tuple(e for e, _ in macro.elements)
            doc = next((e.doc for e, d in macro.elements if canonical(d.name) == macro.key), None)
            result = ir.Name(macro.names[macro.key])
            yield ir.Macro(macro.ident, params, elements, result, doc)
            if not macro.outs:
                continue
            self.copies(macro, params, elements, doc)
            shown = ", ".join(macro.out_idents)
            self.report.changed("macro_outputs", where, macro.name, text=shown)
            for key, ident in zip(macro.outs, macro.out_idents):
                yield ir.Macro(ident, params, elements, ir.Name(macro.names[key]), doc)

    def copies(
        self,
        macro: Macro,
        params: tuple[str, ...],
        elements: tuple[ir.Element, ...],
        doc: Any,
    ) -> None:
        """Count what the macros for the outputs of ``macro`` hold, before they are made:
        long names and numbers by the characters after their first ones, as everywhere in
        the readers, and units and descriptions whole."""
        nodes, characters = len(elements), len(doc or "") + sum(map(_long, params))
        for e in elements:
            characters += _long(e.name) + len(e.unit or "") + len(str(e.doc or ""))
            for tree in e.equations():
                nodes += ir.measure(tree)[0]
                characters += arrays.name_size(tree)
                for node in ir.walk(tree):
                    if isinstance(node, ir.Number):
                        characters += max(0, ir.measure(node)[2] - arrays.NAME_FREE)
        self.write_nodes(nodes * len(macro.outs), macro, macro.line)
        self.write(characters * len(macro.outs), macro.line)

    def check(self, model: ir.Model, lines: dict[str, int]) -> None:
        """Check the macros of ``model`` as the compiler does, so that a file whose
        macros cannot be expanded is an error here that names the line. ``lines`` has the
        line of every variable."""
        if not model.macros:
            return
        checked: list[str] = []
        try:
            check_macros(model, checked)
        except MoniacError as exc:
            name = checked[-1]
            macro = self.by_ident.get(name)
            line = macro.line if macro is not None else lines.get(name, 1)
            raise ParseError(msg("vensim_macro_check", line=line, error=str(exc)), line) from None
