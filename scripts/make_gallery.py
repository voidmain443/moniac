"""Draw the chart gallery and write docs/en/gallery.md and docs/ko/gallery.md.

Every example on the pages runs here, and each picture is what the code above it
draws, so the gallery cannot drift away from the package.

    python scripts/make_gallery.py          # images in docs/{en,ko}/assets/gallery/ and both pages
    python scripts/make_gallery.py --check  # run the examples; exit 1 if a page is out of date

--check does not compare the images: their bytes depend on the fonts installed.
"""

from __future__ import annotations

import argparse
import ast
import os
import sys
import tempfile
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.figure import Figure  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import moniac as mn  # noqa: E402
from moniac.viz.diagram import Diagram  # noqa: E402
from moniac.viz.explore import Explorer  # noqa: E402
from moniac.viz.sketch import Sketch  # noqa: E402

DPI = 120

SETUP = {
    "en": 'import moniac as mn\nmn.set_lang("en")',
    "ko": 'import moniac as mn\nmn.set_lang("ko")',
}

HEADER = {
    "en": """# Gallery

moniac draws simulation results with matplotlib and model structure as SVG diagrams in
system dynamics notation. Every picture on this page is what the code above it draws:
`scripts/make_gallery.py` runs the examples and saves the images, so the page and the
package cannot drift apart. The last section shows the studio, where the same diagram
carries sliders and a time player.

| Picture | Function | Example |
|---|---|---|
| Variables over time, with reference lines | `df.sd.plot()` | 1 |
| Runs compared, one line per parameter value | `Ensemble.plot()` | 2, 7, 9, 12 |
| Sliders that redraw the run against the default one | `Model.explore()` | 3 |
| Stock-and-flow diagram | `Model.diagram()` | 4 |
| Graphs of a run inside the diagram | `Model.diagram(run=...)` | 5 |
| Causal loop diagram | `mn.cld(...).diagram()` | 6 |
| Phase plot | `df.sd.phase()` | 8 |
| Simulation against data | `mn.calibrate(...).plot()` | 10 |
| Fan chart of a Monte Carlo ensemble | `Ensemble.plot()` | 11 |
| The model in the browser, with sliders and a time player | `Model.studio()` | studio |

Variables with different units get separate panels instead of a second y-axis. Labels,
units and legends follow the language set with `mn.set_lang`. Every example starts with
the two lines below, and later examples reuse the models made earlier (`debt`, `pop`).
""",
    "ko": """# 시각화 예제

moniac은 시뮬레이션 결과를 matplotlib 그래프로 그리고, 모형 구조는 시스템 다이내믹스 표기법을
따른 SVG 구조도로 그린다. 이 페이지의 그림은 모두 바로 위의 코드를 실행한 결과다.
`scripts/make_gallery.py`가 예제를 실행해 그림을 저장하므로 페이지와 패키지가 어긋나지 않는다.
마지막 절에서는 같은 구조도에 슬라이더와 시간 재생을 붙인 스튜디오를 소개한다.

| 그림 | 함수 | 예제 |
|---|---|---|
| 시간에 따른 변화와 참고선 | `df.sd.plot()` | 1 |
| 매개변수 값별 실행 비교 | `Ensemble.plot()` | 2, 7, 9, 12 |
| 기본값 실행과 겹쳐 그리는 슬라이더 | `Model.explore()` | 3 |
| 저량-유량도 | `Model.diagram()` | 4 |
| 구조도 안에 그린 실행 결과 | `Model.diagram(run=...)` | 5 |
| 인과지도 | `mn.cld(...).diagram()` | 6 |
| 위상 그림 | `df.sd.phase()` | 8 |
| 시뮬레이션과 관측 자료 비교 | `mn.calibrate(...).plot()` | 10 |
| 몬테카를로 실행의 팬 차트 | `Ensemble.plot()` | 11 |
| 슬라이더와 시간 재생이 있는 브라우저 화면 | `Model.studio()` | 스튜디오 |

단위가 다른 변수는 보조 세로축을 쓰지 않고 패널을 나눠 그린다. 이름표, 단위, 범례는
`mn.set_lang`으로 정한 언어를 따른다. 예제는 모두 아래 두 줄로 시작하며, 뒤의 예제는 앞에서 만든
모형(`debt`, `pop`)을 이어서 쓴다.
""",
}

