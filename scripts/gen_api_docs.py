"""Write docs/en/reference.md and docs/ko/reference.md from the docstrings.

    python scripts/gen_api_docs.py          # rewrite both pages
    python scripts/gen_api_docs.py --check  # exit 1 if a page is out of date

The pages list moniac's public API in the order of SECTIONS: the signature of every
entry and its docstring, converted from reStructuredText to Markdown. The docstrings
stay in English on both pages; the headings and the introductions are translated.
A test runs ``--check``, so a changed signature or docstring fails until the pages are
written again.
"""

from __future__ import annotations

import argparse
import importlib
import inspect
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

WIDTH = 88

HEADER = {
    "en": """# API reference

Every function, class and method of moniac's public Python API, with its signature and
the description from its docstring. The page is generated from the code by
`scripts/gen_api_docs.py`, so it matches the version it was built from. For a
walk-through, start with the [Python guide](python.md); model files have their own
[SD-Markdown reference](language.md).

`mn` stands for `import moniac as mn`. Methods are listed by class: `Model.run` is called
as `m.run(...)` on a model `m`, and `df.sd` is the accessor on the result table that
`m.run()` returns.
""",
    "ko": """# API 레퍼런스

moniac의 공개 파이썬 API를 함수·클래스·메서드별로 모두 싣고, 항목마다 시그니처와
docstring 설명을 붙였다. 이 페이지는 `scripts/gen_api_docs.py`가 코드에서 만들기 때문에
빌드한 버전과 내용이 같다. 설명은 코드의 docstring을 옮긴 것이라 영어로 두었다.
처음이라면 [파이썬 가이드](python.md)부터 읽고, 모형 파일 형식은
[SD-Markdown 레퍼런스](language.md)에서 찾으면 된다.

`mn`은 `import moniac as mn`을 뜻한다. 메서드는 클래스별로 적었다. `Model.run`은 모형
`m`에서 `m.run(...)`으로 부르고, `df.sd`는 `m.run()`이 돌려준 결과 표에 붙는 접근자다.
""",
}

