# 노화 사슬

함수: `pt.aging_chain` · 묶음: 사슬

노화 사슬은 저량을 차례로 거쳐 가는 코호트로 나눈다. 연령층, 학년, 회사의 직급, 프로젝트의 단계가 그 예다. 한 코호트에서 나온 양은 평균 `residence_time`만큼 머문 뒤 다음 코호트로 들어가고, 코호트마다 일정한 비율이 빠져나갈 수도 있다(`loss_rate`, 예를 들어 사망).

입구에서 생긴 변화는 코호트에 차례로 전해지며, 뒤의 코호트일수록 앞 코호트의 지연이 모두 더해져 늦게 나타난다. 그래서 합계가 바뀌기 훨씬 전부터 구성이 먼저 바뀐다. 코호트는 사용자가 준 이름을 가진 모듈의 저량이고, 개수는 이름을 준 만큼이다. 각 코호트는 담긴 양에 비례해 비워지므로 코호트 안에서는 나이가 섞인다. 코호트를 더 잘게 나눌수록 한 해에 태어난 집단을 더 뚜렷하게 따라간다.

## 모형에 더하기

```python
import moniac as mn
from moniac import patterns as pt

m = mn.Model("population", stop=120, dt=0.25, method="rk4", time_unit="year")
births = m.aux("births", 700 - mn.step(300, 10), unit="people/year")
s = pt.aging_chain(m, "people", inflow=births, cohorts=["young", "adult", "old"],
                   residence_time=[15, 50, 15])
m.run()[["people.young", "people.adult", "people.old"]].sd.plot()
```

![노화 사슬의 행태](../assets/patterns/aging_chain_run.png)

10년에 출생이 연 700명에서 400명으로 줄어든다. 감소 폭의 절반에 이르는 때는 청년층이 20년, 장년층이 61년, 노년층이 77년이다. 사슬이 균형점에서 출발하므로 늘어나는 코호트는 없고 차례로 줄어든다. 그 사이 전체에서 노년층이 차지하는 비율은 18.8%에서 53년에 가장 높은 21.0%까지 오른다.

함수와 기본값은 아래와 같다.

```text
pt.aging_chain(
    model, name,
    inflow,
    cohorts=("young", "adult", "old"),
    residence_time=(15, 50, 15),
    loss_rate=None,
    initial=None,
    unit="people",
)
```

## 구조

### 인과지도

![노화 사슬: 인과지도](../assets/patterns/aging_chain_cld.svg)

`people`의 변수에서 시작하거나 끝나는 인과 연결과, 이 연결이 이루는 피드백 루프를 그렸다. 상수는 그리지 않는다. 이 연결로 이어진 `people` 밖의 변수(`births`)도 함께 그렸다.

### 저량-유량도

![노화 사슬: 저량-유량도](../assets/patterns/aging_chain_sfd.svg)

`m.diagram(expand="people")`로 모듈 안을 펼친 그림이다. `expand`를 주지 않으면 모듈은 포트가 달린 상자 하나로 그려진다.

## 포트

| 포트 | 방향 | 단위 | 이름표 |
|---|---|---|---|
| `inflow` | 입력 | `people/year` | 유입량 |
| `total` | 출력 | `people` | 합계 |
| `outflow` | 출력 | `people/year` | 유출량 |

포트는 모듈의 변수다. 결과와 식에서는 `people.total`로, 함수가 돌려준 모듈에서는 `s.total`로 쓴다. 단위는 예제의 단위다.

## 식

예제에서 `people`에 들어간 변수다. 이름은 모듈 안에서 쓰는 대로 적었다. 수로 준 매개변수는 상수가 되므로 `m.run({"people.residence_time_young": ...})`로 바꿔 실행할 수 있다.

| 변수 | 종류 | 식 | 단위 | 이름표 |
|---|---|---|---|---|
| `inflow` | 입력 | `births` | `people/year` | 유입량 |
| `residence_time_young` | 상수 | `15` | `year` | 청년층 체류 시간 |
| `young` | 저량 | `INTEG(entering - aging_young, inflow * residence_time_young)` | `people` | 청년층 |
| `residence_time_adult` | 상수 | `50` | `year` | 장년층 체류 시간 |
| `adult` | 저량 | `INTEG(aging_young - aging_adult, young / residence_time_young * residence_time_adult)` | `people` | 장년층 |
| `residence_time_old` | 상수 | `15` | `year` | 노년층 체류 시간 |
| `old` | 저량 | `INTEG(aging_adult - outflow, adult / residence_time_adult * residence_time_old)` | `people` | 노년층 |
| `entering` | 유량 | `inflow` | `people/year` | 진입량 |
| `aging_young` | 유량 | `young / residence_time_young` | `people/year` | 청년층 이동량 |
| `aging_adult` | 유량 | `adult / residence_time_adult` | `people/year` | 장년층 이동량 |
| `outflow` | 유량 | `old / residence_time_old` | `people/year` | 유출량 |
| `total` | 보조변수 | `young + adult + old` | `people` | 합계 |

## 사고실험

마지막 코호트에 머무는 기간이 15년에서 25년으로 늘면 노년층은 결국 얼마나 많아지는가?

```python
runs = m.run({"people.residence_time_old": [15, 25]})
runs.plot("people.old")
```

![노화 사슬 사고실험](../assets/patterns/aging_chain_experiment.png)

실행이 끝날 때 노년층은 12,146명으로, 체류 시간이 15년일 때의 7,004명보다 많다. 사슬이 안정된 뒤에는 각각 10,000명과 6,000명이 된다. 균형점에서 코호트의 크기는 유입량(여기서는 연 400명)에 체류 시간을 곱한 값이기 때문이다. 체류 시간이 25년인 실행은 17,500명에서 출발한다. 사슬이 주어진 체류 시간의 균형점에서 시작하기 때문이다.

## 참고문헌

- Sterman, J. D. (2000). Business dynamics: Systems thinking and modeling for a complex world. Irwin/McGraw-Hill.

API 레퍼런스: [`pt.aging_chain`](../reference/patterns.md#moniac.patterns.aging_chain). [구조 카탈로그](index.md)로 돌아가기.
