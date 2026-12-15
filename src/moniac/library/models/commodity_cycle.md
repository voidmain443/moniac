---
id: commodity_cycle
title: {en: Commodity prices and the capital cycle, ko: 원자재 가격과 자본 순환}
description:
  en: High prices trigger investment in capacity that arrives only years later. Orders keep piling up on the high price in the meantime, so overcapacity and falling prices follow. How much investors count capacity already under construction (the supply line) sets the size of the cycle.
  ko: 가격이 오르면 생산 설비를 늘리지만 설비는 몇 년 뒤에야 완공된다. 그사이 높은 가격을 보고 주문이 계속 쌓여 과잉 설비와 가격 하락이 뒤따른다. 건설 중인 설비(공급선)를 얼마나 고려하는지가 순환의 크기를 정한다.
domain: [economics, commodities, investment, cycles]
pattern: {en: damped oscillation (capital cycle), ko: 감쇠 진동(자본 순환)}
time: {start: 0, stop: 60, dt: 0.0625, unit: year}
method: euler
labels:
  en: {capacity: Capacity, capacity_on_order: Capacity under construction, inventory: Inventory, price: Price, capacity_orders: Capacity orders, completions: Completions, discards: Discards, production: Production, shipments: Shipments, price_change: Price change, demand: Demand, coverage: Inventory coverage, indicated_price: Indicated price, expected_price: Expected price, desired_capacity: Desired capacity, capacity_gap: Capacity gap, desired_supply_line: Desired supply line, supply_line_gap: Supply line gap, profit_margin: Profit margin, supply_line_weight: Supply line weight, construction_time: Construction time, demand_shock: Demand shock, reference_demand: Reference demand, reference_price: Reference price, unit_cost: Unit cost, demand_elasticity: Price elasticity of demand, utilization: Utilization, desired_coverage: Desired coverage, minimum_shipment_time: Minimum shipment time, price_adjustment_time: Price adjustment time, price_sensitivity: Price sensitivity, price_expectation_time: Price expectation time, capacity_sensitivity: Capacity sensitivity, capacity_adjustment_time: Capacity adjustment time, capacity_life: Capacity life}
  ko: {capacity: 생산 설비, capacity_on_order: 건설 중인 설비, inventory: 재고, price: 가격, capacity_orders: 설비 주문, completions: 설비 완공, discards: 설비 폐기, production: 생산, shipments: 출하, price_change: 가격 변화, demand: 수요, coverage: 재고 보유 기간, indicated_price: 지시 가격, expected_price: 기대 가격, desired_capacity: 목표 설비, capacity_gap: 설비 부족분, desired_supply_line: 목표 공급선, supply_line_gap: 공급선 부족분, profit_margin: 이윤율, supply_line_weight: 공급선 가중치, construction_time: 건설 기간, demand_shock: 수요 충격, reference_demand: 기준 수요, reference_price: 기준 가격, unit_cost: 단위 비용, demand_elasticity: 수요의 가격탄력성, utilization: 가동률, desired_coverage: 목표 재고 보유 기간, minimum_shipment_time: 최소 출하 시간, price_adjustment_time: 가격 조정 시간, price_sensitivity: 가격 민감도, price_expectation_time: 가격 기대 형성 시간, capacity_sensitivity: 설비 투자 민감도, capacity_adjustment_time: 설비 조정 시간, capacity_life: 설비 수명}
references:
  - "Meadows, D. L. (1970). Dynamics of Commodity Production Cycles. Wright-Allen Press."
  - "Sterman, J. D. (2000). Business Dynamics: Systems Thinking and Modeling for a Complex World. Irwin/McGraw-Hill."
  - "Chancellor, E. (Ed.). (2015). Capital Returns: Investing Through the Capital Cycle. Palgrave Macmillan."
