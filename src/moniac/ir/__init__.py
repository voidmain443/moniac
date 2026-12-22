"""The model IR: one form for every way of writing a model.

The Python API, SD-Markdown files and the Vensim reader all produce this intermediate
representation (IR), and the compiler checks and runs it, as polars turns expressions
into a plan that an engine runs::

    ir = m.to_ir()                   # moniac.ir.Model
    ir["births"].equation            # Binary(op='*', left=Name(id='population'), ...)
    text = ir.to_json()              # stable JSON, carrying "moniac_ir": IR_VERSION
    m2 = mn.from_ir(mn.ir.Model.from_json(text))

An IR is a :class:`Model` with :class:`Settings` and a tuple of :class:`Element`;
equations are trees of nine node types (:class:`Number`, :class:`Name`,
:class:`Subscript`, :class:`Call`, :class:`Unary`, :class:`Binary`, :class:`Compare`,
:class:`Conditional`, :class:`Points`). A model with named dimensions lists them as
:class:`Dimension`, and an element defined element by element holds a :class:`Case` for
each part. A model with modules lists them as :class:`Module`, their elements under
names with dots (``retailer.orders``), and the macros it defines as :class:`Macro`.
All are frozen dataclasses. The compiler expands stateful functions
into hidden elements (``m.explain(stage="expanded")`` shows them); only the expanded IR
uses the fields ``Element.owner`` and ``Call.site``. :data:`SCHEMA_PATH` is the JSON
Schema of the JSON form.
"""

from importlib import resources

from .diff import diff
from .model import (
    IR_VERSION,
    KINDS,
    Case,
    DataRef,
    Dimension,
    Element,
    Macro,
    Model,
    Module,
    Settings,
    Text,
    column_names,
)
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
    Subscript,
    Unary,
    calls,
    code_name,
    dotted_name,
    from_ast,
    literal_number,
    measure,
    names,
    split_path,
    to_ast,
    transform,
    unparse,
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
    "Case",
    "Compare",
    "Conditional",
    "DataRef",
    "Dimension",
    "Element",
    "Expr",
    "Macro",
    "Model",
    "Module",
    "Name",
    "Number",
    "Points",
    "Settings",
    "Subscript",
    "Text",
    "Unary",
    "calls",
    "code_name",
    "column_names",
    "diff",
    "dotted_name",
    "from_ast",
    "literal_number",
    "measure",
    "names",
    "schema",
    "split_path",
    "to_ast",
    "transform",
    "unparse",
    "walk",
]
