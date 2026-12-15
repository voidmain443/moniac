---
id: keen_minsky
title: {ko: 킨의 민스키 모형, en: Keen's Minsky model}
description:
  ko: 굿윈 모형에 기업 부채를 더했다. 산출 대비 순이윤이 높으면 기업이 이윤보다 많이 투자하고 그 차이를 빚으로 메운다. 출발점에 따라 경제는 좋은 균형으로 수렴하기도 하고, 부채 비율이 끝없이 오르면서 노동소득분배율과 고용률이 0으로 무너지기도 한다.
  en: Goodwin's model with corporate debt. When the profit share is high, firms invest more than their profits and borrow the difference. Depending on where it starts, the economy either converges to a good equilibrium or the debt ratio grows without bound while the wage share and employment collapse.
domain: [economics, macro, finance, cycles]
pattern: {ko: 감쇠 진동 또는 부채 폭증, en: damped cycles or debt explosion}
time: {start: 0, stop: 300, dt: 0.1, unit: year}
method: rk45
labels:
  ko: {wage_share: 노동소득분배율, employment_rate: 고용률, debt_ratio: 부채 비율(부채/산출), wage_share_change: 노동소득분배율 변화, employment_change: 고용률 변화, debt_ratio_change: 부채 비율 변화, profit_share: 산출 대비 순이윤, investment_share: 투자 비율(투자/산출), growth: 산출 증가율, wage_growth: 임금 상승률, interest_rate: 금리, initial_wage_share: 초기 노동소득분배율, initial_employment: 초기 고용률, initial_debt_ratio: 초기 부채 비율, productivity_growth: 생산성 증가율, labor_force_growth: 노동력 증가율, depreciation: 감가상각률, capital_output_ratio: 자본-산출 비율, kappa0: 투자함수 상수항(κ0), kappa1: 투자함수 계수(κ1), kappa2: 투자함수 민감도(κ2), phi0: 필립스 곡선 상수항(φ0), phi1: 필립스 곡선 계수(φ1)}
  en: {wage_share: Wage share, employment_rate: Employment rate, debt_ratio: Debt ratio (debt/output), wage_share_change: Change in wage share, employment_change: Change in employment rate, debt_ratio_change: Change in debt ratio, profit_share: Net profit share, investment_share: Investment share (investment/output), growth: Output growth, wage_growth: Wage growth, interest_rate: Interest rate, initial_wage_share: Initial wage share, initial_employment: Initial employment rate, initial_debt_ratio: Initial debt ratio, productivity_growth: Productivity growth, labor_force_growth: Labor force growth, depreciation: Depreciation rate, capital_output_ratio: Capital-output ratio, kappa0: Investment function constant (κ0), kappa1: Investment function scale (κ1), kappa2: Investment function sensitivity (κ2), phi0: Phillips curve constant (φ0), phi1: Phillips curve scale (φ1)}
references:
  - "Keen, S. (1995). Finance and economic breakdown: Modeling Minsky's 'financial instability hypothesis'. Journal of Post Keynesian Economics, 17(4), 607–635. https://doi.org/10.1080/01603477.1995.11490053"
  - "Grasselli, M. R., & Costa Lima, B. (2012). An analysis of the Keen model for credit expansion, asset price bubbles and financial fragility. Mathematics and Financial Economics, 6(3), 191–210. https://doi.org/10.1007/s11579-012-0071-8"
  - "Minsky, H. P. (1986). Stabilizing an Unstable Economy. Yale University Press."
experiments:
  - id: debt_crisis
    question:
      ko: 출발 시점의 고용률을 75%에서 70%로 낮추면 경제는 같은 균형으로 돌아오나?
      en: If initial employment is 70% instead of 75%, does the economy still return to the good equilibrium?
    params: {initial_employment: 0.70}
    watch: [debt_ratio, employment_rate, wage_share]
  - id: higher_rates
    question:
      ko: 금리가 3%에서 5%로 오르면 부채 비율과 고용률은 어떻게 되나?
      en: What happens to the debt ratio and employment if the interest rate rises from 3% to 5%?
    params: {interest_rate: 0.05}
    watch: [debt_ratio, employment_rate]
---

# 킨의 민스키 모형 · Keen's Minsky model

킨(1995)은 굿윈 모형에 기업 부채를 더해 민스키의 금융 불안정성 가설을 수식으로 옮겼다.
투자 비율 κ(π)는 산출 대비 순이윤 π가 높을수록 지수적으로 커지고, 투자가 이윤을 넘는 부분은
차입으로 메운다. 부채가 쌓이면 이자가 순이윤을 줄여 투자가 위축되고, 그만큼 빚을 갚기가
어려워진다. Grasselli와 Costa Lima(2012)는 이 모형의 두 균형을 분석했다. 하나는 노동소득분배율
0.836, 고용률 0.969, 부채 비율 0.070인 좋은 균형이고, 다른 하나는 노동소득분배율과 고용률이 0으로
가고 부채 비율이 끝없이 커지는 나쁜 균형이다. 매개변수는 이 논문의 값을 따랐다. 고용률
75%에서 출발하면 좋은 균형으로 수렴하지만, 70%에서 출발하면 부채가 폭증한다.

Keen (1995) added corporate debt to Goodwin's model to formalise Minsky's financial instability
hypothesis. The investment share κ(π) rises exponentially with the net profit share π, and
investment beyond profits is borrowed. As debt accumulates, interest eats into profits,
investment falls, and the debt becomes harder to repay. Grasselli and Costa Lima (2012)
analysed the model's two equilibria: a good one (wage share 0.836, employment 0.969, debt ratio
0.070) and a bad one in which the wage share and employment go to zero while the debt ratio
grows without bound. The parameters follow that paper. Starting from 75% employment the
economy converges to the good equilibrium; starting from 70% the debt explodes.

```sd
stock wage_share = initial_wage_share                 [1]
stock employment_rate = initial_employment            [1]
stock debt_ratio = initial_debt_ratio                 [year]   # private debt / output
flow wage_share_change: -> wage_share = wage_share * (wage_growth - productivity_growth)   [1/year]
flow employment_change: -> employment_rate = employment_rate * (growth - productivity_growth - labor_force_growth)   [1/year]
flow debt_ratio_change: -> debt_ratio = investment_share - profit_share - debt_ratio * growth   [1]
aux profit_share = 1 - wage_share - interest_rate * debt_ratio                   [1]
aux investment_share = kappa0 + kappa1 * EXP(kappa2 * profit_share)              [1]
aux growth = investment_share / capital_output_ratio - depreciation              [1/year]
aux wage_growth = phi1 / (1 - employment_rate) ^ 2 - phi0                        [1/year]   # nonlinear Phillips curve
const productivity_growth = 0.025    [1/year]   # alpha
const labor_force_growth = 0.02      [1/year]   # beta
const depreciation = 0.01            [1/year]   # delta
const capital_output_ratio = 3       [year]     # nu
const interest_rate = 0.03           [1/year]   # r
const kappa0 = -0.0065               [1]
const kappa1 = EXP(-5)               [1]
const kappa2 = 20                    [1]
const phi0 = 0.04 / (1 - 0.04 ^ 2)       [1/year]
const phi1 = 0.04 ^ 3 / (1 - 0.04 ^ 2)   [1/year]
const initial_wage_share = 0.75      [1]
const initial_employment = 0.75      [1]
const initial_debt_ratio = 0.1       [year]
```
