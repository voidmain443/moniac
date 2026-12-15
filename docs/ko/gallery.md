# 시각화 예제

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

```python
import moniac as mn
mn.set_lang("ko")
```

## 1. 시간 그래프와 균형점

가계 부채 모형을 한 번 실행한 결과다. 부채는 400만원으로 다가가고, 점선은 `equilibrium()`으로 구한 균형점이다. 세로축 이름에는 모형에 적은 단위가 붙는다.

```python
debt = mn.parse("""
저량 부채 = 100 [만원]
유량 신규_대출: -> 부채 = 대출_규모 [만원/년]
유량 이자: -> 부채 = 부채 * 금리 [만원/년]
유량 상환: 부채 -> = 부채 / 만기 [만원/년]
상수 대출_규모 = 20 [만원/년]
상수 금리 = 0.05 [1/년]
상수 만기 = 10 [년]
@sim stop=50 dt=0.25 time_unit=년
""")
eq = debt.equilibrium()
debt.run().sd.plot(reference={"균형점": eq.stocks["부채"]})
```

![시간 그래프와 균형점](assets/gallery/01_debt_run.png)

## 2. 사고실험: 금리 네 가지

매개변수에 값 목록을 주면 값마다 한 번씩, 벡터 계산 한 번으로 실행한다. 금리가 상환 비율(1/만기 = 0.1)보다 낮으면 부채는 균형점으로 다가가는데, 금리가 높을수록 균형점이 높고 도달도 느리다. 반면 금리가 12%면 이자가 만드는 강화 루프가 지배해 부채가 멈추지 않고 늘어난다.

```python
runs = debt.run({"금리": [0.03, 0.06, 0.09, 0.12]})
runs.plot("부채")
```

![사고실험: 금리 네 가지](assets/gallery/02_debt_rates.png)

## 3. 슬라이더로 하는 사고실험

`explore()`는 상수마다 슬라이더를 만든다. Jupyter에서 슬라이더를 움직이면 모형을 다시 실행하고, 회색으로 남긴 기본값 실행 위에 새 결과를 그린다. 그림은 금리 슬라이더를 0.12로 옮겼을 때의 그래프이고, `set()`은 같은 일을 코드로 한다.

```python
ex = debt.explore(watch=["부채", "이자"])
ex                  # Jupyter에서는 슬라이더와 그래프가 나타난다
ex.set(금리=0.12)   # 금리 슬라이더를 0.12로 옮긴 것과 같다
```

![슬라이더로 하는 사고실험](assets/gallery/03_debt_explore.png)

## 4. 저량-유량도

`diagram()`은 Vensim, Stella와 같은 표기법으로 모형을 그린다. 저량은 상자, 유량은 밸브가 달린 파이프이고, 유량이 모형 경계를 넘는 곳에는 구름을 그린다. 정보 연결은 + 또는 − 극성을 붙인 곡선 화살표다. 강화 루프에는 R, 균형 루프에는 B 표시를 달고, 표시의 화살표는 루프가 도는 방향을 따른다. 그림은 SVG라서 Jupyter와 VS Code에서 바로 보이고 `save()`로 파일에 저장할 수 있다. 이전 버전의 Mermaid 문법이 필요하면 `style="mermaid"`를 준다.

```python
debt.diagram()
```

![저량-유량도](assets/gallery/04_debt_diagram.svg)

## 5. 구조도 안에 그린 실행 결과

`run=`에 실행 결과를 주면 저량과 유량마다 그 실행의 작은 그래프가 들어가, 구조와 그 구조가 만든 행태를 한 그림에서 볼 수 있다. `baseline=`에 준 기본값 실행은 회색으로 겹친다. 금리를 0.08로 올리면 균형점이 1,000만원으로 높아진다. 다만 금리가 상환 비율(0.1)에 가까워 부채가 천천히 다가가므로 50년 뒤에도 670만원 안팎이다.

```python
debt.diagram(run=debt.run({"금리": 0.08}), baseline=debt.run())
```

![구조도 안에 그린 실행 결과](assets/gallery/05_debt_diagram_run.svg)

## 6. 인과지도와 피드백 루프