# (anchor, titles, introductions, entries). An entry is (shown name, import path).
SECTIONS = [
    (
        "model",
        {"en": "Building and inspecting a model", "ko": "모형 만들기와 살펴보기"},
        {
            "en": "`stock`, `flow`, `aux`, `const`, `lookup` and `data` add a variable to the "
            "model and return it; `set` and `copy` return a model. A model gives its variables "
            'by name, `m["k"]`, `m["k", "y"]` or `m.k`, and iterating over it gives every '
            "variable.",
            "ko": "`stock`, `flow`, `aux`, `const`, `lookup`, `data`는 모형에 변수를 더하고 그 "
            "변수를 돌려주며, `set`과 `copy`는 모형을 돌려준다. 모형에서 변수를 꺼낼 때는 "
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
            ("Model.add", "moniac.Model.add"),
            ("Model.remove", "moniac.Model.remove"),
            ("Model.set", "moniac.Model.set"),
            ("Model.copy", "moniac.Model.copy"),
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
            "name, so it works as a column name, a dictionary key or a chart label.",
            "ko": "변수에 연산자를 쓰면 `Expr`가, 비교 연산자를 쓰면 `Condition`이 만들어지고, "
            "moniac은 `str(expr)`을 식으로 저장한다. 변수는 자기 이름과 같은 `str`이기도 해서 "
            "열 이름, 딕셔너리 키, 차트 이름표로 쓸 수 있다.",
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
            ("mn.Expr", "moniac.Expr"),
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
            ("mn.pink_noise", "moniac.pink_noise"),
            ("mn.smooth", "moniac.smooth"),
            ("mn.delay", "moniac.delay"),
            ("mn.delay_fixed", "moniac.delay_fixed"),
            ("mn.trend", "moniac.trend"),
            ("mn.forecast", "moniac.forecast"),
            ("mn.initial", "moniac.initial"),
            ("mn.npv", "moniac.npv"),
            ("mn.sample_if_true", "moniac.sample_if_true"),
        ],
    ),
    (
        "files",
        {"en": "Loading and saving", "ko": "불러오기와 저장"},
        {
            "en": "Models come from the library, from files or from text, and are saved as "
            "Markdown documents.",
            "ko": "모형은 라이브러리나 파일, 텍스트에서 읽고 마크다운 문서로 저장한다.",
        },
        [
            ("mn.load", "moniac.load"),
            ("mn.parse", "moniac.parse"),
            ("mn.parse_file", "moniac.parse_file"),
            ("mn.read_vensim", "moniac.io.vensim.read_vensim"),
            ("Model.save", "moniac.Model.save"),
            ("Model.to_markdown", "moniac.Model.to_markdown"),
            ("Model.to_text", "moniac.Model.to_text"),
            ("Model.from_text", "moniac.Model.from_text"),
            ("Model.from_file", "moniac.Model.from_file"),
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
            "`Ensemble`.",
            "ko": "한 번의 실행 결과는 `df.sd` 도구가 붙은 DataFrame이고, 여러 번의 실행 결과는 "
            "`Ensemble`이다.",
        },
        [
            ("df.sd.plot", "moniac.core.results.SDAccessor.plot"),
            ("df.sd.phase", "moniac.core.results.SDAccessor.phase"),
            ("df.sd.at", "moniac.core.results.SDAccessor.at"),
            ("df.sd.units", "moniac.core.results.SDAccessor.units"),
            ("df.sd.fit", "moniac.core.results.SDAccessor.fit"),
            ("df.sd.time_label", "moniac.core.results.SDAccessor.time_label"),
            ("df.sd.to_long", "moniac.core.results.SDAccessor.to_long"),
            ("df.sd.to_polars", "moniac.core.results.SDAccessor.to_polars"),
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
            ("Ensemble.to_long", "moniac.Ensemble.to_long"),
            ("Ensemble.to_polars", "moniac.Ensemble.to_polars"),
            ("Ensemble.plot", "moniac.Ensemble.plot"),
        ],
    ),
    (
        "structure",
        {"en": "Structure and diagrams", "ko": "구조와 그림"},
        {
            "en": "Feedback loops, causal links, stock-and-flow diagrams, the studio and "
            "causal loop diagrams.",
            "ko": "피드백 루프, 인과 연결, 저량·유량 그림, 스튜디오, 인과 지도를 다룬다.",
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
            ("CLD.diagram", "moniac.dsl.cld.CLD.diagram"),
        ],
    ),
    (
        "analysis",
        {"en": "Analysis", "ko": "분석"},
        {
            "en": "Steady states, sensitivity, calibration, policy search and validation. The "
            "`Model` methods are shortcuts for the functions with the model as first argument.",
            "ko": "정상상태, 민감도, 보정, 정책 탐색, 검증을 다룬다. `Model`의 메서드는 모형을 "
            "첫 인자로 받는 함수의 줄임이다.",
        },
        [
            ("Model.equilibrium", "moniac.Model.equilibrium"),
            ("mn.equilibrium", "moniac.analysis.equilibrium.equilibrium"),
            ("EquilibriumResult", "moniac.analysis.equilibrium.EquilibriumResult"),
            ("Model.sweep", "moniac.Model.sweep"),
            ("mn.sweep", "moniac.analysis.sensitivity.sweep"),
            ("Model.monte_carlo", "moniac.Model.monte_carlo"),
            ("mn.monte_carlo", "moniac.analysis.sensitivity.monte_carlo"),
            ("mn.sample", "moniac.analysis.sensitivity.sample"),
            ("mn.calibrate", "moniac.analysis.calibration.calibrate"),
            ("CalibrationResult", "moniac.analysis.calibration.CalibrationResult"),
            ("CalibrationResult.plot", "moniac.analysis.calibration.CalibrationResult.plot"),
            ("mn.optimize", "moniac.analysis.optimize.optimize"),
            ("OptimizeResult", "moniac.analysis.optimize.OptimizeResult"),
            ("mn.backcast", "moniac.analysis.optimize.backcast"),
            ("BackcastResult", "moniac.analysis.optimize.BackcastResult"),
            ("BackcastResult.plot", "moniac.analysis.optimize.BackcastResult.plot"),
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
        {"en": "Language and Jupyter", "ko": "언어와 주피터"},
        {"en": "", "ko": ""},
        [
            ("mn.set_lang", "moniac.set_lang"),
            ("mn.get_lang", "moniac.get_lang"),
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

SECTION_NAMES = ("Parameters", "Returns", "Attributes", "Raises", "Notes", "Examples")
LISTED = ("Parameters", "Attributes")
ROLE = re.compile(r":(?:class|func|meth|attr|mod):`(~?)([^`]+)`")
LITERAL = re.compile(r"``(.+?)``")
MODULE_PATH = re.compile(r"\bmoniac(?:\.\w+)*\.(\w+)")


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


def annotation(value) -> str:
    text = value if isinstance(value, str) else inspect.formatannotation(value)
    return MODULE_PATH.sub(r"\1", text)


def signature(shown: str, obj) -> str:
    sig = inspect.signature(obj)
    params = list(sig.parameters.values())
    if params and params[0].name in ("self", "cls"):
        params = params[1:]
    parts: list[str] = []
    star = False
    positional_only = False
    for p in params:
        if p.kind is p.POSITIONAL_ONLY:
            positional_only = True
        elif positional_only:
            parts.append("/")
            positional_only = False
        if p.kind is p.KEYWORD_ONLY and not star:
            parts.append("*")
            star = True
        if p.kind is p.VAR_POSITIONAL:
            star = True
            text = "*" + p.name
        elif p.kind is p.VAR_KEYWORD:
            text = "**" + p.name
        else:
            text = p.name
        annotated = p.annotation is not p.empty
        if annotated:
            text += ": " + annotation(p.annotation)
        if p.default is not p.empty:
            text += (" = " if annotated else "=") + repr(p.default)
        parts.append(text)
    if positional_only:
        parts.append("/")
    returns = ""
    if sig.return_annotation is not sig.empty:
        returns = " -> " + annotation(sig.return_annotation)
    one_line = f"{shown}({', '.join(parts)}){returns}"
    if len(one_line) <= WIDTH:
        return one_line
    body = "".join(f"    {p},\n" for p in parts)
    return f"{shown}(\n{body}){returns}"


def entries(lines: list[str], i: int) -> tuple[list[str], int]:
    """The ``name:`` / indented description list of a Parameters or Attributes section."""
    out: list[str] = []
    while i < len(lines) and lines[i].strip():
        names = lines[i].strip().rstrip(":")
        i += 1
        description = []
        while i < len(lines) and lines[i].startswith(" ") and lines[i].strip():
            description.append(lines[i].strip())
            i += 1
        shown = ", ".join(f"`{n.strip()}`" for n in names.split(","))
        out.append(f"- {shown}: {inline(' '.join(description))}")
    return out, i


def markdown(doc: str) -> list[str]:
    """A docstring in reStructuredText (numpy style) as Markdown lines."""
    lines = doc.splitlines()
    out: list[str] = []
    i = 0
    while i < len(lines):
        line = lines[i]
        underline = lines[i + 1].strip() if i + 1 < len(lines) else ""
        if line.strip() in SECTION_NAMES and underline and set(underline) == {"-"}:
            out += [f"**{line.strip()}**", ""]
            i += 2
            if line.strip() in LISTED:
                items, i = entries(lines, i)
                out += items
            continue
        if line.startswith("    ") and (i == 0 or not lines[i - 1].strip()):
            block = []
            while i < len(lines) and (lines[i].startswith("    ") or not lines[i].strip()):
                block.append(lines[i][4:])
                i += 1
            while block and not block[-1].strip():
                block.pop()
            out += ["```python", *block, "```", ""]
            continue
        if line.rstrip().endswith("::"):
            line = line.rstrip()[:-1]
            if line.strip() == ":":
                i += 1
                continue
        out.append(inline(line))
        i += 1
    return out


def entry(shown: str, path: str) -> list[str]:
    obj = resolve(path)
    out = [f"### `{shown}`", ""]
    if path in VALUES:
        out += ["```python", f"{shown}  # {type(obj).__name__}", "```", ""]
        return out + markdown(VALUES[path]) + [""]
    if inspect.ismodule(obj):
        doc = inspect.getdoc(obj)
    elif isinstance(obj, property):
        returns = inspect.signature(obj.fget).return_annotation
        kind = (
            f"property -> {annotation(returns)}"
            if returns is not inspect.Signature.empty
            else "property"
        )
        out += ["```python", f"{shown}  # {kind}", "```", ""]
        doc = inspect.getdoc(obj.fget)
    elif isinstance(obj, (classmethod, staticmethod)):
        out += ["```python", signature(shown, obj.__func__), "```", ""]
        doc = inspect.getdoc(obj.__func__)
    elif inspect.isclass(obj) and shown.rsplit(".", 1)[-1] in RESULT_CLASSES:
        doc = inspect.getdoc(obj)
    else:
        out += ["```python", signature(shown, obj), "```", ""]
        doc = inspect.getdoc(obj)
    if not doc:
        raise SystemExit(f"{path} has no docstring")
    return out + markdown(doc) + [""]


def error_table(lang: str) -> list[str]:
    head = ERRORS["head"][lang]
    rows = [f"| {head[0]} | {head[1]} | {head[2]} |", "|---|---|---|"]
    for shown, path in ERRORS["classes"]:
        cls = resolve(path)
        bases = ", ".join(f"`{b.__name__}`" for b in cls.__bases__)
        first = inline((inspect.getdoc(cls) or "").split("\n\n")[0].replace("\n", " "))
        rows.append(f"| `{shown}` | {bases} | {first} |")
    return rows


def page(lang: str) -> str:
    out = [HEADER[lang]]
    for anchor, title, intro, items in SECTIONS:
        out += [f"## {title[lang]} {{ #{anchor} }}", ""]
        if intro[lang]:
            out += [intro[lang], ""]
        for shown, path in items:
            out += entry(shown, path)
    out += [f"## {ERRORS['title'][lang]} {{ #errors }}", "", ERRORS["intro"][lang], ""]
    out += error_table(lang)
    text = "\n".join(out).rstrip() + "\n"
    return re.sub(r"\n{3,}", "\n\n", text)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="fail if a page is out of date")
    args = parser.parse_args()
    stale = []
    for lang in ("en", "ko"):
        target = ROOT / "docs" / lang / "reference.md"
        text = page(lang)
        current = target.read_text(encoding="utf-8") if target.exists() else ""
        if text != current:
            if args.check:
                stale.append(str(target.relative_to(ROOT)))
            else:
                target.write_text(text, encoding="utf-8")
                print(f"wrote {target.relative_to(ROOT)}")
    if stale:
        print("out of date: " + ", ".join(stale) + " (run python scripts/gen_api_docs.py)")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
