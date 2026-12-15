---
id: bathtub
title: {en: Bathtub, ko: 욕조}
description:
  en: A stock accumulates the difference between its inflow and outflow. When the outflow is proportional to the level, the water approaches inflow × drain time exponentially.
  ko: 저량은 유입과 유출의 차이를 쌓는다. 유출이 수위에 비례하면 물의 양은 유입량 × 배수 시간인 균형점으로 지수적으로 다가간다.
domain: [basics]
pattern: {en: goal seeking (first-order), ko: 목표 추구(1차 지연)}
time: {start: 0, stop: 60, dt: 0.125, unit: minute}
method: euler
labels:
  en: {water: Water in the tub, inflow: Inflow, outflow: Drain, equilibrium_water: Equilibrium level, faucet: Faucet flow, faucet_change: Change in faucet flow, drain_time: Drain time}
  ko: {water: 물의 양, inflow: 유입, outflow: 배수, equilibrium_water: 균형 수위, faucet: 수도꼭지 유량, faucet_change: 유량 변화, drain_time: 배수 시간}
references:
  - "Sweeney, L. B., & Sterman, J. D. (2000). Bathtub dynamics: Initial results of a systems thinking inventory. System Dynamics Review, 16(4), 249–286. https://doi.org/10.1002/sdr.198"
experiments:
  - id: open_faucet
    question:
      en: If the faucet opens from 5 to 8 liters a minute at minute 10, how high does the water rise, and how fast?
      ko: 10분에 수도꼭지를 분당 5리터에서 8리터로 열면 물은 얼마까지, 얼마나 빨리 차오르나?
    params: {faucet_change: 3}
    watch: [water, inflow, outflow]
---

# Bathtub · 욕조

The tub fills by the difference between inflow and drain. The drain is proportional to the
water in the tub (water ÷ drain time), so with a constant inflow the water approaches
inflow × drain time, and the remaining gap shrinks by about 63% every drain time (10
minutes). In Sweeney and Sterman (2000), even highly educated participants often got such
stock-and-flow questions wrong.

욕조의 물은 유입과 배수의 차이만큼 쌓인다. 배수구로 빠지는 양은 물의 양에 비례하므로
(물의 양 ÷ 배수 시간), 유입이 일정하면 물의 양은 유입량 × 배수 시간인 균형점으로 다가간다.
균형점과의 차이는 배수 시간(10분)이 지날 때마다 약 63%씩 줄어든다. Sweeney와
Sterman(2000)의 실험에서는 고학력 참가자들도 이런 저량·유량 문제를 자주 틀렸다.

```sd
stock water = 50                                               [liter]
flow inflow: -> water = faucet + STEP(faucet_change, 10)       [liter/minute]
flow outflow: water -> = water / drain_time                    [liter/minute]
aux equilibrium_water = inflow * drain_time                    [liter]
const faucet = 5                                               [liter/minute]
const faucet_change = 0                                        [liter/minute]
const drain_time = 10                                          [minute]
```
