"""Write the API reference and the command-line page from the code.

    python scripts/gen_api_docs.py          # rewrite the pages
    python scripts/gen_api_docs.py --check  # exit 1 if a page is out of date

For each language (``docs/en``, ``docs/ko``) it writes:

- ``reference.md``: the public API by task, in the order of SECTIONS, with the first
  paragraph of every docstring and a link to the full entry;
- ``reference/<page>.md``: the full entries, one page per part of the API (the ``Model``
  class, then one page per section of SECTIONS that has other entries, then the errors).
  These pages hold mkdocstrings directives (``::: moniac.Model.run``), so the build renders
  the signatures and docstrings of the code it builds; ``scripts/griffe_moniac.py`` turns
  the reStructuredText roles and literal blocks of the docstrings into Markdown;
- ``cli.md``: the ``moniac`` command, from its argparse parser.

The docstrings stay in English on both sites; the headings and introductions are
translated. A test runs ``--check``, so a new entry, a changed first paragraph or a new
command-line option fails until the pages are written again.
"""

from __future__ import annotations

import argparse
import importlib
import inspect
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

LANGS = ("en", "ko")

HEADER = {
    "en": """# API reference

moniac's public Python API by task: every function, class and method with a short
description and a link to its full entry. The full entries, with signatures, parameters
and examples, are on one page per part of the API; the build renders them from the
docstrings, so they match the code of the version you read. For a
walk-through, start with the [Python guide](python.md); model files have their own
[SD-Markdown reference](language.md) and the `moniac` command its
[command-line page](cli.md).

`mn` stands for `import moniac as mn`. Methods are listed by class: `Model.run` is called
as `m.run(...)` on a model `m`, and `df.sd` is the accessor on the result table that
`m.run()` returns.
""",
    "ko": """# API 레퍼런스

moniac의 공개 파이썬 API를 작업별로 모았다. 함수·클래스·메서드마다 설명의 첫 문단을 싣고,
시그니처와 인자, 예제까지 담은 본문 항목으로 연결했다. 본문 항목은 API의 영역마다 한
페이지씩 있다. 사이트를 빌드할 때 docstring에서 만들기 때문에, 읽고 있는
버전의 코드와 내용이 같다. 설명은 코드의 docstring을 옮긴 것이라 영어로 두었다. 처음이라면
[파이썬 가이드](python.md)부터 읽고, 모형 파일 형식은 [SD-Markdown 레퍼런스](language.md)에서,
`moniac` 명령은 [명령줄](cli.md) 페이지에서 찾으면 된다.

`mn`은 `import moniac as mn`을 뜻한다. 메서드는 클래스별로 적었다. `Model.run`은 모형
`m`에서 `m.run(...)`으로 부르고, `df.sd`는 `m.run()`이 돌려준 결과 표에 붙는 접근자다.
""",
}

# The page for mn.Model and every Model method, whatever their section.
MODEL_PAGE = (
    "model",
    {"en": "Model", "ko": "Model 클래스"},
    {
        "en": "`mn.Model` holds a model's variables and equations, and its methods build, run, "
        "analyse, draw and save it. The [API reference](../reference.md) lists the same "
        "entries by task.",
        "ko": "`mn.Model`은 모형의 변수와 식을 담는다. 모형을 만들고 실행하고 분석하고 "
        "저장하는 일과 그림을 그리는 일은 모두 이 클래스의 메서드로 한다. 같은 항목을 "
        "작업별로 모은 목록은 [API 레퍼런스](../reference.md)에 있다.",
    },
)

# Said once on every Korean entry page, below the introduction.
KO_NOTE = "항목 설명은 코드의 docstring이라 영어로 두었다."

