---
id: regional_migration
title: {en: Migration between two regions, ko: 두 지역 사이의 인구 이동}
description:
  en: Every year a share of each region's people moves, and the movers choose a region by its attractiveness, which falls as the region fills. The population settles where each region keeps as many people as it draws. The model shows named dimensions, with one equation for both regions.
  ko: 해마다 각 지역 인구의 일부가 이동하고, 이동하는 사람은 매력도에 따라 지역을 고른다. 매력도는 지역이 붐빌수록 낮아진다. 인구는 지역마다 떠나는 사람과 들어오는 사람이 같아지는 곳에 자리 잡는다. 식 하나로 두 지역을 함께 쓰는 이름 있는 차원의 예다.
domain: [basics, demography]
pattern: {en: goal seeking, ko: 목표 추구}
time: {start: 0, stop: 100, dt: 0.25, unit: year}
method: rk4
labels:
  en: {population: Population, births: Births, deaths: Deaths, out_migration: Out-migration, in_migration: In-migration, movers: Movers, attractiveness: Attractiveness, share_of_movers: Share of movers, total_population: Total population, population_share: Share of population, birth_rate: Birth rate, lifetime: Average lifetime, mobility: Mobility, amenity: Amenity, capacity: Capacity}
  ko: {population: 인구, births: 출생, deaths: 사망, out_migration: 전출, in_migration: 전입, movers: 이동 인구, attractiveness: 매력도, share_of_movers: 이동 인구의 몫, total_population: 총인구, population_share: 인구 비중, birth_rate: 출생률, lifetime: 평균 수명, mobility: 이동률, amenity: 생활 여건, capacity: 수용력}
references:
  - "Forrester, J. W. (1969). Urban Dynamics. MIT Press."
  - "Sterman, J. D. (2000). Business Dynamics: Systems Thinking and Modeling for a Complex World. Irwin/McGraw-Hill."
experiments:
  - id: equal_amenity
    question:
      en: Where does the population settle when both regions are equally pleasant to live in?
      ko: 두 지역의 생활 여건이 같으면 인구는 어디에 자리 잡나?
    params: {amenity: 1}
    watch: [population_share]
  - id: more_mobile
    question:
      en: If people move twice as often, does the capital end up with a larger share, or does it only get there sooner?
      ko: 사람들이 두 배로 자주 이동하면 수도권의 비중이 더 커지나, 아니면 같은 곳에 더 빨리 이를 뿐인가?
    params: {mobility: 0.1}
    watch: [population_share]
  - id: build_in_the_provinces
    question:
      en: How far does the capital's share fall when the capacity of the provinces doubles?
      ko: 비수도권의 수용력이 두 배가 되면 수도권의 비중은 얼마나 내려가나?
    params: {"capacity[provinces]": 60}
    watch: [population_share, attractiveness]
---

# Migration between two regions · 두 지역 사이의 인구 이동

Two regions, the capital and the provinces, each with births and deaths. Every year a share
of each region's people (`mobility`) moves. The movers of both regions form one pool, and
each region receives the share of the pool that its attractiveness gives it. A region is
attractive when it is pleasant to live in (`amenity`) and has room (`capacity` over
population), so a region that fills becomes less attractive: a balancing loop for each
region. The population settles where each region's share of the people equals its share of
the movers, which is where the population is proportional to the square root of
amenity × capacity. Mobility changes how fast the regions get there, not where they end.

수도권과 비수도권 두 지역에 각각 출생과 사망이 있다. 해마다 각 지역 인구의 일부(`mobility`)가
이동한다. 두 지역에서 떠난 사람을 한데 모으고, 각 지역은 매력도에 비례하는 몫만큼 사람을 받는다.
살기 좋고(`amenity`) 여유가 있는(인구 대비 `capacity`) 지역이 매력이 크므로, 지역이 붐빌수록
매력도가 낮아진다. 지역마다 균형 루프가 하나씩 있는 셈이다. 인구는 각 지역의 인구 비중이 이동
인구의 몫과 같아지는 곳, 곧 인구가 생활 여건 × 수용력의 제곱근에 비례하는 곳에 자리 잡는다.
이동률은 거기에 이르는 속도만 바꾸고 도착점은 바꾸지 않는다.

Each equation is written once for both regions. `SUM(out_migration[region!])` adds the
out-migration of the regions.

식은 두 지역에 대해 한 번만 쓴다. `SUM(out_migration[region!])`은 두 지역의 전출을 더한다.

```sd
dim region: capital, provinces

stock population[region] = 20, 30                              [million people]
flow births[region]: -> population = population * birth_rate   [million people/year]
flow deaths[region]: population -> = population / lifetime     [million people/year]
flow out_migration[region]: population -> = population * mobility          [million people/year]
flow in_migration[region]: -> population = movers * share_of_movers        [million people/year]
aux movers = SUM(out_migration[region!])                       [million people/year]   # one pool for both regions
aux attractiveness[region] = amenity * capacity / population   [1]   # falls as the region fills
aux share_of_movers[region] = attractiveness / SUM(attractiveness[region!])   [1]
aux total_population = SUM(population[region!])                [million people]
aux population_share[region] = population / total_population   [1]
const birth_rate = 0.0125                                      [1/year]
const lifetime = 80                                            [year]
const mobility = 0.05                                          [1/year]
const amenity[region] = 1.5, 1                                 [1]
const capacity[region] = 30, 30                                [million people]
```
