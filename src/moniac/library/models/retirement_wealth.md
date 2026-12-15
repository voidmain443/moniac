---
id: retirement_wealth
title: {ko: 은퇴 자산과 수익률의 순서, en: Retirement wealth and the sequence of returns}
description:
  ko: 평균 수익률이 같아도 폭락과 반등이 은퇴 직후에 오면 자산이 일찍 바닥나고, 일하는 동안 오면 오히려 자산이 늘어난다. 인출이 시작된 뒤에는 싸게 판 자산이 반등에 참여하지 못하기 때문이다.
  en: With the same average return, a crash and rebound right after retirement empties savings early, while the same crash during the working years leaves more money. Once withdrawals begin, assets sold low miss the rebound.
domain: [finance, investment, household]
pattern: {ko: 성장 후 소진, en: accumulation then depletion}
time: {start: 30, stop: 95, dt: 1, unit: year}
method: euler
labels:
  ko: {wealth: 금융 자산, contributions: 저축 납입, investment_income: 투자 수익, withdrawals: 생활비 인출, annual_return: 연 수익률, crash_shock: 폭락 충격, years_of_spending_left: 남은 생활비 연수, initial_wealth: 초기 자산, annual_saving: 연간 저축, annual_spending: 연간 생활비, retirement_age: 은퇴 나이, expected_return: 기대 수익률, volatility: 변동성, crash_size: 폭락 크기, recovery_years: 반등 기간, recovery_boost: 반등기 추가 수익률, crash_age: 폭락 시점(나이)}
  en: {wealth: Financial wealth, contributions: Contributions, investment_income: Investment income, withdrawals: Withdrawals, annual_return: Annual return, crash_shock: Crash shock, years_of_spending_left: Years of spending left, initial_wealth: Initial wealth, annual_saving: Annual saving, annual_spending: Annual spending, retirement_age: Retirement age, expected_return: Expected return, volatility: Volatility, crash_size: Crash size, recovery_years: Rebound years, recovery_boost: Extra return during rebound, crash_age: Age at crash}
references:
  - "Bengen, W. P. (1994). Determining withdrawal rates using historical data. Journal of Financial Planning, 7(4), 171–180."
experiments:
  - id: crash_after_retirement
    question:
      ko: 같은 폭락과 반등이 45세 대신 61세에 오면 자산은 몇 살에 바닥나나?
      en: If the same crash and rebound come at 61 instead of 45, at what age does the money run out?
    baseline: {crash_age: 45}
    params: {crash_age: 61}
    watch: [wealth]
  - id: spend_less
    question:
      ko: 61세 폭락을 가정할 때 생활비를 연 7,000만 원에서 6,000만 원으로 줄이면 자산이 95세까지 버티나?
      en: Assuming the crash at 61, does cutting spending from 70 to 60 million won a year make the money last to 95?
    baseline: {crash_age: 61}
    params: {crash_age: 61, annual_spending: 6000}
    watch: [wealth]
---

# 은퇴 자산과 수익률의 순서 · Retirement wealth and the sequence of returns

30세부터 60세까지 매년 1,500만 원을 저축하고 60세부터 매년 7,000만 원을 꺼내 쓰는 가계를
가정했다. 금액 단위는 만 원이고 기대 수익률은 연 5%다. 폭락이 없으면 자산은 95세에 거의 정확히
소진된다. 폭락한 해의 수익률은 −35%(기대 수익률 5% − 40%)이고, 이후 5년 동안 연 10.57%포인트의
반등이 더해져 6년 누적 수익률은 폭락이 없을 때와 같다. 45세에 폭락하면 싸진 자산에 저축이
들어가 반등을 누리므로 95세에 1억 5,700만 원이 남는다. 61세에 폭락하면 싸진 자산을 팔아
생활비를 대야 하고, 판 자산은 반등에 참여하지 못해 89세에 자산이 바닥난다. 이 효과를 수익률의
순서 위험(sequence-of-returns risk)이라고 하며, Bengen(1994)이 과거 수익률의 순서를 그대로
적용해 안전한 인출률을 계산한 것도 이 때문이다. `volatility`를 0.15로 두고
`model.run(replicates=500)`이나 `model.monte_carlo()`를 쓰면 무작위 수익률에서 자산이 바닥날
확률을 구할 수 있다.

The household saves 15 million won a year from 30 to 60 and withdraws 70 million won a year
from 60 (amounts in units of 10,000 won), with an expected return of 5% a year. Without a crash
the money lasts almost exactly to 95. In the crash year the return is −35% (5% − 40%), and a
rebound of 10.57 percentage points a year over the next five years brings the six-year
cumulative return back to the no-crash path. A crash at 45 lets savings buy cheap assets that
then rebound, leaving 157 million won at 95. A crash at 61 forces sales of cheap assets to pay
for living costs; what was sold misses the rebound, and the money runs out at 89. This is
sequence-of-returns risk, and the reason Bengen (1994) applied historical return sequences in
order when he derived safe withdrawal rates. Set `volatility` to 0.15 and use
`model.run(replicates=500)` or `model.monte_carlo()` to estimate the probability of running out
of money under random returns.

```sd
stock wealth = initial_wealth                                                       [만원]
flow contributions: -> wealth = IF_THEN_ELSE(time < retirement_age, annual_saving, 0)   [만원/year]
flow investment_income: -> wealth = wealth * annual_return                           [만원/year]
flow withdrawals: wealth -> = IF_THEN_ELSE(time >= retirement_age, MIN(annual_spending, MAX(wealth, 0) / TIME_STEP), 0)   [만원/year]
aux annual_return = expected_return + volatility * RANDOM_NORMAL(-4, 4, 0, 1, 1) + crash_shock   [1/year]
aux crash_shock = -crash_size * PULSE(crash_age, 1) + recovery_boost * PULSE(crash_age + 1, recovery_years)   [1/year]
aux years_of_spending_left = wealth / annual_spending                               [year]
const initial_wealth = 3000          [만원]
const annual_saving = 1500           [만원/year]
const annual_spending = 7000         [만원/year]
const retirement_age = 60            [year]
const expected_return = 0.05         [1/year]
const volatility = 0                 [1/year]    # 0.15 for Monte Carlo runs
const crash_size = 0.4               [1/year]
const recovery_years = 5             [year]
const recovery_boost = 0.1057        [1/year]   # ((1+r)^6/(1+r-crash_size))^(1/5) - 1 - r: same 6-year return as no crash
const crash_age = 45                 [year]
```
