---
id: goodwin_cycle
title: {ko: 굿윈 성장 순환, en: Goodwin growth cycle}
description:
  ko: 고용률이 오르면 임금이 올라 이윤과 투자가 줄고, 성장이 둔화해 고용률이 다시 내려간다. 노동소득분배율과 고용률은 줄지도 커지지도 않는 순환을 반복하며, 순환의 크기는 초기값이 정한다.
  en: Rising employment pushes up wages, which squeezes profits and investment; growth slows and employment falls again. The wage share and the employment rate cycle without damping, on an orbit set by the initial values.
domain: [economics, macro, cycles]
pattern: {ko: 지속 진동(포식자-피식자), en: sustained oscillation (predator-prey)}
time: {start: 0, stop: 100, dt: 0.05, unit: year}
method: rk4
labels:
  ko: {wage_share: 노동소득분배율, employment_rate: 고용률, wage_share_change: 노동소득분배율 변화, employment_change: 고용률 변화, real_wage_growth: 실질임금 상승률, output_growth: 산출 증가율, profit_share: 자본소득분배율, productivity_growth: 노동생산성 증가율, labor_force_growth: 노동력 증가율, depreciation: 감가상각률, capital_output_ratio: 자본-산출 비율, phillips_intercept: 필립스 곡선 절편, phillips_slope: 필립스 곡선 기울기, initial_wage_share: 초기 노동소득분배율, initial_employment: 초기 고용률}
  en: {wage_share: Wage share, employment_rate: Employment rate, wage_share_change: Change in wage share, employment_change: Change in employment rate, real_wage_growth: Real wage growth, output_growth: Output growth, profit_share: Profit share, productivity_growth: Productivity growth, labor_force_growth: Labour force growth, depreciation: Depreciation rate, capital_output_ratio: Capital-output ratio, phillips_intercept: Phillips curve intercept, phillips_slope: Phillips curve slope, initial_wage_share: Initial wage share, initial_employment: Initial employment rate}
references:
  - "Goodwin, R. M. (1967). A growth cycle. In C. H. Feinstein (Ed.), Socialism, Capitalism and Economic Growth (pp. 54–58). Cambridge University Press."
experiments:
  - id: faster_productivity
    question:
      ko: 노동생산성 증가율이 연 2%에서 3%로 높아지면 순환의 중심은 어디로 옮겨 가나?
      en: If productivity growth rises from 2% to 3% a year, where does the centre of the cycle move?
    params: {productivity_growth: 0.03}
    watch: [employment_rate, wage_share]
  - id: from_the_centre
    question:
      ko: 순환의 중심(고용률 0.84, 노동소득분배율 0.82)에서 출발하면 경제는 움직이나?
      en: Does the economy move at all if it starts at the centre of the cycle (employment 0.84, wage share 0.82)?
    params: {initial_employment: 0.84, initial_wage_share: 0.82}
    watch: [employment_rate, wage_share]
---

# 굿윈 성장 순환 · Goodwin growth cycle

굿윈(1967)은 로트카-볼테라의 포식자-피식자 방정식을 경기 순환에 적용했다. 고용률이 높으면
노동자의 협상력이 커져 실질임금이 생산성보다 빨리 오르고(필립스 곡선), 노동소득분배율이 높아진 만큼
이윤과 투자가 줄어 성장이 둔화한다. 성장률이 생산성 증가율과 노동력 증가율의 합을 밑돌면
고용률이 내려가고, 임금 상승이 멈추면서 이윤이 회복된다. 순환의 중심은 고용률
(γ+α)/ρ = 0.84, 노동소득분배율 1 − ν(α+β+δ) = 0.82이고, 기본값에서 한 번의 순환은 약 18.5년이다.
마찰이 없는 모형이어서 순환은 줄지도 커지지도 않는다. 같은 궤도 위에서는
ω/ν − a·ln ω + ρλ − c·ln λ (a = 1/ν − α − β − δ, c = γ + α)가 보존된다.

Goodwin (1967) applied the Lotka–Volterra predator–prey equations to the business cycle. High
employment strengthens workers' bargaining power, so real wages outgrow productivity (a
Phillips curve); a larger wage share leaves less profit to invest and growth slows. Once growth
falls below productivity growth plus labour force growth, employment declines, wage growth
stops and profits recover. The cycle turns around employment (γ+α)/ρ = 0.84 and wage share
1 − ν(α+β+δ) = 0.82, with a period of about 18.5 years. Nothing damps the cycle: along an
orbit ω/ν − a·ln ω + ρλ − c·ln λ (a = 1/ν − α − β − δ, c = γ + α) stays constant.

```sd
stock wage_share = initial_wage_share                [1]
stock employment_rate = initial_employment           [1]
flow wage_share_change: -> wage_share = wage_share * (real_wage_growth - productivity_growth)   [1/year]
flow employment_change: -> employment_rate = employment_rate * (output_growth - productivity_growth - labor_force_growth)   [1/year]
aux real_wage_growth = phillips_slope * employment_rate - phillips_intercept   [1/year]   # linear Phillips curve
aux profit_share = 1 - wage_share                                              [1]
aux output_growth = profit_share / capital_output_ratio - depreciation         [1/year]   # all profits invested
const productivity_growth = 0.02     [1/year]   # alpha
const labor_force_growth = 0.01      [1/year]   # beta
const depreciation = 0.03            [1/year]   # delta
const capital_output_ratio = 3       [year]     # nu
const phillips_intercept = 0.4       [1/year]   # gamma
const phillips_slope = 0.5           [1/year]   # rho
const initial_wage_share = 0.8       [1]
const initial_employment = 0.9       [1]
```
