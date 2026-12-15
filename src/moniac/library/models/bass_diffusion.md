---
id: bass_diffusion
title: {ko: 배스 확산 모형, en: Bass diffusion model}
description:
  ko: 신제품 채택은 광고(혁신 계수 p)와 입소문(모방 계수 q)으로 일어난다. 입소문은 채택자가 늘수록 강해지는 강화 루프이고 잠재 고객이 줄어드는 것은 균형 루프여서, 누적 채택은 S자 곡선을 그린다.
  en: Adoption of a new product comes from advertising (innovation coefficient p) and word of mouth (imitation coefficient q). Word of mouth is a reinforcing loop and the shrinking pool of potential adopters a balancing loop, so cumulative adoption follows an S-curve.
domain: [economics, marketing, innovation]
pattern: {ko: S자 성장, en: S-shaped growth}
time: {start: 0, stop: 20, dt: 0.0625, unit: year}
method: rk4
labels:
  ko: {potential_adopters: 잠재 고객, adopters: 채택자, adoption: 채택(판매), adoption_from_advertising: 광고에 의한 채택, adoption_from_word_of_mouth: 입소문에 의한 채택, market_size: 시장 규모, initial_adopters: 초기 채택자, innovation: 혁신 계수 p, imitation: 모방 계수 q}
  en: {potential_adopters: Potential adopters, adopters: Adopters, adoption: Adoption (sales), adoption_from_advertising: Adoption from advertising, adoption_from_word_of_mouth: Adoption from word of mouth, market_size: Market size, initial_adopters: Initial adopters, innovation: Innovation coefficient p, imitation: Imitation coefficient q}
references:
  - "Bass, F. M. (1969). A new product growth for model consumer durables. Management Science, 15(5), 215–227. https://doi.org/10.1287/mnsc.15.5.215"
experiments:
  - id: more_advertising
    question:
      ko: 광고 효과(p)를 두 배로 높이면 판매 정점은 몇 년 앞당겨지나?
      en: If advertising effectiveness (p) doubles, how many years earlier do sales peak?
    params: {innovation: 0.06}
    watch: [adoption, adopters]
  - id: weak_word_of_mouth
    question:
      ko: 입소문(q)이 약한 시장에서는 확산 곡선이 어떻게 달라지나?
      en: How does the diffusion curve change in a market with weak word of mouth (q)?
    params: {imitation: 0.1}
    watch: [adoption, adopters]
---

# 배스 확산 모형 · Bass diffusion model

배스(1969)는 신제품 구매자를 광고나 매체를 보고 스스로 사는 혁신 수용자(계수 p)와 먼저 산
사람을 보고 따라 사는 모방 수용자(계수 q)로 나눴다. 채택자가 늘수록 모방 구매가 늘어나는
강화 루프가 초기 성장을 이끌고, 잠재 고객이 줄어드는 균형 루프가 성장을 멈춘다. 판매(채택
흐름)는 ln(q/p)/(p+q)년에 정점에 이르며, 기본값(p = 0.03, q = 0.38)에서는 약 6.2년이다.

Bass (1969) split buyers of a new product into innovators, who buy because of advertising or
media (coefficient p), and imitators, who follow earlier buyers (coefficient q). Imitation
grows with the number of adopters, a reinforcing loop that drives early growth; the shrinking
pool of potential adopters is a balancing loop that ends it. Sales peak at ln(q/p)/(p+q)
years, about 6.2 years with the defaults (p = 0.03, q = 0.38).

```sd
stock potential_adopters = market_size - initial_adopters   [people]
stock adopters = initial_adopters                           [people]
flow adoption: potential_adopters -> adopters = (innovation + imitation * adopters / market_size) * potential_adopters   [people/year]
aux adoption_from_advertising = innovation * potential_adopters                               [people/year]
aux adoption_from_word_of_mouth = imitation * adopters / market_size * potential_adopters     [people/year]
const market_size = 1000000      [people]
const initial_adopters = 0       [people]
const innovation = 0.03          [1/year]   # p, coefficient of innovation
const imitation = 0.38           [1/year]   # q, coefficient of imitation
```