DEBT = {
    "en": '''debt = mn.parse("""
stock debt = 100 [USD]
flow borrowing: -> debt = new_loans [USD/year]
flow interest: -> debt = debt * interest_rate [USD/year]
flow repayment: debt -> = debt / maturity [USD/year]
const new_loans = 20 [USD/year]
const interest_rate = 0.05 [1/year]
const maturity = 10 [year]
@sim stop=50 dt=0.25 time_unit=year
""")''',
    "ko": '''debt = mn.parse("""
저량 부채 = 100 [만원]
유량 신규_대출: -> 부채 = 대출_규모 [만원/년]
유량 이자: -> 부채 = 부채 * 금리 [만원/년]
유량 상환: 부채 -> = 부채 / 만기 [만원/년]
상수 대출_규모 = 20 [만원/년]
상수 금리 = 0.05 [1/년]
상수 만기 = 10 [년]
@sim stop=50 dt=0.25 time_unit=년
""")''',
}

POPULATION = {
    "en": '''import pandas as pd

data = pd.read_csv("examples/data/korea_population.csv", index_col="year")
pop = mn.parse("""
stock population = initial_population [people]
flow net_growth: -> population = growth_rate * population * (1 - population / capacity) [people/year]
const initial_population = 25e6 [people]
const growth_rate = 0.03 [1/year]
const capacity = 55e6 [people]
@sim start=1960 stop=2024 dt=0.25 time_unit=year
""")
fit = mn.calibrate(pop, data, {
    "growth_rate": (0.005, 0.1),
    "capacity": (30e6, 100e6),
    "initial_population": (20e6, 30e6),
})
fit.plot()''',
    "ko": '''import pandas as pd

data = pd.read_csv("examples/data/korea_population.csv", index_col="year")
data = data.rename(columns={"population": "인구"})
pop = mn.parse("""
저량 인구 = 초기_인구 [명]
유량 순증가: -> 인구 = 성장률 * 인구 * (1 - 인구 / 수용_한계) [명/년]
상수 초기_인구 = 25e6 [명]
상수 성장률 = 0.03 [1/년]
상수 수용_한계 = 55e6 [명]
@sim start=1960 stop=2024 dt=0.25 time_unit=년
""")
fit = mn.calibrate(pop, data, {
    "성장률": (0.005, 0.1),
    "수용_한계": (30e6, 100e6),
    "초기_인구": (20e6, 30e6),
})
fit.plot()''',
}

