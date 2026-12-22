# 배스 확산

함수: `pt.bass_diffusion` · 묶음: 확산

신제품은 두 경로로 퍼진다. 일부는 광고를 보고 채택하며, 그 속도는 아직 채택하지 않은 사람의 `innovation`(계수 p) 비율이다. 다른 일부는 채택자를 만나서 채택하며, 그 속도는 `imitation`(계수 q)에 시장에서 채택자가 차지하는 비율을 곱한 값이다. 채택자가 채택자를 만들기 때문에 입소문은 강화 루프이고, 줄어드는 잠재 고객은 성장을 끝내는 균형 루프다.

따라 할 채택자가 아직 없을 때 확산을 시작하게 하는 것은 광고인데, 로지스틱 성장에는 이런 시작점이 없다. 한 번만 사는 제품이라면 채택이 곧 판매량이고, 판매량은 정점까지 올랐다가 내려온다. 채택자 수는 S자 곡선을 그린다. 라이브러리 모형 `bass_diffusion`은 같은 식을 파일로 쓴 모형이다.

## 모형에 더하기

```python
import moniac as mn
from moniac import patterns as pt

m = mn.Model("launch", stop=20, dt=0.0625, method="rk4", time_unit="year")
s = pt.bass_diffusion(m, "product", market_size=1000, innovation=0.03, imitation=0.38)
m.run()[[s.adopters, s.adoption]].sd.plot()
```

![배스 확산의 행태](../assets/patterns/bass_diffusion_run.png)

1,000명 규모의 시장에서 채택은 6.2년에 연 111명으로 정점에 이르고, 이때 채택자는 460명이다. 시장의 절반이 채택하는 때는 6.6년이고, 20년 뒤 채택자는 996명이다.

함수와 기본값은 아래와 같다.

```text
pt.bass_diffusion(
    model, name,
    market_size=1000,
    innovation=0.03,
    imitation=0.38,
    initial_adopters=0,
    unit="people",
)
```

## 구조

### 인과지도

![배스 확산: 인과지도](../assets/patterns/bass_diffusion_cld.svg)

`product`의 변수에서 시작하거나 끝나는 인과 연결과, 이 연결이 이루는 피드백 루프를 그렸다. 상수는 그리지 않는다.

### 저량-유량도

![배스 확산: 저량-유량도](../assets/patterns/bass_diffusion_sfd.svg)

`m.diagram(expand="product")`로 모듈 안을 펼친 그림이다. `expand`를 주지 않으면 모듈은 포트가 달린 상자 하나로 그려진다.

## 포트

| 포트 | 방향 | 단위 | 이름표 |
|---|---|---|---|
| `adopters` | 출력 | `people` | 채택자 |
| `adoption` | 출력 | `people/year` | 채택 |

포트는 모듈의 변수다. 결과와 식에서는 `product.adopters`로, 함수가 돌려준 모듈에서는 `s.adopters`로 쓴다. 단위는 예제의 단위다. 이 구조에는 입력 포트가 없고, 매개변수가 행태를 정한다.

## 식

예제에서 `product`에 들어간 변수다. 이름은 모듈 안에서 쓰는 대로 적었다. 수로 준 매개변수는 상수가 되므로 `m.run({"product.market_size": ...})`로 바꿔 실행할 수 있다.

| 변수 | 종류 | 식 | 단위 | 이름표 |
|---|---|---|---|---|
| `market_size` | 상수 | `1000` | `people` | 시장 규모 |
| `innovation` | 상수 | `0.03` | `1/year` | 혁신 계수 |
| `imitation` | 상수 | `0.38` | `1/year` | 모방 계수 |
| `initial_adopters` | 상수 | `0` | `people` | 초기 채택자 |
| `potential_adopters` | 저량 | `INTEG(- adoption, market_size - initial_adopters)` | `people` | 잠재 고객 |
| `adopters` | 저량 | `INTEG(adoption, initial_adopters)` | `people` | 채택자 |
| `adoption_from_advertising` | 보조변수 | `innovation * potential_adopters` | `people/year` | 광고에 의한 채택 |
| `adoption_from_word_of_mouth` | 보조변수 | `imitation * potential_adopters * adopters / market_size` | `people/year` | 입소문에 의한 채택 |
| `adoption` | 유량 | `adoption_from_advertising + adoption_from_word_of_mouth` | `people/year` | 채택 |

## 사고실험

입소문의 효과가 절반이면 판매 정점은 얼마나 늦어지는가?

```python
runs = m.run({"product.imitation": [0.19, 0.38]})
runs.plot(s.adoption)
```

![배스 확산 사고실험](../assets/patterns/bass_diffusion_experiment.png)

2.2년 늦어진다. 판매 정점이 6.2년에서 8.4년으로 밀리고, 정점의 높이는 연 111명에서 64명으로 낮아진다. 결국 채택하는 사람은 같고, 채택이 더 긴 기간에 걸쳐 일어난다.

## 참고문헌

- Bass, F. M. (1969). A new product growth for model consumer durables. Management Science, 15(5), 215–227. https://doi.org/10.1287/mnsc.15.5.215

API 레퍼런스: [`pt.bass_diffusion`](../reference/patterns.md#moniac.patterns.bass_diffusion). [구조 카탈로그](index.md)로 돌아가기.
