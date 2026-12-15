# 파이썬 가이드

이 페이지는 파이썬에서 moniac을 사용하는 방법을 연구 순서대로 보여 준다. 모형을 가져와 실행하고,
결과를 읽고, 매개변수를 바꾸고, 분석과 실험을 한 뒤 저장하는 순서다. 이 페이지의 예제는 쓴 그대로
실행되며, 테스트가 실제로 돌려 본다. 함수별 인자는 모두 [API 레퍼런스](reference.md)에 있고,
모형 파일의 문법은 [언어 레퍼런스](language.md)에 있다.

```python
import moniac as mn
```

`import moniac`은 NumPy, pandas, 모형 언어만 불러온다. 분석 도구와 차트, 데이터 커넥터는 처음
사용할 때 불러오므로 import가 빠르다.

## 모형 가져오기

모형은 라이브러리, 파일, 텍스트, 파이썬 코드에서 가져올 수 있다.

```python
solow = mn.load("solow_growth")   # 내장 라이브러리의 모형
mn.library.names()                # 라이브러리 모형의 id 목록
```

`mn.load("내_모형.md")`는 모형 파일을 읽고, `mn.load("model.mdl")`은 Vensim 파일을 변환한다.
`mn.parse`는 같은 문법을 문자열에서 읽는다. 키워드와 변수 이름은 한국어로 써도 된다.

```python
재고_모형 = mn.parse("""
저량 재고 = 100 [개]
유량 생산: -> 재고 = (목표_재고 - 재고) / 조정_시간 [개/주]
상수 목표_재고 = 150 [개]
상수 조정_시간 = 4 [주]
@sim stop=30 dt=0.25 time_unit=주
""")
```

파이썬 코드로 만들 수도 있는데, 요소를 더하는 메서드가 모두 모형을 돌려주므로 호출을 이어서 쓰면
된다.

```python
욕조 = (
    mn.Model("욕조", stop=60, dt=0.25, time_unit="분")
    .stock("물", 50, unit="L")
    .flow("유입", 5, target="물", unit="L/분")
    .flow("배수", "물 / 배수_시간", source="물", unit="L/분")
    .const("배수_시간", 10, unit="분")
)
```

## 모형 살펴보기

주피터에서는 모형을 출력하면 변수 표가 나온다. 같은 정보를 데이터로도 꺼낼 수 있다.

```python
solow.variables()       # 변수마다 한 줄: 종류, 식, 단위, 설명
solow.stocks            # ['k']
solow.constants         # 매개변수 이름
solow.params            # 매개변수의 현재 값
solow.units             # 변수별 단위
solow.label("k", "ko")  # 모형 파일에 적힌 한국어 이름표
print(solow.source())   # moniac이 모형에서 만든 파이썬 코드
```

## 실행하기

`run()`은 저장 시점마다 한 행, 변수마다 한 열인 pandas DataFrame을 돌려준다.

```python
df = solow.run()
df.tail()
df["consumption"].iloc[-1]
solow.run(stop=300, dt=0.5, method="rk4")  # 이번 실행에만 다른 시간 설정
solow.check()                              # 단위·구조 문제 목록. 문제가 없으면 []
```

시간 설정은 모형 파일의 `@sim` 줄이나 머리말의 `time:`에서 온다. `method`는 `"euler"`, `"rk2"`,
`"rk4"` 가운데 하나다. 결과 표의 `df.attrs`에는 그 실행의 단위, 이름표, 매개변수가 들어 있다.

## 결과 읽기와 그리기

결과 표에는 `.sd` 접근자가 붙어 있어 시스템 다이내믹스용 도구를 바로 쓸 수 있다.

```python
df.sd.plot()                          # 저량
df.sd.plot(["y", "consumption"])      # 고른 변수
df.sd.phase("k", "y")                 # 한 변수에 대한 다른 변수의 궤적
df.sd.at(42.5)                        # t = 42.5에서 모든 변수의 값(선형 보간)
df.sd.units()
```

`mn.plot`은 같은 차트를 기준선 같은 선택지와 함께 그린다. 단위가 다른 변수는 패널을 나눠 그린다.

```python
mn.plot(df, ["k", "k_star"], reference={"균형점": df["k_star"].iloc[-1]})
```