# (anchor, titles, introductions, entries). An entry is (shown name, import path).
SECTIONS = [
    (
        "model",
        {"en": "Building and inspecting a model", "ko": "모형 만들기와 살펴보기"},
        {
            "en": "`stock`, `flow`, `aux`, `const`, `lookup` and `data` add a variable to the "
            "model and return it; `set`, `with_params` and `copy` return a model, and only "
            "`set` changes the model it is called on. A model gives its variables "
            'by name, `m["k"]`, `m["k", "y"]` or `m.k`, and iterating over it gives every '
            "variable.",
            "ko": "`stock`, `flow`, `aux`, `const`, `lookup`, `data`는 모형에 변수를 더하고 그 "
            "변수를 돌려주며, `set`, `with_params`, `copy`는 모형을 돌려준다. 이 가운데 "
            "부른 모형 자체를 바꾸는 것은 `set`뿐이다. 모형에서 변수를 꺼낼 때는 "
            '`m["k"]`, `m["k", "y"]`, `m.k`처럼 쓰고, 모형을 순회하면 모든 변수가 나온다.',
        },
        [
            ("mn.Model", "moniac.Model"),
            ("Model.stock", "moniac.Model.stock"),
            ("Model.flow", "moniac.Model.flow"),
            ("Model.aux", "moniac.Model.aux"),
            ("Model.const", "moniac.Model.const"),
            ("Model.lookup", "moniac.Model.lookup"),
            ("Model.data", "moniac.Model.data"),
            ("Model.dim", "moniac.Model.dim"),
            ("Model.dims", "moniac.Model.dims"),
            ("Model.dims_of", "moniac.Model.dims_of"),
            ("Model.element_values", "moniac.Model.element_values"),
            ("Model.constant_values", "moniac.Model.constant_values"),
            ("mn.Dim", "moniac.Dim"),
            ("mn.Module", "moniac.Module"),
            ("Module.build", "moniac.Module.build"),
            ("Module.members", "moniac.Module.members"),
            ("Module.modules", "moniac.Module.modules"),
            ("Model.module", "moniac.Model.module"),
            ("Model.modules", "moniac.Model.modules"),
            ("Model.add_module", "moniac.Model.add_module"),
            ("Model.macro", "moniac.Model.macro"),
            ("Model.macros", "moniac.Model.macros"),
            ("Model.add_macro", "moniac.Model.add_macro"),
            ("Model.add", "moniac.Model.add"),
            ("Model.remove", "moniac.Model.remove"),
            ("Model.set", "moniac.Model.set"),
            ("Model.copy", "moniac.Model.copy"),
            ("Model.with_params", "moniac.Model.with_params"),
            ("Model.invalidate", "moniac.Model.invalidate"),
            ("Model.params", "moniac.Model.params"),
            ("Model.stocks", "moniac.Model.stocks"),
            ("Model.flows", "moniac.Model.flows"),
            ("Model.auxiliaries", "moniac.Model.auxiliaries"),
            ("Model.constants", "moniac.Model.constants"),
            ("Model.lookup_names", "moniac.Model.lookup_names"),
            ("Model.names", "moniac.Model.names"),
            ("Model.elements", "moniac.Model.elements"),
            ("Model.units", "moniac.Model.units"),
            ("Model.title", "moniac.Model.title"),
            ("Model.description", "moniac.Model.description"),
            ("Model.label", "moniac.Model.label"),
            ("Model.variables", "moniac.Model.variables"),
            ("Model.summary", "moniac.Model.summary"),
            ("Model.source", "moniac.Model.source"),
            ("Model.functions", "moniac.Model.functions"),
        ],
    ),
    (
        "variables",
        {"en": "Variables and equations", "ko": "변수와 식"},
        {
            "en": "Operators on variables build an `Expr`, and comparisons a `Condition`; "
            "moniac stores `str(expr)` as the equation. A variable is also a `str` equal to its "
            "name, so it works as a column name, a dictionary key or a chart label. The "
            "methods of `Expr` build the same equations as the functions of the same name, so "
            "they chain: `price.smooth(2).trend(5)`.",
            "ko": "변수에 연산자를 쓰면 `Expr`가, 비교 연산자를 쓰면 `Condition`이 만들어지고, "
            "moniac은 `str(expr)`을 식으로 저장한다. 변수는 자기 이름과 같은 `str`이기도 해서 "
            "열 이름, 딕셔너리 키, 차트 이름표로 쓸 수 있다. `Expr`의 메서드는 이름이 같은 "
            "함수와 같은 식을 만들기 때문에 `price.smooth(2).trend(5)`처럼 이어 쓸 수 있다.",
        },
        [
            ("mn.Variable", "moniac.Variable"),
            ("Variable.kind", "moniac.core.symbolic.Variable.kind"),
            ("Variable.equation", "moniac.core.symbolic.Variable.equation"),
            ("Variable.unit", "moniac.core.symbolic.Variable.unit"),
            ("Variable.doc", "moniac.core.symbolic.Variable.doc"),
            ("Variable.value", "moniac.core.symbolic.Variable.value"),
            ("Variable.source", "moniac.core.symbolic.Variable.source"),
            ("Variable.target", "moniac.core.symbolic.Variable.target"),
            ("Variable.inflows", "moniac.core.symbolic.Variable.inflows"),
            ("Variable.outflows", "moniac.core.symbolic.Variable.outflows"),
            ("Variable.element", "moniac.core.symbolic.Variable.element"),
            ("Variable.dims", "moniac.core.symbolic.Variable.dims"),
            ("mn.Expr", "moniac.Expr"),
            ("Expr.smooth", "moniac.core.symbolic.Expr.smooth"),
            ("Expr.delay", "moniac.core.symbolic.Expr.delay"),
            ("Expr.delay_fixed", "moniac.core.symbolic.Expr.delay_fixed"),
            ("Expr.trend", "moniac.core.symbolic.Expr.trend"),
            ("Expr.forecast", "moniac.core.symbolic.Expr.forecast"),
            ("Expr.initial", "moniac.core.symbolic.Expr.initial"),
            ("Expr.npv", "moniac.core.symbolic.Expr.npv"),
            ("Expr.sample_if", "moniac.core.symbolic.Expr.sample_if"),
            ("Expr.clip", "moniac.core.symbolic.Expr.clip"),
            ("Expr.dims", "moniac.core.symbolic.Expr.dims"),
            ("Expr.sel", "moniac.core.symbolic.Expr.sel"),
            ("Expr.isel", "moniac.core.symbolic.Expr.isel"),
            ("Expr.sum", "moniac.core.symbolic.Expr.sum"),
            ("Expr.mean", "moniac.core.symbolic.Expr.mean"),
            ("Expr.min", "moniac.core.symbolic.Expr.min"),
            ("Expr.max", "moniac.core.symbolic.Expr.max"),
            ("Expr.prod", "moniac.core.symbolic.Expr.prod"),
            ("mn.Condition", "moniac.Condition"),
            ("mn.Lookup", "moniac.Lookup"),
            ("Lookup.points", "moniac.core.symbolic.Lookup.points"),
            ("mn.vectorize", "moniac.vectorize"),
            ("vectorize.evaluate", "moniac.core.symbolic.vectorize.evaluate"),
        ],
    ),
    (
        "functions",
        {"en": "Functions for equations", "ko": "식에 쓰는 함수"},
        {
            "en": "Called with variables, these functions build an equation; the math "
            "functions called with numbers or arrays compute at once, as NumPy does. NumPy's "
            "own functions (`np.exp`, `np.maximum`, `np.where` ...) accept variables too. The "
            "[Python guide](python.md) maps every Vensim function to its name here.",
            "ko": "변수를 넣으면 식을 만들고, 수학 함수에 숫자나 배열을 넣으면 NumPy처럼 그 "
            "자리에서 계산한다. `np.exp`, `np.maximum`, `np.where` 같은 NumPy 함수에도 변수를 "
            "넣을 수 있다. Vensim 함수와의 대응표는 [파이썬 가이드](python.md)에 있다.",
        },
        [
            ("mn.where", "moniac.where"),
            ("mn.minimum", "moniac.minimum"),
            ("mn.maximum", "moniac.maximum"),
            ("mn.clip", "moniac.clip"),
            ("mn.exp", "moniac.exp"),
            ("mn.log", "moniac.log"),
            ("mn.log10", "moniac.log10"),
            ("mn.sqrt", "moniac.sqrt"),
            ("mn.sin", "moniac.sin"),
            ("mn.cos", "moniac.cos"),
            ("mn.tan", "moniac.tan"),
            ("mn.arcsin", "moniac.arcsin"),
            ("mn.arccos", "moniac.arccos"),
            ("mn.arctan", "moniac.arctan"),
            ("mn.tanh", "moniac.tanh"),
            ("mn.sign", "moniac.sign"),
            ("mn.trunc", "moniac.trunc"),
            ("mn.round", "moniac.round"),
            ("mn.abs", "moniac.abs"),
            ("mn.quantum", "moniac.quantum"),
            ("mn.xidz", "moniac.xidz"),
            ("mn.zidz", "moniac.zidz"),
            ("mn.interp", "moniac.interp"),
            ("mn.time", "moniac.time"),
            ("mn.time_step", "moniac.time_step"),
            ("mn.step", "moniac.step"),
            ("mn.pulse", "moniac.pulse"),
            ("mn.ramp", "moniac.ramp"),
            ("mn.pulse_train", "moniac.pulse_train"),
            ("mn.random_uniform", "moniac.random_uniform"),
            ("mn.random_normal", "moniac.random_normal"),
            ("mn.random_exponential", "moniac.random_exponential"),
            ("mn.random_poisson", "moniac.random_poisson"),
            ("mn.random_gamma", "moniac.random_gamma"),
            ("mn.random_beta", "moniac.random_beta"),
            ("mn.random_binomial", "moniac.random_binomial"),
            ("mn.random_weibull", "moniac.random_weibull"),
            ("mn.random_triangular", "moniac.random_triangular"),
            ("mn.pink_noise", "moniac.pink_noise"),
            ("mn.smooth", "moniac.smooth"),
            ("mn.delay", "moniac.delay"),
            ("mn.delay_fixed", "moniac.delay_fixed"),
            ("mn.delay_conveyor", "moniac.delay_conveyor"),
            ("mn.queue_fifo", "moniac.queue_fifo"),
            ("mn.trend", "moniac.trend"),
            ("mn.forecast", "moniac.forecast"),
            ("mn.initial", "moniac.initial"),
            ("mn.npv", "moniac.npv"),
            ("mn.sample_if_true", "moniac.sample_if_true"),
            ("mn.active_initial", "moniac.active_initial"),
            ("mn.lookup_forward", "moniac.lookup_forward"),
            ("mn.lookup_backward", "moniac.lookup_backward"),
            ("mn.lookup_invert", "moniac.lookup_invert"),
            ("mn.lookup_area", "moniac.lookup_area"),
            ("mn.get_data_at_time", "moniac.get_data_at_time"),
            ("mn.vector_select", "moniac.vector_select"),
            ("mn.vector_sort_order", "moniac.vector_sort_order"),
            ("mn.vector_rank", "moniac.vector_rank"),
            ("mn.allocate_by_priority", "moniac.allocate_by_priority"),
        ],
    ),
    (
        "files",
        {"en": "Loading and saving", "ko": "불러오기와 저장"},
        {
            "en": "Models come from the library, from files or from text, and are saved as "
            "Markdown documents or as JSON.",
            "ko": "모형은 라이브러리나 파일, 텍스트에서 읽고 마크다운 문서나 JSON으로 저장한다.",
        },
        [
            ("mn.load", "moniac.load"),
            ("mn.parse", "moniac.parse"),
            ("mn.parse_file", "moniac.parse_file"),
            ("mn.read_vensim", "moniac.io.vensim.read_vensim"),
            ("mn.read_xmile", "moniac.io.xmile.read_xmile"),
            ("Model.save", "moniac.Model.save"),
            ("Model.to_markdown", "moniac.Model.to_markdown"),
            ("Model.to_xmile", "moniac.Model.to_xmile"),
            ("Model.to_pysd", "moniac.Model.to_pysd"),
            ("Model.to_text", "moniac.Model.to_text"),
            ("Model.from_text", "moniac.Model.from_text"),
            ("Model.from_file", "moniac.Model.from_file"),
        ],
    ),
    (
        "ir",
        {"en": "The model IR", "ko": "모형 IR"},
        {
            "en": "Every way of writing a model gives the same intermediate representation "
            "(IR): immutable elements whose equations are expression trees. `m.to_ir()` "
            'returns it, `m.save("model.json")` writes it as stable JSON, `m.explain()` '
            "shows what the compiler makes of it, and `mn.diff` compares two models through it.",
            "ko": "모형을 어떤 방식으로 쓰든 같은 중간 표현(IR)이 나온다. 요소는 바꿀 수 없는 "
            '값이고 식은 식 트리다. `m.to_ir()`가 IR을 돌려주고, `m.save("model.json")`은 '
            "IR을 늘 같은 모양의 JSON으로 쓴다. `m.explain()`은 컴파일러가 IR을 어떻게 "
            "실행하는지 보여 주고, `mn.diff`는 IR로 두 모형을 비교한다.",
        },
        [
            ("Model.to_ir", "moniac.Model.to_ir"),
            ("Model.explain", "moniac.Model.explain"),
            ("mn.from_ir", "moniac.from_ir"),
            ("mn.read_json", "moniac.read_json"),
            ("mn.diff", "moniac.diff"),
            ("mn.ir", "moniac.ir"),
            ("ir.Model", "moniac.ir.Model"),
            ("ir.Model.to_json", "moniac.ir.Model.to_json"),
            ("ir.Model.from_json", "moniac.ir.Model.from_json"),
            ("ir.Settings", "moniac.ir.Settings"),
            ("ir.Element", "moniac.ir.Element"),
            ("ir.DataRef", "moniac.ir.DataRef"),
            ("ir.Expr", "moniac.ir.Expr"),
            ("ir.Number", "moniac.ir.Number"),
            ("ir.Name", "moniac.ir.Name"),
            ("ir.Call", "moniac.ir.Call"),
            ("ir.Unary", "moniac.ir.Unary"),
            ("ir.Binary", "moniac.ir.Binary"),
            ("ir.Compare", "moniac.ir.Compare"),
            ("ir.Conditional", "moniac.ir.Conditional"),
            ("ir.Points", "moniac.ir.Points"),
            ("ir.walk", "moniac.ir.walk"),
            ("ir.names", "moniac.ir.names"),
            ("ir.calls", "moniac.ir.calls"),
            ("ir.transform", "moniac.ir.transform"),
            ("ir.schema", "moniac.ir.schema"),
        ],
    ),
    (
        "run",
        {"en": "Running and checking", "ko": "실행과 점검"},
        {
            "en": "`run` returns a pandas DataFrame indexed by time, or an `Ensemble` when a "
            "parameter is given several values.",
            "ko": "`run`은 시간을 인덱스로 하는 pandas DataFrame을 돌려준다. 매개변수에 값을 "
            "여러 개 주면 `Ensemble`을 돌려준다.",
        },
        [
            ("Model.run", "moniac.Model.run"),
            ("Model.check", "moniac.Model.check"),
        ],
    ),
    (
        "results",
        {"en": "Results", "ko": "실행 결과"},
        {
            "en": "A single run is a DataFrame with the `df.sd` helpers; many runs are an "
            '`Ensemble`. Tables are pandas unless `mn.options.dataframe` says `"polars"`; '
            "polars tables have the same `df.sd` helpers. An argument of the type `TableLike` "
            "(`moniac.core.frames.TableLike`) takes a pandas DataFrame or Series, a polars "
            "DataFrame, LazyFrame or Series, a pyarrow Table, or any object with a "
            "`to_pandas()` method; a table without an index takes its `time` column, or else "
            "its first column, as the times.",
            "ko": "한 번의 실행 결과는 `df.sd` 도구가 붙은 DataFrame이고, 여러 번의 실행 결과는 "
            '`Ensemble`이다. 표는 pandas가 기본이고, `mn.options.dataframe`을 `"polars"`로 '
            "바꾸면 polars로 받는다. polars 표에도 같은 `df.sd` 도구가 붙는다. 형식이 "
            "`TableLike`(`moniac.core.frames.TableLike`)인 인자는 pandas, polars, pyarrow의 "
            "표를 받는다. pandas의 DataFrame과 Series, polars의 DataFrame, LazyFrame, Series, "
            "pyarrow의 Table, 그리고 `to_pandas()` 메서드가 있는 객체를 넣을 수 있다. "
            "인덱스가 없는 표는 `time` 열을, "
            "그 열이 없으면 첫 열을 시간으로 쓴다.",
        },
        [
            ("mn.options", "moniac.core.options.Options"),
            ("options.dataframe", "moniac.core.options.Options.dataframe"),
            ("df.sd.plot", "moniac.core.results.SDAccessor.plot"),
            ("df.sd.get", "moniac.core.results.SDAccessor.get"),
            ("df.sd.phase", "moniac.core.results.SDAccessor.phase"),
            ("df.sd.at", "moniac.core.results.SDAccessor.at"),
            ("df.sd.units", "moniac.core.results.SDAccessor.units"),
            ("df.sd.fit", "moniac.core.results.SDAccessor.fit"),
            ("df.sd.time_label", "moniac.core.results.SDAccessor.time_label"),
            ("df.sd.to_long", "moniac.core.results.SDAccessor.to_long"),
            ("df.sd.to_polars", "moniac.core.results.SDAccessor.to_polars"),
            ("df.sd.to_xarray", "moniac.core.results.SDAccessor.to_xarray"),
            ("pl.DataFrame.sd", "moniac.core.results.SDNamespace"),
            ("mn.Ensemble", "moniac.Ensemble"),
            ("Ensemble.n_runs", "moniac.Ensemble.n_runs"),
            ("Ensemble.shape", "moniac.Ensemble.shape"),
            ("Ensemble.runs", "moniac.Ensemble.runs"),
            ("Ensemble.run", "moniac.Ensemble.run"),
            ("Ensemble.mean", "moniac.Ensemble.mean"),
            ("Ensemble.quantiles", "moniac.Ensemble.quantiles"),
            ("Ensemble.at", "moniac.Ensemble.at"),
            ("Ensemble.final", "moniac.Ensemble.final"),
            ("Ensemble.probability", "moniac.Ensemble.probability"),
            ("Ensemble.sensitivity", "moniac.Ensemble.sensitivity"),
            ("Ensemble.varying", "moniac.Ensemble.varying"),
            ("Ensemble.run_labels", "moniac.Ensemble.run_labels"),
            ("Ensemble.sel", "moniac.Ensemble.sel"),
            ("Ensemble.to_long", "moniac.Ensemble.to_long"),
            ("Ensemble.to_polars", "moniac.Ensemble.to_polars"),
            ("Ensemble.to_xarray", "moniac.Ensemble.to_xarray"),
            ("Ensemble.plot", "moniac.Ensemble.plot"),
        ],
    ),
    (
        "structure",
        {"en": "Structure and diagrams", "ko": "구조와 그림"},
        {
            "en": "Feedback loops, causal links, stock-and-flow diagrams, the studio and "
            "causal loop diagrams.",
            "ko": "피드백 루프, 인과 연결, 저량-유량도, 스튜디오, 인과지도를 다룬다.",
        },
        [
            ("Model.loops", "moniac.Model.loops"),
            ("Model.links", "moniac.Model.links"),
            ("Model.diagram", "moniac.Model.diagram"),
            ("Model.studio", "moniac.Model.studio"),
            ("Model.explore", "moniac.Model.explore"),
            ("mn.loops", "moniac.analysis.loops.loops"),
            ("mn.links", "moniac.analysis.loops.links"),
            ("mn.cld", "moniac.dsl.cld.cld"),
            ("mn.CLD", "moniac.dsl.cld.CLD"),
            ("CLD.from_model", "moniac.dsl.cld.CLD.from_model"),
            ("CLD.from_text", "moniac.dsl.cld.CLD.from_text"),
            ("CLD.variables", "moniac.dsl.cld.CLD.variables"),
            ("CLD.table", "moniac.dsl.cld.CLD.table"),
            ("CLD.loops", "moniac.dsl.cld.CLD.loops"),
            ("CLD.label", "moniac.dsl.cld.CLD.label"),
            ("CLD.diagram", "moniac.dsl.cld.CLD.diagram"),
        ],
    ),
    (
        "analysis",
        {"en": "Analysis", "ko": "분석"},
        {
            "en": "Steady states, sensitivity, calibration, policy search and validation. The "
            "`Model` methods are shortcuts for the functions with the model as first argument, "
            "and no analysis changes the model it receives. The result objects all answer "
            "`summary()`, `to_frame()`, `plot()` and `model` (`AnalysisResult`).",
            "ko": "정상 상태, 민감도, 보정, 정책 탐색, 검증을 다룬다. `Model`의 메서드는 모형을 "
            "첫 인자로 받는 함수의 줄임이고, 어떤 분석도 넘겨받은 모형을 바꾸지 않는다. 분석 "
            "결과 객체는 모두 `summary()`, `to_frame()`, `plot()`, `model`을 갖췄다"
            "(`AnalysisResult`).",
        },
        [
            ("Model.equilibrium", "moniac.Model.equilibrium"),
            ("mn.equilibrium", "moniac.analysis.equilibrium.equilibrium"),
            ("EquilibriumResult", "moniac.analysis.equilibrium.EquilibriumResult"),
            ("EquilibriumResult.plot", "moniac.analysis.equilibrium.EquilibriumResult.plot"),
            ("Model.sweep", "moniac.Model.sweep"),
            ("mn.sweep", "moniac.analysis.sensitivity.sweep"),
            ("Model.monte_carlo", "moniac.Model.monte_carlo"),
            ("mn.monte_carlo", "moniac.analysis.sensitivity.monte_carlo"),
            ("mn.sample", "moniac.analysis.sensitivity.sample"),
            ("Model.calibrate", "moniac.Model.calibrate"),
            ("mn.calibrate", "moniac.analysis.calibration.calibrate"),
            ("CalibrationResult", "moniac.analysis.calibration.CalibrationResult"),
            ("CalibrationResult.plot", "moniac.analysis.calibration.CalibrationResult.plot"),
            ("Model.optimize", "moniac.Model.optimize"),
            ("mn.optimize", "moniac.analysis.optimize.optimize"),
            ("OptimizeResult", "moniac.analysis.optimize.OptimizeResult"),
            ("OptimizeResult.plot", "moniac.analysis.optimize.OptimizeResult.plot"),
            ("Model.backcast", "moniac.Model.backcast"),
            ("mn.backcast", "moniac.analysis.optimize.backcast"),
            ("BackcastResult", "moniac.analysis.optimize.BackcastResult"),
            ("BackcastResult.plot", "moniac.analysis.optimize.BackcastResult.plot"),
            ("AnalysisResult", "moniac.analysis.protocol.AnalysisResult"),
            ("AnalysisResult.summary", "moniac.analysis.protocol.AnalysisResult.summary"),
            ("AnalysisResult.to_frame", "moniac.analysis.protocol.AnalysisResult.to_frame"),
            ("AnalysisResult.plot", "moniac.analysis.protocol.AnalysisResult.plot"),
            ("AnalysisResult.model", "moniac.analysis.protocol.AnalysisResult.model"),
            ("Summary", "moniac.analysis.protocol.Summary"),
            ("mn.fit_stats", "moniac.analysis.validation.fit_stats"),
            ("mn.fit_table", "moniac.analysis.validation.fit_table"),
            ("mn.dt_test", "moniac.analysis.validation.dt_test"),
            ("mn.extreme_conditions", "moniac.analysis.validation.extreme_conditions"),
        ],
    ),
    (
        "experiments",
        {"en": "Experiments, simulators and games", "ko": "실험, 시뮬레이터, 게임"},
        {
            "en": "Scenarios compared side by side, runs advanced step by step, and decisions "
            "made every period by people, rules or language models.",
            "ko": "시나리오를 나란히 비교하고, 실행을 한 단계씩 진행하고, 사람·규칙·언어 모형이 "
            "기간마다 의사결정을 내리게 한다.",
        },
        [
            ("Model.experiments", "moniac.Model.experiments"),
            ("Model.experiment", "moniac.Model.experiment"),
            ("mn.Experiment", "moniac.experiment.scenarios.Experiment"),
            ("Experiment.add", "moniac.experiment.scenarios.Experiment.add"),
            ("Experiment.run", "moniac.experiment.scenarios.Experiment.run"),
            ("ExperimentResult", "moniac.experiment.scenarios.ExperimentResult"),
            ("ExperimentResult.table", "moniac.experiment.scenarios.ExperimentResult.table"),
            ("ExperimentResult.plot", "moniac.experiment.scenarios.ExperimentResult.plot"),
            ("Model.simulator", "moniac.Model.simulator"),
            ("mn.Simulator", "moniac.experiment.simulator.Simulator"),
            ("Simulator.time", "moniac.experiment.simulator.Simulator.time"),
            ("Simulator.done", "moniac.experiment.simulator.Simulator.done"),
            ("Simulator.state", "moniac.experiment.simulator.Simulator.state"),
            ("Simulator.steps", "moniac.experiment.simulator.Simulator.steps"),
            ("Simulator.set", "moniac.experiment.simulator.Simulator.set"),
            ("Simulator.step", "moniac.experiment.simulator.Simulator.step"),
            ("Simulator.advance", "moniac.experiment.simulator.Simulator.advance"),
            ("Simulator.run_to_end", "moniac.experiment.simulator.Simulator.run_to_end"),
            ("Simulator.history", "moniac.experiment.simulator.Simulator.history"),
            ("Simulator.changes", "moniac.experiment.simulator.Simulator.changes"),
            ("mn.DecisionGame", "moniac.experiment.game.DecisionGame"),
            ("DecisionGame.from_model", "moniac.experiment.game.DecisionGame.from_model"),
            ("DecisionGame.observation", "moniac.experiment.game.DecisionGame.observation"),
            ("DecisionGame.decide", "moniac.experiment.game.DecisionGame.decide"),
            ("DecisionGame.play", "moniac.experiment.game.DecisionGame.play"),
            ("DecisionGame.log", "moniac.experiment.game.DecisionGame.log"),
            ("DecisionGame.history", "moniac.experiment.game.DecisionGame.history"),
            ("DecisionGame.score", "moniac.experiment.game.DecisionGame.score"),
            ("DecisionGame.time", "moniac.experiment.game.DecisionGame.time"),
            ("DecisionGame.done", "moniac.experiment.game.DecisionGame.done"),
            ("DecisionGame.widget", "moniac.experiment.game.DecisionGame.widget"),
        ],
    ),
    (
        "charts",
        {"en": "Charts", "ko": "차트"},
        {
            "en": "matplotlib charts in moniac's style. Each returns the axes (or figure) it "
            "drew on.",
            "ko": "moniac 스타일의 matplotlib 차트다. 각 함수는 그린 축(또는 그림)을 돌려준다.",
        },
        [
            ("mn.plot", "moniac.viz.plot.plot"),
            ("mn.plot_phase", "moniac.viz.plot.plot_phase"),
            ("mn.plot_compare", "moniac.viz.plot.plot_compare"),
            ("mn.plot_ensemble", "moniac.viz.plot.plot_ensemble"),
            ("mn.plot_fit", "moniac.viz.plot.plot_fit"),
            ("mn.use_korean_font", "moniac.viz.style.use_korean_font"),
        ],
    ),
    (
        "data",
        {"en": "Data", "ko": "데이터"},
        {
            "en": "Series from statistical services, as pandas objects. They need a network "
            "connection; ECOS and KOSIS also need a free API key.",
            "ko": "통계 서비스의 시계열을 pandas 객체로 받는다. 인터넷 연결이 필요하고, "
            "ECOS와 KOSIS는 무료 API 키도 필요하다.",
        },
        [
            ("mn.data.fred", "moniac.data.fred"),
            ("mn.data.worldbank", "moniac.data.worldbank"),
            ("mn.data.ecos", "moniac.data.ecos"),
            ("mn.data.kosis", "moniac.data.kosis"),
            ("mn.data.to_decimal_year", "moniac.data.to_decimal_year"),
        ],
    ),
    (
        "library",
        {"en": "Model library", "ko": "모형 라이브러리"},
        {
            "en": "The models that ship with moniac; see the [model library](library.md) "
            "for what each one shows.",
            "ko": "moniac에 들어 있는 모형이다. 모형마다 무엇을 보여 주는지는 "
            "[모형 라이브러리](library.md)에 있다.",
        },
        [
            ("mn.library.names", "moniac.library.names"),
            ("mn.library.catalog", "moniac.library.catalog"),
            ("mn.library.load", "moniac.library.load"),
            ("mn.library.read", "moniac.library.read"),
            ("mn.library.path", "moniac.library.path"),
        ],
    ),
    (
        "patterns",
        {"en": "Structure catalog", "ko": "구조 카탈로그"},
        {
            "en": "`pt` stands for `from moniac import patterns as pt`. Each function adds a "
            "structure to a model as a module (`mn.Module`) and returns it; the "
            "[structure catalog](patterns/index.md) has a page for each, with its diagrams, "
            "its behaviour and a thought experiment.",
            "ko": "`pt`는 `from moniac import patterns as pt`를 뜻한다. 함수마다 구조 하나를 "
            "모듈(`mn.Module`)로 모형에 더하고 그 모듈을 돌려준다. 구조마다 구조도와 행태, "
            "사고실험을 실은 페이지가 [구조 카탈로그](patterns/index.md)에 있다.",
        },
        [
            ("pt.catalog", "moniac.patterns.catalog"),
            ("pt.names", "moniac.patterns.names"),
            ("pt.exponential_growth", "moniac.patterns.exponential_growth"),
            ("pt.exponential_decay", "moniac.patterns.exponential_decay"),
            ("pt.goal_seeking", "moniac.patterns.goal_seeking"),
            ("pt.logistic_growth", "moniac.patterns.logistic_growth"),
            ("pt.overshoot_and_collapse", "moniac.patterns.overshoot_and_collapse"),
            ("pt.material_delay", "moniac.patterns.material_delay"),
            ("pt.information_delay", "moniac.patterns.information_delay"),
            ("pt.adaptive_expectations", "moniac.patterns.adaptive_expectations"),
            ("pt.trend_extrapolation", "moniac.patterns.trend_extrapolation"),
            ("pt.aging_chain", "moniac.patterns.aging_chain"),
            ("pt.coflow", "moniac.patterns.coflow"),
            ("pt.stock_management", "moniac.patterns.stock_management"),
            ("pt.capacity_expansion", "moniac.patterns.capacity_expansion"),
            ("pt.bass_diffusion", "moniac.patterns.bass_diffusion"),
            ("pt.sir", "moniac.patterns.sir"),
            ("pt.learning_curve", "moniac.patterns.learning_curve"),
            ("pt.market_share", "moniac.patterns.market_share"),
            ("pt.capital_accumulation", "moniac.patterns.capital_accumulation"),
            ("pt.debt_dynamics", "moniac.patterns.debt_dynamics"),
            ("pt.Pattern", "moniac.patterns.Pattern"),
            ("Pattern.param", "moniac.patterns.Pattern.param"),
            ("Pattern.port", "moniac.patterns.Pattern.port"),
            ("Pattern.named", "moniac.patterns.Pattern.named"),
        ],
    ),
    (
        "llm",
        {"en": "Drafting models with Claude", "ko": "Claude로 모형 초안 만들기"},
        {
            "en": 'Needs the `llm` extra (`pip install "moniac[llm]"`) and credentials: sign '
            "in with `ant auth login` or set `ANTHROPIC_API_KEY`.",
            "ko": '`llm` 추가 기능(`pip install "moniac[llm]"`)과 인증이 필요하다. '
            "`ant auth login`으로 로그인하거나 `ANTHROPIC_API_KEY`를 설정한다.",
        },
        [
            ("mn.llm.generate", "moniac.llm.generate"),
            ("GenerationResult", "moniac.llm.GenerationResult"),
            ("mn.llm.validate", "moniac.llm.validate"),
            ("mn.llm.system_prompt", "moniac.llm.system_prompt"),
            ("mn.llm.retrieve", "moniac.llm.retrieve"),
            ("mn.llm.extract", "moniac.llm.extract"),
            ("mn.llm.LLMAgent", "moniac.llm.LLMAgent"),
        ],
    ),
    (
        "settings",
        {"en": "Language, glossary and Jupyter", "ko": "언어, 용어집, 주피터"},
        {"en": "", "ko": ""},
        [
            ("mn.set_lang", "moniac.set_lang"),
            ("mn.get_lang", "moniac.get_lang"),
            ("mn.glossary", "moniac.terms.glossary"),
            ("%load_ext moniac", "moniac.jupyter"),
        ],
    ),
]

