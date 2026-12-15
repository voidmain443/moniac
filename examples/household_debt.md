---
title: {ko: 가계 부채, en: Household debt}
description:
  ko: 매년 새로 빌리는 돈과 이자가 부채를 늘리고, 만기에 맞춘 상환이 부채를 줄인다. 금리가 상환 비율보다 낮으면 부채는 일정한 수준으로 수렴한다.
  en: New borrowing and interest add to the debt each year, and repayment over the loan term takes it down. While the interest rate stays below the repayment rate, the debt settles at a steady level.
time: {start: 0, stop: 50, dt: 0.25, unit: 년}
labels:
  ko: {debt: 부채, new_loans: 신규 대출, interest: 이자, repayment: 상환, loan_size: 대출 규모, interest_rate: 금리, maturity: 만기}
  en: {debt: Debt, new_loans: New loans, interest: Interest, repayment: Repayment, loan_size: Loan size, interest_rate: Interest rate, maturity: Maturity}
experiments:
  - id: rate_hike
    question:
      ko: 금리가 5%에서 8%로 오르면 부채는 어디서 멈추나?
      en: If the interest rate rises from 5% to 8%, where does the debt settle?
    params: {interest_rate: 0.08}
    watch: [debt]
  - id: short_term
    question:
      ko: 만기를 10년에서 5년으로 줄이면 부채는 얼마나 줄어드나?
      en: How much lower is the debt with a 5-year term instead of 10 years?
    params: {maturity: 5}
    watch: [debt, repayment]
---

# 가계 부채 · Household debt

신규 대출과 이자는 부채를 늘리고, 상환은 부채를 줄인다. 이자는 부채에 비례하므로 강화 루프(R1)를
만들고, 상환도 부채에 비례하므로 균형 루프(B1)를 만든다. 균형점은 대출 규모 ÷ (1/만기 − 금리)다.
기본값에서는 20 ÷ (0.1 − 0.05) = 400만원이고, 금리가 상환 비율(1/만기)을 넘으면 균형점이 사라져
부채가 끝없이 늘어난다.

New loans and interest add to the debt and repayment takes it down. Interest is proportional to
the debt, so it closes a reinforcing loop (R1); so is repayment, which closes a balancing loop
(B1). The debt settles at loan size ÷ (1/maturity − interest rate), 400 with the default values,
and grows without limit once the interest rate exceeds the repayment rate.

```sd
stock debt = 100 [만원]                                 # household debt
flow new_loans: -> debt = loan_size [만원/년]
flow interest: -> debt = debt * interest_rate [만원/년]
flow repayment: debt -> = debt / maturity [만원/년]
const loan_size = 20 [만원/년]
const interest_rate = 0.05 [1/년]                       # annual interest rate
const maturity = 10 [년]                                # loan term
@sim stop=50 dt=0.25 time_unit=년
```

```bash
moniac studio examples/household_debt.md            # 브라우저에서 연다 · open in the browser
moniac studio examples/household_debt.md --lang en
```
