# moniac이 피드백 루프와 루프 극성을 찾는 방법

`m.loops()`는 모형의 피드백 루프를 모두 찾아 강화 루프 R과 균형 루프 B로 나눈다. moniac은 두 단계로
루프를 찾는다. 먼저 모형을 실행하고 식마다 입력을 조금씩 움직여 인과 연결마다 극성을 잰다. 그다음 연결이
이루는 그래프에서 닫힌 경로를 찾고, 경로를 따라 부호를 곱한다. 이 페이지는 두 단계와 그 결과의 뜻을
설명한다.

## 연결: 식이 쓰는 변수

식에는 그 식이 읽는 변수가 적혀 있으므로 연결은 식에서 바로 나온다. `fish`를 쓰는 `births`의 식이 있으면
`fish → births` 연결이 생긴다. 유량은 저량으로 가는 연결을 더한다. 채우는 저량으로는 양의 연결이,
비우는 저량으로는 음의 연결이 간다. `INTEG(net_flow, initial)`로 쓴 저량은 순유량 식에 있는 변수마다
연결을 하나씩 받는다.

상수와 자료 변수는 연결에는 나오지만 루프에는 들지 않는다. 모형 안의 어떤 변수도 이들에게 되돌아가지
않기 때문이다. 표 함수는 그 함수를 부르는 식의 일부이므로, 연결은 표 함수의 입력에서 그 식으로 간다.

## 극성: 유도하지 않고 잰다

다른 조건이 같을 때 원인이 커지면 결과도 커지는 연결은 양의 연결이고, 결과가 작아지면 음의 연결이다.
moniac은 이 극성을 잰다. 모형을 한 번 실행하고 실행 기간에서 고르게 떨어진 일곱 시점을 고른다. 시점마다
입력 하나를 그 크기의 100만분의 1만큼 올리고 내려 식을 두 번 계산한다. 이때 다른 입력은 실행에서 나온
값을 그대로 둔다. 두 계산의 차이의 부호가 그 시점의 극성이다.

| 일곱 시점의 부호 | 극성 |
|---|---|
| 모두 양수(또는 0) | `+` |
| 모두 음수(또는 0) | `-` |
| 양수와 음수가 섞임 | `±`: 극성이 상태에 따라 다르다 |
| 모두 0 | `0`: 이 실행에서는 입력이 영향을 주지 않는다 |

식에서 부호를 유도하지 않고 재기 때문에, 모형이 실행할 수 있는 식이면 무엇이든 다룰 수 있다. 표 함수,
`MIN`과 `MAX`, `IF THEN ELSE`, 그리고 식이 따로 없는 `@mn.vectorize` 파이썬 함수까지 된다. 대신 그
결과는 실행이 지나간 상태만 설명한다. 실행의 범위 밖에서만 부호가 바뀌는 연결은 실행에서 보인 부호를
유지한다. 다른 실행에서 재려면 `m.links(params=...)`나 `run_kwargs=`를 쓴다.

평활 함수와 지연 함수(`SMOOTH`, `DELAY1`, `DELAY3`, `TREND` 등)는 안에 저량을 숨기고 있다. 잴 때는 이런
함수를 그 입력으로 바꾼다. 그래서 `SMOOTH(inventory, 2)`를 거치는 연결은 `inventory`에서 오는 양의
연결로 세고, 지연(`delayed`)으로 표시한다.

```python
import moniac as mn

mn.set_lang("ko")

shop = mn.Model("shop", stop=30, time_unit="week")
inventory = shop.stock("inventory", 100, unit="units")
desired = shop.const("desired", 150, unit="units")
adjustment = shop.const("adjustment_time", 4, unit="week")
perceived = shop.aux("perceived_inventory", mn.smooth(inventory, 2), unit="units")
shop.flow("production", (desired - perceived) / adjustment, target=inventory, unit="units/week")
shop.links()
```

표에는 연결마다 한 행이 있고, 열 `polarity`, `delayed`, `kind`에 극성, 지연 여부, 종류가 나온다. 종류는
세 가지다. `info`는 식을 거치는 연결, `flow`는 저량으로 들어가거나 나오는 유량, `rate`는 `INTEG`로 쓴
저량으로 들어가는 연결이다. `perceived_inventory → production`은 음의 연결이다.
`adjustment_time → production`은 `±`인데, 인지한 재고가 목표를 넘어서면서 조정 시간으로 나누는 재고
차이의 부호가 실행 도중에 바뀌기 때문이다.

## 루프: 그래프의 닫힌 경로