`mn.set_lang("ko")`를 부르면 차트와 메시지가 한국어로 나온다. `mn.use_korean_font()`는 한글을
그릴 수 있는 글꼴을 찾아 matplotlib에 설정한다.

## 매개변수 바꾸기

`run()`에 넘긴 매개변수는 그 실행에만 적용되고, `set()`은 모형의 기본값을 바꾼다.

```python
solow.run({"saving_rate": 0.3})                       # 값 하나를 바꾼 실행
thrifty = solow.copy("thrifty").set(saving_rate=0.3)  # 기본값을 바꾼 사본
thrifty.params["saving_rate"]
```

매개변수를 시간에 따라 바꾸려면 시간의 함수나 pandas Series를 넘긴다.

```python
policy = solow.run({"saving_rate": lambda t: 0.2 if t < 50 else 0.3})
policy["k"].iloc[-1]
```

`자료`(data) 변수는 실행하는 동안 매 단계 시계열에서 값을 읽는다.

```python
import pandas as pd

가게 = mn.parse("""
자료 수요 [개/주]
저량 보유_재고 = 100 [개]
유량 입고: -> 보유_재고 = 20 [개/주]
유량 판매: 보유_재고 -> = 수요 [개/주]
@sim stop=10 time_unit=주
""")
수요 = pd.Series([20, 20, 30, 30, 30], index=[0, 2, 4, 6, 10])
가게.run(data={"수요": 수요})["보유_재고"].iloc[-1]
```

## 여러 번 한꺼번에 실행하기

값의 목록을 넘기면 앙상블을 실행한다. 모든 실행을 벡터 연산 한 번으로 계산하며, 결과는
`Ensemble`이다.

```python
runs = solow.run({"saving_rate": [0.1, 0.2, 0.3, 0.4]})
runs.final("consumption")      # 실행별 최종값과 그 매개변수
runs.plot("consumption")       # 실행마다 선 하나
runs.run(2)                    # 세 번째 실행을 보통의 결과 표로
```

`monte_carlo`는 분포에서 매개변수를 뽑는다. 분포는 `("uniform", 하한, 상한)`,
`("normal", 평균, 표준편차)`, `("lognormal", mu, sigma)`, `("triangular", 하한, 최빈값, 상한)`,
`("choice", [값들])` 가운데 하나로 쓴다.

```python
mc = solow.monte_carlo(
    {"saving_rate": ("uniform", 0.15, 0.35), "depreciation": ("normal", 0.05, 0.005)},
    n=500,
)
mc.quantiles("y").iloc[-1]                     # 마지막 시점의 5%, 25%, 50%, 75%, 95% 분위수
mc.probability("y", lambda v: v > 2)            # 최종값이 2를 넘는 실행의 비율
mc.sensitivity("y")                            # 매개변수별 순위 상관계수
mc.plot("y")                                   # 부채꼴 차트
mc.to_long().head()                            # pandas나 seaborn에 넘기기 좋은 긴 표
```

한편 `sweep`은 매개변수 하나를 여러 값으로 실행하고, `mn.sample`은 모형을 돌리지 않고 매개변수
조합만 뽑는다.

## 구조: 루프와 그림

```python
solow.loops()              # R1, B1 ...: 루프별 극성, 길이, 경로
solow.links()              # 인과 연결과 극성
solow.diagram()            # 시스템 다이내믹스 표기법의 저량·유량 그림(SVG)
solow.diagram(run=True)    # 변수마다 실행 결과 그래프를 넣은 그림
solow.diagram("cld")       # 같은 모형의 인과지도
```

인과지도는 식 없이 따로 쓸 수도 있다.

```python
금리_지도 = mn.cld("""
금리 -> 투자 (-)
투자 -> 소득 (+)
소득 -> 금리 (+, delay)
""")
금리_지도.loops()
금리_지도.diagram()
```

`m.studio()`는 상수마다 슬라이더가 달리고 시간 재생기가 있는 페이지로 모형을 브라우저에서 연다.
페이지는 이 컴퓨터 안(127.0.0.1)에서만 열리며, 돌려받은 객체로 끌 수 있다.