experiments:
  - id: ignore_pipeline
    question:
      en: If investors ignore capacity under construction (supply line weight 0), how much larger does the price cycle get?
      ko: 투자자들이 건설 중인 설비를 무시하면(공급선 가중치 0) 가격 순환은 얼마나 커지나?
    params: {supply_line_weight: 0}
    watch: [price, capacity]
  - id: longer_construction
    question:
      en: How does the cycle change if construction takes 5 years instead of 3?
      ko: 설비 완공에 걸리는 기간이 3년에서 5년으로 늘면 순환은 어떻게 달라지나?
    params: {construction_time: 5}
    watch: [price, capacity]
---

# Commodity prices and the capital cycle · 원자재 가격과 자본 순환

Demand rises 20% in year 5, inventories fall and the price rises. Producers add capacity in
proportion to how far the expected price exceeds cost, but new capacity takes three years on
average to complete. The price stays high in the meantime, so orders keep piling up; when the
ordered capacity arrives, supply overshoots demand and the price falls below cost. Investors
who fully count capacity under construction (supply line weight 1) get a small cycle that dies
out quickly; investors who ignore it get repeated overinvestment and price collapses. Capital
cycle analysis in investment practice focuses on exactly this supply-side delay.

5년에 수요가 20% 늘어나면 재고가 줄면서 가격이 오른다. 생산자는 기대 가격이 원가를 웃도는
만큼 설비를 늘리려 하지만 새 설비는 평균 3년 뒤에 완공된다. 그동안 가격이 높게 유지되므로
주문이 계속 쌓이고, 주문한 설비가 한꺼번에 들어오면 공급이 수요를 넘어 가격이 원가 아래로
떨어진다. 투자자가 건설 중인 설비를 충분히 고려하면(공급선 가중치 1) 순환이 작고 빨리
가라앉지만, 무시하면 과잉 투자와 가격 폭락이 되풀이된다. 투자 실무에서 말하는 자본
순환(capital cycle) 분석은 이 공급 측 지연에 주목한다.

```sd
stock capacity = 100                                         [units/year]        # productive capacity
stock capacity_on_order = desired_supply_line                [units/year]        # supply line
stock inventory = desired_coverage * demand                  [units]
stock price = reference_price                                [USD/units]
flow capacity_orders: -> capacity_on_order = MAX(0, discards + (capacity_gap + supply_line_weight * supply_line_gap) / capacity_adjustment_time)   [units/year/year]
flow completions: capacity_on_order -> capacity = capacity_on_order / construction_time   [units/year/year]
flow discards: capacity -> = capacity / capacity_life       [units/year/year]
flow production: -> inventory = capacity * utilization      [units/year]
flow shipments: inventory -> = MIN(demand, inventory / minimum_shipment_time)   [units/year]
flow price_change: -> price = (indicated_price - price) / price_adjustment_time   [USD/units/year]
aux demand = reference_demand * (1 + STEP(demand_shock, 5)) * (price / reference_price) ^ (-demand_elasticity)   [units/year]
aux coverage = inventory / demand                            [year]
aux indicated_price = price * (desired_coverage / coverage) ^ price_sensitivity   [USD/units]
aux expected_price = SMOOTH(price, price_expectation_time)  [USD/units]
aux desired_capacity = capacity * (expected_price / unit_cost) ^ capacity_sensitivity   [units/year]
aux capacity_gap = desired_capacity - capacity               [units/year]
aux desired_supply_line = discards * construction_time       [units/year]
aux supply_line_gap = desired_supply_line - capacity_on_order   [units/year]
aux profit_margin = (price - unit_cost) / price              [1]
const reference_demand = 100         [units/year]
const reference_price = 1            [USD/units]
const unit_cost = 1                  [USD/units]
const demand_shock = 0.2             [1]
const demand_elasticity = 0.3        [1]
const utilization = 1                [1]
const desired_coverage = 0.25        [year]
const minimum_shipment_time = 0.02   [year]
const price_adjustment_time = 0.25   [year]
const price_sensitivity = 1          [1]
const price_expectation_time = 1     [year]
const capacity_sensitivity = 1       [1]
const capacity_adjustment_time = 2   [year]
const construction_time = 3          [year]
const capacity_life = 20             [year]
const supply_line_weight = 1         [1]
```
