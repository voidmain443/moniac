"""Write the practice-guide notebooks (en and ko) from one bilingual source.

The notebooks in examples/en and examples/ko are generated from this file, so the
two languages keep the same cells. Edit the guides here, then run

    python scripts/make_notebooks.py               # write and run examples/{en,ko}/*.ipynb
    python scripts/make_notebooks.py --no-execute  # write them without outputs

The notebooks are saved with their outputs, so GitHub shows the charts without
running anything. Cells tagged "widget" (sliders, games) keep no output, because
widgets only work in a live kernel. The code cells are formatted with ruff when it
is installed.
"""

import re
import subprocess
import sys
from pathlib import Path

import nbformat
from nbformat.v4 import new_code_cell, new_markdown_cell, new_notebook

REPO = Path(__file__).resolve().parents[1]
EXECUTE = "--no-execute" not in sys.argv


def md(en, ko):
    return ("md", {"en": en, "ko": ko})


def code(src, ko=None, tags=()):
    return ("code", {"en": src, "ko": ko if ko is not None else src}, list(tags))


def minimum_version() -> str:
    """The first release the guides are written for: this version without its patch number."""
    text = (REPO / "src" / "moniac" / "_version.py").read_text(encoding="utf-8")
    major, minor = re.search(r'__version__ = "(\d+)\.(\d+)', text).groups()
    return f"{major}.{minor}"


RAW = "https://raw.githubusercontent.com/voidmain443/moniac/main/examples"
NANUM = "/usr/share/fonts/truetype/nanum/NanumGothic.ttf"


def install(files=()):
    """The first code cell: install moniac where nothing is installed yet.

    Google Colab and JupyterLite start without moniac, so the cell installs it there and
    does nothing anywhere else. JupyterLite takes the wheel that its site carries, with a
    Korean font inside. On Colab the cell also downloads the ``files`` the guide reads
    from ``examples/`` (Colab opens the notebook alone), and the Korean notebook installs
    a Korean font for the figures.
    """
    need = f'    %pip install -q "moniac[jupyter]>={minimum_version()}"\n'
    fetch = ""
    if files:
        fetch = "    import os\n    import urllib.request\n\n"
        for name in files:
            folder = name.rsplit("/", 1)[0]
            fetch += (
                f'    os.makedirs("../{folder}", exist_ok=True)\n'
                f'    urllib.request.urlretrieve(\n        "{RAW}/{name}", "../{name}"\n    )\n'
            )
    font = (
        "    from matplotlib import font_manager\n\n"
        "    !apt-get -qq install -y fonts-nanum > /dev/null\n"
        f'    font_manager.fontManager.addfont("{NANUM}")\n'
    )
    en = (
        "import sys\n\n"
        "# Google Colab and JupyterLite start without moniac. On your own computer this cell does nothing.\n"
        'if "google.colab" in sys.modules or sys.platform == "emscripten":\n' + need
    )
    ko = (
        "import sys\n\n"
        "# 구글 코랩과 JupyterLite에는 moniac이 없어서 여기서 설치한다. 내 컴퓨터에서는 아무 일도 하지 않는다.\n"
        'if "google.colab" in sys.modules or sys.platform == "emscripten":\n' + need
    )
    if files:
        en += 'if "google.colab" in sys.modules:  # the data the guide reads\n' + fetch
        ko += 'if "google.colab" in sys.modules:  # 실습에서 읽는 자료\n' + fetch
    ko += 'if "google.colab" in sys.modules:  # 그래프에 쓸 한글 글꼴\n' + font
    return code(en, ko, tags=["install"])


SETUP = code('import moniac as mn\n\nmn.set_lang("en")', 'import moniac as mn\n\nmn.set_lang("ko")')

