# 지수 성장

함수: `pt.exponential_growth` · 묶음: 성장과 조정

저량의 유입량이 저량 자신의 일정한 비율이다. 저량이 커지면 유입량이 늘고, 유입량이 늘면 저량이 더 커진다. 강화 루프 하나가 있을 뿐이고 이를 막는 것은 없다. 이자가 붙는 예금, 출생률이 일정한 인구, 물가가 일정한 비율로 오를 때의 가격이 이렇게 늘어난다. 저량은 크기와 관계없이 일정한 시간 `ln 2 / growth_rate`마다 두 배가 된다.

## 모형에 더하기

```python
import moniac as mn
from moniac import patterns as pt

m = mn.Model("savings", stop=40, dt=0.25, method="rk4", time_unit="year")
s = pt.exponential_growth(m, "savings", initial=100, growth_rate=0.07, unit="USD")
m.run()[[s.quantity]].sd.plot()
```

![지수 성장의 행태](../assets/patterns/exponential_growth_run.png)

연 7%로 늘어나는 100달러는 40년 뒤 1,644달러가 된다. 배가 시간이 9.9년이어서 실행 기간에 네 번 두 배가 된다.

함수와 기본값은 아래와 같다.

```text
pt.exponential_growth(
    model, name,
    initial=100,
    growth_rate=0.05,
    unit="units",
)
```

## 구조

### 인과지도

![지수 성장: 인과지도](../assets/patterns/exponential_growth_cld.svg)

`savings`의 변수에서 시작하거나 끝나는 인과 연결과, 이 연결이 이루는 피드백 루프를 그렸다. 상수는 그리지 않는다.

### 저량-유량도

![지수 성장: 저량-유량도](../assets/patterns/exponential_growth_sfd.svg)

`m.diagram(expand="savings")`로 모듈 안을 펼친 그림이다. `expand`를 주지 않으면 모듈은 포트가 달린 상자 하나로 그려진다.

## 포트

| 포트 | 방향 | 단위 | 이름표 |
|---|---|---|---|
| `quantity` | 출력 | `USD` | 수량 |
| `growth` | 출력 | `USD/year` | 증가량 |

포트는 모듈의 변수다. 결과와 식에서는 `savings.quantity`로, 함수가 돌려준 모듈에서는 `s.quantity`로 쓴다. 단위는 예제의 단위다. 이 구조에는 입력 포트가 없고, 매개변수가 행태를 정한다.

## 식

예제에서 `savings`에 들어간 변수다. 이름은 모듈 안에서 쓰는 대로 적었다. 수로 준 매개변수는 상수가 되므로 `m.run({"savings.initial": ...})`로 바꿔 실행할 수 있다.

| 변수 | 종류 | 식 | 단위 | 이름표 |
|---|---|---|---|---|
| `initial` | 상수 | `100` | `USD` | 초기값 |
| `growth_rate` | 상수 | `0.07` | `1/year` | 성장률 |
| `quantity` | 저량 | `INTEG(growth, initial)` | `USD` | 수량 |
| `growth` | 유량 | `quantity * growth_rate` | `USD/year` | 증가량 |
| `doubling_time` | 보조변수 | `LN(2) / growth_rate` | `year` | 배가 시간 |

## 사고실험

성장률이 절반이면 40년 뒤의 금액도 절반인가?

```python
runs = m.run({"savings.growth_rate": [0.035, 0.07]})
runs.plot(s.quantity)
```

![지수 성장 사고실험](../assets/patterns/exponential_growth_experiment.png)

아니다. 3.5%에서는 406달러로, 7%일 때(1,644달러)의 4분의 1이다. 성장률이 절반이면 배가 시간이 두 배로 길어져, 같은 기간에 네 번이 아니라 두 번만 두 배가 된다.

## 참고문헌

- Sterman, J. D. (2000). Business dynamics: Systems thinking and modeling for a complex world. Irwin/McGraw-Hill.

API 레퍼런스: [`pt.exponential_growth`](../reference/patterns.md#moniac.patterns.exponential_growth). [구조 카탈로그](index.md)로 돌아가기.
