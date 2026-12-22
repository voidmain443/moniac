# 물질 지연

함수: `pt.material_delay` · 묶음: 지연과 기대

배송 중인 물건, 교육 중인 인력, 건설 중인 건물은 도착하기까지 시간이 걸린다. 물질 지연은 들어온 양을 이어진 저량에 담아 두었다가 나중에 내보낸다. 중간에 사라지거나 생기는 양이 없으므로, 흐름이 안정되면 이동 중인 양은 유입량에 지연 시간을 곱한 값이다.

각 저량은 시간 상수 `delay_time / order`로 비워진다. 저량이 하나이면 유입량이 계단처럼 늘 때 일부가 곧바로 나오고 나머지가 조금씩 뒤따른다. 저량이 많을수록 도착이 지연 시간 근처에 모이고, 차수가 아주 높으면 컨베이어 벨트(`mn.delay_conveyor`)에 가까워진다. 차수는 사용자가 정하는 저량의 개수이며 저량의 이름은 `stage_1`부터 `stage_n`이다. 내장 함수 `mn.delay`는 이 저량들을 드러내지 않고 같은 유출량을 계산한다.

## 모형에 더하기

```python
import moniac as mn
from moniac import patterns as pt

m = mn.Model("shipping", stop=24, dt=0.125, method="rk4", time_unit="week")
orders = m.aux("orders", 10 + mn.step(10, 2), unit="cases/week")
s = pt.material_delay(m, "transit", inflow=orders, delay_time=4, order=3, unit="cases")
m.run()[[orders, s.outflow]].sd.plot()
```

![물질 지연의 행태](../assets/patterns/material_delay_run.png)

2주에 주문이 주당 10상자에서 20상자로 두 배가 된다. 유출량은 5.6주에 증가분의 절반을, 10.4주에 95%를 따라잡는다. 이동 중인 양은 40상자에서 80상자로 늘어난다. 주당 20상자에 4주를 곱한 값이다.

함수와 기본값은 아래와 같다.

```text
pt.material_delay(
    model, name,
    inflow,
    delay_time=4,
    order=3,
    initial=None,
    unit="units",
)
```

## 구조

### 인과지도

![물질 지연: 인과지도](../assets/patterns/material_delay_cld.svg)

`transit`의 변수에서 시작하거나 끝나는 인과 연결과, 이 연결이 이루는 피드백 루프를 그렸다. 상수는 그리지 않는다. 이 연결로 이어진 `transit` 밖의 변수(`orders`)도 함께 그렸다.

### 저량-유량도

![물질 지연: 저량-유량도](../assets/patterns/material_delay_sfd.svg)

`m.diagram(expand="transit")`로 모듈 안을 펼친 그림이다. `expand`를 주지 않으면 모듈은 포트가 달린 상자 하나로 그려진다.

## 포트

| 포트 | 방향 | 단위 | 이름표 |
|---|---|---|---|
| `inflow` | 입력 | `cases/week` | 유입량 |
| `outflow` | 출력 | `cases/week` | 유출량 |
| `in_transit` | 출력 | `cases` | 이동 중인 양 |

포트는 모듈의 변수다. 결과와 식에서는 `transit.outflow`로, 함수가 돌려준 모듈에서는 `s.outflow`로 쓴다. 단위는 예제의 단위다.

## 식

예제에서 `transit`에 들어간 변수다. 이름은 모듈 안에서 쓰는 대로 적었다. 수로 준 매개변수는 상수가 되므로 `m.run({"transit.delay_time": ...})`로 바꿔 실행할 수 있다.

| 변수 | 종류 | 식 | 단위 | 이름표 |
|---|---|---|---|---|
| `inflow` | 입력 | `orders` | `cases/week` | 유입량 |
| `delay_time` | 상수 | `4` | `week` | 지연 시간 |
| `stage_time` | 보조변수 | `delay_time / 3` | `week` | 단계별 지연 시간 |
| `stage_1` | 저량 | `INTEG(entering - transfer_1, inflow * stage_time)` | `cases` | 1단계 |
| `stage_2` | 저량 | `INTEG(transfer_1 - transfer_2, inflow * stage_time)` | `cases` | 2단계 |
| `stage_3` | 저량 | `INTEG(transfer_2 - outflow, inflow * stage_time)` | `cases` | 3단계 |
| `entering` | 유량 | `inflow` | `cases/week` | 진입량 |
| `transfer_1` | 유량 | `stage_1 / stage_time` | `cases/week` | 1단계 이동량 |
| `transfer_2` | 유량 | `stage_2 / stage_time` | `cases/week` | 2단계 이동량 |
| `outflow` | 유량 | `stage_3 / stage_time` | `cases/week` | 유출량 |
| `in_transit` | 보조변수 | `stage_1 + stage_2 + stage_3` | `cases` | 이동 중인 양 |

## 사고실험

지연 시간이 2주, 4주, 8주이면 이동 중인 양은 각각 얼마인가?

```python
runs = m.run({"transit.delay_time": [2, 4, 8]})
runs.plot(s.in_transit)
```

![물질 지연 사고실험](../assets/patterns/material_delay_experiment.png)

실행이 끝날 때 각각 40, 80, 160상자다. 주당 유입량 20상자에 지연 시간을 곱한 값이다. 지연이 길어져도 결국 도착하는 양은 같다. 달라지는 것은 이동 중에 묶여 있는 양과 변화가 드러나기까지 걸리는 시간이다.

## 참고문헌

- Forrester, J. W. (1961). Industrial dynamics. MIT Press.
- Sterman, J. D. (2000). Business dynamics: Systems thinking and modeling for a complex world. Irwin/McGraw-Hill.

API 레퍼런스: [`pt.material_delay`](../reference/patterns.md#moniac.patterns.material_delay). [구조 카탈로그](index.md)로 돌아가기.
