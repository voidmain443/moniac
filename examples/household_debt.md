---
title: {en: Household debt, ko: 가계 부채}
description:
  en: New borrowing and interest add to the debt each year, and repayment over the loan term takes it down. While the interest rate stays below the repayment rate, the debt settles at a steady level.
  ko: 매년 새로 빌리는 돈과 이자가 부채를 늘리고, 만기에 맞춘 상환이 부채를 줄인다. 금리가 상환 비율보다 낮으면 부채는 일정한 수준으로 수렴한다.
time: {start: 0, stop: 50, dt: 0.25, unit: year}
labels:
  en: {debt: Debt, new_loans: New loans, interest: Interest, repayment: Repayment, loan_size: Loan size, interest_rate: Interest rate, maturity: Maturity}
  ko: {debt: 부채, new_loans: 신규 대출, interest: 이자, repayment: 상환, loan_size: 대출 규모, interest_rate: 금리, maturity: 만기}
experiments:
  - id: rate_hike
    question:
      en: If the interest rate rises from 5% to 8%, where does the debt settle?
      ko: 금리가 5%에서 8%로 오르면 부채는 어디서 멈추나?
    params: {interest_rate: 0.08}
    watch: [debt]
  - id: short_term
    question:
      en: How much lower is the debt with a 5-year term instead of 10 years?
      ko: 만기를 10년에서 5년으로 줄이면 부채는 얼마나 줄어드나?
    params: {maturity: 5}
    watch: [debt, repayment]
---

# Household debt · 가계 부채

New loans and interest add to the debt and repayment takes it down. Interest is proportional to
the debt, so it closes a reinforcing loop (R1); so is repayment, which closes a balancing loop
(B1). The debt settles at loan size ÷ (1/maturity − interest rate), 400 with the default values,
and grows without limit once the interest rate exceeds the repayment rate.

신규 대출과 이자는 부채를 늘리고, 상환은 부채를 줄인다. 이자는 부채에 비례하므로 강화 루프(R1)를
만들고, 상환도 부채에 비례하므로 균형 루프(B1)를 만든다. 균형점은 대출 규모 ÷ (1/만기 − 금리)다.
기본값에서는 20 ÷ (0.1 − 0.05) = 400이고, 금리가 상환 비율(1/만기)을 넘으면 균형점이 사라져
부채가 끝없이 늘어난다.

```sd
stock debt = 100 [USD]                                  # household debt
flow new_loans: -> debt = loan_size [USD/year]
flow interest: -> debt = debt * interest_rate [USD/year]
flow repayment: debt -> = debt / maturity [USD/year]
const loan_size = 20 [USD/year]
const interest_rate = 0.05 [1/year]                     # annual interest rate
const maturity = 10 [year]                              # loan term
@sim stop=50 dt=0.25 time_unit=year
```

```bash
moniac studio examples/household_debt.md            # opens the studio in the browser
moniac studio examples/household_debt.md --lang ko  # 한국어 화면
```
