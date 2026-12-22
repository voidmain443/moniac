"""Write the structure catalog: docs/{en,ko}/patterns/ and its figures.

One page for each structure of ``moniac.patterns`` and an index, in English and Korean
with the same file names. Every page is made from the structure itself: the example of
``scripts/catalog_pages.py`` runs here, the diagrams are ``m.diagram()`` of that model,
the table of equations is read from its elements, and the numbers in the text are
computed from its runs.

    python scripts/make_catalog.py          # pages, and figures in docs/{en,ko}/assets/patterns/
    python scripts/make_catalog.py --check  # run the examples; exit 1 if a page or a diagram is out of date

--check compares the pages and the diagrams (SVG). It does not compare the charts (PNG):
their bytes depend on the version of matplotlib. The charts have no time stamp and no
random numbers, and the Korean ones use the font in lite/fonts/, so two runs on one
computer write the same files. It writes nothing into the folder that it checks.

--docs FOLDER writes or checks another folder in place of docs/, with the same layout
(FOLDER/en/patterns/, FOLDER/en/assets/patterns/ and the two of ko); the tests check a
copy this way.
"""

from __future__ import annotations

import argparse
import ast
import inspect
import os
import re
import sys
import tempfile
import time
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from catalog_pages import BREAKS, COMMENTS, ENTRIES, LABELS, TOPICS, WORDS_KO  # noqa: E402
from make_gallery import figure_of, run_code  # noqa: E402

import moniac as mn  # noqa: E402
from moniac import patterns as pt  # noqa: E402

DPI = 100
FONT = ROOT / "lite" / "fonts" / "NanumGothic-Regular.ttf"
SETUP = "import moniac as mn\nfrom moniac import patterns as pt"

WORDS = {
    "en": {
        "function": "Function",
        "group": "Group",
        "add": "Add it to a model",
        "signature": "The function and its defaults:",
        "behaviour": "Typical behaviour",
        "structure": "Structure",
        "cld": "Causal loop diagram",
        "sfd": "Stock-and-flow diagram",
        "cld_note": "The causal links that start or end at a variable of `{path}`, and the "
        "feedback loops that these links close. Constants are left out.",
        "cld_outside": "The diagram also shows the variables of the model that these links "
        "join to `{path}`: {names}.",
        "sfd_note": '`m.diagram(expand="{path}")` opens the module; without `expand` a '
        "module is one box with its ports.",
        "ports": "Ports",
        "port": "Port",
        "direction": "Direction",
        "input": "input",
        "output": "output",
        "unit": "Unit",
        "ports_note": "A port is a member of the module: `{path}.{port}` in results and "
        "equations, and `s.{port}` on the module that the function returns. The units are "
        "those of the example.",
        "no_inputs": "The structure has no input port: it is driven by its parameters.",
        "equations": "Equations",
        "equations_note": "The members of `{path}` as the example defines them, with names "
        "written as inside the module. A parameter given as a number is a constant, to "
        'change in `m.run({{"{path}.{const}": ...}})`.',
        "member": "Member",
        "kind": "Kind",
        "equation": "Equation",
        "label": "Label",
        "kinds": {
            "stock": "stock",
            "flow": "flow",
            "aux": "auxiliary",
            "const": "constant",
            "input": "input",
        },
        "initial": "initial",
        "experiment": "Thought experiment",
        "references": "References",
        "api": "API reference: [`pt.{id}`](../reference/patterns.md#moniac.patterns.{id}). "
        "Back to the [structure catalog](index.md).",
        "alt_run": "Behaviour of {title}",
        "alt_experiment": "Thought experiment with {title}",
    },
    "ko": {
        "function": "함수",
        "group": "묶음",
        "add": "모형에 더하기",
        "signature": "함수와 기본값은 아래와 같다.",
        "behaviour": "전형적인 행태",
        "structure": "구조",
        "cld": "인과지도",
        "sfd": "저량-유량도",
        "cld_note": "`{path}`의 변수에서 시작하거나 끝나는 인과 연결과, 이 연결이 이루는 피드백 "
        "루프를 그렸다. 상수는 그리지 않는다.",
        "cld_outside": "이 연결로 이어진 `{path}` 밖의 변수({names})도 함께 그렸다.",
        "sfd_note": '`m.diagram(expand="{path}")`로 모듈 안을 펼친 그림이다. `expand`를 주지 '
        "않으면 모듈은 포트가 달린 상자 하나로 그려진다.",
        "ports": "포트",
        "port": "포트",
        "direction": "방향",
        "input": "입력",
        "output": "출력",
        "unit": "단위",
        "ports_note": "포트는 모듈의 변수다. 결과와 식에서는 `{path}.{port}`로, 함수가 돌려준 "
        "모듈에서는 `s.{port}`로 쓴다. 단위는 예제의 단위다.",
        "no_inputs": "이 구조에는 입력 포트가 없고, 매개변수가 행태를 정한다.",
        "equations": "식",
        "equations_note": "예제에서 `{path}`에 들어간 변수다. 이름은 모듈 안에서 쓰는 대로 "
        '적었다. 수로 준 매개변수는 상수가 되므로 `m.run({{"{path}.{const}": ...}})`로 바꿔 '
        "실행할 수 있다.",
        "member": "변수",
        "kind": "종류",
        "equation": "식",
        "label": "이름표",
        "kinds": {
            "stock": "저량",
            "flow": "유량",
            "aux": "보조변수",
            "const": "상수",
            "input": "입력",
        },
        "initial": "초기값",
        "experiment": "사고실험",
        "references": "참고문헌",
        "api": "API 레퍼런스: [`pt.{id}`](../reference/patterns.md#moniac.patterns.{id}). "
        "[구조 카탈로그](index.md)로 돌아가기.",
        "alt_run": "{title}의 행태",
        "alt_experiment": "{title} 사고실험",
    },
}

