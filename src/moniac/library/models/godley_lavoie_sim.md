---
id: godley_lavoie_sim
title: {ko: 고들리-라부아 SIM 모형, en: Godley–Lavoie model SIM}
description:
  ko: 정부 지출과 조세, 가계의 화폐 보유만으로 이루어진 가장 단순한 저량-유량 일관(SFC) 모형이다. 정부 적자는 매기 가계 저축과 같고, 소득은 정부 지출 ÷ 세율로 수렴한다.
  en: The simplest stock-flow consistent (SFC) model, with only government spending, taxes and household money. The government deficit equals household saving in every period, and income converges to government spending ÷ tax rate.
domain: [economics, macro, money, sfc]
pattern: {ko: 수렴(회계 항등식), en: convergence (accounting identity)}
time: {start: 0, stop: 60, dt: 1, unit: year}
method: euler
labels:
  ko: {household_money: 가계 보유 화폐, money_supply: 정부 부채(통화량), household_saving: 가계 저축, government_deficit: 정부 적자, income: 국민소득, taxes: 조세, disposable_income: 가처분소득, consumption: 소비, government_spending: 정부 지출, steady_state_income: 정상 상태 소득, base_spending: 기본 정부 지출, spending_change: 정부 지출 변화, tax_rate: 세율, propensity_income: 소득의 소비 성향, propensity_wealth: 자산의 소비 성향}
  en: {household_money: Household money, money_supply: Government debt (money supply), household_saving: Household saving, government_deficit: Government deficit, income: National income, taxes: Taxes, disposable_income: Disposable income, consumption: Consumption, government_spending: Government spending, steady_state_income: Steady-state income, base_spending: Base government spending, spending_change: Change in government spending, tax_rate: Tax rate, propensity_income: Propensity to consume out of income, propensity_wealth: Propensity to consume out of wealth}
references:
  - "Godley, W., & Lavoie, M. (2007). Monetary Economics: An Integrated Approach to Credit, Money, Income, Production and Wealth. Palgrave Macmillan. Chapter 3."
experiments:
  - id: fiscal_expansion
    question:
      ko: 10기부터 정부 지출을 20에서 25로 늘리면 소득과 정부 부채는 어디까지 늘어나나?
      en: If government spending rises from 20 to 25 from period 10, how far do income and government debt rise?
    params: {spending_change: 5}
    watch: [income, money_supply]
  - id: higher_taxes
    question:
      ko: 세율을 20%에서 25%로 올리면 장기 소득과 소비는 얼마나 줄어드나?
      en: How much do long-run income and consumption fall if the tax rate rises from 20% to 25%?
    params: {tax_rate: 0.25}
    watch: [income, consumption]
---

# 고들리-라부아 SIM 모형 · Godley–Lavoie model SIM

SIM은 Godley와 Lavoie(2007) 3장의 모형이다. 정부가 지출한 돈 가운데 세금으로 돌아오지 않은
부분은 가계가 화폐로 보유한다. 그래서 정부 부채(통화량)의 증가는 가계 저축과 매기 정확히
같다. 소비가 가처분소득과 보유 화폐에 의존하므로 소득은 승수 1/(1 − α1(1 − θ))를 거쳐
결정되고, 장기에는 세수가 정부 지출과 같아지는 G/θ = 100으로 수렴한다. 첫 기 소득은
20/0.52 = 38.46이다. 소득 방정식은 동시 방정식을 미리 풀어 둔 축약형이며, 원저의 이산
시간 모형을 재현하기 위해 Euler 방식(dt = 1)으로 푼다.

SIM is the model of chapter 3 of Godley and Lavoie (2007). Whatever the government spends and
does not get back in taxes is held by households as money, so the increase in government debt
(the money supply) equals household saving in every period. Consumption depends on disposable
income and money holdings, so income is set by the multiplier 1/(1 − α1(1 − θ)), and in the long
run it converges to G/θ = 100, where taxes equal spending. Income in the first period is
20/0.52 = 38.46. The income equation is the solved (reduced) form of the simultaneous system,
and Euler integration with dt = 1 reproduces the discrete-time original.

```sd
stock household_money = 0                                            [USD]   # H_h
stock money_supply = 0                                               [USD]   # H_s, government liabilities
flow household_saving: -> household_money = disposable_income - consumption   [USD/year]
flow government_deficit: -> money_supply = government_spending - taxes       [USD/year]
aux income = (government_spending + propensity_wealth * household_money) / (1 - propensity_income * (1 - tax_rate))   [USD/year]
aux taxes = tax_rate * income                                         [USD/year]
aux disposable_income = income - taxes                                [USD/year]
aux consumption = propensity_income * disposable_income + propensity_wealth * household_money   [USD/year]
aux government_spending = base_spending + STEP(spending_change, 10)  [USD/year]
aux steady_state_income = government_spending / tax_rate             [USD/year]
const base_spending = 20             [USD/year]   # G
const spending_change = 0            [USD/year]
const tax_rate = 0.2                 [1]          # theta
const propensity_income = 0.6        [1]          # alpha1
const propensity_wealth = 0.4        [1/year]     # alpha2
```
