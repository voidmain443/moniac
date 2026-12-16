# The model IR

Every way of writing a model gives the same intermediate representation (IR): immutable elements whose equations are expression trees. `m.to_ir()` returns it, `m.save("model.json")` writes it as stable JSON, `m.explain()` shows what the compiler makes of it, and `mn.diff` compares two models through it.

::: moniac.from_ir
    options:
      heading: "mn.from_ir"
      toc_label: "mn.from_ir"
      heading_level: 2

::: moniac.read_json
    options:
      heading: "mn.read_json"
      toc_label: "mn.read_json"
      heading_level: 2

::: moniac.diff
    options:
      heading: "mn.diff"
      toc_label: "mn.diff"
      heading_level: 2

::: moniac.ir
    options:
      heading: "mn.ir"
      toc_label: "mn.ir"
      heading_level: 2

::: moniac.ir.Model
    options:
      heading: "ir.Model"
      toc_label: "ir.Model"
      heading_level: 2

::: moniac.ir.Model.to_json
    options:
      heading: "ir.Model.to_json"
      toc_label: "ir.Model.to_json"
      heading_level: 2

::: moniac.ir.Model.from_json
    options:
      heading: "ir.Model.from_json"
      toc_label: "ir.Model.from_json"
      heading_level: 2

::: moniac.ir.Settings
    options:
      heading: "ir.Settings"
      toc_label: "ir.Settings"
      heading_level: 2

::: moniac.ir.Element
    options:
      heading: "ir.Element"
      toc_label: "ir.Element"
      heading_level: 2

::: moniac.ir.DataRef
    options:
      heading: "ir.DataRef"
      toc_label: "ir.DataRef"
      heading_level: 2

::: moniac.ir.Expr
    options:
      heading: "ir.Expr"
      toc_label: "ir.Expr"
      heading_level: 2
      merge_init_into_class: false

::: moniac.ir.Number
    options:
      heading: "ir.Number"
      toc_label: "ir.Number"
      heading_level: 2

::: moniac.ir.Name
    options:
      heading: "ir.Name"
      toc_label: "ir.Name"
      heading_level: 2

::: moniac.ir.Call
    options:
      heading: "ir.Call"
      toc_label: "ir.Call"
      heading_level: 2

::: moniac.ir.Unary
    options:
      heading: "ir.Unary"
      toc_label: "ir.Unary"
      heading_level: 2

::: moniac.ir.Binary
    options:
      heading: "ir.Binary"
      toc_label: "ir.Binary"
      heading_level: 2

::: moniac.ir.Compare
    options:
      heading: "ir.Compare"
      toc_label: "ir.Compare"
      heading_level: 2

::: moniac.ir.Conditional
    options:
      heading: "ir.Conditional"
      toc_label: "ir.Conditional"
      heading_level: 2

::: moniac.ir.Points
    options:
      heading: "ir.Points"
      toc_label: "ir.Points"
      heading_level: 2

::: moniac.ir.walk
    options:
      heading: "ir.walk"
      toc_label: "ir.walk"
      heading_level: 2

::: moniac.ir.names
    options:
      heading: "ir.names"
      toc_label: "ir.names"
      heading_level: 2

::: moniac.ir.calls
    options:
      heading: "ir.calls"
      toc_label: "ir.calls"
      heading_level: 2

::: moniac.ir.transform
    options:
      heading: "ir.transform"
      toc_label: "ir.transform"
      heading_level: 2

::: moniac.ir.schema
    options:
      heading: "ir.schema"
      toc_label: "ir.schema"
      heading_level: 2
