# 정보 지연

함수: `pt.information_delay` · 묶음: 지연과 기대

사람은 어떤 값을 자신이 믿는 대로 받아들여 행동하고, 그 믿음은 사실을 천천히 따라간다. 보고를 모으고 평균을 내고 논의한 뒤에야 변화를 받아들이기 때문이다. 정보 지연은 이 믿음을 저량으로 두고 매 시점에 오차의 일정한 비율만큼 고친다(지수 평활). 실제 값을 목표로 삼는 균형 루프라는 점에서 목표 추구와 같다.

물질 지연과 달리 보존되는 양은 없다. 믿음은 이동하는 것이 아니라 고쳐지는 것이어서, 어디로도 흘러가는 양 없이 인지한 값이 바뀐다. 같은 구조가 잡음을 걸러 내므로, 지연이 길수록 인지한 값은 덜 흔들리는 대신 늦어진다. `order=3`을 주면 값이 저량 세 개를 거치며, 내장 함수 `mn.smooth`가 같은 계산을 한다.

## 모형에 더하기

```python
import moniac as mn
from moniac import patterns as pt

m = mn.Model("price", stop=30, dt=0.125, method="rk4", time_unit="month")
price = m.aux("price", 100 + mn.step(50, 5), unit="USD")
s = pt.information_delay(m, "buyers", actual=price, delay_time=4, unit="USD")
m.run()[[price, s.perceived]].sd.plot()
```

![정보 지연의 행태](../assets/patterns/information_delay_run.png)

5개월째에 가격이 100달러에서 150달러로 오른다. 지연 시간 하나인 4개월이 지나면 구매자는 가격을 132달러로 인지한다(변화의 63%). 인지한 값과 새 가격의 차이가 1달러 안으로 들어오는 때는 21개월째다.

함수와 기본값은 아래와 같다.

```text
pt.information_delay(
    model, name,
    actual,
    delay_time=4,
    order=1,
    initial=None,
    unit="units",
)
```

## 구조

### 인과지도

![정보 지연: 인과지도](../assets/patterns/information_delay_cld.svg)

`buyers`의 변수에서 시작하거나 끝나는 인과 연결과, 이 연결이 이루는 피드백 루프를 그렸다. 상수는 그리지 않는다. 이 연결로 이어진 `buyers` 밖의 변수(`price`)도 함께 그렸다.

### 저량-유량도

![정보 지연: 저량-유량도](../assets/patterns/information_delay_sfd.svg)

`m.diagram(expand="buyers")`로 모듈 안을 펼친 그림이다. `expand`를 주지 않으면 모듈은 포트가 달린 상자 하나로 그려진다.

## 포트

| 포트 | 방향 | 단위 | 이름표 |
|---|---|---|---|
| `actual` | 입력 | `USD` | 실제 값 |
| `perceived` | 출력 | `USD` | 인지한 값 |

포트는 모듈의 변수다. 결과와 식에서는 `buyers.perceived`로, 함수가 돌려준 모듈에서는 `s.perceived`로 쓴다. 단위는 예제의 단위다.

## 식

예제에서 `buyers`에 들어간 변수다. 이름은 모듈 안에서 쓰는 대로 적었다. 수로 준 매개변수는 상수가 되므로 `m.run({"buyers.delay_time": ...})`로 바꿔 실행할 수 있다.

| 변수 | 종류 | 식 | 단위 | 이름표 |
|---|---|---|---|---|
| `actual` | 입력 | `price` | `USD` | 실제 값 |
| `delay_time` | 상수 | `4` | `month` | 지연 시간 |
| `perceived` | 저량 | `INTEG(change, actual)` | `USD` | 인지한 값 |
| `change` | 유량 | `(actual - perceived) / delay_time` | `USD/month` | 인지 변화 |

## 사고실험

구매자가 1개월, 4개월, 8개월에 걸쳐 인식을 바꾼다면, 가격이 오르고 4개월 뒤에 가격을 얼마로 인지하는가?

```python
runs = m.run({"buyers.delay_time": [1, 4, 8]})
runs.plot(s.perceived)
```

![정보 지연 사고실험](../assets/patterns/information_delay_experiment.png)

각각 149, 132, 120달러다. 지연 시간이 8개월이면 4개월 뒤에도 변화의 40%만 받아들인 상태여서, 이 인식에 따른 결정은 여전히 예전 가격에 맞춰져 있다.

## 참고문헌

- Forrester, J. W. (1961). Industrial dynamics. MIT Press.
- Sterman, J. D. (2000). Business dynamics: Systems thinking and modeling for a complex world. Irwin/McGraw-Hill.

API 레퍼런스: [`pt.information_delay`](../reference/patterns.md#moniac.patterns.information_delay). [구조 카탈로그](index.md)로 돌아가기.