```python
studio = solow.studio()
studio.url
studio.stop()
```

주피터에서는 `m.explore()`로 차트 아래에 슬라이더를 띄울 수 있다.

## 균형점

```python
eq = solow.equilibrium()
eq                    # <Equilibrium found: k=5.58431; stable>
eq.stocks["k"]
eq.stability          # "stable", "stable, damped oscillation", "unstable" ...
eq.eigenvalues
```

## 사고실험

모형 파일에는 사고실험을 정의해 둘 수 있다. 질문, 바꿀 매개변수, 지켜볼 변수를 적어 두면 기준
실행과 나란히 비교한다.

```python
[e["id"] for e in solow.experiments]
result = solow.experiment("golden_rule")
result.question
result.table()               # 기준 실행과 시나리오의 비교 표
result.plot("consumption")
```

코드에서 시나리오를 직접 정해 비교할 때는 `mn.Experiment`를 쓴다.

```python
ex = mn.Experiment(solow, stop=200)
ex.add("baseline").add("thrifty", saving_rate=0.35).add("spendthrift", saving_rate=0.1)
result = ex.run()
result.table(["k", "consumption"])
result["thrifty"].tail()     # 시나리오 하나의 실행 결과
```

## 데이터에 맞추기

`calibrate`는 관측 자료에 맞도록 상수를 추정한다. 아래 예는 로지스틱 모형을 1960~2024년 한국
인구에 맞춘다. 자료 파일은 저장소에 들어 있다.

```python
data = pd.read_csv("examples/data/korea_population.csv", index_col="year")

population = mn.parse("""
stock population = initial_population [people]
flow net_growth: -> population = growth_rate * population * (1 - population / capacity) [people/year]
const initial_population = 25e6 [people]
const growth_rate = 0.03 [1/year]
const capacity = 55e6 [people]
@sim start=1960 stop=2024 dt=0.25 time_unit=year
""")

fit = mn.calibrate(
    population,
    data,
    {
        "growth_rate": (0.005, 0.1),
        "capacity": (30e6, 100e6),
        "initial_population": (20e6, 30e6),
    },
)
fit.params             # 추정값
fit.stats              # RMSE, MAPE, R², 타일 불일치 통계량
fit.plot()             # 추정한 실행과 자료
```

자료의 인덱스는 모형 시간이나 날짜로 쓰는데, 날짜는 소수 연도로 바꿔 읽는다. 또한 어떤 실행이든
`df.sd.fit(data)`나 `mn.fit_table`로 자료와의 차이를 측정할 수 있다.

데이터 커넥터는 FRED, 세계은행, 한국은행 ECOS, 통계청 KOSIS의 시계열을 pandas Series로 가져온다.
인터넷 연결이 필요하고, ECOS와 KOSIS는 `ECOS_API_KEY`나 `KOSIS_API_KEY`에 무료 키를 넣어야 한다.

```python
gdp = mn.data.fred("GDPC1")                          # 미국 실질 GDP
korea = mn.data.worldbank("SP.POP.TOTL", "KOR")      # 한국 인구
base_rate = mn.data.ecos("722Y001", "M", "202001", "202412", "0101000")  # 한국은행 기준금리
```

## 정책 찾기

`optimize`는 목적을 최소화하거나 최대화하는 상수를 찾는다. 목적은 결과 표를 받는 함수로 주거나,
`"final:consumption"`, `"mean:unemployment"`, `"max:debt_ratio"`, `"sum:cost"`, `"at:2050:CO2"` 같은
문자열로 준다. 솔로 모형에서 장기 소비를 최대화하면 저축률이 자본소득분배율과 같아지는 황금률이 나온다.

```python
best = mn.optimize(solow, "final:consumption", {"saving_rate": (0.05, 0.9)}, maximize=True)
best.params["saving_rate"], solow.params["capital_share"]
```

`backcast`는 미래의 목표에서 거꾸로 정책을 찾는다. 아래 예는 95세에 자산 5,000이 남도록 하는 연간
지출을 찾는다.

```python
plan = mn.load("retirement_wealth")
back = mn.backcast(plan, {"wealth": (95, 5000)}, {"annual_spending": (4000, 9000)})
back.controls
back.achieved
```

