---
id: solow_population
title: {en: Solow growth with a population module, ko: 인구 모듈을 단 솔로 성장}
description:
  en: Two library models composed as modules. The population model gives the growth rate of the labour force that the Solow model takes as a constant, so a change in births or lifetimes moves capital and output per worker.
  ko: 라이브러리 모형 둘을 모듈로 엮었다. 솔로 모형이 상수로 두는 노동력 증가율을 인구 모형이 정해 주므로, 출생이나 수명이 달라지면 1인당 자본과 산출이 움직인다.
domain: [economics, growth, demography]
pattern: {en: goal seeking, ko: 목표 추구}
time: {start: 0, stop: 150, dt: 0.25, unit: year}
method: rk4
labels:
  en: {economy: Economy, labour: Labour force, total_output: Total output}
  ko: {economy: 경제, labour: 노동력, total_output: 총산출}
references:
  - "Solow, R. M. (1956). A contribution to the theory of economic growth. Quarterly Journal of Economics, 70(1), 65-94."
  - "Sterman, J. D. (2000). Business Dynamics: Systems Thinking and Modeling for a Complex World. Irwin/McGraw-Hill."
experiments:
  - id: fewer_births
    question:
      en: The birth rate falls from 3% to 2% a year, so the labour force stops growing. Where does capital per worker settle, and what happens to total output?
      ko: 출생률이 연 3%에서 2%로 내려가 노동력이 더 늘지 않는다. 1인당 자본은 어디에 머물고 총산출은 어떻게 되나?
    params: {labour.birth_rate: 0.02}
    watch: [economy.k, economy.k_star, total_output]
  - id: longer_life
    question:
      en: The average lifetime rises from 50 to 80 years. Why does output per worker fall while total output rises?
      ko: 평균 수명이 50년에서 80년으로 늘어난다. 1인당 산출은 줄어드는데 총산출은 왜 늘어나나?
    params: {labour.lifetime: 80}
    watch: [economy.y, labour.population, total_output]
---

# Solow growth with a population module · 인구 모듈을 단 솔로 성장

The Solow model treats the growth rate of the labour force as a constant. Here that
constant is an input of the module `economy`, bound to the net growth rate that the module
`labour` computes from births and deaths. Each module is a library model, unchanged:
`module economy from "solow_growth"` adds every variable of that model under the name
`economy`. The steady state of capital per worker follows the population: slower growth of
the labour force means less dilution of capital and a richer worker, while total output
grows with the labour force.

솔로 모형은 노동력 증가율을 상수로 둔다. 여기서는 그 상수가 `economy` 모듈의 입력이 되어, `labour`
모듈이 출생과 사망으로 계산한 순증가율에 묶인다. 두 모듈은 모두 라이브러리 모형을 고치지 않고 가져왔다.
`module economy from "solow_growth"`는 그 모형의 변수를 모두 `economy`라는 이름 아래에 더한다.
1인당 자본의 정상 상태는 인구를 따라 움직인다. 노동력이 천천히 늘면 자본이 덜 희석되어 노동자 한
사람이 더 부유해지고, 총산출은 노동력과 함께 늘어난다.

```sd
module labour from "population"
module economy from "solow_growth" (population_growth = labour.growth_rate)

aux total_output = economy.y * labour.population    [people/year]   # output of all workers
```