`mn.cld()`는 화살표와 극성으로 적은 정성적 인과지도를 읽는다. `loops()`는 소득과 소비 사이의 강화 루프 R1과, 금리를 거쳐 지연되어 돌아오는 균형 루프 B1을 찾는다. `diagram()`은 변수를 원 위에 놓되 같은 루프의 변수를 이웃하게 두고, 지연이 있는 연결에는 두 줄 표시를 그린다.

```python
cld = mn.cld("""
소득 -> 소비 (+)
소비 -> 소득 (+)
금리 -> 투자 (-)
투자 -> 소득 (+)
소득 -> 금리 (+, 지연)
""")
cld.loops()    # R1 소득 → 소비 → 소득, B1 소득 → 금리 → 투자 → 소득
cld.diagram()
```

![인과지도와 피드백 루프](assets/gallery/06_cld.svg)

## 7. 솔로 모형: 저축률과 1인당 소비

150년 뒤 1인당 소비는 저축률이 자본소득분배율과 같은 30%일 때 1.39로 가장 높다(황금률). 기본값인 20%에서는 1.34다. 반면 저축률을 50%로 올리면 소비는 오히려 1.24로 줄어든다.

```python
solow = mn.load("solow_growth")
solow.run({"saving_rate": [0.1, 0.2, 0.3, 0.5]}).plot("consumption")
```

![솔로 모형: 저축률과 1인당 소비](assets/gallery/07_solow_saving.png)

## 8. 굿윈 모형: 위상 그림

노동소득분배율과 고용률이 닫힌 궤도를 따라 돈다. 고용률이 높으면 임금이 오르고, 임금이 오르면 이윤과 투자가 줄어 고용률이 다시 떨어진다. 궤적은 주황색 점에서 출발해 파란색 점에서 끝난다.

```python
goodwin = mn.load("goodwin_cycle")
goodwin.run().sd.phase("wage_share", "employment_rate")
```

![굿윈 모형: 위상 그림](assets/gallery/08_goodwin_phase.png)

## 9. 킨 모형: 출발점이 가르는 결과

같은 방정식이라도 고용률 75%에서 출발하면 고용률 약 97%의 좋은 균형에 자리 잡는다. 반면 70%에서 출발하면 부채 비율이 끝없이 오르면서 고용률이 0으로 무너진다. Grasselli·Costa Lima(2012)가 보인 결과다.

```python
keen = mn.load("keen_minsky")
keen.run({"initial_employment": [0.75, 0.70]}).plot("employment_rate")
```

![킨 모형: 출발점이 가르는 결과](assets/gallery/09_keen_start.png)

## 10. 보정: 1960~2024년 한국 인구

로지스틱 모형의 매개변수를 세계은행 인구 자료에 맞췄다. 선은 시뮬레이션이고 점은 관측값이며, R²는 0.9994다.

```python
import pandas as pd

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
fit.plot()
```

![보정: 1960~2024년 한국 인구](assets/gallery/10_population_fit.png)

## 11. 몬테카를로 전망: 팬 차트

성장률과 수용 한계를 추정값 주변의 정규분포에서 뽑아 2060년까지 300번 실행했다. 선은 중앙값이고, 띠는 실행의 가운데 50%와 90%가 지나는 구간이다. 2060년 인구의 중앙값은 5,431만 명이다.

```python
proj = pop.copy()
proj.set(**fit.params)
ens = proj.monte_carlo({
    "성장률": ("normal", fit.params["성장률"], 0.004),
    "수용_한계": ("normal", fit.params["수용_한계"], 2e6),
}, n=300, stop=2060)
ens.plot("인구")
```

![몬테카를로 전망: 팬 차트](assets/gallery/11_population_fan.png)

## 12. 은퇴 자산: 폭락 시점에 따른 차이

두 실행 모두 폭락한 해의 수익률이 −35%이고, 이어지는 5년의 반등으로 6년 누적 수익률은 폭락이 없을 때와 같아진다. 다른 것은 폭락 시점뿐이다. 폭락이 45세에 오면 95세에도 1억5,679만원이 남지만, 은퇴 직후인 61세에 오면 89세에 자산이 바닥난다.

```python
retire = mn.load("retirement_wealth")
retire.run({"crash_age": [45, 61]}).plot("wealth")
```

![은퇴 자산: 폭락 시점에 따른 차이](assets/gallery/12_retirement_crash.png)

## 스튜디오: 브라우저에서 보는 모형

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
