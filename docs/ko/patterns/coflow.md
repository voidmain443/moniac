# 공동 흐름

함수: `pt.coflow` · 묶음: 사슬

저량은 사람, 기계, 대출의 수를 센다. 모형에는 그 구성원의 평균 숙련도, 평균 나이, 평균 금리 같은 속성도 필요할 때가 많다. 공동 흐름은 이 속성의 총량을 원래 저량 옆의 두 번째 저량에 담는다. 저량에 들어오는 양은 자신의 속성을 총량에 더하고, 나가는 양은 그때의 평균만큼 총량에서 덜어 낸다.

평균은 총량을 저량으로 나눈 값이다. 평균은 저량이 교체되는 속도로 유입분의 속성에 다가간다. 그래서 천천히 교체되는 저량은 예전 구성을 오래 유지한다. 저량과 그 유량은 사용자의 모형에 그대로 있고, 이 구조는 입력 포트로 그 값을 읽는다.

## 모형에 더하기

```python
import moniac as mn
from moniac import patterns as pt

m = mn.Model("workforce", stop=40, dt=0.125, method="rk4", time_unit="year")
staff = m.stock("staff", 100, unit="people")
tenure = m.const("tenure", 10, unit="year")
hiring = m.flow("hiring", 10 + mn.step(20, 5), target=staff, unit="people/year")
leaving = m.flow("leaving", staff / tenure, source=staff, unit="people/year")
rookie = m.const("rookie_skill", 0.4, unit="tasks/day")
s = pt.coflow(m, "skill", quantity=staff, inflow=hiring, outflow=leaving,
              inflow_attribute=rookie, initial_average=1, attribute_unit="tasks/day")
m.run()[[staff, s.average]].sd.plot()
```

![공동 흐름의 행태](../assets/patterns/coflow_run.png)

직원 100명이 한 사람당 하루 1건을 처리한다. 5년부터 채용을 연 10명에서 30명으로 늘리는데, 신입은 하루 0.4건을 처리한다. 직원 수는 300명을 향해 늘고, 평균 처리량은 15년에 0.46건, 40년에 0.40건으로 떨어진다. 평균은 이제 직원의 대부분을 이루는 신입의 수준 0.4에 다가간다.

함수와 기본값은 아래와 같다.

```text
pt.coflow(
    model, name,
    quantity,
    inflow,
    outflow,
    inflow_attribute,
    initial_average=None,
    unit="people",
    attribute_unit="skill",
)
```

## 구조

### 인과지도

![공동 흐름: 인과지도](../assets/patterns/coflow_cld.svg)

`skill`의 변수에서 시작하거나 끝나는 인과 연결과, 이 연결이 이루는 피드백 루프를 그렸다. 상수는 그리지 않는다. 이 연결로 이어진 `skill` 밖의 변수(`staff`, `hiring`, `leaving`)도 함께 그렸다.

### 저량-유량도

![공동 흐름: 저량-유량도](../assets/patterns/coflow_sfd.svg)

`m.diagram(expand="skill")`로 모듈 안을 펼친 그림이다. `expand`를 주지 않으면 모듈은 포트가 달린 상자 하나로 그려진다.

## 포트

| 포트 | 방향 | 단위 | 이름표 |
|---|---|---|---|
| `quantity` | 입력 | `people` | 저량의 크기 |
| `inflow` | 입력 | `people/year` | 유입량 |
| `outflow` | 입력 | `people/year` | 유출량 |
| `inflow_attribute` | 입력 | `tasks/day` | 유입분의 속성 |
| `average` | 출력 | `tasks/day` | 평균 속성 |

포트는 모듈의 변수다. 결과와 식에서는 `skill.average`로, 함수가 돌려준 모듈에서는 `s.average`로 쓴다. 단위는 예제의 단위다.

## 식

예제에서 `skill`에 들어간 변수다. 이름은 모듈 안에서 쓰는 대로 적었다. 수로 준 매개변수는 상수가 되므로 `m.run({"skill.initial_average": ...})`로 바꿔 실행할 수 있다.

| 변수 | 종류 | 식 | 단위 | 이름표 |
|---|---|---|---|---|
| `quantity` | 입력 | `staff` | `people` | 저량의 크기 |
| `inflow` | 입력 | `hiring` | `people/year` | 유입량 |
| `outflow` | 입력 | `leaving` | `people/year` | 유출량 |
| `inflow_attribute` | 입력 | `rookie_skill` | `tasks/day` | 유입분의 속성 |
| `initial_average` | 상수 | `1` | `tasks/day` | 초기 평균 속성 |
| `total_attribute` | 저량 | `INTEG(attribute_in - attribute_out, initial_average * quantity)` | `tasks/day*people` | 속성 총량 |
| `average` | 보조변수 | `total_attribute / quantity` | `tasks/day` | 평균 속성 |
| `attribute_in` | 유량 | `inflow * inflow_attribute` | `tasks/day*people/year` | 속성 유입 |
| `attribute_out` | 유량 | `outflow * average` | `tasks/day*people/year` | 속성 유출 |

## 사고실험

교육으로 신입의 처리량을 0.8건으로 두 배 높이면 평균의 하락을 얼마나 막을 수 있는가?

```python
runs = m.run({"rookie_skill": [0.4, 0.8]})
runs.plot(s.average)
```

![공동 흐름 사고실험](../assets/patterns/coflow_experiment.png)

3분의 2를 막는다. 실행이 끝날 때 평균은 0.80건으로, 교육이 없을 때의 0.40건보다 높다. 예전 평균 1과의 차이는 유입분과의 차이가 기존 직원에 섞여 옅어진 것이므로, 1에서 신입의 처리량을 뺀 값에 비례한다.

## 참고문헌

- Sterman, J. D. (2000). Business dynamics: Systems thinking and modeling for a complex world. Irwin/McGraw-Hill.
- Hines, J. (2005). Molecules of structure: Building blocks for system dynamics models (Version 2.02). LeapTec and Ventana Systems.

API 레퍼런스: [`pt.coflow`](../reference/patterns.md#moniac.patterns.coflow). [구조 카탈로그](index.md)로 돌아가기.
