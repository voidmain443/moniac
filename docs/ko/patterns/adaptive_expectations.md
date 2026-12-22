# 적응적 기대

함수: `pt.adaptive_expectations` · 묶음: 지연과 기대

적응적 기대에서는 사람들이 지금까지 본 값을 기대값으로 삼고, 오차가 생길 때마다 그 일부만큼 기대를 고친다. 식은 1차 정보 지연과 같고, 이름은 저량이 무엇을 나타내는지를 말한다. 기대 인플레이션, 기대 수요, 기대 가격이 그 예다.

모형에서는 두 가지 성질이 중요하다. 변화가 한 번 일어나 그대로 유지되면 기대는 새 값에 도달한다. 반면 변수가 계속 오르는 동안에는 기대가 실제보다 낮게 유지되고, 그 차이는 단위 시간당 상승 폭에 `adjustment_time`을 곱한 값이다. 추세가 이어지는 한 기대는 같은 방향으로 계속 틀린다.

## 모형에 더하기

```python
import moniac as mn
from moniac import patterns as pt

m = mn.Model("inflation", stop=40, dt=0.125, method="rk4", time_unit="year")
rise = m.const("rise", 0.5, unit="points/year")
inflation = m.aux("inflation", 2 + rise * mn.ramp(1, 5, 21), unit="points")
s = pt.adaptive_expectations(m, "public", actual=inflation, adjustment_time=3, unit="points")
m.run()[[inflation, s.expected]].sd.plot()
```

![적응적 기대의 행태](../assets/patterns/adaptive_expectations_run.png)

인플레이션이 5년부터 21년까지 해마다 0.5%포인트씩 올라 2%에서 10%가 된다. 기대는 1.5%포인트(0.5에 3년을 곱한 값) 뒤처져 따라가고, 인플레이션이 멈춘 뒤에야 10%에 다가간다. 차이가 0.1%포인트 안으로 들어오는 때는 29년이다.

함수와 기본값은 아래와 같다.

```text
pt.adaptive_expectations(
    model, name,
    actual,
    adjustment_time=4,
    initial=None,
    unit="units",
)
```

## 구조

### 인과지도

![적응적 기대: 인과지도](../assets/patterns/adaptive_expectations_cld.svg)

`public`의 변수에서 시작하거나 끝나는 인과 연결과, 이 연결이 이루는 피드백 루프를 그렸다. 상수는 그리지 않는다. 이 연결로 이어진 `public` 밖의 변수(`inflation`)도 함께 그렸다.

### 저량-유량도

![적응적 기대: 저량-유량도](../assets/patterns/adaptive_expectations_sfd.svg)

`m.diagram(expand="public")`로 모듈 안을 펼친 그림이다. `expand`를 주지 않으면 모듈은 포트가 달린 상자 하나로 그려진다.

## 포트

| 포트 | 방향 | 단위 | 이름표 |
|---|---|---|---|
| `actual` | 입력 | `points` | 실제 값 |
| `expected` | 출력 | `points` | 기대값 |

포트는 모듈의 변수다. 결과와 식에서는 `public.expected`로, 함수가 돌려준 모듈에서는 `s.expected`로 쓴다. 단위는 예제의 단위다.

## 식

예제에서 `public`에 들어간 변수다. 이름은 모듈 안에서 쓰는 대로 적었다. 수로 준 매개변수는 상수가 되므로 `m.run({"public.adjustment_time": ...})`로 바꿔 실행할 수 있다.

| 변수 | 종류 | 식 | 단위 | 이름표 |
|---|---|---|---|---|
| `actual` | 입력 | `inflation` | `points` | 실제 값 |
| `adjustment_time` | 상수 | `3` | `year` | 조정 시간 |
| `expected` | 저량 | `INTEG(revision, actual)` | `points` | 기대값 |
| `error` | 보조변수 | `actual - expected` | `points` | 예측 오차 |
| `revision` | 유량 | `error / adjustment_time` | `points/year` | 기대 수정 |

## 사고실험

조정 시간이 1년, 3년, 6년이면 인플레이션이 오르는 동안 기대는 얼마나 뒤처지는가?

```python
runs = m.run({"public.adjustment_time": [1, 3, 6]})
runs.plot("public.error")
```

![적응적 기대 사고실험](../assets/patterns/adaptive_expectations_experiment.png)

21년에 각각 0.5, 1.5, 2.8%포인트다. 추세가 조정 시간의 몇 배만큼 이어지면 오차는 기울기에 조정 시간을 곱한 값이 된다. 조정 시간이 6년이면 상승이 끝날 때까지도 오차가 3%포인트를 향해 커지는 중이다.

## 참고문헌

- Cagan, P. (1956). The monetary dynamics of hyperinflation. In M. Friedman (Ed.), Studies in the quantity theory of money (pp. 25–117). University of Chicago Press.
- Nerlove, M. (1958). Adaptive expectations and cobweb phenomena. Quarterly Journal of Economics, 72(2), 227–240. https://doi.org/10.2307/1880597

API 레퍼런스: [`pt.adaptive_expectations`](../reference/patterns.md#moniac.patterns.adaptive_expectations). [구조 카탈로그](index.md)로 돌아가기.
