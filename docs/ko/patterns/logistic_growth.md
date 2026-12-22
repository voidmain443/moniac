# 로지스틱 성장

함수: `pt.logistic_growth` · 묶음: 성장과 조정

저량은 자신의 일정한 비율만큼 늘어나는데, 그 비율은 저량이 수용 한계를 채워 갈수록 직선으로 떨어진다. 두 루프가 저량 하나를 함께 움직인다. 저량이 작을 때는 성장의 강화 루프가 지배해 거의 지수적으로 늘고, 수용 한계에 가까워지면 과밀의 균형 루프가 지배해 성장이 멈춘다. 그 결과가 S자 성장이다. 순증가량은 저량이 수용 한계의 절반일 때 가장 크고, 지배 루프도 그때 바뀐다.

## 모형에 더하기

```python
import moniac as mn
from moniac import patterns as pt

m = mn.Model("pond", stop=30, dt=0.125, method="rk4", time_unit="year")
s = pt.logistic_growth(m, "fish", initial=10, growth_rate=0.5, carrying_capacity=1000, unit="fish")
m.run()[[s.population, s.net_growth]].sd.plot()
```

![로지스틱 성장의 행태](../assets/patterns/logistic_growth_run.png)

1,000마리를 수용하는 연못에 10마리를 넣으면 9.2년에 500마리를 넘는다. 이때 순증가량이 연 125마리로 가장 크다. 990마리에는 18.5년에 이른다.

함수와 기본값은 아래와 같다.

```text
pt.logistic_growth(
    model, name,
    initial=10,
    growth_rate=0.5,
    carrying_capacity=1000,
    unit="people",
)
```

## 구조

### 인과지도

![로지스틱 성장: 인과지도](../assets/patterns/logistic_growth_cld.svg)

`fish`의 변수에서 시작하거나 끝나는 인과 연결과, 이 연결이 이루는 피드백 루프를 그렸다. 상수는 그리지 않는다.

### 저량-유량도

![로지스틱 성장: 저량-유량도](../assets/patterns/logistic_growth_sfd.svg)

`m.diagram(expand="fish")`로 모듈 안을 펼친 그림이다. `expand`를 주지 않으면 모듈은 포트가 달린 상자 하나로 그려진다.

## 포트

| 포트 | 방향 | 단위 | 이름표 |
|---|---|---|---|
| `population` | 출력 | `fish` | 개체 수 |
| `net_growth` | 출력 | `fish/year` | 순증가량 |

포트는 모듈의 변수다. 결과와 식에서는 `fish.population`로, 함수가 돌려준 모듈에서는 `s.population`로 쓴다. 단위는 예제의 단위다. 이 구조에는 입력 포트가 없고, 매개변수가 행태를 정한다.

## 식

예제에서 `fish`에 들어간 변수다. 이름은 모듈 안에서 쓰는 대로 적었다. 수로 준 매개변수는 상수가 되므로 `m.run({"fish.initial": ...})`로 바꿔 실행할 수 있다.

| 변수 | 종류 | 식 | 단위 | 이름표 |
|---|---|---|---|---|
| `initial` | 상수 | `10` | `fish` | 초기값 |
| `growth_rate` | 상수 | `0.5` | `1/year` | 성장률 |
| `carrying_capacity` | 상수 | `1000` | `fish` | 수용 한계 |
| `population` | 저량 | `INTEG(net_growth, initial)` | `fish` | 개체 수 |
| `net_growth` | 유량 | `growth_rate * population * (1 - population / carrying_capacity)` | `fish/year` | 순증가량 |

## 사고실험

처음에 물고기를 열 배 넣으면 연못이 열 배 빨리 차는가?

```python
runs = m.run({"fish.initial": [10, 100]})
runs.plot(s.population)
```

![로지스틱 성장 사고실험](../assets/patterns/logistic_growth_experiment.png)

아니다. 100마리로 시작하면 990마리에 이르는 때가 18.5년에서 13.6년으로 당겨질 뿐이다. 처음에 많이 넣어 건너뛰는 것은 지수적으로 늘어나는 초기 4.9년이고, 수용 한계 근처에서 느려지는 마지막 구간은 그대로다.

## 참고문헌

- Verhulst, P.-F. (1838). Notice sur la loi que la population suit dans son accroissement. Correspondance mathématique et physique, 10, 113–121.
- Sterman, J. D. (2000). Business dynamics: Systems thinking and modeling for a complex world. Irwin/McGraw-Hill.

API 레퍼런스: [`pt.logistic_growth`](../reference/patterns.md#moniac.patterns.logistic_growth). [구조 카탈로그](index.md)로 돌아가기.
