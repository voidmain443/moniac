# 추세 외삽

함수: `pt.trend_extrapolation` · 묶음: 지연과 기대

성장이 이어진다고 보는 계획 담당자에게는 성장률이 필요한데, 성장률을 읽어 낼 근거는 과거뿐이다. 이 구조는 인지한 현재 값(실제 값을 `perception_time`에 걸쳐 평활한 값)을 기준 값과 비교한다. 기준 값은 인지한 현재 값을 `historical_horizon`에 걸쳐 한 번 더 평활한 값이다. 두 값의 차이를 기준 값과 기간으로 나누면 현재 추세가 나오고, 인지한 추세는 `trend_time`에 걸쳐 이를 따라간다. 예측값은 인지한 현재 값을 이 추세로 늘린 값이다.

변수가 일정한 비율로 성장하면 추세는 정확히 그 성장률에 자리 잡는다. 반면 성장 속도가 바뀌면 추세가 뒤처지므로, 이 추세로 만든 예측은 전환점을 지나쳐 버린다. 내장 함수 `mn.trend`와 `mn.forecast`로 같은 계산을 한 줄에 쓸 수 있다.

## 모형에 더하기

```python
import moniac as mn
from moniac import patterns as pt

m = mn.Model("sales", stop=40, dt=0.125, method="rk4", time_unit="year")
sales = pt.exponential_growth(m, "sales", initial=100, growth_rate=0.05, unit="units")
s = pt.trend_extrapolation(m, "planner", actual=sales.quantity, unit="units")
m.run()[[s.trend]].sd.plot()
```

![추세 외삽의 행태](../assets/patterns/trend_extrapolation_run.png)

판매량은 해마다 5%씩 늘고, 계획 담당자는 처음에 추세가 없다고 본다. 인지한 추세는 4년 뒤 2.0%이고 10.6년에 4.5%를 넘으며, 실행이 끝날 때는 5.00%다.

함수와 기본값은 아래와 같다.

```text
pt.trend_extrapolation(
    model, name,
    actual,
    perception_time=1,
    historical_horizon=4,
    trend_time=1,
    forecast_horizon=1,
    initial_trend=0,
    unit="units",
)
```

## 구조

### 인과지도

![추세 외삽: 인과지도](../assets/patterns/trend_extrapolation_cld.svg)

`planner`의 변수에서 시작하거나 끝나는 인과 연결과, 이 연결이 이루는 피드백 루프를 그렸다. 상수는 그리지 않는다. 이 연결로 이어진 `planner` 밖의 변수(`sales.quantity`)도 함께 그렸다.

### 저량-유량도

![추세 외삽: 저량-유량도](../assets/patterns/trend_extrapolation_sfd.svg)

`m.diagram(expand="planner")`로 모듈 안을 펼친 그림이다. `expand`를 주지 않으면 모듈은 포트가 달린 상자 하나로 그려진다.

## 포트

| 포트 | 방향 | 단위 | 이름표 |
|---|---|---|---|
| `actual` | 입력 | `units` | 실제 값 |
| `trend` | 출력 | `1/year` | 인지한 추세 |
| `forecast` | 출력 | `units` | 예측값 |

포트는 모듈의 변수다. 결과와 식에서는 `planner.trend`로, 함수가 돌려준 모듈에서는 `s.trend`로 쓴다. 단위는 예제의 단위다.

## 식

예제에서 `planner`에 들어간 변수다. 이름은 모듈 안에서 쓰는 대로 적었다. 수로 준 매개변수는 상수가 되므로 `m.run({"planner.perception_time": ...})`로 바꿔 실행할 수 있다.

| 변수 | 종류 | 식 | 단위 | 이름표 |
|---|---|---|---|---|
| `actual` | 입력 | `sales.quantity` | `units` | 실제 값 |
| `perception_time` | 상수 | `1` | `year` | 인지 시간 |
| `historical_horizon` | 상수 | `4` | `year` | 과거 기준 기간 |
| `trend_time` | 상수 | `1` | `year` | 추세 인지 시간 |
| `forecast_horizon` | 상수 | `1` | `year` | 예측 기간 |
| `initial_trend` | 상수 | `0` | `1/year` | 초기 추세 |
| `perceived` | 저량 | `INTEG(perceiving, actual / (1 + perception_time * initial_trend))` | `units` | 인지한 현재 값 |
| `reference` | 저량 | `INTEG(reference_change, perceived / (1 + historical_horizon * initial_trend))` | `units` | 기준 값 |
| `trend` | 저량 | `INTEG(trend_change, initial_trend)` | `1/year` | 인지한 추세 |
| `perceiving` | 유량 | `(actual - perceived) / perception_time` | `units/year` | 인지 변화 |
| `reference_change` | 유량 | `(perceived - reference) / historical_horizon` | `units/year` | 기준 값 변화 |
| `indicated_trend` | 보조변수 | `(perceived - reference) / (reference * historical_horizon)` | `1/year` | 현재 추세 |
| `trend_change` | 유량 | `(indicated_trend - trend) / trend_time` | `1/year/year` | 추세 변화 |
| `forecast` | 보조변수 | `perceived * (1 + trend * (perception_time + forecast_horizon))` | `units` | 예측값 |

## 사고실험

과거를 더 길게 돌아보는 담당자는 추세를 더 빨리 알아내는가, 더 늦게 알아내는가?

```python
runs = m.run({"planner.historical_horizon": [2, 4, 8]})
runs.plot(s.trend)
```

![추세 외삽 사고실험](../assets/patterns/trend_extrapolation_experiment.png)

더 늦게 알아낸다. 과거 기준 기간이 2년, 4년, 8년일 때 인지한 추세가 4.5%를 넘는 때는 각각 7.0년, 10.6년, 17.1년이다. 기간이 길면 더 먼 과거까지 평균하므로 잡음에는 덜 흔들리지만 그만큼 시간이 걸린다.

## 참고문헌

- Sterman, J. D. (1987). Expectation formation in behavioral simulation models. Behavioral Science, 32(3), 190–211. https://doi.org/10.1002/bs.3830320304

API 레퍼런스: [`pt.trend_extrapolation`](../reference/patterns.md#moniac.patterns.trend_extrapolation). [구조 카탈로그](index.md)로 돌아가기.
