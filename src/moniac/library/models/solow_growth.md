---
id: solow_growth
title: {en: Solow growth model, ko: 솔로 성장 모형}
description:
  en: Capital per worker grows with investment and is diluted by depreciation and population growth. Diminishing returns make it converge to a steady state, so the saving rate changes the level of income but not its long-run growth rate.
  ko: 1인당 자본은 투자로 늘고 감가상각과 인구 증가로 희석된다. 수확 체감 때문에 자본은 정상 상태로 수렴하고, 저축률은 소득 수준을 바꾸지만 장기 성장률은 바꾸지 못한다.
domain: [economics, macro, growth]
pattern: {en: convergence (goal seeking), ko: 수렴(목표 추구)}
time: {start: 0, stop: 150, dt: 0.25, unit: year}
method: rk4
labels:
  en: {k: Capital per worker, investment: Investment, dilution: Depreciation and dilution, y: Output per worker, consumption: Consumption per worker, output_growth: Output growth rate, k_star: Steady-state capital, saving_rate: Saving rate, capital_share: Capital share, productivity: Total factor productivity, depreciation: Depreciation rate, population_growth: Population growth rate, initial_capital: Initial capital}
  ko: {k: 1인당 자본, investment: 투자, dilution: 감가상각·희석, y: 1인당 산출, consumption: 1인당 소비, output_growth: 산출 증가율, k_star: 정상 상태 자본, saving_rate: 저축률, capital_share: 자본소득분배율, productivity: 총요소생산성, depreciation: 감가상각률, population_growth: 인구 증가율, initial_capital: 초기 자본}
references:
  - "Solow, R. M. (1956). A contribution to the theory of economic growth. The Quarterly Journal of Economics, 70(1), 65–94. https://doi.org/10.2307/1884513"
experiments:
  - id: golden_rule
    question:
      en: If the saving rate rises from 20% to the golden-rule level of 30%, what happens to long-run consumption and growth?
      ko: 저축률을 20%에서 황금률 수준인 30%로 올리면 장기 소비와 성장률은 어떻게 되나?
    params: {saving_rate: 0.3}
    watch: [consumption, output_growth]
  - id: over_saving
    question:
      en: With a 50% saving rate, is long-run consumption lower than with the default 20%?
      ko: 저축률이 50%면 장기 소비가 기본값(20%)일 때보다 줄어드나?
    params: {saving_rate: 0.5}
    watch: [consumption, y]
---

# Solow growth model · 솔로 성장 모형

Output per worker has diminishing returns to capital per worker (y = A·k^α). Saving is
invested and adds capital, while depreciation and population growth dilute it. Each extra
unit of capital adds less output, so capital settles where investment equals dilution:
k* = (sA/(n+δ))^(1/(1−α)), about 5.58 with the defaults. A higher saving rate raises income
in the steady state, but growth of output per worker returns to zero. Long-run consumption is
highest when the saving rate equals the capital share α (the golden rule).

Capital and output are in normalised units (dimensionless capital per worker), which keeps
the Cobb–Douglas units consistent.

1인당 산출은 1인당 자본의 수확 체감 함수(y = A·k^α)다. 저축한 만큼 투자되어 자본이 늘지만,
감가상각과 인구 증가가 1인당 자본을 희석한다. 자본이 늘수록 추가 자본이 더하는 산출이 줄기
때문에 자본은 투자와 희석이 같아지는 정상 상태의 값 k* = (sA/(n+δ))^(1/(1−α))에 이른다.
기본값에서 k*는 약 5.58이다. 경제학에서는 이 정상 상태를 균제상태라고 부른다.

저축률을 높이면 정상 상태의 소득은 높아지지만 1인당 산출의 증가율은 결국 0으로 돌아간다. 장기
소비를 가장 크게 하는 저축률(황금률)은 자본소득분배율 α와 같다.

자본과 산출은 정규화한 단위(근로자 1인당 무차원 자본)로 나타낸다. 그래서 콥-더글러스 식의
단위가 맞는다.

```sd
stock k = initial_capital                                         [1]        # capital per worker (normalised)
flow investment: -> k = saving_rate * y                           [1/year]
flow dilution: k -> = (depreciation + population_growth) * k      [1/year]
aux y = productivity * k ^ capital_share                          [1/year]   # output per worker
aux consumption = (1 - saving_rate) * y                           [1/year]
aux output_growth = TREND(y, 1, 0)                                [1/year]   # fractional growth rate of y
aux k_star = (saving_rate * productivity / (depreciation + population_growth)) ^ (1 / (1 - capital_share))   [1]
const initial_capital = 1          [1]
const saving_rate = 0.2            [1]
const capital_share = 0.3          [1]        # alpha
const productivity = 1             [1/year]   # A
const depreciation = 0.05          [1/year]   # delta
const population_growth = 0.01     [1/year]   # n
```
