# Errors

The errors moniac defines all derive from `MoniacError`, so `except mn.MoniacError` catches them; some also derive from the built-in exception that fits them. A missing model file raises Python's own `FileNotFoundError`.

::: moniac.errors.MoniacError
    options:
      heading: "mn.MoniacError"
      toc_label: "mn.MoniacError"
      heading_level: 2

::: moniac.errors.ParseError
    options:
      heading: "mn.ParseError"
      toc_label: "mn.ParseError"
      heading_level: 2

::: moniac.errors.EquationError
    options:
      heading: "mn.EquationError"
      toc_label: "mn.EquationError"
      heading_level: 2

::: moniac.errors.ModelError
    options:
      heading: "mn.ModelError"
      toc_label: "mn.ModelError"
      heading_level: 2

::: moniac.errors.UndefinedNameError
    options:
      heading: "mn.UndefinedNameError"
      toc_label: "mn.UndefinedNameError"
      heading_level: 2

::: moniac.errors.DimensionError
    options:
      heading: "mn.DimensionError"
      toc_label: "mn.DimensionError"
      heading_level: 2

::: moniac.errors.AlgebraicLoopError
    options:
      heading: "mn.AlgebraicLoopError"
      toc_label: "mn.AlgebraicLoopError"
      heading_level: 2

::: moniac.errors.SimulationError
    options:
      heading: "mn.SimulationError"
      toc_label: "mn.SimulationError"
      heading_level: 2

::: moniac.data.sources.DataSourceError
    options:
      heading: "mn.data.DataSourceError"
      toc_label: "mn.data.DataSourceError"
      heading_level: 2

::: moniac.llm.LLMError
    options:
      heading: "mn.llm.LLMError"
      toc_label: "mn.llm.LLMError"
      heading_level: 2

::: moniac.viz.studio.StudioError
    options:
      heading: "moniac.viz.studio.StudioError"
      toc_label: "moniac.viz.studio.StudioError"
      heading_level: 2

::: moniac.errors.SimulationWarning
    options:
      heading: "mn.SimulationWarning"
      toc_label: "mn.SimulationWarning"
      heading_level: 2