`knots=[...]`를 주면 통제 변수가 그 시점들을 지나는 경로로 바뀐다.

## 모형 검증

```python
mn.dt_test(solow)              # 시간 간격을 절반으로 줄여도 결과가 같은지
mn.extreme_conditions(solow)   # 극단적인 매개변수에서 NaN, 무한대, 음수 저량이 나오는지
```

## 한 단계씩 실행하기와 의사결정 게임

`Simulator`는 실행을 몇 단계씩 진행하므로 중간에 정책을 바꿀 수 있다.

```python
sim = solow.simulator()
sim.advance(50)                # 처음 50년
sim.set(saving_rate=0.3)       # t = 50에 정책 변경
history = sim.run_to_end()
sim.changes
```

`DecisionGame`은 기간마다 의사결정을 하나씩 받으며, 결정은 사람·규칙·언어 모형 누구든 내릴 수
있다. 예를 들어 재고 관리 모형에는 게임 설정이 들어 있다.

```python
game = mn.DecisionGame.from_model(mn.load("stock_management"))
game.observation()             # 참가자가 보는 값

def anchor_and_adjust(obs, t):
    gap = 12 - obs["net_inventory"]
    return max(0, obs["customer_demand"] + gap / 2)

game.play(anchor_and_adjust)   # 규칙이 모든 회차를 진행
game.score                     # 누적 비용. 낮을수록 좋다
game.log.head()                # 회차마다 한 행
```

주피터에서는 `game.widget()`으로 직접 해 볼 수 있고, `mn.llm.LLMAgent`를 쓰면 Claude가 게임을
진행한다.

## Claude로 모형 초안 만들기

`mn.llm.generate`는 Claude에게 모형을 요청한 뒤, 답을 읽고 실행하고 단위를 검사한다. 문제가 남으면
고쳐 달라고 다시 보낸다. `pip install "moniac[llm]"`로 설치하고, `ant auth login`으로 로그인하거나
`ANTHROPIC_API_KEY`를 설정해야 한다.

```python
from moniac import llm

draft = llm.generate("가계부채, 주택가격, 소비의 관계")
draft.problems           # 모형을 읽고 실행하고 단위 검사를 통과하면 []
draft.model.loops()
```

## 저장하기

```python
욕조.save("욕조.md")             # 머리말과 sd 블록이 있는 마크다운 문서
print(욕조.to_markdown())
mn.load("욕조.md").run().tail()
```

저장한 파일은 손으로 쓰는 문법과 같으므로 git에 넣어 리뷰할 수 있고, 누구든 다시 읽을 수 있다.

## 주피터

`%load_ext moniac`을 실행하면 셀 매직 두 개가 생긴다. `%%sd`는 셀을 모형으로, `%%cld`는 셀을
인과지도로 읽는다.

```text
%load_ext moniac

%%sd 욕조 --run
저량 물 = 50 [L]
유량 유입: -> 물 = 5 [L/분]
유량 배수: 물 -> = 물 / 10 [L/분]
@sim stop=60 dt=0.25
```

`--run`을 붙이면 모형을 실행해 저량을 그리고, `--diagram`을 붙이면 구조도를 그린다. 슬라이더와
게임에 필요한 추가 패키지는 `pip install "moniac[jupyter]"`로 설치한다.

## 명령줄

`moniac` 명령은 파이썬 코드 없이 쓸 수 있다.

```bash
moniac list                          # 라이브러리 모형 목록
moniac run solow_growth > solow.csv  # 실행 결과를 CSV로
moniac studio solow_growth           # 브라우저에서 스튜디오 열기
moniac studio 내_모형.md --lang ko --port 8800 --no-browser
uvx moniac studio bathtub            # 설치하지 않고 한 번 실행
```

## 오류

moniac이 정의한 오류는 모두 `mn.MoniacError`를 상속하고, 메시지에 문제가 된 변수나 줄을 적는다.

```python
try:
    mn.parse("stock x = y [units]").run()
except mn.MoniacError as error:
    print(type(error).__name__, error)   # UndefinedNameError 'y' is not defined (used in 'x').
```

오류 클래스 전체는 [API 레퍼런스](reference.md#errors)에 있다.
