---
id: stock_management
title: {ko: 재고 관리(맥주 게임의 한 단계), en: Stock management (one stage of the beer game)}
description:
  ko: 주문한 물건이 몇 주 뒤에 도착하는 재고 관리 문제다. 이미 주문해 둔 물량(공급선)을 덜 고려할수록 과잉 주문과 재고 진동이 커진다. 의사결정 게임으로 직접 주문해 볼 수 있다.
  en: An inventory manager whose orders arrive weeks later. The less weight the supply line of orders already placed gets, the larger the over-ordering and the inventory oscillation. Play it yourself as a decision game.
domain: [operations, behavioral, experimental economics]
pattern: {ko: 진동(지연이 있는 목표 추구), en: oscillation (goal seeking with delays)}
time: {start: 0, stop: 40, dt: 0.25, unit: week}
method: euler
game:
  decision: manual_orders
  switch: use_manual_orders
  observe: [net_inventory, supply_line, customer_demand, acquisitions]
  period: 1
  score: total_cost
  minimize: true
labels:
  ko: {net_inventory: 순재고(음수는 미출고), supply_line: 공급선(주문 후 미도착), orders: 주문, acquisitions: 입고, shipments: 출고, total_cost: 누적 비용, cost_accrual: 비용 발생, customer_demand: 고객 수요, expected_demand: 기대 수요, desired_supply_line: 목표 공급선, rule_orders: 의사결정 규칙의 주문량, inventory_cost: 주간 비용, desired_inventory: 목표 재고, acquisition_delay: 조달 지연, expectation_time: 기대 형성 시간, stock_adjustment_time: 재고 조정 시간, supply_line_weight: 공급선 가중치, demand_step: 수요 증가분, holding_cost: 재고 유지 비용, backlog_cost: 미출고 비용, manual_orders: 직접 주문량, use_manual_orders: 직접 주문 여부, initial_demand: 초기 수요}
  en: {net_inventory: Net inventory (negative = backlog), supply_line: Supply line (on order), orders: Orders, acquisitions: Acquisitions, shipments: Shipments, total_cost: Total cost, cost_accrual: Cost accrual, customer_demand: Customer demand, expected_demand: Expected demand, desired_supply_line: Desired supply line, rule_orders: Orders from the decision rule, inventory_cost: Weekly cost, desired_inventory: Desired inventory, acquisition_delay: Acquisition delay, expectation_time: Expectation formation time, stock_adjustment_time: Stock adjustment time, supply_line_weight: Supply line weight, demand_step: Demand increase, holding_cost: Holding cost, backlog_cost: Backlog cost, manual_orders: Manual orders, use_manual_orders: Use manual orders, initial_demand: Initial demand}
references:
  - "Sterman, J. D. (1989). Modeling managerial behavior: Misperceptions of feedback in a dynamic decision making experiment. Management Science, 35(3), 321–339. https://doi.org/10.1287/mnsc.35.3.321"
  - "Sterman, J. D. (1989). Misperceptions of feedback in dynamic decision making. Organizational Behavior and Human Decision Processes, 43(3), 301–335. https://doi.org/10.1016/0749-5978(89)90041-1"
experiments:
  - id: full_pipeline
    question:
      ko: 공급선을 재고와 똑같이 고려하면(가중치 1) 재고 진동과 비용은 얼마나 줄어드나?
      en: If the supply line counts as much as inventory (weight 1), how much do the oscillation and the cost fall?
    params: {supply_line_weight: 1}
    watch: [net_inventory, orders, total_cost]
  - id: patient_manager
    question:
      ko: 재고 차이를 2주가 아니라 6주에 걸쳐 천천히 메우면 비용이 줄어드나?
      en: Does closing inventory gaps over 6 weeks instead of 2 lower the cost?
    params: {stock_adjustment_time: 6}
    watch: [net_inventory, orders, total_cost]
---

# 재고 관리 · Stock management

Sterman(1989)은 맥주 게임 실험에서 참가자의 주문을 "기대 수요 + (목표 재고 − 재고) +
β × (목표 공급선 − 공급선)을 조정 시간으로 나눈 값"이라는 의사결정 규칙으로 설명했다. 대부분의
참가자는 공급선 가중치 β를 1보다 훨씬 작게 두었다. 이미 주문했지만 아직 도착하지 않은 물량을
잊고 다시 주문하기 때문에 재고가 크게 출렁인다. 이 모형의 기본값은 β = 0.3이고, 주문한 물건은
맥주 게임처럼 정확히 4주 뒤에 도착한다. 5주에 고객 수요가 주당 4상자에서 8상자로 늘어나면
순재고가 23상자까지 불어났다가 미출고로 돌아서기를 반복한다. β = 1이면 같은 충격에도 재고가
목표치 12상자를 넘지 않는다. 순재고가 음수이면 미출고 주문이 쌓인 것이다.

`mn.DecisionGame.from_model(model)`로 같은 모형을 게임으로 만들면 의사결정 규칙 대신 매주 직접
주문량을 정할 수 있다. 사람, 규칙, LLM 에이전트의 누적 비용을 같은 조건에서 비교할 수 있다.

Sterman (1989) described the orders of beer-game players with a decision rule: expected demand
plus the inventory gap plus β times the supply-line gap, divided by an adjustment time. Most
players gave the supply line a weight β far below 1: they forgot orders already placed and
ordered again, which made inventory swing widely. The default here is β = 0.3, and orders arrive
exactly four weeks later, as in the beer game. When customer demand rises from 4 to 8 cases a
week in week 5, net inventory swings up to 23 cases and back into backlog several times; with
β = 1 the same shock never pushes inventory above its target of 12. Negative net inventory is
a backlog.

`mn.DecisionGame.from_model(model)` turns the model into a game in which you choose the order
every week instead of the rule, so people, rules and LLM agents can be compared on total cost
under the same conditions.

```sd
stock net_inventory = desired_inventory                                     [cases]
stock supply_line = desired_supply_line                                     [cases]
stock total_cost = 0                                                        [USD]
flow orders: -> supply_line = IF_THEN_ELSE(use_manual_orders > 0, manual_orders, rule_orders)   [cases/week]
flow acquisitions: supply_line -> net_inventory = DELAY_FIXED(orders, acquisition_delay, initial_demand)   [cases/week]   # orders arrive after a fixed delay
flow shipments: net_inventory -> = customer_demand                         [cases/week]   # negative inventory = backlog
flow cost_accrual: -> total_cost = inventory_cost                          [USD/week]
aux customer_demand = initial_demand + STEP(demand_step, 5)                [cases/week]
aux expected_demand = SMOOTH(customer_demand, expectation_time)            [cases/week]
aux desired_supply_line = expected_demand * acquisition_delay              [cases]
aux rule_orders = MAX(0, expected_demand + (desired_inventory - net_inventory + supply_line_weight * (desired_supply_line - supply_line)) / stock_adjustment_time)   [cases/week]
aux inventory_cost = holding_cost * MAX(net_inventory, 0) + backlog_cost * MAX(-net_inventory, 0)   [USD/week]
const desired_inventory = 12         [cases]
const acquisition_delay = 4          [week]
const expectation_time = 2           [week]
const stock_adjustment_time = 2      [week]
const supply_line_weight = 0.3       [1]
const initial_demand = 4             [cases/week]
const demand_step = 4                [cases/week]
const holding_cost = 0.5             [USD/(cases*week)]
const backlog_cost = 1               [USD/(cases*week)]
const manual_orders = 4              [cases/week]
const use_manual_orders = 0          [1]
```