INDEX = {
    "en": """# Structure catalog

A few small structures recur in almost every system dynamics model: a stock that
approaches a goal, a delay, an inventory with a supply line. `moniac.patterns` has them as
functions. Each function adds one structure to a model as a [module](../python.md#modules-and-macros)
and returns it, so a structure is one line of a model and may be used as often as the
model needs it:

```python
import moniac as mn
from moniac import patterns as pt

m = mn.Model("beer_game", stop=40, dt=0.25, time_unit="week")
incoming = m.aux("customer_demand", 4 + mn.step(4, 5), unit="cases/week")
stages = []
for name in ["retailer", "wholesaler", "distributor", "factory"]:
    stage = pt.stock_management(m, name, demand=incoming, delay=2, adjustment_time=4)
    stages.append(stage)
    incoming = stage.orders              # the next stage takes these orders as its demand

m.run()[[s.inventory for s in stages]].sd.plot()
```

- The variables of a structure are members of its module: `retailer.inventory` in
  results, equations and overrides, and `stage.inventory` in Python.
- The ports are the inputs a structure takes from the model and the outputs it is meant
  to give. An input is a number or any expression of the model.
- A parameter given as a number becomes a constant of the module, which a run can
  change (`m.run({"retailer.delay": 4})`); given as an expression it becomes an
  auxiliary.
- Every member has a unit, built from `unit=` and the time unit of the model, so
  `m.check()` stays empty, and a Korean label for charts and diagrams.
- A structure is a module and nothing more: the model computes what the same equations
  give when they are written out by hand, and `m.save()` writes them as a `module`
  block.

`pt.catalog()` gives the list below as a table. Each page has the causal loop diagram,
the stock-and-flow diagram, the typical behaviour, the equations, one thought experiment
and the sources. The pages are written by `scripts/make_catalog.py`, which runs every
example, so the figures and the numbers in the text are what the package computes.
""",
    "ko": """# 구조 카탈로그

시스템 다이내믹스 모형에는 목표로 다가가는 저량, 지연, 공급선이 있는 재고처럼 작은 구조 몇
가지가 거의 빠짐없이 나온다. `moniac.patterns`는 이런 구조를 함수로 제공한다. 함수마다 구조
하나를 [모듈](../python.md#modules-and-macros)로 모형에 더하고 그 모듈을 돌려준다. 그래서 구조
하나는 모형의 한 줄이 되고, 같은 구조를 필요한 만큼 여러 번 쓸 수 있다.

```python
import moniac as mn
from moniac import patterns as pt

m = mn.Model("beer_game", stop=40, dt=0.25, time_unit="week")
incoming = m.aux("customer_demand", 4 + mn.step(4, 5), unit="cases/week")
stages = []
for name in ["retailer", "wholesaler", "distributor", "factory"]:
    stage = pt.stock_management(m, name, demand=incoming, delay=2, adjustment_time=4)
    stages.append(stage)
    incoming = stage.orders              # 다음 단계는 이 단계의 주문을 수요로 받는다

m.run()[[s.inventory for s in stages]].sd.plot()
```

- 구조의 변수는 모듈에 속한다. 결과, 식, 실행할 때 바꾸는 값에서는 `retailer.inventory`로,
  파이썬에서는 `stage.inventory`로 쓴다.
- 포트는 구조가 모형에서 받는 입력과 모형에 내주는 출력이다. 입력에는 수나 모형의 식을 준다.
- 수로 준 매개변수는 모듈의 상수가 되어 실행할 때 바꿀 수 있고
  (`m.run({"retailer.delay": 4})`), 식으로 준 매개변수는 보조변수가 된다.
- 모든 변수에는 `unit=`과 모형의 시간 단위로 만든 단위가 붙어 `m.check()`가 빈 목록을
  돌려준다. 그래프와 구조도에 쓰는 한국어 이름표도 붙는다.
- 구조는 모듈일 뿐이다. 모형은 같은 식을 손으로 풀어 썼을 때와 같은 값을 계산하고,
  `m.save()`는 구조를 `module` 블록으로 저장한다.

`pt.catalog()`는 아래 목록을 표로 돌려준다. 페이지마다 인과지도, 저량-유량도, 전형적인 행태,
식, 사고실험 하나와 출처를 실었다. 페이지는 `scripts/make_catalog.py`가 예제를 모두 실행해
만들기 때문에, 그림과 본문의 숫자는 패키지가 계산한 값 그대로다.
""",
}