ERRORS = {
    "title": {"en": "Errors", "ko": "오류"},
    "intro": {
        "en": "The errors moniac defines all derive from `MoniacError`, so "
        "`except mn.MoniacError` catches them; some also derive from the built-in exception "
        "that fits them. A missing model file raises Python's own `FileNotFoundError`.",
        "ko": "moniac이 정의한 오류는 모두 `MoniacError`를 상속하므로 `except mn.MoniacError`로 "
        "한꺼번에 잡을 수 있다. 몇몇은 성격이 맞는 파이썬 기본 예외도 함께 상속한다. 모형 "
        "파일이 없을 때는 파이썬의 `FileNotFoundError`가 난다.",
    },
    "classes": [
        ("mn.MoniacError", "moniac.errors.MoniacError"),
        ("mn.ParseError", "moniac.errors.ParseError"),
        ("mn.EquationError", "moniac.errors.EquationError"),
        ("mn.ModelError", "moniac.errors.ModelError"),
        ("mn.UndefinedNameError", "moniac.errors.UndefinedNameError"),
        ("mn.DimensionError", "moniac.errors.DimensionError"),
        ("mn.AlgebraicLoopError", "moniac.errors.AlgebraicLoopError"),
        ("mn.SimulationError", "moniac.errors.SimulationError"),
        ("mn.data.DataSourceError", "moniac.data.sources.DataSourceError"),
        ("mn.llm.LLMError", "moniac.llm.LLMError"),
        ("moniac.viz.studio.StudioError", "moniac.viz.studio.StudioError"),
        ("mn.SimulationWarning", "moniac.errors.SimulationWarning"),
    ],
    "head": {"en": ("Class", "Derives from", "Meaning"), "ko": ("클래스", "상속", "뜻")},
}

