# SIR 전염병

함수: `pt.sir` · 묶음: 확산

닫힌 인구에서 모든 사람은 감수성자, 감염자, 면역을 얻은 회복자 가운데 하나다. 감염은 사람을 첫째 저량에서 둘째 저량으로 옮긴다. 감수성자 한 사람은 단위 시간에 `contact_rate`명을 만나고, 그 가운데 일부가 감염자이며, 감염자와 접촉하면 `infectivity`의 확률로 감염된다. 감염자는 `duration`이 지나면 회복한다. 감염자가 많을수록 더 많이 감염시키므로 감염은 강화 루프이고, 줄어드는 감수성자와 회복은 균형 루프다.

어느 쪽이 지배하는지는 기초감염재생산수 `contact_rate * infectivity * duration`이 정한다. 모두가 감수성자인 인구에서 환자 한 명이 감염시키는 사람 수다. 이 값이 1보다 크면 전염병이 번지고, 감수성자의 비율이 이 값의 역수로 떨어질 때 감염자가 정점에 이르며, 끝까지 감염되지 않는 사람이 남는다.

## 모형에 더하기

```python
import moniac as mn
from moniac import patterns as pt

m = mn.Model("epidemic", stop=300, dt=0.125, method="rk4", time_unit="day")
s = pt.sir(m, "flu", population=1000, contact_rate=6, infectivity=0.05, duration=10)
m.run()[[s.susceptible, s.infectious, s.recovered]].sd.plot()
```

![SIR 전염병의 행태](../assets/patterns/sir_run.png)

기초감염재생산수가 3이면 1,000명 가운데 환자 한 명에서 시작해 38일에 감염자가 301명으로 정점에 이른다. 이때 감수성자는 전체의 3분의 1인 333명이다. 끝까지 감염되지 않는 사람은 59명이다.

함수와 기본값은 아래와 같다.

```text
pt.sir(
    model, name,
    population=1000,
    initial_infectious=1,
    contact_rate=6,
    infectivity=0.05,
    duration=10,
    unit="people",
)
```

## 구조

### 인과지도

![SIR 전염병: 인과지도](../assets/patterns/sir_cld.svg)

`flu`의 변수에서 시작하거나 끝나는 인과 연결과, 이 연결이 이루는 피드백 루프를 그렸다. 상수는 그리지 않는다.

### 저량-유량도

![SIR 전염병: 저량-유량도](../assets/patterns/sir_sfd.svg)

`m.diagram(expand="flu")`로 모듈 안을 펼친 그림이다. `expand`를 주지 않으면 모듈은 포트가 달린 상자 하나로 그려진다.

## 포트

| 포트 | 방향 | 단위 | 이름표 |
|---|---|---|---|
| `susceptible` | 출력 | `people` | 감수성자 |
| `infectious` | 출력 | `people` | 감염자 |
| `recovered` | 출력 | `people` | 회복자 |

포트는 모듈의 변수다. 결과와 식에서는 `flu.susceptible`로, 함수가 돌려준 모듈에서는 `s.susceptible`로 쓴다. 단위는 예제의 단위다. 이 구조에는 입력 포트가 없고, 매개변수가 행태를 정한다.

## 식

예제에서 `flu`에 들어간 변수다. 이름은 모듈 안에서 쓰는 대로 적었다. 수로 준 매개변수는 상수가 되므로 `m.run({"flu.population": ...})`로 바꿔 실행할 수 있다.

| 변수 | 종류 | 식 | 단위 | 이름표 |
|---|---|---|---|---|
| `population` | 상수 | `1000` | `people` | 전체 인구 |
| `initial_infectious` | 상수 | `1` | `people` | 초기 감염자 |
| `contact_rate` | 상수 | `6` | `1/day` | 접촉률 |
| `infectivity` | 상수 | `0.05` | `1` | 감염 확률 |
| `duration` | 상수 | `10` | `day` | 감염 기간 |
| `susceptible` | 저량 | `INTEG(- infection, population - initial_infectious)` | `people` | 감수성자 |
| `infectious` | 저량 | `INTEG(infection - recovery, initial_infectious)` | `people` | 감염자 |
| `recovered` | 저량 | `INTEG(recovery, 0)` | `people` | 회복자 |
| `infection` | 유량 | `contact_rate * infectivity * susceptible * infectious / population` | `people/day` | 감염 |
| `recovery` | 유량 | `infectious / duration` | `people/day` | 회복 |
| `reproduction_number` | 보조변수 | `contact_rate * infectivity * duration` | `1` | 기초감염재생산수 |

## 사고실험

사람들이 접촉을 절반으로 줄이면 감염자의 정점도 절반이 되는가?

```python
runs = m.run({"flu.contact_rate": [3, 6]})
runs.plot(s.infectious)
```

![SIR 전염병 사고실험](../assets/patterns/sir_experiment.png)

절반보다 훨씬 낮아진다. 정점의 감염자가 301명에서 64명으로 줄고, 정점은 38일에서 114일로 늦어진다. 끝까지 감염되지 않는 사람은 59명에서 416명으로 늘어난다. 접촉을 절반으로 줄이면 기초감염재생산수가 3에서 1.5로 내려가 문턱값 1에 가까워지고, 이때는 강화 루프가 회복을 겨우 앞선다.

## 참고문헌

- Kermack, W. O., & McKendrick, A. G. (1927). A contribution to the mathematical theory of epidemics. Proceedings of the Royal Society of London. Series A, 115(772), 700–721. https://doi.org/10.1098/rspa.1927.0118

API 레퍼런스: [`pt.sir`](../reference/patterns.md#moniac.patterns.sir). [구조 카탈로그](index.md)로 돌아가기.