# ---------------------------------------------------------------------------
# Guide 1
# ---------------------------------------------------------------------------
G1 = [
    md(
        "# Guide 1 · Stocks, flows and feedback\n\n"
        "This guide covers stocks and flows, steady states, units, the time step and causal "
        "loop diagrams (chapters 3 to 7 of Kwak and Yoo's *System Dynamics Modeling and "
        "Simulation*). Run the cells in order. Questions to try on your own close the guide. "
        "The [glossary](https://voidmain443.github.io/moniac/glossary/) defines every term in English "
        "and Korean.",
        "# 실습 1 · 저량, 유량, 피드백\n\n"
        "저량과 유량, 정상 상태, 단위, 타임스텝, 인과지도를 실습한다. 곽상만·유재국의 "
        "《시스템 다이내믹스 모델링과 시뮬레이션》 3~7장에 해당한다. 셀을 차례로 실행하고, "
        "마지막의 질문은 직접 풀어 본다. 용어의 정의는 "
        "[용어집](https://voidmain443.github.io/moniac/ko/glossary/)에 영어와 한국어로 정리해 두었다.",
    ),
    install(),
    SETUP,
    md(
        "## 1. The bathtub\n\n"
        "A stock accumulates its inflow minus its outflow. In the `bathtub` model the faucet "
        "adds 5 litres a minute and the drain lets water out in proportion to the level "
        "(water ÷ drain time, with a drain time of 10 minutes). `mn.glossary` shows the "
        "definition of a term in English and Korean.",
        "## 1. 욕조\n\n"
        "저량은 유입량에서 유출량을 뺀 만큼 쌓인다. `bathtub` 모형에서 수도꼭지는 분당 5리터를 "
        "채우고, 배수구는 물의 양에 비례해 물을 내보낸다(물의 양 ÷ 배수 시간, 배수 시간은 10분). "
        "`mn.glossary`는 용어의 정의를 영어와 한국어로 보여 준다.",
    ),
    code('mn.glossary("stock")', 'mn.glossary("저량")'),
    code('tub = mn.load("bathtub")\ntub'),
    md(
        "The tub starts with 50 litres. At that level the drain lets out 50 ÷ 10 = 5 litres a "
        "minute, exactly the inflow, so nothing changes: the tub is in a steady state. "
        "`equilibrium()` finds the steady state and its stability from the equations.",
        "욕조에는 처음에 물이 50리터 있다. 이때 배수량은 50 ÷ 10 = 5리터로 유입량과 같아서 물의 "
        "양이 변하지 않는다. 이런 상태를 정상 상태라 한다. `equilibrium()`은 방정식에서 정상 "
        "상태와 그 안정성을 구한다.",
    ),
    code("tub.equilibrium()"),
    md(
        "### A thought experiment\n\n"
        "The model file declares a thought experiment in its front matter. "
        "`experiment()` runs the baseline and the scenario side by side.",
        "### 사고실험\n\n"
        "모형 파일의 머리말에는 사고실험이 정의돼 있다. `experiment()`는 기준 시나리오와 비교 "
        "시나리오를 함께 실행한다.",
    ),
    code('res = tub.experiment("open_faucet")\nprint(res.question)\nres.table()'),
    code('res.plot("water");'),
    md(
        "The new steady state is 8 × 10 = 80 litres. The water covers about 63% of the gap in "
        "one drain time and about 95% in three, as in every first-order goal-seeking system.",
        "새 정상 상태는 8 × 10 = 80리터다. 물은 배수 시간 한 번(10분)에 남은 차이의 약 63%를, "
        "세 번이면 약 95%를 메운다. 1차 목표 추구 시스템은 모두 이렇게 움직인다.",
    ),
    md(
        "## 2. The time step\n\n"
        "The simulation advances in steps of `dt`. Euler's method, the default, is accurate "
        "only when `dt` is small compared with the shortest time constant (here the 10-minute "
        "drain time). A common rule is to keep `dt` below a quarter of it.",
        "## 2. 타임스텝\n\n"
        "시뮬레이션은 `dt` 간격으로 진행한다. 기본값인 오일러 방법은 `dt`가 가장 짧은 시간 "
        "상수(여기서는 배수 시간 10분)보다 충분히 작을 때만 정확하다. 보통 시간 상수의 4분의 1 "
        "이하로 잡는다.",
    ),
    code(
        'runs = {f"dt = {dt:g}": tub.run({"faucet_change": 3}, dt=dt) for dt in (15, 5, 1, 0.125)}\n'
        'mn.plot_compare(runs, "water");'
    ),
    md(
        "With `dt = 15` the path zigzags around the new level. That is an integration error "
        "from too large a time step: a real tub cannot overshoot. `dt_test` halves the time step and reports how much the "
        'results move; a fourth-order Runge–Kutta method (`method="rk4"`) stays accurate '
        "with larger steps.",
        "`dt = 15`이면 경로가 새 수위 위아래로 지그재그를 그린다. 타임스텝이 너무 커서 생긴 "
        "적분 오차로, 실제 욕조에서는 일어날 수 없다. `dt_test`는 타임스텝을 절반으로 줄였을 때 결과가 얼마나 바뀌는지 "
        '알려 준다. 4차 룽게-쿠타 방법(`method="rk4"`)을 쓰면 더 큰 간격에서도 정확하다.',
    ),
    code('mn.dt_test(tub, params={"faucet_change": 3})'),
    md(
        "## 3. Your own model: capital accumulation\n\n"
        "Capital grows with investment and shrinks with depreciation. If output is "
        "proportional to capital (Y = A·K) and a fixed share s of output is invested, a "
        "reinforcing loop (investment) and a balancing loop (depreciation) act on the same "
        "stock.",
        "## 3. 직접 만드는 모형: 자본 축적\n\n"
        "자본은 투자로 늘고 감가상각으로 준다. 산출이 자본에 비례하고(Y = A·K) 산출의 일정 "
        "비율 s를 투자한다면, 투자가 만드는 강화 루프와 감가상각이 만드는 균형 루프가 같은 "
        "저량에 작용한다.",
    ),
    md(
        "A model is Python code. Each method adds one variable and returns it, and arithmetic "
        "on the variables writes the equations; nothing is computed until the model runs.",
        "모형은 파이썬 코드다. 메서드 하나가 변수 하나를 더하고 그 변수를 돌려주며, 변수로 쓴 "
        "계산식이 방정식이 된다. 계산은 모형을 실행할 때 한꺼번에 일어난다.",
    ),
    code(
        'k = mn.Model("capital", stop=50, dt=0.25, time_unit="year")\n'
        'capital = k.stock("capital", 100, unit="USD", doc="capital stock")\n'
        'saving_rate = k.const("saving_rate", 0.2, unit="1")\n'
        'productivity = k.const("productivity", 0.25, unit="1/year")\n'
        'depreciation_rate = k.const("depreciation_rate", 0.05, unit="1/year")\n'
        'output = k.aux("output", productivity * capital, unit="USD/year")\n'
        'k.flow("investment", saving_rate * output, target=capital, unit="USD/year")\n'
        'k.flow("depreciation", capital * depreciation_rate, source=capital, unit="USD/year")\n'
        "k.check()",
        'k = mn.Model("자본_축적", stop=50, dt=0.25, time_unit="년")\n'
        '자본 = k.stock("자본", 100, unit="억원", doc="자본 저량")\n'
        '저축률 = k.const("저축률", 0.2, unit="1")\n'
        '생산성 = k.const("생산성", 0.25, unit="1/년")\n'
        '감가상각률 = k.const("감가상각률", 0.05, unit="1/년")\n'
        '산출 = k.aux("산출", 생산성 * 자본, unit="억원/년")\n'
        'k.flow("투자", 저축률 * 산출, target=자본, unit="억원/년")\n'
        'k.flow("감가상각", 자본 * 감가상각률, source=자본, unit="억원/년")\n'
        "k.check()",
    ),
    md(
        "An empty list means that every equation has consistent units. `print(k.to_markdown())` "
        "shows the same model as an SD-Markdown document, the format of model files. Next, the "
        "feedback loops and the stock-and-flow diagram:",
        "빈 목록은 모든 식의 단위가 맞는다는 뜻이다. `print(k.to_markdown())`을 실행하면 같은 "
        "모형을 모형 파일 형식인 SD-Markdown 문서로 볼 수 있다. 이어서 피드백 루프와 저량-유량도를 "
        "본다.",
    ),
    code("k.loops()"),
    code("k.diagram()"),
    md(
        "With these values investment (0.2 × 0.25 × K = 0.05K) exactly offsets depreciation "
        "(0.05K), so capital stays at 100. Now vary the saving rate:",
        "이 값에서는 투자(0.2 × 0.25 × K = 0.05K)와 감가상각(0.05K)이 같아 자본이 100에 머문다. "
        "저축률을 바꿔 본다.",
    ),
    code(
        "k.run(saving_rate=[0.1, 0.2, 0.3]).plot(capital);",
        "k.run(저축률=[0.1, 0.2, 0.3]).plot(자본);",
    ),
    md(
        "At s = 0.3 the reinforcing loop is stronger and capital grows by s·A − δ = 2.5% a "
        "year; at s = 0.1 the balancing loop is stronger and capital shrinks by 2.5% a year. "
        "This is the AK growth model. With diminishing returns (Y = A·K^α) the strength of "
        "the reinforcing loop falls as capital grows, and capital converges to a steady state "
        'instead: the Solow model (`mn.load("solow_growth")`).',
        "s = 0.3이면 강화 루프가 더 강해 자본이 연 s·A − δ = 2.5%씩 늘고, s = 0.1이면 균형 "
        "루프가 더 강해 연 2.5%씩 준다. 이것이 AK 성장 모형이다. 수확 체감(Y = A·K^α)이 있으면 "
        "자본이 늘수록 강화 루프가 약해져 자본은 정상 상태로 수렴한다. 이것이 솔로 "
        '모형(`mn.load("solow_growth")`)이다.',
    ),
    md(
        "The diagram can carry a run as well. Every stock and flow gets a small graph of the "
        "run over the default run in grey, and a changed constant is shown in blue. Here the "
        "saving rate of 0.3 makes the reinforcing loop R1 win:",
        "구조도에 실행 결과를 함께 그릴 수도 있다. 저량과 유량마다 그 실행의 작은 그래프가 "
        "회색 기본값 실행과 겹쳐 들어가고, 바꾼 상수의 값은 파란색으로 표시된다. 저축률 0.3에서 "
        "강화 루프 R1이 우세해지는 모습이 구조도 안에 보인다.",
    ),
    code(
        "k.diagram(run=k.run(saving_rate=0.3), baseline=k.run())",
        "k.diagram(run=k.run(저축률=0.3), baseline=k.run())",
    ),
    md(
        "## 4. Causal loop diagrams\n\n"
        "Before writing equations it helps to sketch the causal structure. A causal loop "
        "diagram can be written as text, one link per line, with its polarity in brackets.",
        "## 4. 인과지도\n\n"
        "방정식을 쓰기 전에 인과 구조를 먼저 그려 보면 도움이 된다. 인과지도는 한 줄에 연결 "
        "하나씩, 극성을 괄호에 넣어 텍스트로 쓸 수 있다.",
    ),
    code(
        'c = mn.cld("""\n'
        "income -> disposable_income (+)\n"
        "disposable_income -> consumption (+)\n"
        "consumption -> income (+)\n"
        "income -> tax (+)\n"
        "tax -> disposable_income (-)\n"
        "income -> interest_rate (+, delay)\n"
        "interest_rate -> investment (-)\n"
        "investment -> income (+)\n"
        '""")\n'
        "c.loops()",
        'c = mn.cld("""\n'
        "소득 -> 가처분소득 (+)\n"
        "가처분소득 -> 소비 (+)\n"
        "소비 -> 소득 (+)\n"
        "소득 -> 세금 (+)\n"
        "세금 -> 가처분소득 (-)\n"
        "소득 -> 금리 (+, 지연)\n"
        "금리 -> 투자 (-)\n"
        "투자 -> 소득 (+)\n"
        '""")\n'
        "c.loops()",
    ),
    code("c.diagram()"),
    md(
        "The consumption multiplier is a reinforcing loop (R1). Taxes weaken it through a "
        "balancing loop (B1), and monetary policy adds a second, delayed balancing loop (B2).",
        "소비 승수는 강화 루프(R1)다. 세금은 균형 루프(B1)로 이 효과를 줄이고, 통화정책은 "
        "지연이 있는 두 번째 균형 루프(B2)를 더한다.",
    ),
    md(
        "## Questions\n\n"
        "1. In the bathtub experiment, how many minutes after the faucet opens is the water "
        'within 5% of the new steady state? Check with `res["open_faucet"]`.\n'
        "2. Rewrite the capital model with diminishing returns, "
        "`productivity * capital ** 0.3`, and compare the three saving rates again.\n"
        "3. Add house prices to the causal loop diagram: income raises house prices, house "
        "prices raise household debt, and debt service lowers consumption. Which loops appear?",
        "## 질문\n\n"
        "1. 욕조 실험에서 수도꼭지를 연 뒤 몇 분이 지나야 물의 양이 새 정상 상태의 5% 안으로 "
        '들어오나? `res["open_faucet"]`로 확인한다.\n'
        "2. 자본 모형의 산출을 수확 체감이 있는 식(`생산성 * 자본 ** 0.3`)으로 바꾸고 저축률 세 "
        "가지를 다시 비교한다.\n"
        "3. 인과지도에 주택 가격을 더한다. 소득이 주택 가격을 올리고, 주택 가격이 가계 부채를 "
        "늘리며, 원리금 상환이 소비를 줄인다. 어떤 루프가 생기나?",
    ),
]

