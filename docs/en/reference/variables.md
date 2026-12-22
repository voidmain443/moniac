# Variables and equations

Operators on variables build an `Expr`, and comparisons a `Condition`; moniac stores `str(expr)` as the equation. A variable is also a `str` equal to its name, so it works as a column name, a dictionary key or a chart label. The methods of `Expr` build the same equations as the functions of the same name, so they chain: `price.smooth(2).trend(5)`.

::: moniac.Variable
    options:
      heading: "mn.Variable"
      toc_label: "mn.Variable"
      heading_level: 2
      merge_init_into_class: false

::: moniac.core.symbolic.Variable.kind
    options:
      heading: "Variable.kind"
      toc_label: "Variable.kind"
      heading_level: 2

::: moniac.core.symbolic.Variable.equation
    options:
      heading: "Variable.equation"
      toc_label: "Variable.equation"
      heading_level: 2

::: moniac.core.symbolic.Variable.unit
    options:
      heading: "Variable.unit"
      toc_label: "Variable.unit"
      heading_level: 2

::: moniac.core.symbolic.Variable.doc
    options:
      heading: "Variable.doc"
      toc_label: "Variable.doc"
      heading_level: 2

::: moniac.core.symbolic.Variable.value
    options:
      heading: "Variable.value"
      toc_label: "Variable.value"
      heading_level: 2

::: moniac.core.symbolic.Variable.source
    options:
      heading: "Variable.source"
      toc_label: "Variable.source"
      heading_level: 2

::: moniac.core.symbolic.Variable.target
    options:
      heading: "Variable.target"
      toc_label: "Variable.target"
      heading_level: 2

::: moniac.core.symbolic.Variable.inflows
    options:
      heading: "Variable.inflows"
      toc_label: "Variable.inflows"
      heading_level: 2

::: moniac.core.symbolic.Variable.outflows
    options:
      heading: "Variable.outflows"
      toc_label: "Variable.outflows"
      heading_level: 2

::: moniac.core.symbolic.Variable.element
    options:
      heading: "Variable.element"
      toc_label: "Variable.element"
      heading_level: 2

::: moniac.core.symbolic.Variable.dims
    options:
      heading: "Variable.dims"
      toc_label: "Variable.dims"
      heading_level: 2

::: moniac.Expr
    options:
      heading: "mn.Expr"
      toc_label: "mn.Expr"
      heading_level: 2
      merge_init_into_class: false

::: moniac.core.symbolic.Expr.smooth
    options:
      heading: "Expr.smooth"
      toc_label: "Expr.smooth"
      heading_level: 2

::: moniac.core.symbolic.Expr.delay
    options:
      heading: "Expr.delay"
      toc_label: "Expr.delay"
      heading_level: 2

::: moniac.core.symbolic.Expr.delay_fixed
    options:
      heading: "Expr.delay_fixed"
      toc_label: "Expr.delay_fixed"
      heading_level: 2

::: moniac.core.symbolic.Expr.trend
    options:
      heading: "Expr.trend"
      toc_label: "Expr.trend"
      heading_level: 2

::: moniac.core.symbolic.Expr.forecast
    options:
      heading: "Expr.forecast"
      toc_label: "Expr.forecast"
      heading_level: 2

::: moniac.core.symbolic.Expr.initial
    options:
      heading: "Expr.initial"
      toc_label: "Expr.initial"
      heading_level: 2

::: moniac.core.symbolic.Expr.npv
    options:
      heading: "Expr.npv"
      toc_label: "Expr.npv"
      heading_level: 2

::: moniac.core.symbolic.Expr.sample_if
    options:
      heading: "Expr.sample_if"
      toc_label: "Expr.sample_if"
      heading_level: 2

::: moniac.core.symbolic.Expr.clip
    options:
      heading: "Expr.clip"
      toc_label: "Expr.clip"
      heading_level: 2

::: moniac.core.symbolic.Expr.dims
    options:
      heading: "Expr.dims"
      toc_label: "Expr.dims"
      heading_level: 2

::: moniac.core.symbolic.Expr.sel
    options:
      heading: "Expr.sel"
      toc_label: "Expr.sel"
      heading_level: 2

::: moniac.core.symbolic.Expr.isel
    options:
      heading: "Expr.isel"
      toc_label: "Expr.isel"
      heading_level: 2

::: moniac.core.symbolic.Expr.sum
    options:
      heading: "Expr.sum"
      toc_label: "Expr.sum"
      heading_level: 2

::: moniac.core.symbolic.Expr.mean
    options:
      heading: "Expr.mean"
      toc_label: "Expr.mean"
      heading_level: 2

::: moniac.core.symbolic.Expr.min
    options:
      heading: "Expr.min"
      toc_label: "Expr.min"
      heading_level: 2

::: moniac.core.symbolic.Expr.max
    options:
      heading: "Expr.max"
      toc_label: "Expr.max"
      heading_level: 2

::: moniac.core.symbolic.Expr.prod
    options:
      heading: "Expr.prod"
      toc_label: "Expr.prod"
      heading_level: 2

::: moniac.Condition
    options:
      heading: "mn.Condition"
      toc_label: "mn.Condition"
      heading_level: 2
      merge_init_into_class: false

::: moniac.Lookup
    options:
      heading: "mn.Lookup"
      toc_label: "mn.Lookup"
      heading_level: 2
      merge_init_into_class: false

::: moniac.core.symbolic.Lookup.points
    options:
      heading: "Lookup.points"
      toc_label: "Lookup.points"
      heading_level: 2

::: moniac.vectorize
    options:
      heading: "mn.vectorize"
      toc_label: "mn.vectorize"
      heading_level: 2

::: moniac.core.symbolic.vectorize.evaluate
    options:
      heading: "vectorize.evaluate"
      toc_label: "vectorize.evaluate"
      heading_level: 2
