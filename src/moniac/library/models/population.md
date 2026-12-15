---
id: population
title: {ko: 인구 성장, en: Population growth}
description:
  ko: 출생은 인구를 늘리는 강화 루프를, 사망은 인구를 줄이는 균형 루프를 이룬다. 출생률과 사망률의 차이가 지수 성장률이 된다.
  en: Births form a reinforcing loop and deaths a balancing loop. The difference between the birth rate and the death rate is the exponential growth rate.
domain: [basics, demography]
pattern: {ko: 지수 성장, en: exponential growth}
time: {start: 0, stop: 100, dt: 0.25, unit: year}
method: rk4
labels:
  ko: {population: 인구, births: 출생, deaths: 사망, growth_rate: 순증가율, doubling_time: 배가 시간, initial_population: 초기 인구, birth_rate: 출생률, lifetime: 평균 수명}
  en: {population: Population, births: Births, deaths: Deaths, growth_rate: Net growth rate, doubling_time: Doubling time, initial_population: Initial population, birth_rate: Birth rate, lifetime: Average lifetime}
references:
  - "Sterman, J. D. (2000). Business Dynamics: Systems Thinking and Modeling for a Complex World. Irwin/McGraw-Hill."
experiments:
  - id: replacement
    question:
      ko: 출생률이 사망률(1/평균 수명)과 같아지면 인구는 어떻게 움직이나?
      en: What does the population do when the birth rate equals the death rate (1/lifetime)?
    params: {birth_rate: 0.02}
    watch: [population]
  - id: longer_life
    question:
      ko: 평균 수명이 50년에서 80년으로 늘면 100년 뒤 인구는 몇 배가 되나?
      en: How much larger is the population after 100 years if the average lifetime rises from 50 to 80 years?
    params: {lifetime: 80}
    watch: [population]
---

# 인구 성장 · Population growth

인구가 많을수록 태어나는 아이도 많으므로 출생은 인구를 키우는 강화 루프(R)다. 사망은 인구에
비례해 인구를 줄이는 균형 루프(B)다. 두 흐름이 모두 인구에 비례하기 때문에 인구는
순증가율(출생률 − 1/평균 수명)로 지수적으로 변한다. 기본값에서 순증가율은 연 1%이고,
인구가 두 배가 되는 데 약 69년이 걸린다.

More people means more births: a reinforcing loop (R). Deaths are proportional to the
population and form a balancing loop (B). Because both flows are proportional to the stock,
the population changes exponentially at the net rate (birth rate − 1/lifetime). With the
defaults the net rate is 1% a year and the population doubles in about 69 years.

```sd
stock population = initial_population                 [people]
flow births: -> population = population * birth_rate  [people/year]   # reinforcing loop
flow deaths: population -> = population / lifetime    [people/year]   # balancing loop
aux growth_rate = birth_rate - 1 / lifetime           [1/year]
aux doubling_time = IF_THEN_ELSE(growth_rate > 0, LN(2) / growth_rate, 0)   [year]   # 0 when not growing
const initial_population = 1000                        [people]
const birth_rate = 0.03                                [1/year]
const lifetime = 50                                    [year]
```