# Classes users receive but do not build: shown without a constructor signature.
RESULT_CLASSES = {
    "EquilibriumResult",
    "CalibrationResult",
    "OptimizeResult",
    "BackcastResult",
    "ExperimentResult",
    "GenerationResult",
    "Variable",
    "Expr",
    "Condition",
    "Lookup",
}

# Values (not functions) in the API, with the description the page shows for them.
VALUES = {
    "moniac.time": "The simulation time (Vensim ``Time``), for use in equations: "
    "``mn.where(mn.time > 10, a, b)``.",
    "moniac.time_step": "The time step of the run (Vensim ``TIME STEP``), for use in equations.",
}

ROLE = re.compile(r":(?:class|func|meth|attr|mod):`(~?)([^`]+)`")
LITERAL = re.compile(r"``(.+?)``")

# The command-line page: titles, introduction and the Korean help texts. A new option
# needs its Korean help here; the script stops and names it otherwise.
CLI = {
    "title": {"en": "The command line", "ko": "명령줄"},
    "intro": {
        "en": "The `moniac` command opens, lists and runs models without writing Python. It "
        "comes with the package, and `uvx moniac ...` runs it without installing anything. "
        "Every command also takes `--help`; the [Python guide](python.md#the-command-line) "
        "has examples.",
        "ko": "`moniac` 명령으로 파이썬 코드 없이 모형을 열고, 목록을 보고, 실행한다. 패키지와 "
        "함께 설치되며, 설치하지 않고 `uvx moniac ...`으로 바로 실행할 수도 있다. 모든 명령에 "
        '`--help`를 붙일 수 있고, 예제는 [파이썬 가이드](python.md)의 "명령줄" 절에 있다.',
    },
    "head": {"en": ("Argument", "Description"), "ko": ("인자", "설명")},
    "ko": {
        "Open, list and run moniac system dynamics models.": "moniac의 시스템 다이내믹스 "
        "모형을 열고, 목록을 보고, 실행한다.",
        "show program's version number and exit": "버전을 보여 주고 끝낸다.",
        "open a model in the browser, with sliders and a time player": "모형을 브라우저에서 "
        "연다. 슬라이더와 시간 재생 막대가 함께 나온다.",
        "model file (.md, .markdown, .sd, .mdl, .json, .xmile, .stmx, .itmx) or the name of a "
        "library model": "모형 파일(.md, .markdown, .sd, .mdl, .json, .xmile, .stmx, .itmx)이나 "
        "라이브러리 모형의 이름",
        "port on 127.0.0.1 (default: 8765 or the next free one)": "127.0.0.1에서 쓸 포트. "
        "기본값은 8765이고, 이미 쓰고 있으면 다음 빈 포트를 쓴다.",
        "do not open a browser window": "브라우저 창을 열지 않는다.",
        "language of the page (default: $MONIAC_LANG or en)": "페이지의 언어. 기본값은 "
        "`$MONIAC_LANG`이고, 이 값이 없으면 en이다.",
        "list the models in the built-in library": "내장 라이브러리의 모형 목록을 보여 준다.",
        "language of the list (default: $MONIAC_LANG or en)": "목록의 언어. 기본값은 "
        "`$MONIAC_LANG`이고, 이 값이 없으면 en이다.",
        "run a model and print the result as CSV": "모형을 실행하고 결과를 CSV로 출력한다.",
    },
}