# ---------------------------------------------------------------------------
# Guide 2
# ---------------------------------------------------------------------------
G2 = [
    md(
        "# Guide 2 · Patterns, thought experiments and a decision game\n\n"
        "This guide covers built-in functions, modelling patterns and policy experiments "
        "(chapters 8 to 11 of Kwak and Yoo). It then runs thought experiments on published "
        "economic models and turns a model into a decision game for experimental economics. "
        "The [glossary](https://voidmain443.github.io/moniac/glossary/) defines the terms.",
        "# 실습 2 · 패턴, 사고실험, 의사결정 게임\n\n"
        "내장 함수, 모델링 패턴, 정책실험을 실습한다. 곽상만·유재국 교재의 8~11장에 해당한다. "
        "이어서 논문으로 발표된 경제 모형으로 사고실험을 하고, 모형을 실험경제학용 의사결정 "
        "게임으로 바꿔 본다. 용어의 정의는 "
        "[용어집](https://voidmain443.github.io/moniac/ko/glossary/)에 있다.",
    ),
    install(),
    SETUP,
    md(
        "## 1. Four basic patterns\n\n"
        "Much of the behaviour of dynamic systems is built from a few patterns. The library "
        "has a model for each.",
        "## 1. 기본 패턴 네 가지\n\n"
        "동태적 시스템의 행태는 대부분 몇 가지 기본 패턴의 조합이다. 라이브러리에는 패턴마다 "
        "모형이 있다.",
    ),
    code(
        "import matplotlib.pyplot as plt\n\n"
        "cases = [\n"
        '    ("population", "population", "Exponential growth"),\n'
        '    ("bathtub", "water", "Goal seeking"),\n'
        '    ("bass_diffusion", "adopters", "S-shaped growth"),\n'
        '    ("stock_management", "net_inventory", "Oscillation"),\n'
        "]\n"
        'fig, axes = plt.subplots(2, 2, figsize=(10, 6), layout="constrained")\n'
        "for ax, (name, column, title) in zip(axes.flat, cases):\n"
        '    params = {"faucet_change": 3} if name == "bathtub" else None\n'
        "    mn.plot(mn.load(name).run(params), [column], ax=ax, title=title)",
        "import matplotlib.pyplot as plt\n\n"
        "cases = [\n"
        '    ("population", "population", "지수 성장"),\n'
        '    ("bathtub", "water", "목표 추구"),\n'
        '    ("bass_diffusion", "adopters", "S자 성장"),\n'
        '    ("stock_management", "net_inventory", "진동"),\n'
        "]\n"
        'fig, axes = plt.subplots(2, 2, figsize=(10, 6), layout="constrained")\n'
        "for ax, (name, column, title) in zip(axes.flat, cases):\n"
        '    params = {"faucet_change": 3} if name == "bathtub" else None\n'
        "    mn.plot(mn.load(name).run(params), [column], ax=ax, title=title)",
    ),
    md(
        "Exponential growth comes from a dominant reinforcing loop and goal seeking from a "
        "balancing loop. S-shaped growth appears when dominance shifts from a reinforcing to a "
        "balancing loop, and oscillation when a balancing loop acts through a delay.",
        "지수 성장은 강화 루프가 지배할 때, 목표 추구는 균형 루프가 지배할 때 나타난다. S자 "
        "성장은 지배 루프가 강화 루프에서 균형 루프로 바뀔 때, 진동은 균형 루프에 지연이 있을 "
        "때 나타난다.",
    ),
    md(
        "## 2. Delays\n\n"
        "Delays are the most common source of oscillation. moniac has information delays "
        "(`mn.smooth`, Vensim's `SMOOTH`), material delays (`mn.delay`, Vensim's `DELAY1` and "
        "`DELAY3`) and a pipeline delay (`mn.delay_fixed`, Vensim's `DELAY FIXED`). Their "
        "responses to a step in the input differ.",
        "## 2. 지연\n\n"
        "진동은 대부분 지연에서 생긴다. moniac에는 정보 지연(`mn.smooth`, Vensim의 `SMOOTH`), "
        "물질 지연(`mn.delay`, Vensim의 `DELAY1`·`DELAY3`), 파이프라인 지연(`mn.delay_fixed`, Vensim의 "
        "`DELAY FIXED`)이 있다. 입력이 계단처럼 바뀔 때 각 지연의 반응은 다르다.",
    ),
    code(
        'd = mn.Model("delays", stop=16, dt=0.0625)\n'
        'step_input = d.aux("input", 10 + mn.step(10, 2))\n'
        "responses = [\n"
        '    d.aux("smooth", mn.smooth(step_input, 4)),\n'
        '    d.aux("delay3", mn.delay(step_input, 4, order=3)),\n'
        '    d.aux("pipeline", mn.delay_fixed(step_input, 4, 10)),\n'
        "]\n"
        "mn.plot(d.run(), [step_input, *responses]);",
        'd = mn.Model("지연", stop=16, dt=0.0625)\n'
        '입력 = d.aux("입력", 10 + mn.step(10, 2))\n'
        "반응 = [\n"
        '    d.aux("지수평활", mn.smooth(입력, 4)),\n'
        '    d.aux("지연_3차", mn.delay(입력, 4, order=3)),\n'
        '    d.aux("파이프라인_지연", mn.delay_fixed(입력, 4, 10)),\n'
        "]\n"
        "mn.plot(d.run(), [입력, *반응]);",
    ),
    md(
        "`smooth` responds at once and approaches the new value exponentially. The "
        "third-order `delay` starts slowly and gives an S-shaped response with the same "
        "average delay of 4. `delay_fixed` passes the step on exactly 4 time units later.",
        "`smooth`는 곧바로 반응해 새 값으로 지수적으로 다가간다. 3차 `delay`는 천천히 반응하기 "
        "시작해 S자 모양을 그리며, 평균 지연은 똑같이 4다. `delay_fixed`는 계단을 정확히 4만큼 "
        "늦게 전달한다.",
    ),
    md(
        "## 3. Thought experiments with economic models\n\n"
        "### Solow: the golden rule\n\n"
        "In the Solow model the saving rate changes the level of income but not its "
        "long-run growth rate. Which saving rate gives the highest consumption in the steady "
        "state?",
        "## 3. 경제 모형으로 하는 사고실험\n\n"
        "### 솔로 모형과 황금률\n\n"
        "솔로 모형에서 저축률은 소득 수준을 바꾸지만 장기 성장률은 바꾸지 못한다. 정상 상태의 "
        "소비를 가장 크게 하는 저축률은 얼마인가?",
    ),
    code(
        'solow = mn.load("solow_growth")\nres = solow.experiment("golden_rule")\nprint(res.question)\nres.table()'
    ),
    code(
        'best = mn.optimize(solow, "final:consumption", {"saving_rate": (0.05, 0.9)},\n'
        '                   maximize=True, run_kwargs={"stop": 400})\n'
        "best"
    ),
    md(
        "The optimiser finds a saving rate of about 0.3, equal to the capital share α. This is "
        "Phelps's golden rule of accumulation (1961).",
        "최적화로 찾은 저축률은 약 0.3으로 자본소득분배율 α와 같다. 펠프스(Phelps, 1961)의 "
        "자본 축적 황금률이다.",
    ),
    md(
        "### Sliders\n\n"
        "`explore()` puts the model's constants on sliders. Moving a slider re-runs the model "
        "and draws the new run over the default one, which stays in grey. The menu above the "
        "sliders sets them to the thought experiments in the model file. The sliders appear "
        "only when the notebook runs in Jupyter.",
        "### 슬라이더로 하는 사고실험\n\n"
        "`explore()`는 모형의 상수를 슬라이더로 만든다. 슬라이더를 움직이면 모형을 다시 "
        "실행하고, 회색으로 남긴 기본값 실행 위에 새 결과를 그린다. 슬라이더 위의 메뉴에서는 "
        "모형 파일에 정의된 사고실험을 고를 수 있다. 슬라이더는 Jupyter에서 노트북을 실행할 "
        "때만 나타난다.",
    ),
    code(
        'ex = solow.explore(["saving_rate", "depreciation", "population_growth"])\nex',
        tags=["widget"],
    ),
    md(
        "Choosing an experiment from code moves the sliders as well. The chart is the "
        "golden-rule experiment: consumption per worker settles above the default run, while "
        "output growth returns to zero in both.",
        "코드로 사고실험을 고르면 슬라이더도 함께 움직인다. 아래 그래프는 황금률 사고실험의 "
        "결과다. 1인당 소비는 기본값 실행보다 높은 수준에서 멈추고, 산출 증가율은 두 실행 모두 "
        "0으로 돌아간다.",
    ),
    code('ex.experiment("golden_rule").figure'),
    md(
        "### Studio\n\n"
        "The same thought experiments can be run in the browser. `studio()` serves the model "
        "from this computer (127.0.0.1) and opens a page with the stock-and-flow diagram: a "
        "slider under every constant, a small graph in every variable and a time player that "
        "fills the stocks and runs the flows. The experiment menu at the top holds the "
        "thought experiments of the model file. Run it in your own notebook or terminal:\n\n"
        "```python\n"
        "st = solow.studio()   # opens http://127.0.0.1:8765\n"
        "st.stop()             # when you are done\n"
        "```\n\n"
        "```bash\n"
        "moniac studio solow_growth\n"
        "```",
        "### 스튜디오\n\n"
        "같은 사고실험을 브라우저에서도 해 볼 수 있다. `studio()`는 모형을 이 컴퓨터"
        "(127.0.0.1)에서 띄우고 저량-유량도가 있는 페이지를 연다. 상수마다 슬라이더가, 변수마다 "
        "작은 그래프가 붙고, 시간 재생을 누르면 저량이 차오르고 유량이 흐른다. 위쪽의 사고실험 "
        "메뉴에는 모형 파일에 적힌 사고실험이 들어 있다. 직접 실행하는 노트북이나 터미널에서 "
        "아래처럼 연다.\n\n"
        "```python\n"
        "st = solow.studio()   # http://127.0.0.1:8765 가 열린다\n"
        "st.stop()             # 다 쓰면 멈춘다\n"
        "```\n\n"
        "```bash\n"
        "moniac studio solow_growth\n"
        "```",
    ),
    md(
        "### Goodwin: a cycle of wages and employment",
        "### 굿윈 모형: 임금과 고용의 순환",
    ),
    code(
        'goodwin = mn.load("goodwin_cycle")\nmn.plot_phase(goodwin.run(), "wage_share", "employment_rate");'
    ),
    md(
        "The path is a closed orbit. High employment raises wages, higher wages cut profits "
        "and investment, employment falls, wages fall, and the cycle repeats. "
        "`equilibrium()` finds the centre of the cycle and its period.",
        "경로는 닫힌 궤도를 그린다. 고용률이 높으면 임금이 오르고, 임금이 오르면 이윤과 투자가 "
        "줄어 고용률이 떨어진다. 고용률이 떨어지면 임금이 내려가고 순환이 되풀이된다. "
        "`equilibrium()`으로 순환의 중심과 주기를 구한다.",
    ),
    code("goodwin.equilibrium()"),
    md(
        "### Keen: when debt decides the outcome\n\n"
        "Keen's model adds corporate debt to Goodwin's. Grasselli and Costa Lima (2012) showed "
        "that the same equations lead to a good equilibrium or to a debt explosion depending "
        "on where the economy starts.",
        "### 킨 모형: 부채가 결과를 가를 때\n\n"
        "킨 모형은 굿윈 모형에 기업 부채를 더했다. Grasselli와 Costa Lima(2012)는 같은 "
        "방정식이라도 출발점에 따라 좋은 균형으로 가거나 부채가 폭증한다는 것을 보였다.",
    ),
    code(
        'keen = mn.load("keen_minsky")\nres = keen.experiment("debt_crisis")\nprint(res.question)\nres.plot("employment_rate");'
    ),
    md(
        "From 75% employment the economy settles at the good equilibrium (employment about "
        "97%). From 70% the debt ratio grows without limit and employment collapses. Near "
        "the collapse the equations change very fast, which is why the model file asks for "
        "an adaptive solver (`method: rk45`).",
        "고용률 75%에서 출발하면 경제는 좋은 균형(고용률 약 97%)에 자리 잡는다. 70%에서 "
        "출발하면 부채 비율이 끝없이 오르고 고용률은 무너진다. 붕괴 직전에는 변수가 매우 빠르게 "
        "변하므로 모형 파일은 적응형 적분기(`method: rk45`)를 쓴다.",
    ),
    md(
        "## 4. A decision game\n\n"
        "In the `stock_management` model (one stage of the beer game) orders arrive four weeks "
        "after they are placed. Sterman (1989) found that players give too little weight to "
        "the supply line of orders already placed, and that this explains much of the "
        "oscillation in the game. Two ordering rules play the same game here.",
        "## 4. 의사결정 게임\n\n"
        "`stock_management` 모형(맥주 게임의 한 단계)에서 주문한 물건은 4주 뒤에 도착한다. "
        "Sterman(1989)은 참가자들이 이미 주문해 둔 물량(공급선)을 충분히 고려하지 않으며, "
        "이것이 게임에서 나타나는 진동의 상당 부분을 설명한다는 것을 밝혔다. 아래에서는 두 가지 "
        "주문 규칙으로 같은 게임을 진행한다.",
    ),
    code(
        "def ignore_supply_line(obs, t):\n"
        '    gap = 12 - obs["net_inventory"]\n'
        '    return max(0, obs["customer_demand"] + gap / 2)\n\n\n'
        "def count_supply_line(obs, t):\n"
        '    gap = 12 - obs["net_inventory"]\n'
        '    pipeline_gap = 4 * obs["customer_demand"] - obs["supply_line"]\n'
        '    return max(0, obs["customer_demand"] + (gap + pipeline_gap) / 2)\n\n\n'
        "scores = {}\n"
        "for rule in (ignore_supply_line, count_supply_line):\n"
        '    game = mn.DecisionGame.from_model(mn.load("stock_management"))\n'
        "    game.play(rule)\n"
        "    scores[rule.__name__] = round(game.score, 1)\n"
        "scores"
    ),
    md(
        "Counting the supply line lowers the total cost. To play the game yourself, run the "
        "next cell: each round you choose an order and see what happens.",
        "공급선을 고려하는 규칙의 총비용이 더 낮다. 직접 게임을 하려면 다음 셀을 실행한다. "
        "매 회차 주문량을 정하면 결과가 바로 나타난다.",
    ),
    code(
        'game = mn.DecisionGame.from_model(mn.load("stock_management"))\ngame.widget()',
        tags=["widget"],
    ),
    md(
        "## Questions\n\n"
        "1. Change the delay time in section 2 from 4 to 8. Which response changes the most?\n"
        "2. Find the lowest initial employment rate from which the Keen economy still "
        'converges, for example with `keen.run({"initial_employment": [0.70, 0.71, 0.72, '
        "0.73, 0.74]})`.\n"
        "3. Write an ordering rule with a lower cost than both rules above. "
        "`moniac.llm.LLMAgent` lets a language model play the same game.",
        "## 질문\n\n"
        "1. 2절의 지연 시간을 4에서 8로 바꾸면 어느 반응이 가장 크게 달라지나?\n"
        "2. 킨 모형의 경제가 여전히 수렴하는 가장 낮은 초기 고용률은 얼마인가? "
        '`keen.run({"initial_employment": [0.70, 0.71, 0.72, 0.73, 0.74]})`처럼 찾아본다.\n'
        "3. 위의 두 규칙보다 비용이 낮은 주문 규칙을 만들어 본다. `moniac.llm.LLMAgent`를 쓰면 "
        "언어 모형에게 같은 게임을 맡길 수 있다.",
    ),
]