EXAMPLES = [
    {
        "id": "debt_run",
        "title": {"en": "A run over time and its equilibrium", "ko": "시간 그래프와 균형점"},
        "text": {
            "en": "One run of the household debt model. Debt approaches 400, the equilibrium "
            "that `equilibrium()` finds, drawn as the dashed line. The axis label carries the "
            "unit written in the model.",
            "ko": "가계 부채 모형을 한 번 실행한 결과다. 부채는 400만원으로 다가가고, 점선은 "
            "`equilibrium()`으로 구한 균형점이다. 세로축 이름에는 모형에 적은 단위가 붙는다.",
        },
        "code": {
            "en": DEBT["en"] + "\neq = debt.equilibrium()\n"
            'debt.run().sd.plot(reference={"equilibrium": eq.stocks["debt"]})',
            "ko": DEBT["ko"] + "\neq = debt.equilibrium()\n"
            'debt.run().sd.plot(reference={"균형점": eq.stocks["부채"]})',
        },
    },
    {
        "id": "debt_rates",
        "title": {"en": "Thought experiment: four interest rates", "ko": "사고실험: 금리 네 가지"},
        "text": {
            "en": "A list of values runs the model once per value, in one vectorised pass. "
            "Below the repayment rate (1/maturity = 0.1) debt approaches an equilibrium, which "
            "is higher and further away the higher the rate. At 12% the reinforcing loop "
            "through interest dominates and debt keeps growing.",
            "ko": "매개변수에 값 목록을 주면 값마다 한 번씩, 벡터 계산 한 번으로 실행한다. 금리가 "
            "상환 비율(1/만기 = 0.1)보다 낮으면 부채는 균형점으로 다가가는데, 금리가 높을수록 "
            "균형점이 높고 도달도 느리다. 반면 금리가 12%면 이자가 만드는 강화 루프가 지배해 "
            "부채가 멈추지 않고 늘어난다.",
        },
        "code": {
            "en": 'runs = debt.run({"interest_rate": [0.03, 0.06, 0.09, 0.12]})\nruns.plot("debt")',
            "ko": 'runs = debt.run({"금리": [0.03, 0.06, 0.09, 0.12]})\nruns.plot("부채")',
        },
    },
    {
        "id": "debt_explore",
        "title": {"en": "Sliders for thought experiments", "ko": "슬라이더로 하는 사고실험"},
        "text": {
            "en": "`explore()` puts each constant on a slider. In Jupyter, moving a slider "
            "re-runs the model and draws the new run over the default one, which stays in "
            "grey. The picture shows the chart after the interest rate slider moves to 0.12; "
            "`set()` does the same from code.",
            "ko": "`explore()`는 상수마다 슬라이더를 만든다. Jupyter에서 슬라이더를 움직이면 "
            "모형을 다시 실행하고, 회색으로 남긴 기본값 실행 위에 새 결과를 그린다. 그림은 금리 "
            "슬라이더를 0.12로 옮겼을 때의 그래프이고, `set()`은 같은 일을 코드로 한다.",
        },
        "code": {
            "en": 'ex = debt.explore(watch=["debt", "interest"])\n'
            "ex                          # in Jupyter: the sliders and the chart\n"
            "ex.set(interest_rate=0.12)  # the same as moving the slider to 0.12",
            "ko": 'ex = debt.explore(watch=["부채", "이자"])\n'
            "ex                  # Jupyter에서는 슬라이더와 그래프가 나타난다\n"
            "ex.set(금리=0.12)   # 금리 슬라이더를 0.12로 옮긴 것과 같다",
        },
    },
    {
        "id": "debt_diagram",
        "title": {"en": "Stock-and-flow diagram", "ko": "저량-유량도"},
        "text": {
            "en": "`diagram()` draws the model in the notation of Vensim and Stella. Stocks "
            "are boxes, flows are pipes with a valve, and a cloud marks where a flow crosses "
            "the model boundary. Information links are curved arrows marked + or −, and "
            "every feedback loop gets an R (reinforcing) or B (balancing) marker whose arrow "
            "turns the way the loop runs. The diagram is SVG: Jupyter and VS Code show it "
            'directly and `save()` writes it to a file. `style="mermaid"` still gives the '
            "Mermaid text of earlier versions.",
            "ko": "`diagram()`은 Vensim, Stella와 같은 표기법으로 모형을 그린다. 저량은 상자, "
            "유량은 밸브가 달린 파이프이고, 유량이 모형 경계를 넘는 곳에는 구름을 그린다. 정보 "
            "연결은 + 또는 − 극성을 붙인 곡선 화살표다. 강화 루프에는 R, 균형 루프에는 B "
            "표시를 달고, 표시의 화살표는 루프가 도는 방향을 따른다. 그림은 SVG라서 Jupyter와 "
            "VS Code에서 바로 보이고 `save()`로 파일에 저장할 수 있다. 이전 버전의 Mermaid "
            '문법이 필요하면 `style="mermaid"`를 준다.',
        },
        "code": {"en": "debt.diagram()", "ko": "debt.diagram()"},
    },
    {
        "id": "debt_diagram_run",
        "title": {"en": "A run drawn inside the diagram", "ko": "구조도 안에 그린 실행 결과"},
        "text": {
            "en": "With `run=`, every stock and flow carries a small graph of its behaviour, "
            "so the structure and the behaviour it produces sit in one picture; `baseline=` "
            "adds the default run in grey. At an interest rate of 0.08 the equilibrium "
            "rises to 1,000, but with the rate this close to the repayment rate (0.1) debt "
            "approaches it slowly and is still near 670 after 50 years.",
            "ko": "`run=`에 실행 결과를 주면 저량과 유량마다 그 실행의 작은 그래프가 들어가, "
            "구조와 그 구조가 만든 행태를 한 그림에서 볼 수 있다. `baseline=`에 준 기본값 "
            "실행은 회색으로 겹친다. 금리를 0.08로 올리면 균형점이 1,000만원으로 높아진다. 다만 "
            "금리가 상환 비율(0.1)에 가까워 부채가 천천히 다가가므로 50년 뒤에도 670만원 "
            "안팎이다.",
        },
        "code": {
            "en": 'debt.diagram(run=debt.run({"interest_rate": 0.08}), baseline=debt.run())',
            "ko": 'debt.diagram(run=debt.run({"금리": 0.08}), baseline=debt.run())',
        },
    },
    {
        "id": "cld",
        "title": {"en": "Causal loop diagram", "ko": "인과지도와 피드백 루프"},
        "text": {
            "en": "`mn.cld()` reads a qualitative diagram written as arrows with polarities. "
            "`loops()` finds the reinforcing loop R1 between income and consumption and the "
            "balancing loop B1 that comes back through the interest rate with a delay. "
            "`diagram()` puts the variables on a circle, keeps each loop together and marks "
            "the delayed link with two strokes.",
            "ko": "`mn.cld()`는 화살표와 극성으로 적은 정성적 인과지도를 읽는다. `loops()`는 "
            "소득과 소비 사이의 강화 루프 R1과, 금리를 거쳐 지연되어 돌아오는 균형 루프 B1을 "
            "찾는다. `diagram()`은 변수를 원 위에 놓되 같은 루프의 변수를 이웃하게 두고, "
            "지연이 있는 연결에는 두 줄 표시를 그린다.",
        },
        "code": {
            "en": 'cld = mn.cld("""\n'
            "income -> consumption (+)\n"
            "consumption -> income (+)\n"
            "interest_rate -> investment (-)\n"
            "investment -> income (+)\n"
            "income -> interest_rate (+, delay)\n"
            '""")\n'
            "cld.loops()    # R1 income → consumption → income, B1 income → interest_rate → investment → income\n"
            "cld.diagram()",
            "ko": 'cld = mn.cld("""\n'
            "소득 -> 소비 (+)\n"
            "소비 -> 소득 (+)\n"
            "금리 -> 투자 (-)\n"
            "투자 -> 소득 (+)\n"
            "소득 -> 금리 (+, 지연)\n"
            '""")\n'
            "cld.loops()    # R1 소득 → 소비 → 소득, B1 소득 → 금리 → 투자 → 소득\n"
            "cld.diagram()",
        },
    },
    {
        "id": "solow_saving",
        "title": {
            "en": "Solow: the saving rate and consumption per worker",
            "ko": "솔로 모형: 저축률과 1인당 소비",
        },
        "text": {
            "en": "After 150 years consumption per worker is highest at a saving rate of 30%, "
            "equal to the capital share (the golden rule): 1.39 against 1.34 at 20%. Saving "
            "50% leaves less to consume, 1.24.",
            "ko": "150년 뒤 1인당 소비는 저축률이 자본소득분배율과 같은 30%일 때 1.39로 가장 "
            "높다(황금률). 기본값인 20%에서는 1.34다. 반면 저축률을 50%로 올리면 소비는 오히려 "
            "1.24로 줄어든다.",
        },
        "code": {
            "en": 'solow = mn.load("solow_growth")\n'
            'solow.run({"saving_rate": [0.1, 0.2, 0.3, 0.5]}).plot("consumption")',
            "ko": 'solow = mn.load("solow_growth")\n'
            'solow.run({"saving_rate": [0.1, 0.2, 0.3, 0.5]}).plot("consumption")',
        },
    },
    {
        "id": "goodwin_phase",
        "title": {"en": "Goodwin: a phase plot", "ko": "굿윈 모형: 위상 그림"},
        "text": {
            "en": "The wage share and the employment rate move round a closed orbit. High "
            "employment raises wages, higher wages cut profits and investment, and employment "
            "falls again. The orange dot marks the start and the blue dot the end.",
            "ko": "노동소득분배율과 고용률이 닫힌 궤도를 따라 돈다. 고용률이 높으면 임금이 오르고, "
            "임금이 오르면 이윤과 투자가 줄어 고용률이 다시 떨어진다. 궤적은 주황색 점에서 출발해 "
            "파란색 점에서 끝난다.",
        },
        "code": {
            "en": 'goodwin = mn.load("goodwin_cycle")\n'
            'goodwin.run().sd.phase("wage_share", "employment_rate")',
            "ko": 'goodwin = mn.load("goodwin_cycle")\n'
            'goodwin.run().sd.phase("wage_share", "employment_rate")',
        },
    },
    {
        "id": "keen_start",
        "title": {
            "en": "Keen: the starting point decides the outcome",
            "ko": "킨 모형: 출발점이 가르는 결과",
        },
        "text": {
            "en": "From 75% employment the economy settles at the good equilibrium, with "
            "employment near 97%. From 70% the debt ratio grows without limit and employment "
            "collapses to zero. Grasselli and Costa Lima (2012) showed this result.",
            "ko": "같은 방정식이라도 고용률 75%에서 출발하면 고용률 약 97%의 좋은 균형에 자리 "
            "잡는다. 반면 70%에서 출발하면 부채 비율이 끝없이 오르면서 고용률이 0으로 무너진다. "
            "Grasselli·Costa Lima(2012)가 보인 결과다.",
        },
        "code": {
            "en": 'keen = mn.load("keen_minsky")\n'
            'keen.run({"initial_employment": [0.75, 0.70]}).plot("employment_rate")',
            "ko": 'keen = mn.load("keen_minsky")\n'
            'keen.run({"initial_employment": [0.75, 0.70]}).plot("employment_rate")',
        },
    },
    {
        "id": "population_fit",
        "title": {
            "en": "Calibration: Korea's population, 1960–2024",
            "ko": "보정: 1960~2024년 한국 인구",
        },
        "text": {
            "en": "The logistic model's parameters fitted to World Bank data. The line is the "
            "simulation and the dots are the observations; R² is 0.9994.",
            "ko": "로지스틱 모형의 매개변수를 세계은행 인구 자료에 맞췄다. 선은 시뮬레이션이고 "
            "점은 관측값이며, R²는 0.9994다.",
        },
        "code": POPULATION,
    },
    {
        "id": "population_fan",
        "title": {"en": "Monte Carlo projection: a fan chart", "ko": "몬테카를로 전망: 팬 차트"},
        "text": {
            "en": "300 runs to 2060 draw the growth rate and the capacity from normal "
            "distributions around the estimates. The line is the median and the bands hold the "
            "central 50% and 90% of the runs. The median population in 2060 is {median_en}.",
            "ko": "성장률과 수용 한계를 추정값 주변의 정규분포에서 뽑아 2060년까지 300번 실행했다. "
            "선은 중앙값이고, 띠는 실행의 가운데 50%와 90%가 지나는 구간이다. 2060년 인구의 "
            "중앙값은 {median_ko}이다.",
        },
        "code": {
            "en": "proj = pop.copy()\n"
            "proj.set(**fit.params)\n"
            "ens = proj.monte_carlo({\n"
            '    "growth_rate": ("normal", fit.params["growth_rate"], 0.004),\n'
            '    "capacity": ("normal", fit.params["capacity"], 2e6),\n'
            "}, n=300, stop=2060)\n"
            'ens.plot("population")',
            "ko": "proj = pop.copy()\n"
            "proj.set(**fit.params)\n"
            "ens = proj.monte_carlo({\n"
            '    "성장률": ("normal", fit.params["성장률"], 0.004),\n'
            '    "수용_한계": ("normal", fit.params["수용_한계"], 2e6),\n'
            "}, n=300, stop=2060)\n"
            'ens.plot("인구")',
        },
    },
    {
        "id": "retirement_crash",
        "title": {
            "en": "Retirement wealth: when the crash comes",
            "ko": "은퇴 자산: 폭락 시점에 따른 차이",
        },
        "text": {
            "en": "In both runs the return is −35% in the crash year, and five years of rebound "
            "bring the six-year return back to the no-crash path; only the age at the crash "
            "differs. With the crash at 45, 156.8 million won (15,679 in units of "
            "10,000 won) is left at 95. With the crash at 61, right after retirement, the money "
            "runs out at 89.",
            "ko": "두 실행 모두 폭락한 해의 수익률이 −35%이고, 이어지는 5년의 반등으로 6년 누적 "
            "수익률은 폭락이 없을 때와 같아진다. 다른 것은 폭락 시점뿐이다. 폭락이 45세에 오면 "
            "95세에도 1억5,679만원이 남지만, 은퇴 직후인 61세에 오면 89세에 자산이 바닥난다.",
        },
        "code": {
            "en": 'retire = mn.load("retirement_wealth")\n'
            'retire.run({"crash_age": [45, 61]}).plot("wealth")',
            "ko": 'retire = mn.load("retirement_wealth")\n'
            'retire.run({"crash_age": [45, 61]}).plot("wealth")',
        },
    },
]


