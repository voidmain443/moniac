# 매력도와 시장 점유율

함수: `pt.market_share` · 묶음: 경쟁과 학습

고객은 제품을 비교한다. 이 구조는 제품마다 매력도를 둔다. 매력도는 가격, 품질, 납기처럼 고객이 따지는 요소로 모형이 만드는 양수다. 한 제품의 점유율은 그 제품의 매력도를 모든 제품의 매력도 합으로 나눈 값이다. 그러면 점유율의 합은 언제나 1이고, 점유율은 다른 제품과 비교한 매력도로 정해진다.

고객이 한꺼번에 옮겨 가지는 않으므로 시장 점유율은 매력도에 따른 점유율에 `adjustment_time`에 걸쳐 다가가는 저량이다. 학습 곡선이나 사용자 네트워크처럼 점유율이 높을수록 좋아지는 변수에서 매력도를 가져오면, 큰 제품이 더 커지는 강화 루프가 된다.

## 모형에 더하기

```python
import moniac as mn
from moniac import patterns as pt

m = mn.Model("market", stop=20, dt=0.125, method="rk4", time_unit="year")
ours = m.aux("our_attractiveness", 1 + mn.step(1, 5), unit="1")
others = m.const("other_products", 3, unit="1")
s = pt.market_share(m, "product", attractiveness=ours, competitor_attractiveness=others,
                    adjustment_time=2)
m.run()[[s.market_share, "product.indicated_share"]].sd.plot()
```

![매력도와 시장 점유율의 행태](../assets/patterns/market_share_run.png)

우리 제품의 매력도는 1이고 나머지 제품의 합은 3이어서 점유율은 25%다. 5년에 우리 제품의 매력도가 두 배가 된다. 매력도에 따른 점유율은 곧바로 40%로 뛰고 시장 점유율이 이를 따라간다. 2년 뒤에는 34.5%, 실행이 끝날 때는 40.0%다.

함수와 기본값은 아래와 같다.

```text
pt.market_share(
    model, name,
    attractiveness,
    competitor_attractiveness,
    adjustment_time=2,
    initial=None,
)
```

## 구조

### 인과지도

![매력도와 시장 점유율: 인과지도](../assets/patterns/market_share_cld.svg)

`product`의 변수에서 시작하거나 끝나는 인과 연결과, 이 연결이 이루는 피드백 루프를 그렸다. 상수는 그리지 않는다. 이 연결로 이어진 `product` 밖의 변수(`our_attractiveness`)도 함께 그렸다.

### 저량-유량도

![매력도와 시장 점유율: 저량-유량도](../assets/patterns/market_share_sfd.svg)

`m.diagram(expand="product")`로 모듈 안을 펼친 그림이다. `expand`를 주지 않으면 모듈은 포트가 달린 상자 하나로 그려진다.

## 포트

| 포트 | 방향 | 단위 | 이름표 |
|---|---|---|---|
| `attractiveness` | 입력 | `1` | 매력도 |
| `competitor_attractiveness` | 입력 | `1` | 경쟁 제품의 매력도 |
| `market_share` | 출력 | `1` | 시장 점유율 |

포트는 모듈의 변수다. 결과와 식에서는 `product.market_share`로, 함수가 돌려준 모듈에서는 `s.market_share`로 쓴다. 단위는 예제의 단위다.

## 식

예제에서 `product`에 들어간 변수다. 이름은 모듈 안에서 쓰는 대로 적었다. 수로 준 매개변수는 상수가 되므로 `m.run({"product.adjustment_time": ...})`로 바꿔 실행할 수 있다.

| 변수 | 종류 | 식 | 단위 | 이름표 |
|---|---|---|---|---|
| `attractiveness` | 입력 | `our_attractiveness` | `1` | 매력도 |
| `competitor_attractiveness` | 입력 | `other_products` | `1` | 경쟁 제품의 매력도 |
| `adjustment_time` | 상수 | `2` | `year` | 조정 시간 |
| `indicated_share` | 보조변수 | `attractiveness / (attractiveness + competitor_attractiveness)` | `1` | 매력도에 따른 점유율 |
| `market_share` | 저량 | `INTEG(share_change, indicated_share)` | `1` | 시장 점유율 |
| `share_change` | 유량 | `(indicated_share - market_share) / adjustment_time` | `1/year` | 점유율 변화 |

## 사고실험

매력도가 두 배가 됐는데 점유율은 25%에서 50%가 아니라 40%로 올랐다. 경쟁 제품도 매력도를 두 배로 높여 대응하면 어떻게 되는가?

```python
runs = m.run({"other_products": [3, 6]})
runs.plot(s.market_share)
```

![매력도와 시장 점유율 사고실험](../assets/patterns/market_share_experiment.png)

실행이 끝날 때 점유율은 25.0%로, 처음 수준으로 돌아간다. 2 대 6은 1 대 3과 같기 때문이다. 이 실행의 5년까지는 가만히 있을 때 잃는 것을 보여 준다. 경쟁 제품만 좋아진 동안 점유율은 14.3%였다.

## 참고문헌

- Bell, D. E., Keeney, R. L., & Little, J. D. C. (1975). A market share theorem. Journal of Marketing Research, 12(2), 136–141. https://doi.org/10.1177/002224377501200202
- Sterman, J. D. (2000). Business dynamics: Systems thinking and modeling for a complex world. Irwin/McGraw-Hill.

API 레퍼런스: [`pt.market_share`](../reference/patterns.md#moniac.patterns.market_share). [구조 카탈로그](index.md)로 돌아가기.
