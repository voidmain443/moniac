# 목표 추구

함수: `pt.goal_seeking` · 묶음: 성장과 조정

저량이 목표와 자신의 차이 가운데 일정한 비율만큼 바뀐다. 차이가 크면 빨리, 작으면 천천히 고치므로 저량은 처음에는 빠르게, 갈수록 느리게 목표로 다가가고 목표를 넘지 않는다. 균형 루프의 가장 단순한 형태다. 난방 중인 방의 온도, 채워 넣는 재고, 목표 인원에 맞춰 뽑는 인력이 이렇게 움직인다. 조정 시간 `adjustment_time`은 처음 속도가 그대로 이어진다고 할 때 차이가 모두 메워지는 데 걸리는 시간이다.

## 모형에 더하기

```python
import moniac as mn
from moniac import patterns as pt

m = mn.Model("heating", stop=20, dt=0.25, method="rk4", time_unit="hour")
s = pt.goal_seeking(m, "room", goal=22, initial=10, adjustment_time=3, unit="degrees")
m.run()[[s.state, s.goal]].sd.plot()
```

![목표 추구의 행태](../assets/patterns/goal_seeking_run.png)

방은 10도에서 출발하고 목표는 22도다. 조정 시간 하나(3시간)가 지나면 17.6도로, 차이의 63%가 메워진다. 남은 차이가 5% 아래로 내려가는 때는 조정 시간의 세 배인 9.0시간 뒤다.

함수와 기본값은 아래와 같다.

```text
pt.goal_seeking(
    model, name,
    goal,
    initial=0,
    adjustment_time=5,
    unit="units",
)
```

## 구조

### 인과지도

![목표 추구: 인과지도](../assets/patterns/goal_seeking_cld.svg)

`room`의 변수에서 시작하거나 끝나는 인과 연결과, 이 연결이 이루는 피드백 루프를 그렸다. 상수는 그리지 않는다.

### 저량-유량도

![목표 추구: 저량-유량도](../assets/patterns/goal_seeking_sfd.svg)

`m.diagram(expand="room")`로 모듈 안을 펼친 그림이다. `expand`를 주지 않으면 모듈은 포트가 달린 상자 하나로 그려진다.

## 포트

| 포트 | 방향 | 단위 | 이름표 |
|---|---|---|---|
| `goal` | 입력 | `degrees` | 목표 |
| `state` | 출력 | `degrees` | 상태 |
| `adjustment` | 출력 | `degrees/hour` | 조정량 |

포트는 모듈의 변수다. 결과와 식에서는 `room.state`로, 함수가 돌려준 모듈에서는 `s.state`로 쓴다. 단위는 예제의 단위다.

## 식

예제에서 `room`에 들어간 변수다. 이름은 모듈 안에서 쓰는 대로 적었다. 수로 준 매개변수는 상수가 되므로 `m.run({"room.initial": ...})`로 바꿔 실행할 수 있다.

| 변수 | 종류 | 식 | 단위 | 이름표 |
|---|---|---|---|---|
| `goal` | 입력 | `22` | `degrees` | 목표 |
| `initial` | 상수 | `10` | `degrees` | 초기값 |
| `adjustment_time` | 상수 | `3` | `hour` | 조정 시간 |
| `state` | 저량 | `INTEG(adjustment, initial)` | `degrees` | 상태 |
| `gap` | 보조변수 | `goal - state` | `degrees` | 차이 |
| `adjustment` | 유량 | `gap / adjustment_time` | `degrees/hour` | 조정량 |

## 사고실험

난방이 두 배 세면(조정 시간이 절반이면) 방이 두 배 빨리 따뜻해지는가?

```python
runs = m.run({"room.adjustment_time": [1.5, 3, 6]})
runs.plot(s.state)
```

![목표 추구 사고실험](../assets/patterns/goal_seeking_experiment.png)

그렇다. 조정 시간이 1.5, 3, 6시간일 때 남은 차이가 5% 아래로 내려가는 데 각각 4.5, 9.0, 18.0시간이 걸린다. 언제나 조정 시간의 세 배다. 곡선의 모양은 같고 시간축만 늘어나거나 줄어든다.

## 참고문헌

- Sterman, J. D. (2000). Business dynamics: Systems thinking and modeling for a complex world. Irwin/McGraw-Hill.

API 레퍼런스: [`pt.goal_seeking`](../reference/patterns.md#moniac.patterns.goal_seeking). [구조 카탈로그](index.md)로 돌아가기.
