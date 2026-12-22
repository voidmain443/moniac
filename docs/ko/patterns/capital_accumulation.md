# 자본 축적

함수: `pt.capital_accumulation` · 묶음: 경제

자본이 산출을 만들고, 산출의 일부가 저축되어 투자되며, 투자는 자본을 늘린다. 강화 루프다. 한편 자본은 자신의 크기에 비례해 낡아 없어진다. 균형 루프다. 성장이 이어지는지는 자본 한 단위가 산출을 얼마나 늘리는지에 달려 있다. 수확 체감이 있으면(`capital_share`가 1보다 작으면) 자본을 늘릴수록 산출이 덜 늘어나 투자가 감가상각보다 느리게 커지고, 자본은 둘이 같아지는 정상 상태로 다가간다.

노동력이 일정한 솔로 성장 모형의 핵심 구조이며, 라이브러리 모형 `solow_growth`는 여기에 인구 증가와 기술 진보를 더한 모형이다. 산출은 기준점에 대한 비율로 `productivity * (capital / reference_capital) ** capital_share`라고 쓴다. 모든 값의 단위를 검사할 수 있게 하기 위해서다.

## 모형에 더하기

```python
import moniac as mn
from moniac import patterns as pt

m = mn.Model("economy", stop=150, dt=0.25, method="rk4", time_unit="year")
s = pt.capital_accumulation(m, "economy", initial=40, saving_rate=0.2, depreciation_rate=0.05)
m.run()[[s.capital, s.output]].sd.plot()
```

![자본 축적의 행태](../assets/patterns/capital_accumulation_run.png)

자본 40에서 출발한 경제는 정상 상태의 자본 130를 향해 성장한다. 정상 상태에서는 연 32.4의 산출 가운데 20%를 저축해, 해마다 낡아 없어지는 자본 5%를 꼭 대체한다. 출발점에서 정상 상태까지 거리의 절반에 이르는 때는 22년이다.

함수와 기본값은 아래와 같다.

```text
pt.capital_accumulation(
    model, name,
    initial=100,
    saving_rate=0.2,
    depreciation_rate=0.05,
    capital_share=0.3,
    productivity=30,
    reference_capital=100,
    unit="USD",
)
```

## 구조

### 인과지도

![자본 축적: 인과지도](../assets/patterns/capital_accumulation_cld.svg)

`economy`의 변수에서 시작하거나 끝나는 인과 연결과, 이 연결이 이루는 피드백 루프를 그렸다. 상수는 그리지 않는다.

### 저량-유량도

![자본 축적: 저량-유량도](../assets/patterns/capital_accumulation_sfd.svg)

`m.diagram(expand="economy")`로 모듈 안을 펼친 그림이다. `expand`를 주지 않으면 모듈은 포트가 달린 상자 하나로 그려진다.

## 포트

| 포트 | 방향 | 단위 | 이름표 |
|---|---|---|---|
| `capital` | 출력 | `USD` | 자본 |
| `output` | 출력 | `USD/year` | 산출 |

포트는 모듈의 변수다. 결과와 식에서는 `economy.capital`로, 함수가 돌려준 모듈에서는 `s.capital`로 쓴다. 단위는 예제의 단위다. 이 구조에는 입력 포트가 없고, 매개변수가 행태를 정한다.

## 식

예제에서 `economy`에 들어간 변수다. 이름은 모듈 안에서 쓰는 대로 적었다. 수로 준 매개변수는 상수가 되므로 `m.run({"economy.initial": ...})`로 바꿔 실행할 수 있다.

| 변수 | 종류 | 식 | 단위 | 이름표 |
|---|---|---|---|---|
| `initial` | 상수 | `40` | `USD` | 초기 자본 |
| `saving_rate` | 상수 | `0.2` | `1` | 저축률 |
| `depreciation_rate` | 상수 | `0.05` | `1/year` | 감가상각률 |
| `capital_share` | 상수 | `0.3` | `1` | 자본소득분배율 |
| `productivity` | 상수 | `30` | `USD/year` | 기준 산출 |
| `reference_capital` | 상수 | `100` | `USD` | 기준 자본 |
| `capital` | 저량 | `INTEG(investment - depreciation, initial)` | `USD` | 자본 |
| `output` | 보조변수 | `productivity * (capital / reference_capital) ** capital_share` | `USD/year` | 산출 |
| `investment` | 유량 | `saving_rate * output` | `USD/year` | 투자 |
| `depreciation` | 유량 | `depreciation_rate * capital` | `USD/year` | 감가상각 |
| `consumption` | 보조변수 | `output - investment` | `USD/year` | 소비 |

## 사고실험

저축률이 높을수록 장기적으로 소비할 수 있는 양도 늘어나는가?

```python
runs = m.run({"economy.saving_rate": [0.1, 0.2, 0.3, 0.4]})
runs.plot("economy.consumption")
```

![자본 축적 사고실험](../assets/patterns/capital_accumulation_experiment.png)

아니다. 저축률이 10%, 20%, 30%, 40%일 때 150년 뒤의 소비는 각각 연 21.69, 25.92, 26.97, 26.15이다. 저축률이 자본소득분배율과 같은 30%일 때 가장 높다(황금률). 이보다 더 저축하면 늘어난 자본을 유지하는 비용이 그 자본이 늘리는 산출보다 크다.

## 참고문헌

- Solow, R. M. (1956). A contribution to the theory of economic growth. Quarterly Journal of Economics, 70(1), 65–94. https://doi.org/10.2307/1884513

API 레퍼런스: [`pt.capital_accumulation`](../reference/patterns.md#moniac.patterns.capital_accumulation). [구조 카탈로그](index.md)로 돌아가기.