def resolve(path: str):
    """Import ``a.b.C.d``: the longest importable module, then attributes."""
    parts = path.split(".")
    for i in range(len(parts), 0, -1):
        try:
            obj = importlib.import_module(".".join(parts[:i]))
        except ImportError:
            continue
        for name in parts[i:]:
            obj = inspect.getattr_static(obj, name) if inspect.isclass(obj) else getattr(obj, name)
        return obj
    raise ImportError(path)


def inline(text: str) -> str:
    text = ROLE.sub(lambda m: f"`{m[2].rsplit('.', 1)[-1] if m[1] else m[2]}`", text)
    return LITERAL.sub(r"`\1`", text)


def summary(path: str) -> str:
    """The first paragraph of an entry's docstring, on one line, for a table cell."""
    if path in VALUES:
        doc = VALUES[path]
    else:
        obj = resolve(path)
        if isinstance(obj, property):
            obj = obj.fget
        elif isinstance(obj, (classmethod, staticmethod)):
            obj = obj.__func__
        doc = inspect.getdoc(obj)
    if not doc:
        raise SystemExit(f"{path} has no docstring")
    first = " ".join(doc.split("\n\n")[0].split())
    if first.endswith("::"):  # a reStructuredText literal block follows
        first = first[:-1]
    return inline(first).replace("|", "\\|")


