# 지수 감소

함수: `pt.exponential_decay` · 묶음: 성장과 조정

저량의 유출량이 저량을 시간 상수로 나눈 값이다. 저량이 줄면 유출량도 함께 줄어들기 때문에 저량은 0에 가까워질 뿐 0이 되지는 않는다. 비어 있는 상태가 목표인 균형 루프 하나다. 혈액에서 빠져나가는 약물, 낡아 가는 기계, 일정한 비율로 해지하는 고객이 이렇게 줄어든다. 시간 상수는 한 단위가 저량에 머무는 평균 시간이며, 저량은 `ln 2 * time_constant`마다 절반이 된다.

## 모형에 더하기

```python
import moniac as mn
from moniac import patterns as pt

m = mn.Model("dose", stop=36, dt=0.25, method="rk4", time_unit="hour")
s = pt.exponential_decay(m, "drug", initial=200, time_constant=6, unit="mg")
m.run()[[s.quantity]].sd.plot()
```

![지수 감소의 행태](../assets/patterns/exponential_decay_run.png)

시간 상수가 6시간이면 반감기는 4.2시간이다. 200mg 가운데 시간 상수 하나가 지난 뒤에는 74mg(37%)이 남고, 36시간 뒤에는 0.5mg이 남는다.

함수와 기본값은 아래와 같다.

```text
pt.exponential_decay(
    model, name,
    initial=100,
    time_constant=10,
    unit="units",
)
```

## 구조

### 인과지도

![지수 감소: 인과지도](../assets/patterns/exponential_decay_cld.svg)

`drug`의 변수에서 시작하거나 끝나는 인과 연결과, 이 연결이 이루는 피드백 루프를 그렸다. 상수는 그리지 않는다.

### 저량-유량도

![지수 감소: 저량-유량도](../assets/patterns/exponential_decay_sfd.svg)

`m.diagram(expand="drug")`로 모듈 안을 펼친 그림이다. `expand`를 주지 않으면 모듈은 포트가 달린 상자 하나로 그려진다.

## 포트

| 포트 | 방향 | 단위 | 이름표 |
|---|---|---|---|
| `quantity` | 출력 | `mg` | 수량 |
| `decay` | 출력 | `mg/hour` | 감소량 |

포트는 모듈의 변수다. 결과와 식에서는 `drug.quantity`로, 함수가 돌려준 모듈에서는 `s.quantity`로 쓴다. 단위는 예제의 단위다. 이 구조에는 입력 포트가 없고, 매개변수가 행태를 정한다.

## 식

예제에서 `drug`에 들어간 변수다. 이름은 모듈 안에서 쓰는 대로 적었다. 수로 준 매개변수는 상수가 되므로 `m.run({"drug.initial": ...})`로 바꿔 실행할 수 있다.

| 변수 | 종류 | 식 | 단위 | 이름표 |
|---|---|---|---|---|
| `initial` | 상수 | `200` | `mg` | 초기값 |
| `time_constant` | 상수 | `6` | `hour` | 시간 상수 |
| `quantity` | 저량 | `INTEG(- decay, initial)` | `mg` | 수량 |
| `decay` | 유량 | `quantity / time_constant` | `mg/hour` | 감소량 |
| `half_life` | 보조변수 | `LN(2) * time_constant` | `hour` | 반감기 |

## 사고실험

약물이 두 배 빨리 빠져나갈 때와 절반 속도로 빠져나갈 때, 12시간 뒤에 얼마가 남는가?

```python
runs = m.run({"drug.time_constant": [3, 6, 12]})
runs.plot(s.quantity)
```

![지수 감소 사고실험](../assets/patterns/exponential_decay_experiment.png)

시간 상수가 3, 6, 12시간일 때 각각 4mg, 27mg, 74mg이 남는다. 12시간은 시간 상수의 네 배, 두 배, 한 배이고, 시간 상수 하나가 지날 때마다 37%가 남는다.

## 참고문헌

- Sterman, J. D. (2000). Business dynamics: Systems thinking and modeling for a complex world. Irwin/McGraw-Hill.

API 레퍼런스: [`pt.exponential_decay`](../reference/patterns.md#moniac.patterns.exponential_decay). [구조 카탈로그](index.md)로 돌아가기.