# ---------------------------------------------------------------------------
# Guide 3
# ---------------------------------------------------------------------------
G3 = [
    md(
        "# Guide 3 · Data, calibration and policy\n\n"
        "This guide covers calibration, sensitivity analysis, backcasting and validation "
        "(chapters 11 to 14 of Kwak and Yoo) with Korea's population and a retirement "
        "savings model. The [glossary](https://voidmain443.github.io/moniac/glossary/) defines the terms.",
        "# 실습 3 · 데이터, 보정, 정책 분석\n\n"
        "한국 인구 자료와 은퇴 자산 모형으로 보정, 민감도 분석, 백캐스팅, 검증을 실습한다. "
        "곽상만·유재국 교재의 11~14장에 해당한다. 용어의 정의는 "
        "[용어집](https://voidmain443.github.io/moniac/ko/glossary/)에 있다.",
    ),
    install(["data/korea_population.csv"]),
    code(
        'import pandas as pd\n\nimport moniac as mn\n\nmn.set_lang("en")',
        'import pandas as pd\n\nimport moniac as mn\n\nmn.set_lang("ko")',
    ),
    md(
        "## 1. Data\n\n"
        "The guide reads a snapshot of World Bank data saved in `examples/data`, so it runs "
        "offline and gives the same numbers every time. "
        '`mn.data.worldbank("SP.POP.TOTL", "KOR", 1960, 2024)` downloads the latest '
        "figures.",
        "## 1. 자료\n\n"
        "이 실습은 `examples/data`에 저장한 세계은행 자료를 읽는다. 그래서 인터넷 연결 없이도 "
        "실행되고 결과가 늘 같다. 최신 자료는 "
        '`mn.data.worldbank("SP.POP.TOTL", "KOR", 1960, 2024)`로 내려받는다.',
    ),
    code(
        'data = pd.read_csv("../data/korea_population.csv", index_col="year")\ndata.tail()',
        'data = pd.read_csv("../data/korea_population.csv", index_col="year")\n'
        'data = data.rename(columns={"population": "인구"})\n'
        "data.tail()",
    ),
    md(
        "## 2. A logistic model\n\n"
        "Korea's population grew quickly in the 1960s and has hardly changed since 2020. The "
        "simplest model of growth that slows down is logistic growth: net growth is proportional to "
        "the population and to the room left below a capacity.",
        "## 2. 로지스틱 모형\n\n"
        "한국 인구는 1960년대에 빠르게 늘었고 2020년 이후로는 거의 변하지 않았다. 성장이 "
        "느려지는 가장 단순한 모형은 로지스틱 성장 모형이다. 순증가는 인구에 비례하고, 수용 한계까지 "
        "남은 여유에도 비례한다.",
    ),
    code(
        'pop = mn.Model("korea", start=1960, stop=2024, dt=0.25, time_unit="year")\n'
        'initial = pop.const("initial_population", 25e6, unit="people")\n'
        'rate = pop.const("growth_rate", 0.03, unit="1/year")\n'
        'capacity = pop.const("capacity", 55e6, unit="people")\n'
        'people = pop.stock("population", initial, unit="people")\n'
        "pop.flow(\n"
        '    "net_growth", rate * people * (1 - people / capacity), target=people, unit="people/year"\n'
        ")\n"
        "pop.loops()",
        'pop = mn.Model("한국_인구", start=1960, stop=2024, dt=0.25, time_unit="년")\n'
        '초기_인구 = pop.const("초기_인구", 25e6, unit="명")\n'
        '성장률 = pop.const("성장률", 0.03, unit="1/년")\n'
        '수용_한계 = pop.const("수용_한계", 55e6, unit="명")\n'
        '인구 = pop.stock("인구", 초기_인구, unit="명")\n'
        'pop.flow("순증가", 성장률 * 인구 * (1 - 인구 / 수용_한계), target=인구, unit="명/년")\n'
        "pop.loops()",
    ),
    md(
        "moniac reports this loop as undetermined (U1). The link from population to net growth "
        "is positive below half the capacity and negative above it, so the same loop is "
        "reinforcing while the population is small and balancing later. This shift in loop "
        "dominance is what produces S-shaped growth.",
        "moniac은 이 루프를 판별 불가(U1)로 표시한다. 인구가 순증가에 주는 영향은 인구가 수용 "
        "한계의 절반보다 작을 때는 양(+)이고 클 때는 음(-)이다. 그래서 같은 루프가 인구가 적을 "
        "때는 강화 루프로, 나중에는 균형 루프로 작동한다. 이렇게 지배 루프가 바뀌면서 S자 성장이 "
        "나타난다.",
    ),
    md(
        "## 3. Calibration\n\n"
        "`calibrate` searches the given ranges for the parameter values that bring the "
        "simulation closest to the data (least squares).",
        "## 3. 보정\n\n"
        "`calibrate`는 주어진 범위 안에서 시뮬레이션이 자료에 가장 가까워지는 매개변수 값을 "
        "최소제곱법으로 찾는다.",
    ),
    code(
        "fit = mn.calibrate(pop, data, {rate: (0.005, 0.1), capacity: (30e6, 100e6), "
        "initial: (20e6, 30e6)})\n"
        "fit",
        "fit = mn.calibrate(pop, data, {성장률: (0.005, 0.1), 수용_한계: (30e6, 100e6), "
        "초기_인구: (20e6, 30e6)})\n"
        "fit",
    ),
    code("fit.plot();"),
    code("fit.stats"),
    md(
        "The fit is close: R² is 0.999 and the mean absolute percentage error about 0.4%. "
        "Theil's statistics put almost all of the remaining error in the covariance "
        "share (UC close to 1). The error is therefore unsystematic: there is no bias (UM) and "
        "no difference in variance (US).",
        "적합도는 높다. R²은 0.999이고 평균 절대 백분율 오차는 약 0.4%다. 타일 통계량을 보면 남은 "
        "오차는 거의 모두 공분산 비중(UC가 1에 가까움)에 속한다. 따라서 오차는 체계적이지 않다. "
        "편향(UM)도, 분산 차이(US)도 거의 없다.",
    ),
    md(
        "## 4. Projection with uncertainty\n\n"
        "A Monte Carlo simulation draws the parameters from distributions around the estimates. A fan "
        "chart shows the median and the central 50% and 90% of the runs.",
        "## 4. 불확실성을 반영한 전망\n\n"
        "몬테카를로 시뮬레이션은 추정값 주변의 분포에서 매개변수를 뽑는다. 팬 차트는 중앙값과 실행의 "
        "가운데 50%, 90% 구간을 보여 준다.",
    ),
    code(
        "proj = pop.copy()\n"
        "proj.set(**fit.params)\n"
        "ens = proj.monte_carlo({\n"
        '    rate: ("normal", fit.params[rate], 0.004),\n'
        '    capacity: ("normal", fit.params[capacity], 2e6),\n'
        "}, n=300, stop=2060)\n"
        "ax = ens.plot(people)\n"
        'ax.plot(data.index, data[people], "o", markersize=3, color="#191919", label="World Bank")\n'
        "ax.legend(frameon=False);",
        "proj = pop.copy()\n"
        "proj.set(**fit.params)\n"
        "ens = proj.monte_carlo({\n"
        '    성장률: ("normal", fit.params[성장률], 0.004),\n'
        '    수용_한계: ("normal", fit.params[수용_한계], 2e6),\n'
        "}, n=300, stop=2060)\n"
        "ax = ens.plot(인구)\n"
        'ax.plot(data.index, data[인구], "o", markersize=3, color="#191919", label="세계은행")\n'
        "ax.legend(frameon=False);",
    ),
    code(
        "ens.quantiles(people).loc[[2030, 2040, 2060]]",
        "ens.quantiles(인구).loc[[2030, 2040, 2060]]",
    ),
    md(
        "## 5. Validation\n\n"
        "A close fit does not make a model valid. The logistic model can only level off: it "
        "has no births and deaths, so it cannot produce the decline that follows from a "
        "fertility rate far below replacement, which Statistics Korea projects. Structural "
        "tests ask whether a model can produce such behaviour at all. `dt_test` and "
        "`extreme_conditions` are two simple ones.",
        "## 5. 검증\n\n"
        "적합도가 높다고 해서 모형이 타당한 것은 아니다. 로지스틱 모형에는 출생과 사망이 없어서 "
        "인구가 평평해질 수만 있다. 대체 출산율에 크게 못 미치는 출산율이 낳는 인구 감소, 곧 "
        "통계청이 전망하는 감소는 만들어 내지 못한다. 구조 검증은 모형이 그런 행태를 만들어 낼 "
        "수 있는지를 묻는다. `dt_test`와 `extreme_conditions`는 간단한 검증 도구다.",
    ),
    code("mn.dt_test(proj)"),
    code("mn.extreme_conditions(proj)"),
    md(
        "`extreme_conditions` sets every constant to 0 and to ten times its value. A capacity of "
        "0 divides by zero; `mn.xidz(people, capacity, 1)` would make the equation robust.",
        "`extreme_conditions`는 상수를 하나씩 0과 원래 값의 10배로 바꿔 실행한다. 수용 한계가 "
        "0이면 0으로 나누게 된다. `mn.xidz(인구, 수용_한계, 1)`을 쓰면 식이 이런 극단값에도 "
        "견딘다.",
    ),
    md(
        "## 6. Backcasting a retirement plan\n\n"
        "Backcasting starts from a target and searches for the policy that reaches it. In the "
        "`retirement_wealth` model (amounts in 10,000 won) a crash right after retirement at "
        "61 empties savings by 89 with annual spending of 70 million won. Which level of "
        "spending still leaves 50 million won at 95?",
        "## 6. 은퇴 계획 백캐스팅\n\n"
        "백캐스팅은 목표에서 출발해 그 목표에 이르는 정책을 찾는다. `retirement_wealth` "
        "모형(단위 만 원)에서 은퇴 직후인 61세에 폭락이 오면 연 7,000만 원을 쓸 때 자산이 "
        "89세에 바닥난다. 95세에 5,000만 원을 남기려면 생활비를 얼마로 해야 하나?",
    ),
    code(
        'plan = mn.load("retirement_wealth").copy()\n'
        "plan.set(crash_age=61)\n"
        'b = mn.backcast(plan, {"wealth": (95, 5000)}, {"annual_spending": (4000, 9000)})\n'
        "b.controls"
    ),
    code(
        'spending = b.controls["annual_spending"]\n'
        "runs = {\n"
        '    "7,000": plan.run(),\n'
        '    f"{spending:,.0f}": plan.run({"annual_spending": spending}),\n'
        "}\n"
        'mn.plot_compare(runs, "wealth", legend_title="annual_spending");',
        'spending = b.controls["annual_spending"]\n'
        "runs = {\n"
        '    "7,000": plan.run(),\n'
        '    f"{spending:,.0f}": plan.run({"annual_spending": spending}),\n'
        "}\n"
        'mn.plot_compare(runs, "wealth", legend_title="연 생활비(만 원)");',
    ),
    md(
        "Spending about 62.6 million won a year instead of 70 million leaves the target at 95, "
        "even with the crash right after retirement.",
        "생활비를 연 7,000만 원에서 약 6,258만 원으로 줄이면 은퇴 직후 폭락이 와도 95세에 목표 "
        "금액이 남는다.",
    ),
    md(
        "## Questions\n\n"
        "1. Fit the logistic model to 1960–2000 only and compare its projection for "
        "2001–2024 with the data. How large is the out-of-sample error?\n"
        "2. Replace the logistic model with births and deaths driven by the fertility rate "
        '(`mn.data.worldbank("SP.DYN.TFRT.IN", "KOR")`). Can it reproduce the levelling '
        "off since 2020?\n"
        "3. With `knots=[61, 70, 80, 95]`, backcast a spending path that changes with age "
        "instead of a constant.",
        "## 질문\n\n"
        "1. 1960~2000년 자료만으로 로지스틱 모형을 보정하고 2001~2024년 전망을 실제 자료와 "
        "비교한다. 표본 밖 오차는 얼마나 되나?\n"
        "2. 로지스틱 모형 대신 출산율이 출생과 사망을 정하는 모형을 만든다"
        '(`mn.data.worldbank("SP.DYN.TFRT.IN", "KOR")`). 2020년 이후 인구가 정체한 모습을 '
        "재현할 수 있나?\n"
        "3. `knots=[61, 70, 80, 95]`를 주고 나이에 따라 달라지는 생활비 경로를 백캐스팅한다.",
    ),
]

