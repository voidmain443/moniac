# 재고 관리

함수: `pt.stock_management` · 묶음: 의사결정

채우는 데 시간이 걸리는 재고를 목표 수준으로 유지하려면 저량 두 개를 관리해야 한다. 하나는 재고이고, 다른 하나는 주문했지만 아직 도착하지 않은 물량인 공급선이다. 이 구조의 주문은 세 부분의 합이다. 기대 수요, 목표 재고와 실제 재고의 차이 가운데 일부, 그리고 공급선의 차이 가운데 일부에 `supply_line_weight`를 곱한 값이다. 두 차이가 각각 균형 루프를 만든다. 재고를 거치는 루프에는 조달 지연이 들어 있는데, 지연이 있는 균형 루프는 세게 조정할수록 진동한다. 공급선을 거치는 루프에는 지연이 없어 이 진동을 줄인다. 이미 주문해 둔 물량을 다시 주문하지 않게 하기 때문이다.

여러 단계가 이어지면 한 단계의 주문이 다음 단계의 수요가 되므로, 뒤 단계일수록 고객이 일으킨 것보다 큰 변동을 겪는다. 예제는 맥주 게임의 공급망으로, 네 단계를 `orders`로 이었다.

## 모형에 더하기

```python
import moniac as mn
from moniac import patterns as pt

m = mn.Model("beer_game", stop=40, dt=0.25, time_unit="week")
incoming = m.aux("customer_demand", 4 + mn.step(4, 5), unit="cases/week")
stages = []
for name in ["retailer", "wholesaler", "distributor", "factory"]:
    s = pt.stock_management(m, name, demand=incoming, delay=2, adjustment_time=4)
    stages.append(s)
    incoming = s.orders              # 다음 단계는 이 단계의 주문을 수요로 받는다
m.run()[[stage.inventory for stage in stages]].sd.plot()
```

![재고 관리의 행태](../assets/patterns/stock_management_run.png)

5주부터 고객 주문이 주당 4상자에서 8상자로 늘어난다. 주문의 정점은 소매점이 주당 8.7상자, 공장이 10.0상자로, 단계를 거칠수록 변동이 커진다. 공장의 재고는 6.2상자까지 줄고, 네 단계의 재고가 모두 목표 12상자에서 반 상자 안으로 돌아오는 때는 32주다.

함수와 기본값은 아래와 같다.

```text
pt.stock_management(
    model, name,
    demand,
    delay=2,
    adjustment_time=4,
    desired_inventory=12,
    expectation_time=2,
    supply_line_weight=1,
    shipment_time=1,
    unit="cases",
)
```

## 구조

### 인과지도

![재고 관리: 인과지도](../assets/patterns/stock_management_cld.svg)

`retailer`의 변수에서 시작하거나 끝나는 인과 연결과, 이 연결이 이루는 피드백 루프를 그렸다. 상수는 그리지 않는다. 이 연결로 이어진 `retailer` 밖의 변수(`customer_demand`, `wholesaler.demand`)도 함께 그렸다.

### 저량-유량도

![재고 관리: 저량-유량도](../assets/patterns/stock_management_sfd.svg)

`m.diagram(expand="retailer")`로 모듈 안을 펼친 그림이다. `expand`를 주지 않으면 모듈은 포트가 달린 상자 하나로 그려진다.

## 포트

| 포트 | 방향 | 단위 | 이름표 |
|---|---|---|---|
| `demand` | 입력 | `cases/week` | 수요 |
| `orders` | 출력 | `cases/week` | 주문 |
| `inventory` | 출력 | `cases` | 재고 |

포트는 모듈의 변수다. 결과와 식에서는 `retailer.orders`로, 함수가 돌려준 모듈에서는 `s.orders`로 쓴다. 단위는 예제의 단위다.

## 식

예제에서 `retailer`에 들어간 변수다. 이름은 모듈 안에서 쓰는 대로 적었다. 수로 준 매개변수는 상수가 되므로 `m.run({"retailer.delay": ...})`로 바꿔 실행할 수 있다.

| 변수 | 종류 | 식 | 단위 | 이름표 |
|---|---|---|---|---|
| `demand` | 입력 | `customer_demand` | `cases/week` | 수요 |
| `delay` | 상수 | `2` | `week` | 조달 지연 |
| `adjustment_time` | 상수 | `4` | `week` | 조정 시간 |
| `desired_inventory` | 상수 | `12` | `cases` | 목표 재고 |
| `expectation_time` | 상수 | `2` | `week` | 기대 형성 시간 |
| `supply_line_weight` | 상수 | `1` | `1` | 공급선 가중치 |
| `shipment_time` | 상수 | `1` | `week` | 최소 출고 시간 |
| `expected_demand` | 보조변수 | `SMOOTH(demand, expectation_time)` | `cases/week` | 기대 수요 |
| `desired_supply_line` | 보조변수 | `expected_demand * delay` | `cases` | 목표 공급선 |
| `inventory` | 저량 | `INTEG(acquisitions - shipments, desired_inventory)` | `cases` | 재고 |
| `supply_line` | 저량 | `INTEG(orders - acquisitions, desired_supply_line)` | `cases` | 공급선 |
| `orders` | 유량 | `MAX(0, expected_demand + (desired_inventory - inventory) / adjustment_time + supply_line_weight * (desired_supply_line - supply_line) / adjustment_time)` | `cases/week` | 주문 |
| `acquisitions` | 유량 | `supply_line / delay` | `cases/week` | 입고 |
| `shipments` | 유량 | `MIN(demand, inventory / shipment_time)` | `cases/week` | 출고 |

## 사고실험

소매점이 주문한 물건이 2주, 4주, 8주 뒤에 도착한다면 공장이 받는 주문은 어떻게 달라지는가?

```python
runs = m.run({"retailer.delay": [2, 4, 8]})
runs.plot("factory.orders")
```

![재고 관리 사고실험](../assets/patterns/stock_management_experiment.png)

공장의 주문 정점은 각각 주당 10.0, 10.4, 11.5상자다. 소매점의 지연이 길면 수요가 늘어난 뒤 채워야 할 공급선도 길어진다. 뒤의 세 단계는 자기 구간에서 달라진 것이 없는데도 이 추가 주문을 더 키워서 전달한다.

## 참고문헌

- Sterman, J. D. (1989). Modeling managerial behavior: Misperceptions of feedback in a dynamic decision making experiment. Management Science, 35(3), 321–339. https://doi.org/10.1287/mnsc.35.3.321
- Sterman, J. D. (2000). Business dynamics: Systems thinking and modeling for a complex world. Irwin/McGraw-Hill.

API 레퍼런스: [`pt.stock_management`](../reference/patterns.md#moniac.patterns.stock_management). [구조 카탈로그](index.md)로 돌아가기.
