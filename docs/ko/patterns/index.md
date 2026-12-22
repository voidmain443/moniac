# 구조 카탈로그

시스템 다이내믹스 모형에는 목표로 다가가는 저량, 지연, 공급선이 있는 재고처럼 작은 구조 몇
가지가 거의 빠짐없이 나온다. `moniac.patterns`는 이런 구조를 함수로 제공한다. 함수마다 구조
하나를 [모듈](../python.md#modules-and-macros)로 모형에 더하고 그 모듈을 돌려준다. 그래서 구조
하나는 모형의 한 줄이 되고, 같은 구조를 필요한 만큼 여러 번 쓸 수 있다.

```python
import moniac as mn
from moniac import patterns as pt

m = mn.Model("beer_game", stop=40, dt=0.25, time_unit="week")
incoming = m.aux("customer_demand", 4 + mn.step(4, 5), unit="cases/week")
stages = []
for name in ["retailer", "wholesaler", "distributor", "factory"]:
    stage = pt.stock_management(m, name, demand=incoming, delay=2, adjustment_time=4)
    stages.append(stage)
    incoming = stage.orders              # 다음 단계는 이 단계의 주문을 수요로 받는다

m.run()[[s.inventory for s in stages]].sd.plot()
```

- 구조의 변수는 모듈에 속한다. 결과, 식, 실행할 때 바꾸는 값에서는 `retailer.inventory`로,
  파이썬에서는 `stage.inventory`로 쓴다.
- 포트는 구조가 모형에서 받는 입력과 모형에 내주는 출력이다. 입력에는 수나 모형의 식을 준다.
- 수로 준 매개변수는 모듈의 상수가 되어 실행할 때 바꿀 수 있고
  (`m.run({"retailer.delay": 4})`), 식으로 준 매개변수는 보조변수가 된다.
- 모든 변수에는 `unit=`과 모형의 시간 단위로 만든 단위가 붙어 `m.check()`가 빈 목록을
  돌려준다. 그래프와 구조도에 쓰는 한국어 이름표도 붙는다.
- 구조는 모듈일 뿐이다. 모형은 같은 식을 손으로 풀어 썼을 때와 같은 값을 계산하고,
  `m.save()`는 구조를 `module` 블록으로 저장한다.

`pt.catalog()`는 아래 목록을 표로 돌려준다. 페이지마다 인과지도, 저량-유량도, 전형적인 행태,
식, 사고실험 하나와 출처를 실었다. 페이지는 `scripts/make_catalog.py`가 예제를 모두 실행해
만들기 때문에, 그림과 본문의 숫자는 패키지가 계산한 값 그대로다.

## 성장과 조정

교재에서 다루는 주제: 지수적 변화, 목표로 다가가는 점근 행태, 성장의 한계.

| 구조 | 함수 | 입력 | 출력 |
|---|---|---|---|
| [지수 성장](exponential_growth.md) | `pt.exponential_growth` | – | `quantity`, `growth` |
| [지수 감소](exponential_decay.md) | `pt.exponential_decay` | – | `quantity`, `decay` |
| [목표 추구](goal_seeking.md) | `pt.goal_seeking` | `goal` | `state`, `adjustment` |
| [로지스틱 성장](logistic_growth.md) | `pt.logistic_growth` | – | `population`, `net_growth` |
| [과잉 성장과 붕괴](overshoot_and_collapse.md) | `pt.overshoot_and_collapse` | – | `population`, `resource` |

## 지연과 기대

교재에서 다루는 주제: 지연과 기대, 지연이 만드는 진동.

| 구조 | 함수 | 입력 | 출력 |
|---|---|---|---|
| [물질 지연](material_delay.md) | `pt.material_delay` | `inflow` | `outflow`, `in_transit` |
| [정보 지연](information_delay.md) | `pt.information_delay` | `actual` | `perceived` |
| [적응적 기대](adaptive_expectations.md) | `pt.adaptive_expectations` | `actual` | `expected` |
| [추세 외삽](trend_extrapolation.md) | `pt.trend_extrapolation` | `actual` | `trend`, `forecast` |

## 사슬

교재에서 다루는 주제: 이어진 저량 사이의 천이.

| 구조 | 함수 | 입력 | 출력 |
|---|---|---|---|
| [노화 사슬](aging_chain.md) | `pt.aging_chain` | `inflow` | `total`, `outflow` |
| [공동 흐름](coflow.md) | `pt.coflow` | `quantity`, `inflow`, `outflow`, `inflow_attribute` | `average` |

## 의사결정

교재에서 다루는 주제: 재고와 주문, 생산 능력.

| 구조 | 함수 | 입력 | 출력 |
|---|---|---|---|
| [재고 관리](stock_management.md) | `pt.stock_management` | `demand` | `orders`, `inventory` |
| [생산 능력 확충](capacity_expansion.md) | `pt.capacity_expansion` | `demand` | `capacity`, `utilisation` |

## 확산

교재에서 다루는 주제: 제품과 질병의 확산.

| 구조 | 함수 | 입력 | 출력 |
|---|---|---|---|
| [배스 확산](bass_diffusion.md) | `pt.bass_diffusion` | – | `adopters`, `adoption` |
| [SIR 전염병](sir.md) | `pt.sir` | – | `susceptible`, `infectious`, `recovered` |

## 경쟁과 학습

교재에서 다루는 주제: 경쟁과 학습.

| 구조 | 함수 | 입력 | 출력 |
|---|---|---|---|
| [학습 곡선](learning_curve.md) | `pt.learning_curve` | `production` | `unit_cost`, `experience` |
| [매력도와 시장 점유율](market_share.md) | `pt.market_share` | `attractiveness`, `competitor_attractiveness` | `market_share` |

## 경제

교재에서 다루는 주제: 여러 유형을 합친 경제 모형.

| 구조 | 함수 | 입력 | 출력 |
|---|---|---|---|
| [자본 축적](capital_accumulation.md) | `pt.capital_accumulation` | – | `capital`, `output` |
| [부채 동학](debt_dynamics.md) | `pt.debt_dynamics` | `income` | `debt`, `debt_ratio` |

## 직접 만드는 구조

구조는 `mn.Module`을 상속한 클래스다. `inputs`와 `outputs`를 적고 `build`에서 변수를 더하면
된다. 방법은 [파이썬 가이드](../python.md#modules-and-macros)에 있다. 이 카탈로그의 구조는
`pt.Pattern`을 상속한다. `pt.Pattern`은 수를 상수로, 식을 보조변수로 만드는 `param`과
이름표를 더한 클래스다.

## 저량 여러 개와 차원

n차 물질 지연과 노화 사슬은 저량이 줄지어 이어진 구조다. 두 구조 모두 차원이 있는 저량 하나로
만들지 않고, 이름이 따로 있는 저량 여러 개(`stage_1`, `stage_2`, `young`, `adult`, `old`)로
만들었다. 지연의 단계는 수가 적고 모듈 밖의 식에 쓰이지 않는다. 노화 사슬의 코호트는 체류 시간과
유출 비율이 서로 다르고, 모형을 쓰는 사람은 보통 그 가운데 하나를 `people.adult`처럼 이름으로
식에 쓴다. 차원은 모형 전체에 선언되므로 구조가 차원을 더하면 모형의 차원과 이름이 겹칠 수 있고,
저량-유량도에서 사슬이 보이지 않는다. 코호트가 수십 개인 모형이라면 이 구조 옆에 차원을 직접 선언해 쓰면 된다.

## 출처

카탈로그의 글과 식, 그림은 모두 moniac에서 새로 작성했다. 묶음 옆에 적은 교재 주제는
강의에서 보통 그 구조를 다루는 단원을 가리킨다. 이런 작은 구조의 목록은 Hines가 처음
정리했다. 구조별 출처는 각 페이지에 있다.

- Hines, J. (2005). Molecules of structure: Building blocks for system dynamics models
  (Version 2.02). LeapTec and Ventana Systems.
- Sterman, J. D. (2000). Business dynamics: Systems thinking and modeling for a complex
  world. Irwin/McGraw-Hill.