def page_of(shown: str, section: str) -> str:
    """The entry page of an item: Model and its methods on one page, the rest by section."""
    return MODEL_PAGE[0] if shown == "mn.Model" or shown.startswith("Model.") else section


def pages() -> list[tuple[str, dict, dict, list]]:
    """(slug, titles, introductions, groups); a group is (section anchor, titles, entries)."""
    model_groups = []
    out = []
    for anchor, title, intro, items in SECTIONS:
        on_model = [(s, p) for s, p in items if page_of(s, anchor) == MODEL_PAGE[0]]
        rest = [(s, p) for s, p in items if page_of(s, anchor) != MODEL_PAGE[0]]
        if on_model:
            model_groups.append((anchor, title, on_model))
        if rest:
            out.append((anchor, title, intro, [(anchor, title, rest)]))
    errors = (
        "errors",
        ERRORS["title"],
        ERRORS["intro"],
        [("errors", ERRORS["title"], ERRORS["classes"])],
    )
    return [(*MODEL_PAGE, model_groups), *out, errors]


def directive(shown: str, path: str, level: int) -> list[str]:
    if path in VALUES:  # a value, not something mkdocstrings documents
        kind = type(resolve(path)).__name__
        return [
            f"{'#' * level} `{shown}` {{ #{path} }}",
            "",
            "```python",
            f"{shown}  # {kind}",
            "```",
            "",
            VALUES[path].replace("``", "`"),
            "",
        ]
    options = {"heading": shown, "toc_label": shown, "heading_level": level}
    if shown.rsplit(".", 1)[-1] in RESULT_CLASSES:
        options["merge_init_into_class"] = False
    lines = [f"::: {path}", "    options:"]
    lines += [
        f"      {key}: {json.dumps(value, ensure_ascii=False)}" for key, value in options.items()
    ]
    return [*lines, ""]