STUDIO = {
    "en": """## Studio: the model in the browser

`m.studio()`, or `moniac studio <model>` in a terminal, opens the model in a page served
from your own computer (127.0.0.1; nothing leaves the machine). Every constant has a
slider in the diagram, and moving one re-runs the model at once and redraws every small
graph against the default run in grey. The play button fills the stocks and runs the
flows over time. Clicking a variable shows its chart, its equation and the variables
that drive it, and hovering a loop in the list highlights it in the diagram. A run can
be kept for comparison, a thought experiment from the model file set with one click, and
variables dragged to new places and the layout saved next to the model file.

```python
st = mn.load("stock_management").studio()   # opens http://127.0.0.1:8765
st.stop()
```

![moniac studio](assets/studio.png)
""",
    "ko": """## 스튜디오: 브라우저에서 보는 모형

`m.studio()`나 터미널의 `moniac studio <모형>`은 모형을 내 컴퓨터에서 띄운 페이지
(127.0.0.1)로 연다. 자료는 컴퓨터 밖으로 나가지 않는다. 구조도의 상수마다 슬라이더가 붙어
있어 하나를 움직이면 모형을 곧바로 다시 실행하고, 변수마다 들어 있는 작은 그래프를 회색 기본값
실행과 겹쳐 다시 그린다. 재생 버튼을 누르면 시간이 흐르면서 저량이 차오르고 유량이 흐른다.

변수를 누르면 그래프, 방정식, 그 변수를 움직이는 변수가 나오고, 목록의 피드백 루프에 마우스를
올리면 구조도에서 그 루프가 강조된다. 비교할 실행을 고정해 둘 수 있고, 모형 파일에 적힌 사고실험을
한 번에 적용할 수 있다. 변수를 끌어 자리를 옮긴 뒤 배치를 모형 파일 옆에 저장할 수도 있다.

```python
st = mn.load("stock_management").studio()   # http://127.0.0.1:8765 가 열린다
st.stop()
```

![moniac 스튜디오](assets/studio.png)
""",
}

