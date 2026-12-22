# 학습 곡선

함수: `pt.learning_curve` · 묶음: 경쟁과 학습

기업은 제품을 많이 만들어 볼수록 다음 한 개를 더 싸게 만든다. 작업자가 일을 익히고 공정이 개선되고 설계가 단순해지기 때문이다. 학습 곡선은 누적 생산량이 두 배가 될 때마다 단위 원가가 일정한 비율(진보율)로 떨어진다는 규칙성을 나타낸다. 누적 생산량은 생산이 채우기만 하고 빠져나가는 것이 없는 저량이어서 원가는 내려가기만 한다. 다만 두 배가 되려면 매번 앞선 때의 두 배를 생산해야 하므로, 시간이 갈수록 원가는 더 느리게 내려간다.

시장 모형에서 이 구조는 강화 루프를 만든다. 원가가 내려가면 가격을 낮출 수 있고, 가격이 낮으면 더 많이 팔리며, 많이 팔릴수록 경험이 빨리 쌓인다.

## 모형에 더하기

```python
import moniac as mn
from moniac import patterns as pt

m = mn.Model("factory", stop=30, dt=0.125, method="rk4", time_unit="year")
output = m.aux("output", 500, unit="units/year")
s = pt.learning_curve(m, "line", production=output, initial_cost=100, progress_ratio=0.8,
                      initial_experience=1000)
m.run()[[s.unit_cost]].sd.plot()
```

![학습 곡선의 행태](../assets/patterns/learning_curve_run.png)

진보율이 80%이고 해마다 500개를 생산하면, 누적 생산량이 1,000개에서 2,000개로 두 배가 되는 2년에 단위 원가가 100달러에서 80달러로 내려간다. 6년에는 64달러가 되고, 30년 뒤에는 41.0달러다.

함수와 기본값은 아래와 같다.

```text
pt.learning_curve(
    model, name,
    production,
    initial_cost=100,
    progress_ratio=0.8,
    initial_experience=1000,
    unit="units",
    cost_unit="USD",
)
```

## 구조

### 인과지도

![학습 곡선: 인과지도](../assets/patterns/learning_curve_cld.svg)

`line`의 변수에서 시작하거나 끝나는 인과 연결과, 이 연결이 이루는 피드백 루프를 그렸다. 상수는 그리지 않는다. 이 연결로 이어진 `line` 밖의 변수(`output`)도 함께 그렸다.

### 저량-유량도

![학습 곡선: 저량-유량도](../assets/patterns/learning_curve_sfd.svg)

`m.diagram(expand="line")`로 모듈 안을 펼친 그림이다. `expand`를 주지 않으면 모듈은 포트가 달린 상자 하나로 그려진다.

## 포트

| 포트 | 방향 | 단위 | 이름표 |
|---|---|---|---|
| `production` | 입력 | `units/year` | 생산량 |
| `unit_cost` | 출력 | `USD/units` | 단위 원가 |
| `experience` | 출력 | `units` | 누적 생산량 |

포트는 모듈의 변수다. 결과와 식에서는 `line.unit_cost`로, 함수가 돌려준 모듈에서는 `s.unit_cost`로 쓴다. 단위는 예제의 단위다.

## 식

예제에서 `line`에 들어간 변수다. 이름은 모듈 안에서 쓰는 대로 적었다. 수로 준 매개변수는 상수가 되므로 `m.run({"line.initial_cost": ...})`로 바꿔 실행할 수 있다.

| 변수 | 종류 | 식 | 단위 | 이름표 |
|---|---|---|---|---|
| `production` | 입력 | `output` | `units/year` | 생산량 |
| `initial_cost` | 상수 | `100` | `USD/units` | 초기 단위 원가 |
| `progress_ratio` | 상수 | `0.8` | `1` | 진보율 |
| `initial_experience` | 상수 | `1000` | `units` | 초기 누적 생산량 |
| `experience` | 저량 | `INTEG(gaining, initial_experience)` | `units` | 누적 생산량 |
| `gaining` | 유량 | `production` | `units/year` | 경험 축적 |
| `learning_exponent` | 보조변수 | `LN(progress_ratio) / LN(2)` | `1` | 학습 지수 |
| `unit_cost` | 보조변수 | `initial_cost * (experience / initial_experience) ** learning_exponent` | `USD/units` | 단위 원가 |

## 사고실험

30년 뒤의 단위 원가를 더 크게 좌우하는 것은 무엇인가? 진보율을 80%에서 70%로 낮추는 것인가, 생산량을 두 배로 늘리는 것인가?

```python
runs = m.run({"line.progress_ratio": [0.7, 0.8, 0.9]})
runs.plot(s.unit_cost)
```

![학습 곡선 사고실험](../assets/patterns/learning_curve_experiment.png)

진보율이다. 진보율이 70%, 80%, 90%일 때 30년 뒤의 원가는 각각 24.0, 41.0, 65.6달러다. 생산량을 두 배로 늘려도 30년 동안 누적 생산량이 한 번 더 두 배가 되는 데 못 미치며, 진보율 80%에서 원가는 33.1달러가 된다.

## 참고문헌

- Wright, T. P. (1936). Factors affecting the cost of airplanes. Journal of the Aeronautical Sciences, 3(4), 122–128. https://doi.org/10.2514/8.155
- Arrow, K. J. (1962). The economic implications of learning by doing. Review of Economic Studies, 29(3), 155–173. https://doi.org/10.2307/2295952

API 레퍼런스: [`pt.learning_curve`](../reference/patterns.md#moniac.patterns.learning_curve). [구조 카탈로그](index.md)로 돌아가기.