LOCAL_LINK = re.compile(r"\]\((?![a-z]+://|#|\.\./)([^)]+\.md(?:#[^)]*)?)\)")


def one_level_up(text: str) -> str:
    """Links between pages of the docs root, as seen from a page in reference/."""
    return LOCAL_LINK.sub(r"](../\1)", text)


def entry_page(lang: str, title: dict, intro: dict, groups: list) -> str:
    out = [f"# {title[lang]}", ""]
    if intro[lang]:
        out += [one_level_up(intro[lang]), ""]
    if lang == "ko":
        out += [KO_NOTE, ""]
    nested = len(groups) > 1
    for anchor, group_title, items in groups:
        if nested:
            out += [f"## {group_title[lang]} {{ #{anchor} }}", ""]
        for shown, path in items:
            out += directive(shown, path, 3 if nested else 2)
    return "\n".join(out).rstrip() + "\n"


def link(shown: str, path: str, slug: str) -> str:
    if path in VALUES:  # a plain heading: a relative link
        return f"[`{shown}`](reference/{slug}.md#{path})"
    return f"[`{shown}`][{path}]"


def index_page(lang: str) -> str:
    entry_pages = pages()
    names = ", ".join(f"[{title[lang]}](reference/{slug}.md)" for slug, title, *_ in entry_pages)
    more = {
        "en": f"The entry pages: {names}.",
        "ko": f"본문 항목 페이지: {names}.",
    }
    out = [HEADER[lang], more[lang], ""]
    head = {"en": ("Name", "Description"), "ko": ("이름", "설명")}[lang]
    for anchor, title, intro, items in SECTIONS:
        out += [f"## {title[lang]} {{ #{anchor} }}", ""]
        if intro[lang]:
            out += [intro[lang], ""]
        out += [f"| {head[0]} | {head[1]} |", "|---|---|"]
        for shown, path in items:
            out.append(f"| {link(shown, path, page_of(shown, anchor))} | {summary(path)} |")
        out.append("")
    out += [f"## {ERRORS['title'][lang]} {{ #errors }}", "", ERRORS["intro"][lang], ""]
    out += error_table(lang)
    text = "\n".join(out).rstrip() + "\n"
    return re.sub(r"\n{3,}", "\n\n", text)