INDEX_WORDS = {
    "en": {
        "structure": "Structure",
        "function": "Function",
        "inputs": "Inputs",
        "outputs": "Outputs",
        "topic": "Textbook topic",
        "own": """## A structure of your own

A structure is a class that inherits from `mn.Module`: list its `inputs` and `outputs`
and add its variables in `build`, as the [Python guide](../python.md#modules-and-macros)
shows. `pt.Pattern` is the base class of this catalog; it adds `param`, which makes a
constant of a number and an auxiliary of an expression, and the labels.

## Stocks or a dimension

The material delay of order n and the aging chain are rows of stocks. Each is built as
that many stocks with names of their own (`stage_1`, `stage_2`; `young`, `adult`, `old`),
not as one stock over a dimension. The stages of a delay are few and take part in no
equation outside the module. The cohorts of an aging chain differ in residence time and
loss rate, and a model usually names one of them (`people.adult`). A dimension is
declared for the whole model, so a structure that added one could collide with the
model's own dimensions, and it would hide the chain in the stock-and-flow diagram. Use a
dimension of your own beside the structure when a model has dozens of cohorts.

## Sources

The catalog was written for moniac: its text, equations and figures are its own. The
textbook topic beside each group says where a course usually treats the structures. A
catalogue of small structures of this kind was first collected by Hines; each page lists
the sources of its structure.

- Hines, J. (2005). Molecules of structure: Building blocks for system dynamics models
  (Version 2.02). LeapTec and Ventana Systems.
- Sterman, J. D. (2000). Business dynamics: Systems thinking and modeling for a complex
  world. Irwin/McGraw-Hill.
""",
    },
    "ko": {
        "structure": "구조",
        "function": "함수",
        "inputs": "입력",
        "outputs": "출력",
        "topic": "교재에서 다루는 주제",
        "own": """## 직접 만드는 구조

구조는 `mn.Module`을 상속한 클래스다. `inputs`와 `outputs`를 적고 `build`에서 변수를 더하면
된다. 방법은 [파이썬 가이드](../python.md#modules-and-macros)에 있다. 이 카탈로그의 구조는
`pt.Pattern`을 상속한다. `pt.Pattern`은 수를 상수로, 식을 보조변수로 만드는 `param`과
이름표를 더한 클래스다.

## 저량 여러 개와 차원

n차 물질 지연과 노화 사슬은 저량이 줄지어 이어진 구조다. 두 구조 모두 차원이 있는 저량 하나로
만들지 않고, 이름이 따로 있는 저량 여러 개(`stage_1`, `stage_2`, `young`, `adult`, `old`)로
만들었다. 지연의 단계는 수가 적고 모듈 밖의 식에 쓰이지 않는다. 노화 사슬의 코호트는 체류 시간과
유출 비율이 서로 다르고, 모형을 쓰는 사람은 보통 그 가운데 하나를 `people.adult`처럼 이름으로
식에 쓴다. 차원은 모형 전체에 선언되므로 구조가 차원을 더하면 모형의 차원과 이름이 겹칠 수 있고,
저량-유량도에서 사슬이 보이지 않는다. 코호트가 수십 개인 모형이라면 이 구조 옆에 차원을 직접 선언해 쓰면 된다.

## 출처

카탈로그의 글과 식, 그림은 모두 moniac에서 새로 작성했다. 묶음 옆에 적은 교재 주제는
강의에서 보통 그 구조를 다루는 단원을 가리킨다. 이런 작은 구조의 목록은 Hines가 처음
정리했다. 구조별 출처는 각 페이지에 있다.

- Hines, J. (2005). Molecules of structure: Building blocks for system dynamics models
  (Version 2.02). LeapTec and Ventana Systems.
- Sterman, J. D. (2000). Business dynamics: Systems thinking and modeling for a complex
  world. Irwin/McGraw-Hill.
""",
    },
}

