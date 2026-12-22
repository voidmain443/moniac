# 생산 능력 확충

함수: `pt.capacity_expansion` · 묶음: 의사결정

생산 능력은 바꾸는 데 돈이 많이 들고 짓는 데 오래 걸리는 저량이다. 기업은 기대 수요를 목표 가동률로 감당할 만큼의 능력을 갖추려 한다. 착공에는 세 가지 목적이 있다. 낡아서 폐기되는 능력을 대체하고, 목표 생산 능력과 실제 능력의 차이를 메우고, 건설 중인 물량을 알맞게 유지한다.

재고 관리 구조에서 재고 자리에 생산 능력이, 조달 지연 자리에 건설 기간이 들어간 구조이며 행태도 닮았다. 수요가 늘면 새 능력이 완공될 때까지 공장이 목표 가동률보다 높게 돌아가고, 건설 중인 물량을 잊은 기업은 필요보다 많이 짓는다.

## 모형에 더하기

```python
import moniac as mn
from moniac import patterns as pt

m = mn.Model("plant", stop=40, dt=0.125, method="rk4", time_unit="year")
demand = m.aux("demand", 100 + mn.step(20, 5), unit="units/year")
s = pt.capacity_expansion(m, "plant", demand=demand, construction_time=2, lifetime=20)
m.run()[[s.capacity, s.utilisation]].sd.plot()
```

![생산 능력 확충의 행태](../assets/patterns/capacity_expansion_run.png)

5년에 수요가 연 100개에서 120개로 늘어난다. 가동률은 80%에서 96%로 뛰었다가 15.4년에 82% 아래로 돌아오고, 생산 능력은 연 125개에서 150개로 늘어난다. 착공은 연 11.2개까지 늘었다가, 폐기분을 대체하는 데 필요한 연 7.5개로 내려온다.

함수와 기본값은 아래와 같다.

```text
pt.capacity_expansion(
    model, name,
    demand,
    construction_time=2,
    lifetime=20,
    adjustment_time=3,
    expectation_time=1,
    target_utilisation=0.8,
    supply_line_weight=1,
    unit="units/year",
)
```

## 구조

### 인과지도

![생산 능력 확충: 인과지도](../assets/patterns/capacity_expansion_cld.svg)

`plant`의 변수에서 시작하거나 끝나는 인과 연결과, 이 연결이 이루는 피드백 루프를 그렸다. 상수는 그리지 않는다. 이 연결로 이어진 `plant` 밖의 변수(`demand`)도 함께 그렸다.

### 저량-유량도

![생산 능력 확충: 저량-유량도](../assets/patterns/capacity_expansion_sfd.svg)

`m.diagram(expand="plant")`로 모듈 안을 펼친 그림이다. `expand`를 주지 않으면 모듈은 포트가 달린 상자 하나로 그려진다.

## 포트

| 포트 | 방향 | 단위 | 이름표 |
|---|---|---|---|
| `demand` | 입력 | `units/year` | 수요 |
| `capacity` | 출력 | `units/year` | 생산 능력 |
| `utilisation` | 출력 | `1` | 가동률 |

포트는 모듈의 변수다. 결과와 식에서는 `plant.capacity`로, 함수가 돌려준 모듈에서는 `s.capacity`로 쓴다. 단위는 예제의 단위다.

## 식

예제에서 `plant`에 들어간 변수다. 이름은 모듈 안에서 쓰는 대로 적었다. 수로 준 매개변수는 상수가 되므로 `m.run({"plant.construction_time": ...})`로 바꿔 실행할 수 있다.

| 변수 | 종류 | 식 | 단위 | 이름표 |
|---|---|---|---|---|
| `demand` | 입력 | `demand` | `units/year` | 수요 |
| `construction_time` | 상수 | `2` | `year` | 건설 기간 |
| `lifetime` | 상수 | `20` | `year` | 수명 |
| `adjustment_time` | 상수 | `3` | `year` | 조정 시간 |
| `expectation_time` | 상수 | `1` | `year` | 기대 형성 시간 |
| `target_utilisation` | 상수 | `0.8` | `1` | 목표 가동률 |
| `supply_line_weight` | 상수 | `1` | `1` | 공급선 가중치 |
| `expected_demand` | 보조변수 | `SMOOTH(demand, expectation_time)` | `units/year` | 기대 수요 |
| `desired_capacity` | 보조변수 | `expected_demand / target_utilisation` | `units/year` | 목표 생산 능력 |
| `capacity` | 저량 | `INTEG(completions - discards, desired_capacity)` | `units/year` | 생산 능력 |
| `desired_under_construction` | 보조변수 | `capacity / lifetime * construction_time` | `units/year` | 목표 건설 물량 |
| `under_construction` | 저량 | `INTEG(starts - completions, desired_under_construction)` | `units/year` | 건설 중인 능력 |
| `starts` | 유량 | `MAX(0, capacity / lifetime + (desired_capacity - capacity) / adjustment_time + supply_line_weight * (desired_under_construction - under_construction) / adjustment_time)` | `units/year/year` | 착공 |
| `completions` | 유량 | `under_construction / construction_time` | `units/year/year` | 완공 |
| `discards` | 유량 | `capacity / lifetime` | `units/year/year` | 폐기 |
| `utilisation` | 보조변수 | `demand / capacity` | `1` | 가동률 |

## 사고실험

건설 기간이 1년, 2년, 4년이면 공장이 목표보다 높은 가동률로 돌아가는 기간은 얼마나 되는가?

```python
runs = m.run({"plant.construction_time": [1, 2, 4]})
runs.plot(s.utilisation)
```

![생산 능력 확충 사고실험](../assets/patterns/capacity_expansion_experiment.png)

수요가 늘어난 뒤 가동률이 82% 아래로 돌아오기까지 각각 8.5년, 10.4년, 14.2년이 걸린다. 건설 기간은 기업이 수요를 알아차리고 결정하는 시간에 더해지는 것이어서, 건설 기간을 절반으로 줄여도 기다리는 기간이 절반이 되지는 않는다.

## 참고문헌

- Forrester, J. W. (1968). Market growth as influenced by capital investment. Industrial Management Review, 9(2), 83–105.
- Sterman, J. D. (2000). Business dynamics: Systems thinking and modeling for a complex world. Irwin/McGraw-Hill.

API 레퍼런스: [`pt.capacity_expansion`](../reference/patterns.md#moniac.patterns.capacity_expansion). [구조 카탈로그](index.md)로 돌아가기.