def error_table(lang: str) -> list[str]:
    head = ERRORS["head"][lang]
    rows = [f"| {head[0]} | {head[1]} | {head[2]} |", "|---|---|---|"]
    for shown, path in ERRORS["classes"]:
        cls = resolve(path)
        bases = ", ".join(f"`{b.__name__}`" for b in cls.__bases__)
        rows.append(f"| [`{shown}`][{path}] | {bases} | {summary(path)} |")
    return rows


def _usage(name: str, parser: argparse.ArgumentParser) -> str:
    """The usage line as argparse writes it: options first, then positional arguments."""
    options, positionals = [], []
    for action in parser._actions:
        if isinstance(action, argparse._HelpAction):
            continue
        if isinstance(action, argparse._SubParsersAction):
            positionals.append("{" + ",".join(action.choices) + "} ...")
        elif action.option_strings:
            options.append(f"[{_option(action)}]")
        else:
            positionals.append(action.dest)
    return " ".join([name, *options, *positionals])


def _option(action: argparse.Action) -> str:
    flag = max(action.option_strings, key=len)
    if action.nargs == 0:
        return flag
    if action.choices:
        return f"{flag} {{{','.join(action.choices)}}}"
    return f"{flag} {action.metavar or action.dest.upper()}"


def _help(text: str | None, lang: str) -> str:
    if not text:
        raise SystemExit("every option of the moniac command needs a help text")
    if lang == "en":
        return text[0].upper() + text[1:] + ("" if text.endswith(".") else ".")
    if text not in CLI["ko"]:
        raise SystemExit(f"add a Korean help text for {text!r} to CLI in gen_api_docs.py")
    return CLI["ko"][text].rstrip(".") + "."


def cli_page(lang: str) -> str:
    from moniac.cli import build_parser

    parser = build_parser()
    head = CLI["head"][lang]
    out = [f"# {CLI['title'][lang]}", "", CLI["intro"][lang], ""]
    out += ["```text", _usage("moniac", parser), "```"]
    out += ["", _help(parser.description, lang), ""]
    version = next(a for a in parser._actions if isinstance(a, argparse._VersionAction))
    out += [
        f"| {head[0]} | {head[1]} |",
        "|---|---|",
        f"| `--version` | {_help(version.help, lang)} |",
    ]
    sub = next(a for a in parser._actions if isinstance(a, argparse._SubParsersAction))
    helps = {choice.dest: choice.help for choice in sub._choices_actions}
    for name, command in sub.choices.items():
        out += ["", f"## `moniac {name}` {{ #{name} }}", "", _help(helps[name], lang), ""]
        out += ["```text", _usage(f"moniac {name}", command), "```", ""]
        out += [f"| {head[0]} | {head[1]} |", "|---|---|"]
        for action in command._actions:
            if isinstance(action, argparse._HelpAction):
                continue
            shown = _option(action) if action.option_strings else action.dest
            out.append(f"| `{shown}` | {_help(action.help, lang)} |")
    return "\n".join(out).rstrip() + "\n"


def documents() -> dict[Path, str]:
    """Every generated page, by path."""
    out = {}
    for lang in LANGS:
        base = ROOT / "docs" / lang
        out[base / "reference.md"] = index_page(lang)
        for slug, title, intro, groups in pages():
            out[base / "reference" / f"{slug}.md"] = entry_page(lang, title, intro, groups)
        out[base / "cli.md"] = cli_page(lang)
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="fail if a page is out of date")
    args = parser.parse_args()
    wanted = documents()
    stale = []
    for lang in LANGS:  # entry pages that no longer belong to a part of the API
        for path in sorted((ROOT / "docs" / lang / "reference").glob("*.md")):
            if path not in wanted:
                stale.append(str(path.relative_to(ROOT)))
                if not args.check:
                    path.unlink()
                    print(f"removed {path.relative_to(ROOT)}")
    for target, text in wanted.items():
        current = target.read_text(encoding="utf-8") if target.exists() else ""
        if text != current:
            if args.check:
                stale.append(str(target.relative_to(ROOT)))
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(text, encoding="utf-8")
                print(f"wrote {target.relative_to(ROOT)}")
    if stale and args.check:
        print("out of date: " + ", ".join(stale) + " (run python scripts/gen_api_docs.py)")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
