# 부채 동학

함수: `pt.debt_dynamics` · 묶음: 경제

부채는 두 가지 이유로 늘어난다. 하나는 신규 차입으로, 여기서는 소득의 일정한 비율이다. 다른 하나는 이미 있는 부채에 붙는 이자다. 부채가 이자를 낳고 갚지 않은 이자가 다시 부채가 되므로 이자는 강화 루프다.

차입자가 감당할 수 있는 부채는 소득에 달려 있으므로, 살펴볼 변수는 부채를 소득으로 나눈 부채 비율이다. 소득이 늘면 이 비율이 내려가고 이자는 비율을 끌어올린다. 소득의 성장률이 금리보다 높으면 부채 비율은 `deficit_ratio / (성장률 - interest_rate)`에 자리 잡고, 그렇지 않으면 끝없이 오른다. 소득은 단위 시간당 유량이므로 부채 비율의 단위는 시간이다. 0.5는 반년 치 소득, 곧 연 소득의 50%를 뜻한다. 예제는 다른 구조인 `pt.exponential_growth`에서 소득을 가져온다.

## 모형에 더하기

```python
import moniac as mn
from moniac import patterns as pt

m = mn.Model("public_debt", stop=100, dt=0.25, method="rk4", time_unit="year")
gdp = pt.exponential_growth(m, "gdp", initial=1000, growth_rate=0.04, unit="USD/year")
s = pt.debt_dynamics(m, "state", income=gdp.quantity, deficit_ratio=0.02,
                     interest_rate=0.02, initial_ratio=0.5)
m.run()[[s.debt_ratio]].sd.plot()
```

![부채 동학의 행태](../assets/patterns/debt_dynamics_run.png)

소득은 해마다 4%씩 늘고, 정부는 소득의 2%를 새로 빌리며 2%의 이자를 낸다. 부채 비율은 소득 0.5년 치에서 0.02 / (0.04 - 0.02) = 1년 치를 향해 오른다. 30년 뒤 0.73, 100년 뒤 0.93이고, 그동안 부채 자체는 102배가 된다.

함수와 기본값은 아래와 같다.

```text
pt.debt_dynamics(
    model, name,
    income,
    deficit_ratio=0.03,
    interest_rate=0.02,
    initial_ratio=0.5,
    unit="USD",
)
```

## 구조

### 인과지도

![부채 동학: 인과지도](../assets/patterns/debt_dynamics_cld.svg)

`state`의 변수에서 시작하거나 끝나는 인과 연결과, 이 연결이 이루는 피드백 루프를 그렸다. 상수는 그리지 않는다. 이 연결로 이어진 `state` 밖의 변수(`gdp.quantity`)도 함께 그렸다.

### 저량-유량도

![부채 동학: 저량-유량도](../assets/patterns/debt_dynamics_sfd.svg)

`m.diagram(expand="state")`로 모듈 안을 펼친 그림이다. `expand`를 주지 않으면 모듈은 포트가 달린 상자 하나로 그려진다.

## 포트

| 포트 | 방향 | 단위 | 이름표 |
|---|---|---|---|
| `income` | 입력 | `USD/year` | 소득 |
| `debt` | 출력 | `USD` | 부채 |
| `debt_ratio` | 출력 | `year` | 부채 비율 |

포트는 모듈의 변수다. 결과와 식에서는 `state.debt`로, 함수가 돌려준 모듈에서는 `s.debt`로 쓴다. 단위는 예제의 단위다.

## 식

예제에서 `state`에 들어간 변수다. 이름은 모듈 안에서 쓰는 대로 적었다. 수로 준 매개변수는 상수가 되므로 `m.run({"state.deficit_ratio": ...})`로 바꿔 실행할 수 있다.

| 변수 | 종류 | 식 | 단위 | 이름표 |
|---|---|---|---|---|
| `income` | 입력 | `gdp.quantity` | `USD/year` | 소득 |
| `deficit_ratio` | 상수 | `0.02` | `1` | 기초 적자 비율 |
| `interest_rate` | 상수 | `0.02` | `1/year` | 금리 |
| `initial_ratio` | 상수 | `0.5` | `year` | 초기 부채 비율 |
| `debt` | 저량 | `INTEG(borrowing + interest, initial_ratio * income)` | `USD` | 부채 |
| `borrowing` | 유량 | `deficit_ratio * income` | `USD/year` | 신규 차입 |
| `interest` | 유량 | `interest_rate * debt` | `USD/year` | 이자 |
| `debt_ratio` | 보조변수 | `debt / income` | `year` | 부채 비율 |

## 사고실험

금리가 성장률과 같아지거나 성장률보다 높아지면 부채 비율은 어떻게 되는가?

```python
runs = m.run({"state.interest_rate": [0.02, 0.04, 0.05]})
runs.plot(s.debt_ratio)
```

![부채 동학 사고실험](../assets/patterns/debt_dynamics_experiment.png)

더는 한 값에 자리 잡지 않는다. 금리가 성장률과 같은 4%이면 부채 비율은 적자 비율만큼 직선으로 올라 100년 뒤 소득 2.5년 치가 된다. 5%이면 지수적으로 늘어 4.8년 치가 된다. 금리 2%에서는 문제없던 적자가 5%에서는 감당할 수 없는 적자가 된다.

## 참고문헌

- Domar, E. D. (1944). The "burden of the debt" and the national income. American Economic Review, 34(4), 798–827.

API 레퍼런스: [`pt.debt_dynamics`](../reference/patterns.md#moniac.patterns.debt_dynamics). [구조 카탈로그](index.md)로 돌아가기.