GUIDES = {
    "01_stocks_flows_feedback": G1,
    "02_patterns_experiments_games": G2,
    "03_data_calibration_policy": G3,
}


def build(lang: str, cells) -> nbformat.NotebookNode:
    nb = new_notebook()
    nb.metadata["kernelspec"] = {
        "name": "python3",
        "display_name": "Python 3",
        "language": "python",
    }
    nb.metadata["language_info"] = {"name": "python"}
    for kind, text, *rest in cells:
        src = text[lang]
        if kind == "md":
            nb.cells.append(new_markdown_cell(src))
        else:
            cell = new_code_cell(src)
            if rest and rest[0]:
                cell.metadata["tags"] = list(rest[0])
            nb.cells.append(cell)
    return nb


def strip_widgets(nb) -> None:
    """Drop outputs that only a live kernel can show (sliders, games)."""
    for cell in nb.cells:
        if cell.cell_type == "code" and "widget" in cell.metadata.get("tags", []):
            cell.outputs = []
    nb.metadata.pop("widgets", None)


def main() -> None:
    from nbclient import NotebookClient

    written = []
    for lang in ("en", "ko"):
        folder = REPO / "examples" / lang
        folder.mkdir(parents=True, exist_ok=True)
        for name, cells in GUIDES.items():
            nb = build(lang, cells)
            path = folder / f"{name}.ipynb"
            if EXECUTE:
                client = NotebookClient(
                    nb,
                    timeout=600,
                    kernel_name="python3",
                    record_timing=False,
                    resources={"metadata": {"path": str(folder)}},
                )
                client.execute()
                strip_widgets(nb)
            nbformat.write(nb, str(path))
            written.append(str(path))
            print("wrote", path)
    try:
        subprocess.run([sys.executable, "-m", "ruff", "format", "--quiet", *written], check=True)
    except (OSError, subprocess.CalledProcessError):
        print("ruff is not available: run `ruff format examples/` before committing")


if __name__ == "__main__":
    main()
