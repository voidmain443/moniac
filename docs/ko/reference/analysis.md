# 분석

정상 상태, 민감도, 보정, 정책 탐색, 검증을 다룬다. `Model`의 메서드는 모형을 첫 인자로 받는 함수의 줄임이고, 어떤 분석도 넘겨받은 모형을 바꾸지 않는다. 분석 결과 객체는 모두 `summary()`, `to_frame()`, `plot()`, `model`을 갖췄다(`AnalysisResult`).

항목 설명은 코드의 docstring이라 영어로 두었다.

::: moniac.analysis.equilibrium.equilibrium
    options:
      heading: "mn.equilibrium"
      toc_label: "mn.equilibrium"
      heading_level: 2

::: moniac.analysis.equilibrium.EquilibriumResult
    options:
      heading: "EquilibriumResult"
      toc_label: "EquilibriumResult"
      heading_level: 2
      merge_init_into_class: false

::: moniac.analysis.equilibrium.EquilibriumResult.plot
    options:
      heading: "EquilibriumResult.plot"
      toc_label: "EquilibriumResult.plot"
      heading_level: 2

::: moniac.analysis.sensitivity.sweep
    options:
      heading: "mn.sweep"
      toc_label: "mn.sweep"
      heading_level: 2

::: moniac.analysis.sensitivity.monte_carlo
    options:
      heading: "mn.monte_carlo"
      toc_label: "mn.monte_carlo"
      heading_level: 2

::: moniac.analysis.sensitivity.sample
    options:
      heading: "mn.sample"
      toc_label: "mn.sample"
      heading_level: 2

::: moniac.analysis.calibration.calibrate
    options:
      heading: "mn.calibrate"
      toc_label: "mn.calibrate"
      heading_level: 2

::: moniac.analysis.calibration.CalibrationResult
    options:
      heading: "CalibrationResult"
      toc_label: "CalibrationResult"
      heading_level: 2
      merge_init_into_class: false

::: moniac.analysis.calibration.CalibrationResult.plot
    options:
      heading: "CalibrationResult.plot"
      toc_label: "CalibrationResult.plot"
      heading_level: 2

::: moniac.analysis.optimize.optimize
    options:
      heading: "mn.optimize"
      toc_label: "mn.optimize"
      heading_level: 2

::: moniac.analysis.optimize.OptimizeResult
    options:
      heading: "OptimizeResult"
      toc_label: "OptimizeResult"
      heading_level: 2
      merge_init_into_class: false

::: moniac.analysis.optimize.OptimizeResult.plot
    options:
      heading: "OptimizeResult.plot"
      toc_label: "OptimizeResult.plot"
      heading_level: 2

::: moniac.analysis.optimize.backcast
    options:
      heading: "mn.backcast"
      toc_label: "mn.backcast"
      heading_level: 2

::: moniac.analysis.optimize.BackcastResult
    options:
      heading: "BackcastResult"
      toc_label: "BackcastResult"
      heading_level: 2
      merge_init_into_class: false

::: moniac.analysis.optimize.BackcastResult.plot
    options:
      heading: "BackcastResult.plot"
      toc_label: "BackcastResult.plot"
      heading_level: 2

::: moniac.analysis.protocol.AnalysisResult
    options:
      heading: "AnalysisResult"
      toc_label: "AnalysisResult"
      heading_level: 2

::: moniac.analysis.protocol.AnalysisResult.summary
    options:
      heading: "AnalysisResult.summary"
      toc_label: "AnalysisResult.summary"
      heading_level: 2

::: moniac.analysis.protocol.AnalysisResult.to_frame
    options:
      heading: "AnalysisResult.to_frame"
      toc_label: "AnalysisResult.to_frame"
      heading_level: 2

::: moniac.analysis.protocol.AnalysisResult.plot
    options:
      heading: "AnalysisResult.plot"
      toc_label: "AnalysisResult.plot"
      heading_level: 2

::: moniac.analysis.protocol.AnalysisResult.model
    options:
      heading: "AnalysisResult.model"
      toc_label: "AnalysisResult.model"
      heading_level: 2

::: moniac.analysis.protocol.Summary
    options:
      heading: "Summary"
      toc_label: "Summary"
      heading_level: 2

::: moniac.analysis.validation.fit_stats
    options:
      heading: "mn.fit_stats"
      toc_label: "mn.fit_stats"
      heading_level: 2

::: moniac.analysis.validation.fit_table
    options:
      heading: "mn.fit_table"
      toc_label: "mn.fit_table"
      heading_level: 2

::: moniac.analysis.validation.dt_test
    options:
      heading: "mn.dt_test"
      toc_label: "mn.dt_test"
      heading_level: 2

::: moniac.analysis.validation.extreme_conditions
    options:
      heading: "mn.extreme_conditions"
      toc_label: "mn.extreme_conditions"
      heading_level: 2
