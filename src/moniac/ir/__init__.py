"""The model IR: one form for every way of writing a model.

The Python API, SD-Markdown files and the Vensim reader all produce this intermediate
representation (IR), and the compiler checks and runs it, as polars turns expressions
into a plan that an engine runs::

    ir = m.to_ir()                   # moniac.ir.Model
    ir["births"].equation            # Binary(op='*', left=Name(id='population'), ...)
    text = ir.to_json()              # stable JSON, carrying "moniac_ir": IR_VERSION
    m2 = mn.from_ir(mn.ir.Model.from_json(text))

An IR is a :class:`Model` with :class:`Settings` and a tuple of :class:`Element`;
equations are trees of eight node types (:class:`Number`, :class:`Name`, :class:`Call`,
:class:`Unary`, :class:`Binary`, :class:`Compare`, :class:`Conditional`,
:class:`Points`). All are frozen dataclasses. The compiler expands stateful functions
into hidden elements (``m.explain(stage="expanded")`` shows them); only the expanded IR
uses the fields ``Element.owner`` and ``Call.site``. :data:`SCHEMA_PATH` is the JSON
Schema of the JSON form.
"""

from importlib import resources

from .diff import diff
from .model import IR_VERSION, KINDS, DataRef, Element, Model, Settings, Text
from .nodes import (
    BINARY_OPS,
    COMPARE_OPS,
    NODE_TYPES,
    UNARY_OPS,
    Binary,
    Call,
    Compare,
    Conditional,
    Expr,
    Name,
    Number,
    Points,
    Unary,
    calls,
    from_ast,
    literal_number,
    names,
    to_ast,
    transform,
    walk,
)

#: The JSON Schema of the JSON form, as a file of the installed package.
SCHEMA_PATH = resources.files(__name__).joinpath("schema.json")


def schema() -> dict:
    """The JSON Schema of the IR's JSON form, as a dictionary."""
    import json

    return json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))


__all__ = [
    "IR_VERSION",
    "KINDS",
    "SCHEMA_PATH",
    "BINARY_OPS",
    "COMPARE_OPS",
    "NODE_TYPES",
    "UNARY_OPS",
    "Binary",
    "Call",
    "Compare",
    "Conditional",
    "DataRef",
    "Element",
    "Expr",
    "Model",
    "Name",
    "Number",
    "Points",
    "Settings",
    "Text",
    "Unary",
    "calls",
    "diff",
    "from_ast",
    "literal_number",
    "names",
    "schema",
    "to_ast",
    "transform",
    "walk",
]
