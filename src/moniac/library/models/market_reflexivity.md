---
id: market_reflexivity
title: {ko: 시장의 재귀성(교육용 장난감 모형), en: Market reflexivity (a teaching toy model)}
description:
  ko: 가격 상승이 추세 추종 매수를 부르고 그 매수가 다시 가격을 올리는 강화 루프와, 가치와 가격의 괴리를 좁히는 균형 루프가 경쟁한다. 추세 추종의 힘이 임계값을 넘으면 뉴스 한 번에도 거품과 붕괴가 반복된다.
  en: A reinforcing loop (rising prices attract trend followers whose buying raises prices further) competes with a balancing loop (value investors close the gap between price and value). Above a threshold strength of trend following, a single piece of news sets off repeated booms and busts.
domain: [finance, investment, behavioral]
pattern: {ko: 감쇠 진동 또는 거품-붕괴 순환, en: damped oscillation or boom-bust cycles}
time: {start: 0, stop: 40, dt: 0.03125, unit: year}
method: rk4
labels:
  ko: {price: 가격, fundamental_value: 내재 가치, price_change: 가격 변화, value_change: 가치 변화, price_return: 가격 수익률, perceived_trend: 체감 추세, valuation_gap: 가치 대비 괴리(로그), value_growth: 가치 증가율, news: 뉴스 충격, max_return: 최대 수익률, trend_weight: 추세 추종 강도, trend_time: 추세 인식 기간, value_weight: 가치 회귀 강도, base_growth: 기본 가치 증가율, reflexivity: 재귀성(가격이 가치에 미치는 영향), news_size: 뉴스 크기, news_time: 뉴스 시점}
  en: {price: Price, fundamental_value: Fundamental value, price_change: Price change, value_change: Value change, price_return: Price return, perceived_trend: Perceived trend, valuation_gap: Valuation gap (log), value_growth: Value growth, news: News shock, max_return: Maximum return, trend_weight: Trend-following strength, trend_time: Trend perception time, value_weight: Value reversion strength, base_growth: Base value growth, reflexivity: Reflexivity (effect of price on value), news_size: News size, news_time: News time}
references:
  - "Soros, G. (1987). The Alchemy of Finance: Reading the Mind of the Market. Simon & Schuster."
experiments:
  - id: momentum_market
    question:
      ko: 추세 추종 강도가 0.8에서 1.6으로 커지면 한 번의 호재 뉴스가 어떤 가격 경로를 만드나?
      en: If trend following strengthens from 0.8 to 1.6, what price path follows a single piece of good news?
    params: {trend_weight: 1.6}
    watch: [price, fundamental_value]
  - id: reflexive_boom
    question:
      ko: 높은 가격이 실제 가치까지 끌어올리는 재귀성이 더해지면 거품의 크기와 길이는 어떻게 바뀌나?
      en: If high prices also lift fundamental value (reflexivity), how do the size and length of the boom change?
    baseline: {trend_weight: 1.6}
    params: {trend_weight: 1.6, reflexivity: 0.3}
    watch: [price, fundamental_value]
---

# 시장의 재귀성 · Market reflexivity

소로스(1987)가 말한 재귀성, 곧 시장 참가자의 인식이 가격을 움직이고 가격이 다시 인식과
기초 여건을 바꾸는 순환에서 착안한 교육용 모형이다. 소로스가 제시한 수식 모형은 아니다.
가격 수익률은 최근 가격 추세(강화 루프)와 내재 가치 대비 괴리(균형 루프)의 가중합이며,
TANH로 연 ±100% 안에 묶었다. 추세 추종 강도 w가 1 + (가치 회귀 강도 × 추세 인식 기간) =
1.25를 넘으면 균형점이 불안정해진다. 이때 1년 시점의 호재 하나가 거품과 붕괴의 반복으로
이어진다. 재귀성 계수를 양수로 두면 높은 가격이 내재 가치까지 끌어올린다.

A teaching model inspired by Soros's (1987) idea of reflexivity, in which participants'
perceptions move prices and prices in turn change perceptions and fundamentals. It is not a
model Soros himself wrote down. The price return is a weighted sum of the recent price trend (a
reinforcing loop) and the gap between value and price (a balancing loop), bounded to ±100% a
year by TANH. When trend-following strength w exceeds 1 + value reversion × trend perception
time = 1.25, the equilibrium becomes unstable, and one piece of good news in year 1 sets off
repeated booms and busts. A positive reflexivity coefficient lets high prices raise
fundamental value as well.

```sd
stock price = 100                                                    [USD]
stock fundamental_value = 100                                        [USD]
flow price_change: -> price = price * price_return                   [USD/year]
flow value_change: -> fundamental_value = fundamental_value * value_growth   [USD/year]
aux price_return = max_return * TANH((trend_weight * perceived_trend + value_weight * valuation_gap + news) / max_return)   [1/year]
aux perceived_trend = TREND(price, trend_time, base_growth)          [1/year]
aux valuation_gap = LN(fundamental_value / price)                    [1]
aux value_growth = base_growth + reflexivity * LN(price / fundamental_value)   [1/year]
aux news = news_size * PULSE(news_time, 0.25)                        [1/year]
const max_return = 1                 [1/year]
const trend_weight = 0.8             [1]
const trend_time = 0.5               [year]
const value_weight = 0.5             [1/year]
const base_growth = 0.03             [1/year]
const reflexivity = 0                [1/year]
const news_size = 0.8                [1/year]
const news_time = 1                  [year]
```