STALE: list[str] = []


def run_code(code: str, ns: dict):
    """Run ``code`` like a notebook cell and return the value of its last expression."""
    tree = ast.parse(code)
    last = tree.body.pop() if tree.body and isinstance(tree.body[-1], ast.Expr) else None
    exec(compile(tree, "<gallery>", "exec"), ns)  # noqa: S102 - our own example code
    if last is None:
        return None
    return eval(compile(ast.Expression(last.value), "<gallery>", "eval"), ns)  # noqa: S307


def figure_of(value) -> Figure:
    if isinstance(value, Explorer):
        return value.figure
    if isinstance(value, Figure):
        return value
    if isinstance(value, np.ndarray):
        return value.flat[0].figure
    if hasattr(value, "figure"):
        return value.figure
    raise TypeError(f"an example must end by drawing a chart or a diagram, not {type(value)}")


def _millions(value: float, lang: str) -> str:
    if lang == "ko":
        return f"{value / 1e4:,.0f}만 명"
    return f"{value / 1e6:.1f} million"


def build(lang: str, write_images: bool) -> str:
    """Run the examples in ``lang``; save the images and return the page."""
    mn.set_lang(lang)
    ns: dict = {}
    run_code(SETUP[lang], ns)
    folder = ROOT / "docs" / lang / "assets" / "gallery"
    stale: list[str] = []
    if write_images:
        folder.mkdir(parents=True, exist_ok=True)
        for old in [*folder.glob("*.png"), *folder.glob("*.svg")]:
            old.unlink()
    parts = [HEADER[lang], f"```python\n{SETUP[lang]}\n```\n"]
    for i, example in enumerate(EXAMPLES, 1):
        value = run_code(example["code"][lang], ns)
        text = example["text"][lang]
        if "{median_" in text:
            median = float(ns["ens"].quantiles(ns["pop"].stocks[0]).loc[2060, 0.5])
            text = text.format(median_en=_millions(median, "en"), median_ko=_millions(median, "ko"))
        title = example["title"][lang]
        parts.append(f"## {i}. {title}\n\n{text}\n\n```python\n{example['code'][lang]}\n```\n")
        if isinstance(value, Diagram):
            parts.append(value.to_markdown() + "\n")
        elif isinstance(value, Sketch):
            name = f"{i:02d}_{example['id']}.svg"
            if write_images:
                value.save(folder / name)
            else:
                target = folder / name
                # saved outside the folder that is checked, so that two checks at the
                # same time do not meet
                with tempfile.TemporaryDirectory() as scratch:
                    fresh = Path(scratch) / name
                    value.save(fresh)
                    if not target.exists() or target.read_bytes() != fresh.read_bytes():
                        stale.append(str(target.relative_to(ROOT)))
            parts.append(f"![{title}](assets/gallery/{name})\n")
        else:
            name = f"{i:02d}_{example['id']}.png"
            if write_images:
                figure_of(value).savefig(
                    folder / name, dpi=DPI, facecolor="white", metadata={"Software": None}
                )
            parts.append(f"![{title}](assets/gallery/{name})\n")
        plt.close("all")
    parts.append(STUDIO[lang])
    mn.set_lang("en")
    STALE.extend(stale)
    return "\n".join(parts)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="fail if a page is out of date")
    args = parser.parse_args()
    os.chdir(ROOT)
    stale = []
    for lang in ("en", "ko"):
        page = build(lang, write_images=not args.check)
        target = ROOT / "docs" / lang / "gallery.md"
        if args.check:
            if not target.exists() or target.read_text(encoding="utf-8") != page:
                stale.append(str(target.relative_to(ROOT)))
        else:
            target.write_text(page, encoding="utf-8")
            print("wrote", target.relative_to(ROOT))
    stale += STALE
    if stale:
        print("out of date (run scripts/make_gallery.py):", ", ".join(stale))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