저량, 유량, 보조변수와 그 사이의 연결은 방향 그래프를 이룬다. 피드백 루프는 이 그래프에서 같은 변수를
두 번 지나지 않는 닫힌 경로다. moniac은 변수마다 차례로 깊이 우선 탐색을 하면서 정해진 순서에서 뒤에
오는 변수만 방문한다. 그래서 루프마다 한 번씩만 찾는다. 탐색은 루프 5,000개에서 멈춘다(`max_loops=`).
루프의 수는 변수의 수보다 훨씬 빨리 늘 수 있어서, 큰 모형에는 루프가 그만큼 있을 수 있다.

루프 극성은 루프에 있는 연결의 부호를 모두 곱해 정한다. 음의 연결이 짝수 개면 강화 루프, 홀수 개면 균형
루프다. 연결 가운데 하나라도 `±`나 `0`이면 루프 극성을 정할 수 없다.

```python
shop.loops()
```

이 가게 모형에는 `inventory → perceived_inventory → production → inventory` 루프 하나가 있다. 음의
연결이 하나이므로 균형 루프 B1이고, 평활을 거치므로 지연된 루프다.

루프 이름은 강화 루프가 R1, R2 …, 균형 루프가 B1, B2 …, 극성을 정할 수 없는 루프가 U1 …이고, 종류마다
짧은 루프부터 번호를 붙인다. 루프의 경로는 그 루프의 첫 저량에서 시작한다. 표에는 변수의 수(`length`),
저량의 수, 지연 여부, 변수 목록도 나온다.

## 식 하나, 루프 둘

식을 어떻게 쓰느냐에 따라 moniac이 볼 수 있는 것이 달라진다. 어장의 로지스틱 성장 모형에서는 재생산이
식 하나다.

```python
fishery = mn.Model("fishery", stop=40, time_unit="year")
fish = fishery.stock("fish", 100, unit="tonnes")
capacity = fishery.const("capacity", 1000, unit="tonnes")
rate = fishery.const("growth_rate", 0.4, unit="1/year")
fishery.flow("regrowth", rate * fish * (1 - fish / capacity), target=fish, unit="tonnes/year")
fishery.loops()[["type", "path"]]      # U1: fish → regrowth → fish
```

물고기가 수용 한계의 절반보다 적은 동안에는 저량이 늘수록 재생산이 늘고, 그보다 많아지면 줄어든다.
그래서 100톤에서 1,000톤까지 가는 실행에서 `fish → regrowth` 연결은 `±`이고 루프 극성은 정해지지 않는다.
저량이 500톤 아래에 머무는 처음 5년만 보면 같은 루프가 강화 루프다.
`fishery.loops(run_kwargs={"stop": 5})`는 R1을 돌려준다.

같은 모형을 유량 둘로 쓰면 극성이 정해진 루프 둘이 생긴다. 하나는 출생, 하나는 밀집 때문에 늘어나는
사망이다.

```python
fishery2 = mn.Model("fishery", stop=40, time_unit="year")
fish = fishery2.stock("fish", 100, unit="tonnes")
capacity = fishery2.const("capacity", 1000, unit="tonnes")
rate = fishery2.const("growth_rate", 0.4, unit="1/year")
fishery2.flow("births", rate * fish, target=fish, unit="tonnes/year")
fishery2.flow("crowding_deaths", rate * fish * fish / capacity, source=fish, unit="tonnes/year")
fishery2.loops()[["type", "path"]]     # births를 지나는 R1, crowding_deaths를 지나는 B1
```

두 실행은 똑같다. 달라진 것은 moniac과 독자가 볼 수 있는 구조뿐이다. 시스템 다이내믹스에서 흔히 하는
조언도 같다. 메커니즘마다 유량이나 보조변수를 따로 두면 루프마다 극성이 하나로 정해진다.

## 인과지도

텍스트로 쓴 인과지도 `mn.cld("income -> consumption (+)\n...")`에는 잴 식이 없다. 극성은 텍스트에 적힌
그대로이고, 같은 탐색이 루프와 루프 극성을 찾는다.

## 극성이 알려 주지 않는 것

극성은 루프가 어느 쪽으로 미는지를 알려 줄 뿐, 얼마나 세게 미는지는 알려 주지 않는다. 어장 모형의
강화 루프와 균형 루프는 실행 내내 함께 작동한다. 저량이 커질수록 균형 루프가 강해져서 결국 지배 루프가
되고, 그래서 성장이 느려진다. 어느 시점에 어느 루프가 행태를 지배하는지는 다른 질문이고, 이 질문에
답하는 루프 지배력 분석은 계획되어 있다.
