# 과잉 성장과 붕괴

함수: `pt.overshoot_and_collapse` · 묶음: 성장과 조정

숲처럼 다시 자라는 자원에 기대어 사는 인구다. 자원이 넉넉할수록 출생이 많고, 사람마다 자원을 수확한다. 인구 증가는 강화 루프이고, 줄어드는 자원이 이를 누르는 균형 루프를 만든다. 그런데 자원은 다시 자라는 데 오래 걸리는 저량이어서 이 균형 루프는 자원이 이미 줄어든 뒤에야 작동한다.

로지스틱 성장에서는 한계가 고정돼 있어 저량이 그 아래에서 멈춘다. 이 구조에서는 인구가 한계 자체를 깎아 내리므로, 인구가 자원이 감당할 수준을 넘어 늘어난 뒤 자원과 함께 줄어든다.

## 모형에 더하기

```python
import moniac as mn
from moniac import patterns as pt

m = mn.Model("island", stop=300, dt=0.25, method="rk4", time_unit="year")
s = pt.overshoot_and_collapse(m, "island")
m.run()[[s.population, s.resource]].sd.plot()
```

![과잉 성장과 붕괴의 행태](../assets/patterns/overshoot_and_collapse_run.png)

나무 12,000그루가 있는 섬에서 40명으로 시작한 인구는 63년에 360명까지 늘어난다. 이때 나무는 4,798그루만 남아 출생이 사망보다 적어지고, 인구는 300년에 9명까지 줄어든다. 이 자원이 계속 부양할 수 있는 인구는 72명인데, 정점의 인구는 그 5.0배였다.

함수와 기본값은 아래와 같다.

```text
pt.overshoot_and_collapse(
    model, name,
    initial=40,
    birth_rate=0.1,
    lifetime=25,
    resource_capacity=12000,
    regeneration_rate=0.01,
    harvest_per_person=1,
    initial_resource=None,
    unit="people",
    resource_unit="trees",
)
```

## 구조

### 인과지도

![과잉 성장과 붕괴: 인과지도](../assets/patterns/overshoot_and_collapse_cld.svg)

`island`의 변수에서 시작하거나 끝나는 인과 연결과, 이 연결이 이루는 피드백 루프를 그렸다. 상수는 그리지 않는다.

### 저량-유량도

![과잉 성장과 붕괴: 저량-유량도](../assets/patterns/overshoot_and_collapse_sfd.svg)

`m.diagram(expand="island")`로 모듈 안을 펼친 그림이다. `expand`를 주지 않으면 모듈은 포트가 달린 상자 하나로 그려진다.

## 포트

| 포트 | 방향 | 단위 | 이름표 |
|---|---|---|---|
| `population` | 출력 | `people` | 인구 |
| `resource` | 출력 | `trees` | 자원 |

포트는 모듈의 변수다. 결과와 식에서는 `island.population`로, 함수가 돌려준 모듈에서는 `s.population`로 쓴다. 단위는 예제의 단위다. 이 구조에는 입력 포트가 없고, 매개변수가 행태를 정한다.

## 식

예제에서 `island`에 들어간 변수다. 이름은 모듈 안에서 쓰는 대로 적었다. 수로 준 매개변수는 상수가 되므로 `m.run({"island.initial": ...})`로 바꿔 실행할 수 있다.

| 변수 | 종류 | 식 | 단위 | 이름표 |
|---|---|---|---|---|
| `initial` | 상수 | `40` | `people` | 초기 인구 |
| `birth_rate` | 상수 | `0.1` | `1/year` | 최대 출생률 |
| `lifetime` | 상수 | `25` | `year` | 수명 |
| `resource_capacity` | 상수 | `12000` | `trees` | 자원 수용 한계 |
| `regeneration_rate` | 상수 | `0.01` | `1/year` | 재생률 |
| `harvest_per_person` | 상수 | `1` | `trees/(people*year)` | 1인당 수확량 |
| `population` | 저량 | `INTEG(births - deaths, initial)` | `people` | 인구 |
| `resource` | 저량 | `INTEG(regeneration - harvest, resource_capacity)` | `trees` | 자원 |
| `availability` | 보조변수 | `resource / resource_capacity` | `1` | 자원 가용도 |
| `births` | 유량 | `population * birth_rate * availability` | `people/year` | 출생 |
| `deaths` | 유량 | `population / lifetime` | `people/year` | 사망 |
| `regeneration` | 유량 | `regeneration_rate * resource * (1 - availability)` | `trees/year` | 재생량 |
| `harvest` | 유량 | `population * harvest_per_person * availability` | `trees/year` | 수확량 |

## 사고실험

자원이 네 배 빨리 다시 자라면 붕괴를 피할 수 있는가?

```python
runs = m.run({"island.regeneration_rate": [0.01, 0.04]})
runs.plot(s.population)
```

![과잉 성장과 붕괴 사고실험](../assets/patterns/overshoot_and_collapse_experiment.png)

붕괴의 크기가 줄어든다. 재생률이 0.04이면 인구는 506명에서 정점을 찍고 210명으로 줄어 정점보다 58% 낮아진다. 재생률이 0.01일 때는 98% 낮아졌다. 그래도 과잉 성장은 남는다. 수확이 자원 부족으로 나타나기까지의 지연이 그대로이기 때문이다.

## 참고문헌

- Brander, J. A., & Taylor, M. S. (1998). The simple economics of Easter Island: A Ricardo-Malthus model of renewable resource use. American Economic Review, 88(1), 119–138.
- Meadows, D. H., Meadows, D. L., Randers, J., & Behrens, W. W., III (1972). The limits to growth. Universe Books.

API 레퍼런스: [`pt.overshoot_and_collapse`](../reference/patterns.md#moniac.patterns.overshoot_and_collapse). [구조 카탈로그](index.md)로 돌아가기.
