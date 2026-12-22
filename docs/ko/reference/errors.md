# 오류

moniac이 정의한 오류는 모두 `MoniacError`를 상속하므로 `except mn.MoniacError`로 한꺼번에 잡을 수 있다. 몇몇은 성격이 맞는 파이썬 기본 예외도 함께 상속한다. 모형 파일이 없을 때는 파이썬의 `FileNotFoundError`가 난다.

항목 설명은 코드의 docstring이라 영어로 두었다.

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