STALE: list[str] = []
#: The folder of the pages and their figures; --docs gives another.
DOCS = ROOT / "docs"


def named(target: Path) -> str:
    """A page or a figure as a message names it: ``docs/en/patterns/sir.md``."""
    return str(Path("docs") / target.relative_to(DOCS))


def experiment_code(text: str) -> str:
    """``m.run(X).plot(Y)`` as the two lines the page shows and the script runs."""
    found = re.fullmatch(r"m\.run\((.*)\)\.plot\((.*)\)", text, re.S)
    assert found, text
    return f"runs = m.run({found[1]})\nruns.plot({found[2]})"


def short(text: str, path: str) -> str:
    """``text`` with the members of the module ``path`` named as inside the module."""
    return re.sub(rf"(?<![\w.]){re.escape(path)}\.", "", text)


def number(value) -> str:
    return f"{float(value):g}"


def equation_rows(model: mn.Model, module: mn.Module) -> list[tuple[str, str, str, str]]:
    """Member, kind, equation and unit of every variable of ``module``."""
    prefix = module.path + "."
    rows = []
    for name in module.members:
        e = model.elements[name]
        own = name[len(prefix) :]
        kind = "input" if own in module.inputs else e.kind
        if e.kind == "const":
            text = number(e.value) if e.equation is None else short(e.equation, module.path)
        elif e.kind == "stock":
            flows = [
                ("+ " if f.target == name else "- ") + short(n, module.path)
                for n, f in model.elements.items()
                if f.kind == "flow" and name in (f.target, f.source)
            ]
            rate = " ".join(flows).removeprefix("+ ")
            text = f"INTEG({rate}, {short(e.equation or '0', module.path)})"
        else:
            text = short(e.equation or "", module.path)
        rows.append((own, kind, text, e.unit or ""))
    return rows


def save_svg(sketch, target: Path, write: bool) -> None:
    if write:
        sketch.save(target)
        return
    with tempfile.TemporaryDirectory() as scratch:  # not beside the target: see --check
        fresh = Path(scratch) / target.name
        sketch.save(fresh)
        if not target.exists() or target.read_bytes() != fresh.read_bytes():
            STALE.append(named(target))


def save_png(value, target: Path, write: bool) -> None:
    if write:
        figure_of(value).savefig(target, dpi=DPI, facecolor="white", metadata={"Software": None})
    elif not target.exists():
        STALE.append(named(target))
    plt.close("all")


def signature(name: str) -> str:
    """The call of a structure's function with its defaults, on lines of their own."""
    params = list(inspect.signature(getattr(pt, name)).parameters.values())[2:]
    lines = [f"pt.{name}(", "    model, name,"]
    for p in params:
        default = "" if p.default is inspect.Parameter.empty else f"={p.default!r}"
        default = default.replace("'", '"')
        lines.append(f"    {p.name}{default},")
    return "\n".join([*lines, ")"])


def table(header: list[str], rows: list[list[str]]) -> str:
    out = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    out += ["| " + " | ".join(row) + " |" for row in rows]
    return "\n".join(out)


def run_example(code: str, ns: dict, labels: dict[str, str], words: dict[str, str]):
    """Run the example and return its chart, drawn with the Korean ``labels`` in place.

    The labels belong to the variables that the example defines outside its structure.
    They are set between the model and its chart, so the code a page prints needs no
    label arguments.
    """
    tree = ast.parse(code)
    last = tree.body.pop()
    assert isinstance(last, ast.Expr), "an example ends with the expression that draws its chart"
    exec(compile(tree, "<catalog>", "exec"), ns)  # noqa: S102 - our own example code
    model: mn.Model = ns["m"]
    outside = {name for name in model.elements if "." not in name}
    assert outside == set(labels), f"catalog_pages.LABELS: {sorted(outside ^ set(labels))}"
    if labels:
        model.meta["labels"] = {"ko": dict(labels)}
    for element in model.elements.values():  # names the example chose, inside Korean labels
        korean = element.label.get("ko") if isinstance(element.label, dict) else None
        for english, word in words.items():
            if korean:
                korean = re.sub(rf"(?<![A-Za-z_]){english}(?![A-Za-z_])", word, korean)
        if korean:
            element.label = {**element.label, "ko": korean}
    return eval(compile(ast.Expression(last.value), "<catalog>", "eval"), ns)  # noqa: S307


def module_cld(model: mn.Model, module: mn.Module) -> mn.CLD:
    """The causal loop diagram of one module: the links that start or end at a member.

    The members of the module are all there, and what feeds the module and what it feeds
    stand around it as single variables.
    """
    diagram = mn.CLD.from_model(model)
    members = set(module.members)
    diagram.links = [
        link for link in diagram.links if link["source"] in members or link["target"] in members
    ]
    return diagram


def cld_note(model: mn.Model, module: mn.Module, cld: mn.CLD, words: dict) -> str:
    """What the causal loop diagram of a page shows, with the variables around the module."""
    note = words["cld_note"].format(path=module.path)
    outside = [name for name in cld.variables if name not in set(module.members)]
    if not outside:
        return note
    names = ", ".join(f"`{name}`" for name in outside)
    return note + " " + words["cld_outside"].format(path=module.path, names=names)


def shown(code: str, lang: str) -> str:
    """The example code as a page prints it: the comments in the language of the page."""
    if lang == "ko":
        for english, korean in COMMENTS.items():
            code = code.replace(english, korean)
        assert not re.search(r"#\s*[A-Za-z]", code), code
    return code


def page(entry: dict, lang: str, folder: Path, write: bool) -> str:
    """Run the example of ``entry`` in ``lang``, save its figures and return its page."""
    words = WORDS[lang]
    cls = pt.STRUCTURES[entry["id"]]
    title = cls.title[lang]
    ns: dict = {}
    run_code(SETUP, ns)
    chart = run_example(
        entry["code"], ns, LABELS.get(entry["id"], {}), WORDS_KO.get(entry["id"], {})
    )
    model: mn.Model = ns["m"]
    module: mn.Module = ns["stages"][0] if "stages" in ns else ns["s"]
    name = entry["id"]
    save_png(chart, folder / f"{name}_run.png", write)
    cld = module_cld(model, module)
    save_svg(cld.diagram(lang=lang), folder / f"{name}_cld.svg", write)
    save_svg(model.diagram(expand=module.path), folder / f"{name}_sfd.svg", write)
    code = experiment_code(entry["experiment"])
    save_png(run_code(code, ns), folder / f"{name}_experiment.png", write)
    values = entry["values"](model.run(), ns["runs"], ns["s"])
    assert model.check() == [], (name, model.check())

    group = pt.GROUPS[cls.group][lang]
    about = entry["about"][lang]
    if name in BREAKS:  # the long descriptions are two paragraphs
        opening = BREAKS[name][lang]
        assert about.count(" " + opening) == 1, (name, lang, opening)
        about = about.replace(" " + opening, "\n\n" + opening)
    parts = [
        f"# {title}",
        f"{words['function']}: `pt.{name}` · {words['group']}: {group}",
        about,
        f"## {words['add']}",
        f"```python\n{SETUP}\n\n{shown(entry['code'], lang)}\n```",
        f"![{words['alt_run'].format(title=title)}](../assets/patterns/{name}_run.png)",
        entry["behaviour"][lang].format(**values),
        f"{words['signature']}\n\n```text\n{signature(name)}\n```",
        f"## {words['structure']}",
        f"### {words['cld']}",
        f"![{title}: {words['cld']}](../assets/patterns/{name}_cld.svg)",
        cld_note(model, module, cld, words),
        f"### {words['sfd']}",
        f"![{title}: {words['sfd']}](../assets/patterns/{name}_sfd.svg)",
        words["sfd_note"].format(path=module.path),
        f"## {words['ports']}",
    ]
    ports = [
        [f"`{p}`", words[direction], f"`{model.elements[f'{module.path}.{p}'].unit}`"]
        + ([short(model.label(f"{module.path}.{p}", "ko"), module.path)] if lang == "ko" else [])
        for direction, names in (("input", module.inputs), ("output", module.outputs))
        for p in names
    ]
    header = [words["port"], words["direction"], words["unit"]]
    parts.append(table(header + ([words["label"]] if lang == "ko" else []), ports))
    note = words["ports_note"].format(path=module.path, port=module.outputs[0])
    parts.append(note if module.inputs else f"{note} {words['no_inputs']}")
    rows = equation_rows(model, module)
    const = next((r[0] for r in rows if r[1] == "const"), module.outputs[0])
    parts += [
        f"## {words['equations']}",
        words["equations_note"].format(path=module.path, const=const),
    ]
    header = [words["member"], words["kind"], words["equation"], words["unit"]]
    body = [
        [f"`{own}`", words["kinds"][kind], f"`{text}`", f"`{unit}`"]
        + ([short(model.label(f"{module.path}.{own}", "ko"), module.path)] if lang == "ko" else [])
        for own, kind, text, unit in rows
    ]
    parts.append(table(header + ([words["label"]] if lang == "ko" else []), body))
    alt = words["alt_experiment"].format(title=title)
    parts += [
        f"## {words['experiment']}",
        entry["question"][lang],
        f"```python\n{code}\n```",
        f"![{alt}](../assets/patterns/{name}_experiment.png)",
        entry["answer"][lang].format(**values),
        f"## {words['references']}",
        "\n".join(f"- {r}" for r in cls.references),
        words["api"].format(id=name),
    ]
    return "\n\n".join(parts) + "\n"


def index(lang: str) -> str:
    words = INDEX_WORDS[lang]
    parts = [INDEX[lang]]
    for key, names in pt.GROUPS.items():
        parts.append(f"## {names[lang]}\n\n{words['topic']}: {TOPICS[key][lang]}.\n")
        rows = [
            [
                f"[{cls.title[lang]}]({cls.id}.md)",
                f"`pt.{cls.id}`",
                ", ".join(f"`{p}`" for p in cls.inputs) or "–",
                ", ".join(f"`{p}`" for p in cls.outputs),
            ]
            for cls in pt.STRUCTURES.values()
            if cls.group == key
        ]
        header = [words["structure"], words["function"], words["inputs"], words["outputs"]]
        parts.append(table(header, rows) + "\n")
    parts.append(words["own"])
    return "\n".join(parts)


def build(lang: str, write: bool) -> dict[Path, str]:
    """The pages of the catalog in ``lang``, by path; the figures are saved on the way."""
    mn.set_lang(lang)
    family = list(matplotlib.rcParams["font.family"])
    if lang == "ko":
        mn.use_korean_font(str(FONT))
    folder = DOCS / lang / "assets" / "patterns"
    pages = DOCS / lang / "patterns"
    if write:
        folder.mkdir(parents=True, exist_ok=True)
        pages.mkdir(parents=True, exist_ok=True)
        for old in [*folder.glob("*.png"), *folder.glob("*.svg"), *pages.glob("*.md")]:
            old.unlink()
    try:
        out = {pages / f"{e['id']}.md": page(e, lang, folder, write) for e in ENTRIES}
        out[pages / "index.md"] = index(lang)
    finally:
        matplotlib.rcParams["font.family"] = family
        mn.set_lang("en")
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="fail if a page is out of date")
    parser.add_argument("--docs", type=Path, help="the folder to write or check, in place of docs/")
    args = parser.parse_args()
    if args.docs is not None:
        global DOCS
        DOCS = args.docs.resolve()
    os.chdir(ROOT)
    started = time.perf_counter()
    assert [e["id"] for e in ENTRIES] == pt.names(), "catalog_pages.py: one entry per structure"
    for lang in ("en", "ko"):
        for target, text in build(lang, write=not args.check).items():
            if not args.check:
                target.write_text(text, encoding="utf-8")
            elif not target.exists() or target.read_text(encoding="utf-8") != text:
                STALE.append(named(target))
    if args.check and STALE:
        print("out of date (run scripts/make_catalog.py):", ", ".join(STALE))
        return 1
    if not args.check:
        print(f"wrote the structure catalog in {time.perf_counter() - started:.1f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
