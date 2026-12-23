# 파이썬 가이드

moniac에서 모형은 파이썬 코드다. 변수는 파이썬 객체이고, 식은 그 변수로 쓴 파이썬 식이며, 결과는
pandas 표다. 그래서 모형을 만들 때도 결과를 다룰 때도 NumPy, pandas, polars, matplotlib을 그대로
활용할 수 있다.

이 페이지는 연구 순서를 따라 API를 소개한다. 모형을 쓰고 실행한 뒤 결과를 읽고, 매개변수를
바꾸고, 모형을 분석하고 저장하는 순서다. 예제는 모두 쓴 그대로 실행되며, 테스트가 실제로 돌려 본다.
함수별 인자는 모두 [API 레퍼런스](reference.md)에 있고, 모형 파일의 텍스트 형식은
[SD-Markdown 레퍼런스](language.md)에서 설명한다.

| 이렇게 쓰면 | 돌려받는 것 |
|---|---|
| `m.stock(...)`, `m.flow(...)`, `m.aux(...)`, `m.const(...)` | 식에도 쓰고 이름으로도 쓰는 `Variable` |
| `a * b`, `np.exp(a)`, `mn.where(a > b, a, b)`, `mn.smooth(a, 4)` | moniac이 저장하는 식인 `Expr` |
| `m.run()` | 변수마다 열이 하나인 pandas `DataFrame` |
| `m.run(rate=[0.1, 0.2, 0.3])` | 시간 × 변수 × 실행 배열인 `Ensemble` |
| `m.sweep(a=[1, 2], b=[3, 4, 5])` | 값의 모든 조합을 실행한 `Ensemble`(`.sel(a=1)`, `.to_xarray()`) |
| `for t in m.simulator(): ...` | 한 단계씩 진행하며 중간에 바꿀 수 있는 실행 |

```python
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import moniac as mn

mn.set_lang("ko")   # 메시지와 차트의 이름표를 한국어로
```

moniac의 기본 언어는 영어여서, 한국어 메시지와 이름표를 보려면 위처럼 `mn.set_lang("ko")`를
먼저 실행한다. 환경 변수 `MONIAC_LANG=ko`를 설정하면 모든 세션이 한국어로 시작한다.

`import moniac`은 NumPy와 pandas만 불러온다. 분석 도구와 차트, 데이터 커넥터는 처음 사용할 때
불러오므로 import가 빠르다.

## 첫 모형

`mn.Model`은 변수와 시간 설정을 담는다. 변수를 더하는 메서드는 그 변수를 돌려주고, 변수에 파이썬
연산자를 쓰면 식이 된다. 이름은 한국어로 써도 된다.

```python
욕조 = mn.Model("욕조", stop=60, dt=0.25, time_unit="분")

물 = 욕조.stock("물", 50, unit="L")
배수_시간 = 욕조.const("배수_시간", 10, unit="분")
유입 = 욕조.flow("유입", 5, target=물, unit="L/분")
배수 = 욕조.flow("배수", 물 / 배수_시간, source=물, unit="L/분")

df = 욕조.run()   # pandas DataFrame: 시점마다 한 행, 변수마다 한 열
df.sd.plot()      # 저량
```

유량은 `source` 저량에서 빠져나가 `target` 저량으로 들어간다. 모형 밖에서 들어오거나 모형 밖으로
나가는 유량은 한쪽을 비워 둔다. `물 / 배수_시간`을 쓰는 순간에는 아무것도 계산하지 않고 식만
기록한다. 모형을 실행하면 moniac이 모든 식을 검사하고 계산 순서를 정한 뒤, 모형 전체를 계산하는
NumPy 함수 하나를 만든다.

## 변수

`stock`, `flow`, `aux`, `const`, `data`는 `mn.Variable`을 돌려준다. 변수는 자기 정의를 알고 있다.

```python
배수                     # <flow 배수: 물 -> = 물 / 배수_시간 [L/분]>
배수.equation            # '물 / 배수_시간'
배수.source              # 물: 이 유량이 빼내는 저량
물.inflows, 물.outflows
배수_시간.value          # 10.0: 상수의 현재 값
```

변수는 자기 이름과 같은 문자열이기도 하다. 그래서 결과 표의 열 이름, 딕셔너리의 키, 차트의 이름표처럼
이름이 들어갈 자리라면 어디든 넣을 수 있다.

```python
df[물].iloc[-1]                       # df["물"]과 같다
df[[물, 배수]].head()
욕조.run({배수_시간: 5})[물].iloc[-1]
```

파일에서 읽은 모형은 DataFrame이 열을 꺼내 주듯 이름으로 변수를 꺼내 준다.

```python
solow = mn.load("solow_growth")        # 내장 라이브러리의 모형
k = solow["k"]                         # solow.k로 써도 된다
s, y = solow["saving_rate", "y"]
[v.name for v in solow]                # 모형을 순회하면 모든 변수가 나온다
```

`solow.k`처럼 점으로 꺼내는 방식은 `run`이나 `stop`처럼 `Model`의 메서드·설정과 이름이 겹치지 않는
변수에만 가능하다. 반면 `solow["k"]`는 이름과 관계없이 항상 가능하다.

## 식 쓰기

산술 연산자, 비교 연산자, `mn`의 함수로 식을 만든다. 수학 함수는 NumPy의 이름을 따르고, NumPy 함수에
변수를 넣어도 된다. 아래에서는 솔로 모형의 사본에 변수 몇 개를 더한다.

```python
growth = solow.copy("growth")                       # 원래 solow는 그대로 남는다
k, y, s = growth["k", "y", "saving_rate"]
growth.aux("output_capital_ratio", y / k, unit="1/year")
growth.aux("log_capital", np.log(k), unit="1")
growth.aux("capped_saving", mn.minimum(s * y, 0.5), unit=y.unit)
```

조건은 NumPy, pandas와 마찬가지로 `&`, `|`, `~`로 묶고, 비교식마다 괄호를 친다. 두 값 가운데 하나를
고를 때는 `mn.where`를 쓴다(Vensim의 `IF THEN ELSE`).

```python
boom = (y > 1.5) & (mn.time > 20)
growth.aux("bonus_rate", mn.where(boom, 0.05, 0.0), unit="1")
```

식은 모형을 만드는 동안에는 값이 없고, 실행하는 동안 매 단계 계산된다. 반면 파이썬의 `if`, `and`,
`min`, `max`는 그 자리에서 값이 필요하다. 그래서 식에 넣으면 오류가 나고, 오류 메시지가 대신 사용할
함수를 알려 준다.

```python
try:
    if y > 1.5:
        pass
except TypeError as error:
    print(error)    # 'y > 1.5'는 모형을 만드는 동안에는 참·거짓 값이 없습니다 ...
```

분기가 많은 규칙은 파이썬 함수로 작성해 모형 안에서 실행할 수도 있다. 아래 '식 안의 파이썬 함수' 절에서
다룬다.

Vensim 함수는 모두 파이썬 이름이 있다. 수학 함수는 NumPy에 같은 함수가 있으면 NumPy의 이름을 따르고,
나머지는 Vensim 이름을 소문자로 쓴다.

| Vensim | moniac | NumPy |
|---|---|---|
| `IF THEN ELSE(c, a, b)` | `mn.where(c, a, b)` | `np.where` |
| `a :AND: b`, `a :OR: b`, `:NOT: a` | `a & b`, `a \| b`, `~a` | `np.logical_and` ... |
| `MIN(a, b)`, `MAX(a, b)` | `mn.minimum(a, b)`, `mn.maximum(a, b)` | `np.minimum`, `np.maximum` |
| `ABS`, `EXP`, `LN`, `LOG10`, `SQRT` | `abs(x)`, `mn.exp`, `mn.log`, `mn.log10`, `mn.sqrt` | `np.abs`, `np.exp`, `np.log` ... |
| `LOG(x, base)` | `mn.log(x, base)` | |
| `SIN`, `COS`, `TAN`, `ARCSIN`, `ARCCOS`, `ARCTAN`, `TANH` | `mn.sin` ... `mn.tanh` | `np.sin` ... |
| `INTEGER(x)`, `ROUND(x)`, `SIGN(x)` | `mn.trunc(x)`, `round(x)`, `mn.sign(x)` | `np.trunc`, `np.round`, `np.sign` |
| `MODULO(a, b)`, `POWER(a, b)` | `a % b`, `a ** b` | `np.mod`, `np.power` |
| `XIDZ(a, b, x)`, `ZIDZ(a, b)`, `QUANTUM(x, q)` | `mn.xidz`, `mn.zidz`, `mn.quantum` | |
| `WITH LOOKUP(x, ((0, 1), ...))` | `mn.interp(x, xs, ys)` | `np.interp` |
| `Time`, `TIME STEP` | `mn.time`, `mn.time_step` | |
| `STEP`, `PULSE`, `RAMP`, `PULSE TRAIN` | `mn.step(height, start)`, `mn.pulse(start, width)`, `mn.ramp(slope, start, end)`, `mn.pulse_train` | |
| `RANDOM UNIFORM`, `RANDOM NORMAL`, `PINK NOISE` | `mn.random_uniform(low, high)`, `mn.random_normal(mean, sd)`, `mn.pink_noise` | |
| `RANDOM EXPONENTIAL`, `RANDOM POISSON`, `RANDOM GAMMA`, `RANDOM BETA` | `mn.random_exponential(mean)`, `mn.random_poisson(mean)`, `mn.random_gamma(shape, scale)`, `mn.random_beta(a, b)`. 경계는 `low=`, `high=`로 준다 | `rng.exponential`, `rng.poisson`, ... |
| `RANDOM BINOMIAL`, `RANDOM WEIBULL`, `RANDOM TRIANGULAR` | `mn.random_binomial(n, p)`, `mn.random_weibull(shape, scale)`, `mn.random_triangular(left, mode, right)` | |
| `SMOOTH`, `SMOOTHI`, `SMOOTH3`, `SMOOTH3I`, `SMOOTHN` | `mn.smooth(x, time, order=1, initial=None)` | |
| `DELAY1`, `DELAY1I`, `DELAY3`, `DELAY3I`, `DELAYN` | `mn.delay(x, time, order=1, initial=None)` | |
| `DELAY FIXED`, `TREND`, `FORECAST`, `INITIAL`, `NPV`, `SAMPLE IF TRUE` | `mn.delay_fixed`, `mn.trend`, `mn.forecast`, `mn.initial`, `mn.npv`, `mn.sample_if_true` | |
| `DELAY CONVEYOR`, `QUEUE FIFO`, `ACTIVE INITIAL` | `mn.delay_conveyor(x, time, initial=0, capacity=None)`, `mn.queue_fifo(x, rate, initial=0)`, `mn.active_initial(active, initial)` | |
| `LOOKUP FORWARD`, `LOOKUP BACKWARD`, `LOOKUP INVERT`, `LOOKUP AREA` | `mn.lookup_forward(table, x)`, `mn.lookup_backward(table, x)`, `mn.lookup_invert(table, y)`, `mn.lookup_area(table, a, b)`. `table`에는 `m.lookup(...)`이 돌려준 표 함수를 넣는다 | |
| `GET DATA AT TIME` | `mn.get_data_at_time(data, time)`. `data`에는 `m.data(...)`가 돌려준 자료 변수를 넣는다 | |
| `VECTOR SELECT`, `VECTOR SORT ORDER`, `VECTOR RANK` | `mn.vector_select(selection, x, dim, missing=0, action="sum")`, `mn.vector_sort_order(x, dim)`, `mn.vector_rank(x, dim)` | `np.argsort` |
| `ALLOCATE BY PRIORITY` | `mn.allocate_by_priority(request, priority, width, supply, dim)` | |

식에 `str()`을 쓰면 moniac이 저장하는 식이 나오며, 표기는 Vensim을 따른다.

```python
str(mn.smooth(y, 3, order=3))          # 'SMOOTH3(y, 3)'
str(np.maximum(s * y - 0.1, 0))        # 'MAX(saving_rate * y - 0.1, 0)'
```

수학 함수에 보통의 숫자나 배열을 넣으면 NumPy처럼 그 자리에서 결과를 계산한다. 예를 들어
`mn.minimum(np.array([1, 5]), 3)`은 `array([1, 3])`이다.

## 지연과 평활

`mn.smooth`는 정보 지연을, `mn.delay`는 물질 지연을 숨은 저량으로 만든다. 아래 가게는 수요 예측을 4주에
걸쳐 평활하고, 주문한 물건은 3주짜리 3차 지연을 거쳐 들어온다. 이미 주문해 둔 물량을 주문량에 반영하지
않기 때문에 재고가 목표를 넘어섰다가 진동한다. 재고 관리 문제에서 잘 알려진 결과다.

```python
가게 = mn.Model("가게", stop=60, dt=0.25, time_unit="주")
수요 = 가게.aux("수요", 100 + mn.step(20, 5), unit="개/주")
예측_시간 = 가게.const("예측_시간", 4, unit="주")
예상_수요 = 가게.aux("예상_수요", mn.smooth(수요, 예측_시간), unit="개/주")
재고 = 가게.stock("재고", 400, unit="개")
보유_기간 = 가게.const("보유_기간", 4, unit="주")
조정_시간 = 가게.const("조정_시간", 2, unit="주")
조달_기간 = 가게.const("조달_기간", 3, unit="주")
주문 = 가게.aux(
    "주문",
    mn.maximum(예상_수요 + (보유_기간 * 예상_수요 - 재고) / 조정_시간, 0),
    unit="개/주",
)
가게.flow("입고", mn.delay(주문, 조달_기간, order=3), target=재고, unit="개/주")
가게.flow("판매", 수요, source=재고, unit="개/주")
가게.check()                     # 단위·구조 문제가 없으면 []
가게.run().sd.plot()
```

## 표 함수

표 함수(Vensim의 lookup)는 점들을 이어 한 값을 다른 값으로 바꾼다. `m.lookup`이 표 함수를 돌려주고,
여기에 변수를 넣어 부르면 식이 된다.

```python
effect = growth.lookup("effect_of_output", x=[0, 1, 2, 3], y=[0.6, 1.0, 1.2, 1.3])
growth.aux("confidence", effect(y), unit="1")
effect(1.5)                      # 1.1: 숫자를 넣으면 그 자리에서 값을 돌려준다
```

`m.lookup`에는 `[(x1, y1), (x2, y2), ...]`나, 인덱스에 x 값을 둔 pandas Series를 넘겨도 된다. 점 사이는
직선으로 잇고, 표의 범위 밖에서는 끝점의 값을 유지한다. 식 하나에서만 사용하는 표라면
`mn.interp(y, [0, 1, 2], [0.6, 1.0, 1.2])`(또는 `np.interp`)로 식 안에 바로 적어도 된다.

## 반복문으로 구조 만들기

모형이 파이썬 코드이므로 반복문, 컴프리헨션, 함수로 구조를 만들 수 있다. 아래는 연령층 네 개로 된 노화
사슬이다.

```python
사슬 = mn.Model("노화_사슬", stop=100, time_unit="년")
체류_시간 = 사슬.const("체류_시간", 20, unit="년")
연령층 = [사슬.stock(f"연령층_{i}", 250, unit="명") for i in range(4)]

사슬.flow("출생", 50, target=연령층[0], unit="명/년")
for i, (아래층, 위층) in enumerate(zip(연령층, 연령층[1:])):
    사슬.flow(f"노화_{i}", 아래층 / 체류_시간, source=아래층, target=위층, unit="명/년")
사슬.flow("사망", 연령층[-1] / 체류_시간, source=연령층[-1], unit="명/년")
인구 = 사슬.aux("인구", sum(연령층), unit="명")

사슬.run()[연령층].plot()        # pandas가 연령층 네 개를 그린다
```

또한 변수를 담은 NumPy 배열은 원소별로 계산된다. `np.array(연령층, dtype=object) / 20`은 식 네 개를 담은
배열이다. 변수를 더하는 함수를 만들어 두면 이 모형에서든 다른 모형에서든 부품처럼 다시 쓸 수 있다.

```python
def 운송(m, 이름, 출하량, 운송_시간):
    """평균 운송_시간이 걸려 도착하는 물건(1차 물질 지연)."""
    운송중 = m.stock(f"{이름}_운송중", 출하량 * 운송_시간)
    m.flow(f"{이름}_출하", 출하량, target=운송중)
    return m.flow(f"{이름}_도착", 운송중 / 운송_시간, source=운송중)


무역 = mn.Model("무역", stop=30)
출하량 = 무역.aux("출하량", 10 + mn.step(5, 5))
도착 = 운송(무역, "상품", 출하량, 무역.const("운송_시간", 4))
무역.run()[[출하량, 도착]].plot()
```

## 식 안의 파이썬 함수

누진 세율표나 분기가 많은 의사결정 규칙, 다른 라이브러리를 부르는 계산처럼 식 하나로 표현하기 어려운
규칙도 있다. `mn.vectorize`는 `numpy.vectorize`에서 이름을 딴 데코레이터로, 파이썬 함수를 식 안에서 부를 수
있게 감싼다. 함수는 매 타임스텝에 보통의 숫자를 받으므로 안에서 `if`, `for`, `min`을 그대로 사용할 수 있다.

```python
@mn.vectorize
def 소득세(소득):
    """1,200까지는 6%, 넘는 부분에는 15%를 매기는 두 구간 세율."""
    if 소득 <= 1200:
        return 0.06 * 소득
    return 72 + 0.15 * (소득 - 1200)


경제 = mn.Model("세금", stop=10)
소득 = 경제.const("소득", 2000)
경제.aux("세금", 소득세(소득))
경제.aux("가처분소득", 소득 - 소득세(소득))

소득세(2000)                                     # 192.0: 규칙만 따로 시험
경제.run(소득=[1000, 2000, 4000]).final("세금")  # 앙상블에서는 실행마다 한 번씩
```

다만 파이썬 함수는 내장 함수보다 느리다. 또 모형 파일에는 파이썬 코드를 담을 수 없어서, 파이썬 함수를 부르는
모형은 파일로 저장하지 못한다. 이런 모형은 `.py` 파일이나 노트북에 둔다.

## 파일에서 모형 읽기

SD-Markdown은 moniac의 파일 형식이다. 모형 코드를 `sd` 블록에 담은 마크다운 문서라서 파이썬 없이도
읽힌다. `mn.load`는 파일이나 라이브러리 모형을 읽고, `mn.parse`는 같은 텍스트를 문자열에서 읽는다. 둘 다
파이썬 코드로 만든 것과 같은 `Model`을 돌려주며, 키워드와 변수 이름은 한국어로 써도 된다.

```python
mn.library.names()                     # 라이브러리 모형의 id 목록
재고_모형 = mn.parse("""
저량 재고 = 100 [개]
유량 생산: -> 재고 = (목표_재고 - 재고) / 조정_시간 [개/주]
상수 목표_재고 = 150 [개]
상수 조정_시간 = 4 [주]
@sim stop=30 dt=0.25 time_unit=주
""")
재고_모형["생산"].equation            # '(목표_재고 - 재고) / 조정_시간'
```

`mn.load("내_모형.md")`는 모형 파일을 읽고, `mn.load("model.mdl")`이나 `mn.load("model.stmx")`는
Vensim이나 XMILE 파일을 변환한다([Vensim, Stella, XMILE 모형 가져오기](howto/import-vensim.md) 참고).
어떤 모형이든 파일로 저장할 수 있다.

```python
욕조.save("욕조.md")             # 머리말과 sd 블록이 있는 마크다운 문서
print(욕조.to_markdown())
```

저장한 파일은 손으로 쓰는 형식과 같아서 git에 넣어 리뷰할 수 있고, 누구든 다시 읽을 수 있다. 파일에서
읽은 모형에 파이썬으로 변수를 더할 수도 있다.

```python
새_욕조 = mn.load("욕조.md")
새_욕조.aux("채움_비율", 새_욕조.물 / 100, unit="1")
새_욕조.run()["채움_비율"].iloc[-1]
```

## 모형 살펴보기

주피터에서는 모형을 출력하면 변수 표가 나온다. 같은 정보를 데이터로도 꺼낼 수 있다.

```python
solow.variables()       # 변수마다 한 줄: 종류, 식, 단위, 설명
solow.stocks            # ['k']: 저량의 이름
solow.constants         # 매개변수의 이름
solow.params            # 매개변수의 현재 값
solow.units             # 변수별 단위
solow.label("k", "ko")  # 모형 파일에 적힌 한국어 이름표
print(solow.source())   # moniac이 모형에서 만든 파이썬 코드
```

## 모형 IR

모형을 파이썬으로 썼든 SD-Markdown이나 Vensim으로 썼든, moniac은 모형을 하나의 중간 표현(IR)으로
바꾼다. IR의 요소는 바꿀 수 없는 값이고 식은 식 트리로 담긴다. 컴파일러는 이 IR을 점검하고 실행한다.
사용자도 IR을 읽고 저장할 수 있고, 두 모형을 비교하는 데 쓸 수 있다.

```python
재고 = mn.load("stock_management")
print(재고.explain())          # 실행 계획: 저량, 숨은 저량, 식의 계산 순서, 단위
ir = 재고.to_ir()              # moniac.ir.Model: 설정과 요소
ir["orders"].equation         # Call(func='IF_THEN_ELSE', args=(Compare(...), ...))
재고.save("재고.json")          # IR을 늘 같은 모양의 JSON으로 저장
다시_읽은_재고 = mn.load("재고.json")   # mn.read_json도 같다
빠른_조달 = 재고.copy().set(acquisition_delay=2)
mn.diff(재고, 빠른_조달)        # 추가·삭제·변경된 요소마다 한 줄
```

`m.explain()`은 컴파일러가 모형을 어떻게 실행하는지 보여 준다. 저량과 그 변화율, `SMOOTH`·`DELAY3`·
`DELAY_FIXED`가 더한 숨은 저량과 보조변수, 초기값과 타임스텝마다 식을 계산하는 순서, 변수별 단위,
적분 방법이 나온다. 추론한 단위는 괄호 안에 적는다. `m.explain(stage="expanded")`는 이 함수들을 펼친
뒤의 IR을, `m.source()`는 거기서 만든 파이썬 코드를 보여 준다. JSON 파일에는 마크다운 파일과 같은
모형이 다른 프로그램이 읽기 쉬운 형식으로 들어 있다. 그 구조는 `mn.ir.schema()`가 돌려주는 JSON
Schema에 적혀 있고, `mn.from_ir`는 IR에서 모형을 만든다.

## 실행하기

`run()`은 저장 시점마다 한 행, 변수마다 한 열인 pandas DataFrame을 돌려준다.

```python
df = solow.run()
df.tail()
df["consumption"].iloc[-1]
solow.run(stop=300, dt=0.5, method="rk4")  # 이번 실행에만 다른 시간 설정
solow.check()                              # 단위·구조 문제 목록. 문제가 없으면 []
```

시간 설정은 `mn.Model(...)`의 인자나 모형 파일에서 온다. `method`는 `"euler"`, `"rk2"`, `"rk4"` 가운데
하나다. 결과 표의 `df.attrs`에는 그 실행의 단위, 이름표, 매개변수가 들어 있다.

`mn.random_normal` 같은 난수 함수는 `rng`에서 난수를 뽑는다. 기본값 `rng=0`이면 실행할 때마다 같은
난수가 나오고, 다른 정수를 주면 다른 난수가 나온다. `rng=None`이면 실행마다 새 난수가 나온다. NumPy
`Generator`를 넘기면 실행할 때마다 그 생성기에서 정수 하나를 뽑아 난수 시드로 삼는다. 그 실행의 난수
시드는 `df.attrs["rng"]`에 남으므로 어떤 실행이든 그대로 재현할 수 있다.

```python
noisy = mn.parse("stock s = 0\nflow f: -> s = RANDOM_NORMAL(-9, 9, 0, 1)\n@sim stop=20")
first = noisy.run(rng=None)                       # 새 난수로 실행
again = noisy.run(rng=first.attrs["rng"])         # 같은 난수로 다시 실행
noisy.run(rng=np.random.default_rng(42))          # NumPy Generator도 넘길 수 있다
```

`monte_carlo`, `sample`, `calibrate`, `optimize`, `Simulator`, `DecisionGame`도 같은 방식으로
`rng`를 받는다. 예전 인자 `seed`는 moniac 1.0 전까지 동작하지만 경고를 낸다.

## 결과 표 다루기

결과 표에는 `.sd` 접근자가 붙어 있어 시스템 다이내믹스용 도구를 바로 쓸 수 있다.

```python
df.sd.plot()                           # 저량
df.sd.plot([y, "consumption"])         # 고른 변수. 변수로도 이름으로도 고를 수 있다
df.sd.phase(k, y)                      # 한 변수에 대한 다른 변수의 궤적
df.sd.at(42.5)                         # t = 42.5에서 모든 변수의 값(선형 보간)
df.sd.units()
```

그 밖의 작업은 평소처럼 pandas, NumPy, matplotlib으로 한다.

```python
mn.use_korean_font()         # 한글을 그릴 수 있는 글꼴을 matplotlib에 설정
fig, ax = plt.subplots()
ax.plot(df.index, df[k], label="1인당 자본")
ax.axhline(df["k_star"].iloc[-1], linestyle="--", label="균형점")
ax.set_xlabel(df.sd.time_label())
ax.legend()

df[[k, y]].describe()
df.to_numpy()                # NumPy 배열
df.sd.to_long().head()       # time, variable, value 세 열의 긴 표(seaborn, plotnine용)
df.sd.to_polars()            # 같은 표를 polars로(pip install "moniac[polars]")
df.sd.to_xarray()            # 단위를 attrs에 담은 xarray Dataset(pip install "moniac[xarray]")
```

결과는 기본적으로 pandas 표다. `mn.options.dataframe = "polars"`로 바꾸면 `run()`의 결과, 앙상블의 표,
분석 함수가 돌려주는 표가 polars DataFrame으로 나온다. polars 표에도 같은 `df.sd` 도구가 붙고 단위도
그대로 남는다. `with mn.options(dataframe="polars"):` 블록 안에서만 바꿀 수도 있다.

```python
with mn.options(dataframe="polars"):
    table = solow.run()          # 첫 열이 time인 polars DataFrame
    table.sd.plot(["k", "y"])
    table.sd.units()["k"]
```

`run(data=...)`나 `mn.calibrate`에 넘기는 자료 표는 pandas, polars, pyarrow 가운데 무엇이든 된다.
polars와 pyarrow 표에는 인덱스가 없다. 그래서 `time` 열을 시간으로 읽고, 이 열이 없으면 첫 열을
시간으로 읽는다.

`mn.plot`은 `.sd`의 차트를 기준선 같은 선택지와 함께 그린다. 단위가 다른 변수는 패널을 나눠 그린다.

```python
mn.plot(df, [k, "k_star"], reference={"균형점": df["k_star"].iloc[-1]})
```

## 매개변수 바꾸기

`run()`에 넘긴 상수 값은 그 실행에만 적용된다. 이름으로 넘겨도 되고 변수를 키로 써도 된다. 모형의
기본값을 바꿀 때는 `set()`을 쓴다.

```python
solow.run(saving_rate=0.3)                            # 값 하나를 바꾼 실행
solow.run({s: 0.3})                                   # 같은 실행을 변수 키로
thrifty = solow.copy("thrifty").set(saving_rate=0.3)  # 기본값을 바꾼 사본
thrifty.params["saving_rate"]
```

값을 `for` 문으로 돌리면 그대로 민감도 분석이 된다.

```python
fig, ax = plt.subplots()
for rate in [0.1, 0.2, 0.3, 0.4]:
    run = solow.run(saving_rate=rate)
    ax.plot(run.index, run["consumption"], label=f"s = {rate}")
ax.legend()
```

매개변수를 시간에 따라 바꾸려면 시간의 함수나 pandas Series를 넘긴다.

```python
policy = solow.run(saving_rate=lambda t: 0.2 if t < 50 else 0.3)
policy["k"].iloc[-1]
```

자료(`data`) 변수는 실행하는 동안 매 단계 시계열에서 값을 읽는다.

```python
매장 = mn.Model("매장", stop=10, time_unit="주")
수요_자료 = 매장.data("수요", unit="개/주")
보유_재고 = 매장.stock("보유_재고", 100, unit="개")
매장.flow("입고", 20, target=보유_재고, unit="개/주")
매장.flow("판매", 수요_자료, source=보유_재고, unit="개/주")

주간_수요 = pd.Series([20, 20, 30, 30, 30], index=[0, 2, 4, 6, 10])
매장.run(data={수요_자료: 주간_수요})[보유_재고].iloc[-1]
```

## 여러 번 한꺼번에 실행하기

값의 배열을 넘기면 앙상블을 실행한다. NumPy의 브로드캐스팅처럼 모든 실행을 벡터 연산 한 번으로
계산하며, 결과는 시간 × 변수 × 실행 배열인 `Ensemble`이다.

```python
runs = solow.run(saving_rate=np.linspace(0.1, 0.4, 4))
runs.final("consumption")                 # 실행별 최종값과 그 매개변수
runs.plot("consumption")                  # 실행마다 선 하나
np.asarray(runs).shape                    # (시점 수, 변수 수, 실행 수)

for params, run in runs.runs():           # 실행마다 보통의 결과 표 하나
    print(f"s = {params['saving_rate']:.1f}: 소비 {run['consumption'].iloc[-1]:.3f}")
```

`monte_carlo`는 분포에서 매개변수를 뽑는다. 분포는 `("uniform", 하한, 상한)`,
`("normal", 평균, 표준편차)`, `("lognormal", mu, sigma)`, `("triangular", 하한, 최빈값, 상한)`,
`("choice", [값들])` 가운데 하나로 쓴다.

```python
mc = solow.monte_carlo(
    {s: ("uniform", 0.15, 0.35), "depreciation": ("normal", 0.05, 0.005)},
    n=500,
)
mc.quantiles("y").iloc[-1]                     # 마지막 시점의 5%, 25%, 50%, 75%, 95% 분위수
mc.probability("y", lambda v: v > 2)            # 최종값이 2를 넘는 실행의 비율
mc.sensitivity("y")                            # 매개변수별 순위 상관계수
mc.plot("y")                                   # 부채꼴 차트
mc.to_long().head()                            # pandas나 seaborn에 넘기기 좋은 긴 표
mc.to_polars().head()                          # 같은 표를 polars로
```

`sweep`은 받은 값의 모든 조합을 실행해 하나의 앙상블로 돌려준다. 이 앙상블은 어떤 상수를 어떤 값으로
바꿨는지 기억한다. `sel`로 매개변수 값에 맞는 실행을 고르고, `to_xarray`로 바꾼 상수마다 차원이 하나씩
있는 Dataset을 만든다.

```python
grid = solow.sweep(saving_rate=[0.1, 0.2, 0.3], depreciation=[0.03, 0.05])  # 3 × 2 = 6회 실행
grid.sel(saving_rate=0.2).plot("consumption")   # 감가상각률마다 선 하나
ds = grid.to_xarray()                           # 차원: time, saving_rate, depreciation
ds["consumption"].isel(time=-1).to_pandas()     # 저축률 × 감가상각률별 최종 소비
```

상수 하나만 바꿀 때는 `solow.sweep("saving_rate", [0.1, 0.2, 0.3])`처럼 쓴다. `mn.sample`은 모형을
돌리지 않고 몬테카를로 시뮬레이션의 매개변수 조합만 뽑는다.

## 차원 { #dimensions }

여러 지역이나 연령대를 다루는 모형은 같은 식을 지역마다, 연령대마다 되풀이한다. 차원은 이런 묶음에
이름을 한 번 붙여 두는 것이고, `dims=`를 준 변수는 원소마다 값을 하나씩 가진다.

```python
cities = mn.Model("cities", stop=50, time_unit="year")
region = cities.dim("region", ["seoul", "busan"])
age = cities.dim("age", ["0-14", "15-64", "65+"])

people = cities.stock(
    "population",
    pd.DataFrame([[1.0, 6.5, 1.8], [0.3, 2.2, 0.8]], index=region.elements, columns=age.elements),
    dims=[region, age],
    unit="million people",
)
mortality = cities.const("mortality", {"0-14": 0.0003, "15-64": 0.002, "65+": 0.04}, dims=age, unit="1/year")
deaths = cities.flow("deaths", people * mortality, source=people, unit="million people/year")
deaths.dims                                  # ('region', 'age'), 식의 차원을 그대로 받는다
```

값은 모든 원소에 쓰는 숫자 하나이거나 원소별 값이다. 원소별 값은 딕셔너리, pandas Series나
DataFrame, 또는 차원 순서를 따르는 배열로 준다. 연산은 값을 차원의 순서가 아니라 이름으로 맞춘다.
그래서 `people * mortality`는 모든 지역에 연령대별 사망률을 곱한다. `sum`, `mean`, `min`, `max`,
`prod`는 차원을 없애고, `sel`과 `isel`은 원소 하나를 고른다.

```python
cities.aux("by_region", people.sum("age"), unit="million people")    # 차원: region
cities.aux("total", people.sum(), unit="million people")             # 숫자 하나
cities.aux("old_share", people.sel(age="65+") / people.sum("age"))   # 차원: region
```

식의 딕셔너리를 주면 변수를 원소별로 따로 정의한다.

```python
cities.aux("weight", {"seoul": 1.0, "busan": people.sel(region="busan").sum() / 10}, dims=region)
```

결과에는 원소마다 열이 하나씩 있다. `sd.get`은 한 변수의 열을 모으고, `sd.plot`은 그 열을 그리며,
`to_xarray`는 차원을 그대로 둔다.

```python
result = cities.run()
result["population[seoul,65+]"].iloc[-1]     # 원소마다 열 하나
result.sd.get("population").head()           # 표 하나. 열은 지역과 연령대로 나뉜다
result.sd.plot("by_region")                  # 지역마다 선 하나
result.sd.to_xarray()["population"].dims     # ('time', 'region', 'age')
```

한 축에는 선을 24개까지 그린다. 여덟 색을 실선, 파선, 점선 순서로 쓴다. 원소가 더 많으면 `sd.plot`은
앞의 24개를 그리고 모두 몇 개인지 범례에 적는다. 다른 원소를 보려면 보고 싶은 열의 이름을 준다.

실행할 때 상수를 모든 원소에서, 일부 원소에서, 또는 원소 하나에서 바꿀 수 있다. 원소 하나에 배열을
주면 앙상블을 실행한다.

```python
cities.run(mortality=0.01)                              # 모든 연령대
cities.run({mortality: {"65+": 0.05}})                  # 한 연령대만. 나머지는 그대로다
runs = cities.run({"mortality[65+]": [0.03, 0.04, 0.05]})
runs.to_xarray()["population"].dims          # ('time', 'run', 'region', 'age')
```

단위, 루프, `equilibrium()`, `explain()`, 시뮬레이터는 차원이 없을 때와 같이 쓴다. 변수 하나의 단위는
하나이고, 루프는 원소마다가 아니라 변수마다 한 번씩 나온다. 차원이나 원소, 값의 모양이 맞지 않으면
변수 이름을 밝힌 `mn.DimensionError`가 난다. SD-Markdown에서는 같은 모형을
[`dim` 줄과 첨자](language.md#dimensions)로 쓴다. 라이브러리의 [`regional_migration`](library.md)이
완성된 예다.

## 모듈과 매크로 { #modules-and-macros }

모듈은 모형 가운데 따로 이름이 있는 부분이다. 구조를 클래스로 한 번 쓰고 받는 포트와 내놓는 포트를
적어 두면, 이름만 바꾸어 필요한 만큼 모형에 더할 수 있다.

```python
class StockManagement(mn.Module):
    """공급망의 한 단계."""

    inputs = ("demand",)
    outputs = ("orders", "inventory")

    def build(self, demand, delay=2):
        inventory = self.stock("inventory", 12, unit="cases")
        supply = self.stock("supply_line", 8, unit="cases")
        expected = self.aux("expected", mn.smooth(demand, 2))
        orders = self.aux("orders", mn.maximum(0, expected + (12 - inventory) / 4 + (expected * delay - supply) / 4))
        self.flow("ordering", orders, target=supply)
        self.flow("arrivals", supply / delay, source=supply, target=inventory)
        self.flow("shipments", mn.minimum(demand, inventory), source=inventory)

chain = mn.Model("chain", stop=40, time_unit="week")
demand = chain.aux("customer_demand", 4 + mn.step(4, 5))
for name in ["retailer", "wholesaler", "distributor", "factory"]:
    demand = StockManagement(chain, name, demand=demand).orders     # 단계마다 다음 단계에 주문한다

chain.modules                                    # 이름별 모듈 넷
chain.run()["factory.inventory"].min()           # 모듈의 변수는 경로로 부른다
```

입력은 모두 키워드 인수이며, 모듈 밖 모형의 식을 준다. `build`는 `self.stock`, `self.flow`, `self.aux`
같은 모형의 메서드로 변수를 더한다. 모듈의 변수는 결과와 수식과 재정의에서 모듈 이름과 점과 제 이름을
이은 `retailer.orders`로 부른다. 모듈 안에 모듈을 두면 단계가 하나 늘어서, `mn.Module(plant, "line1")`의
변수는 `plant.line1.buffer`가 된다. 모듈은 이름만 바꾼다. 모형은 모듈 없이 같은 수식을 썼을 때와 같은
값을 계산하고, 한 모듈의 변수는 다른 모듈의 어느 변수든 쓸 수 있다.

모형 전체를 모듈로 넣을 수도 있다. `Model.module`은 라이브러리 모형의 id, 모형 파일의 경로, `Model`
가운데 하나를 받는다. 키워드 인수는 그 모형의 상수나 보조변수를 바깥 모형의 수식으로 바꾼다.

```python
growth = mn.Model("growth", stop=150, dt=0.25, method="rk4", time_unit="year")
labour = growth.module("labour", "population")
economy = growth.module("economy", "solow_growth", population_growth=labour.growth_rate)
growth.aux("total_output", economy.y * labour.population)
growth.run({"labour.birth_rate": 0.02})["economy.k"].iloc[-1]
growth.diagram()                       # 모듈은 포트가 달린 상자 하나로 그린다
growth.diagram(expand="economy")       # 모듈 하나의 안쪽
```

라이브러리의 [`solow_population`](library.md)은 이 모형을 파일로 옮긴 모형이다.

매크로는 저량을 품은 사용자 함수다. 한 번 적어 두면 `mn.smooth`를 호출할 때처럼 호출마다 저량의 사본이
따로 생긴다.

```python
def adjust(body, x, tau):
    level = body.stock("level", x)
    body.flow("change", (x - level) / tau, target=level)
    return level

ADJUST = chain.macro("ADJUST", adjust)
chain.aux("slow_view", ADJUST(chain["customer_demand"], 8))
chain.aux("fast_view", ADJUST(chain["customer_demand"], 2))       # 따로 움직이는 두 번째 상태
```

`m.save("chain.md")`는 모듈과 매크로를 모두 저장하고, 그 파일을 읽으면 같은 모형이 된다.
SD-Markdown에서는 [블록](language.md#modules-and-macros)으로 쓴다. `m.to_xmile()`은 모듈과 매크로를
XMILE의 모형과 매크로로 쓰고, 쓰지 못하는 경우는 [가져오기 안내서](howto/import-vensim.md#to-xmile)에
정리했다.

여러 모형에 공통으로 나오는 구조는 moniac에 모듈로 들어 있다. [구조 카탈로그](patterns/index.md)에는
목표 추구, 지연, 노화 사슬 같은 구조마다 함수가 하나씩 있다. `pt.stock_management`는 위의 공급망 한
단계와 같은 구조이며, 모든 변수에 단위가 붙어 있고 숫자는 상수로 들어 있다.

```python
from moniac import patterns as pt

beer = mn.Model("beer_game", stop=40, dt=0.25, time_unit="week")
incoming = beer.aux("customer_demand", 4 + mn.step(4, 5), unit="cases/week")
for name in ["retailer", "wholesaler", "distributor", "factory"]:
    stage = pt.stock_management(beer, name, demand=incoming, delay=2, adjustment_time=4)
    incoming = stage.orders
beer.check()                                        # [] : 단위가 모두 맞는다
beer.run({"retailer.delay": 4})["factory.orders"].max()
pt.catalog()                                        # 구조 목록을 표로
```

## 한 단계씩 실행하기

`Simulator`는 직접 진행하는 실행이다. `for` 문으로 순회하면 한 단계씩 나아간다. 반복문 안에서는 모든
변수에 값이 있으므로 `if`, `max` 같은 보통의 파이썬 문법으로 정책을 쓸 수 있다.

```python
sim = solow.simulator()
for t in sim:                    # 반복 한 번에 dt 한 칸
    if t == 50:
        sim[s] = 0.3             # t = 50에 정책 변경
sim.history[k].iloc[-1]
sim.changes                      # 바꾼 기록
```

`sim.steps(every=1)`은 시간 단위 하나마다 한 번씩 돈다. 아래에서는 재고 관리 모형의 주문량을 규칙이
매주 정한다.

```python
beer = mn.load("stock_management")
sim = beer.simulator()
sim["use_manual_orders"] = 1
for week in sim.steps(every=1):
    gap = 12 - sim["net_inventory"]
    sim["manual_orders"] = max(0, sim["customer_demand"] + gap / 2)
sim.history["total_cost"].iloc[-1]
```

`DecisionGame`은 같은 규칙이나 사람, 언어 모형의 결정을 기간마다 하나씩 받아 진행하고 점수를 매긴다.

```python
game = mn.DecisionGame.from_model(mn.load("stock_management"))
game.observation()             # 참가자가 보는 값


def anchor_and_adjust(obs, t):
    gap = 12 - obs["net_inventory"]
    return max(0, obs["customer_demand"] + gap / 2)


game.play(anchor_and_adjust)   # 규칙이 모든 회차를 진행
game.score                     # 누적 비용. 낮을수록 좋다
game.log.head()                # 회차마다 한 행
```

주피터에서는 `game.widget()`으로 직접 해 볼 수 있고, `mn.llm.LLMAgent`를 쓰면 Claude가 게임을
진행한다.

## 구조: 루프와 그림

```python
solow.loops()              # R1, B1 ...: 루프별 극성, 길이, 경로
solow.links()              # 인과 연결과 극성
solow.diagram()            # 시스템 다이내믹스 표기법의 저량-유량도(SVG)
solow.diagram(run=True)    # 변수마다 실행 결과 그래프를 넣은 그림
solow.diagram("cld")       # 같은 모형의 인과지도
```

구조도는 변수마다 빈자리를 찾고, 연결선이 덜 엇갈리는 곡선을 찾는다. 변수와 연결이 합쳐서 1,000개를
넘으면 찾지 않고 변수를 모형에 적힌 순서대로 줄지어 놓으므로, 연결선이 이름 위를 지날 수 있다. 그래도
변수와 연결은 빠짐없이 그린다.

이보다 작은 구조도에서도 새 연결선을 먼저 그린 연결선과 비교하는 횟수는 30억 번까지다. 변수가 서로
촘촘히 이어진 인과지도는 연결 300개쯤에서 이 횟수에 이른다. 그 뒤의 연결선은 이름은 계속 피하지만 다른
연결선과 더 많이 엇갈릴 수 있다.

큰 모형은 모듈로 나누어 `expand=`로 보거나 `positions=`로 자리를 정하면 더 잘 보인다.

인과지도는 식 없이 따로 쓸 수도 있다.

```python
금리_지도 = mn.cld("""
금리 -> 투자 (-)
투자 -> 소득 (+)
소득 -> 금리 (+, delay)
""")
금리_지도.loops()
금리_지도.diagram()
```

`m.studio()`는 상수마다 슬라이더가 달리고 시간 재생기가 있는 페이지로 모형을 브라우저에서 연다.
페이지는 이 컴퓨터 안(127.0.0.1)에서만 열리며, 돌려받은 객체로 끌 수 있다.

```python
studio = solow.studio()
studio.url
studio.stop()
```

주피터에서는 `m.explore()`로 차트 아래에 슬라이더를 띄울 수 있다.

## 균형점

```python
eq = solow.equilibrium()
eq                    # <Equilibrium found: k=5.58431; stable>
eq.stocks["k"]
eq.stability          # "stable", "stable, damped oscillation", "unstable" ...
eq.eigenvalues
```

## 사고실험

모형 파일에는 사고실험을 정의해 둘 수 있다. 질문, 바꿀 매개변수, 지켜볼 변수를 적어 두면 기준 실행과
나란히 비교한다.

```python
[e["id"] for e in solow.experiments]
result = solow.experiment("golden_rule")
result.question
result.table()               # 기준 실행과 시나리오의 비교 표
result.plot("consumption")
```

코드에서 시나리오를 직접 정해 비교할 때는 `mn.Experiment`를 쓴다.

```python
ex = mn.Experiment(solow, stop=200)
ex.add("baseline").add("thrifty", saving_rate=0.35).add("spendthrift", saving_rate=0.1)
result = ex.run()
result.table([k, "consumption"])
result["thrifty"].tail()     # 시나리오 하나의 실행 결과
```

## 데이터에 맞추기

`calibrate`는 관측 자료에 맞도록 상수를 추정한다. 아래 예는 한국 인구의 로지스틱 모형을 1960~2024년
인구 자료에 맞춘다. 자료 파일은 저장소에 들어 있고, 자료의 열 이름과 저량의 이름이 `population`으로
같다.

```python
data = pd.read_csv("examples/data/korea_population.csv", index_col="year")

korea = mn.Model("korea", start=1960, stop=2024, dt=0.25, time_unit="year")
initial = korea.const("initial_population", 25e6, unit="people")
rate = korea.const("growth_rate", 0.03, unit="1/year")
capacity = korea.const("capacity", 55e6, unit="people")
people = korea.stock("population", initial, unit="people")
korea.flow(
    "net_growth", rate * people * (1 - people / capacity), target=people, unit="people/year"
)

fit = mn.calibrate(
    korea, data, {rate: (0.005, 0.1), capacity: (30e6, 100e6), initial: (20e6, 30e6)}
)
fit.params             # 추정값
fit.stats              # RMSE, MAPE, R², 타일 불일치 통계량
fit.plot()             # 추정한 실행과 자료
```

자료의 인덱스는 모형 시간이나 날짜로 쓰는데, 날짜는 소수 연도로 바꿔 읽는다. 또한 어떤 실행이든
`df.sd.fit(data)`나 `mn.fit_table`로 자료와의 차이를 측정할 수 있다.

데이터 커넥터는 FRED, 세계은행, 한국은행 ECOS, 통계청 KOSIS의 시계열을 pandas Series로 가져온다.
인터넷 연결이 필요하고, FRED, ECOS, KOSIS는 각자 무료로 발급받은 키를 `FRED_API_KEY`, `ECOS_API_KEY`,
`KOSIS_API_KEY`에 넣어야 한다.

```python
gdp = mn.data.fred("GDPC1")                          # 미국 실질 GDP
korea_population = mn.data.worldbank("SP.POP.TOTL", "KOR")         # 한국 인구
base_rate = mn.data.ecos("722Y001", "M", "202001", "202412", "0101000")  # 한국은행 기준금리
```

## 정책 찾기

`optimize`는 목적을 최소화하거나 최대화하는 상수를 찾는다. 목적은 결과 표를 받는 함수로 주거나,
`"final:consumption"`, `"mean:unemployment"`, `"max:debt_ratio"`, `"sum:cost"`, `"at:2050:CO2"` 같은
문자열로 준다. 솔로 모형에서 장기 소비를 최대화하면 저축률이 자본소득분배율과 같아지는 황금률이 나온다.

```python
best = mn.optimize(solow, "final:consumption", {s: (0.05, 0.9)}, maximize=True)
best.params["saving_rate"], solow.params["capital_share"]
```

`backcast`는 미래의 목표에서 거꾸로 정책을 찾는다. 아래 예는 95세에 자산 5,000이 남도록 하는 연간
지출을 찾는다.

```python
plan = mn.load("retirement_wealth")
back = mn.backcast(plan, {"wealth": (95, 5000)}, {"annual_spending": (4000, 9000)})
back.controls
back.achieved
```

`knots=[...]`를 주면 통제 변수가 그 시점들을 지나는 경로로 바뀐다.

## 메서드로 이어 쓰기

지연과 평활 함수는 모든 변수와 식의 메서드로도 부를 수 있다. pandas에서 `s.rolling(4).mean()`이라고
쓰는 것과 같은 방식이다. 메서드는 식을 첫 인자로 받는 같은 이름의 함수와 똑같은 식을 만든다. 따라서
`수요.smooth(4)`는 `mn.smooth(수요, 4)`와 같고, 이어 쓴 메서드는 계산 순서대로 왼쪽에서 오른쪽으로
읽힌다.

```python
매장 = mn.Model("매장", stop=40, dt=0.25, time_unit="주")
수요 = 매장.aux("수요", 100 + mn.step(20, 5), unit="개/주")
예상_수요 = 매장.aux("예상_수요", 수요.smooth(4), unit="개/주")
수요_증가율 = 매장.aux("수요_증가율", 수요.smooth(2).trend(5), unit="1/주")
재고 = 매장.stock("재고", 400, unit="개")
목표_재고 = 매장.const("목표_재고", 400, unit="개")
조정_시간 = 매장.const("조정_시간", 2, unit="주")
주문 = 매장.aux("주문", 예상_수요 + ((목표_재고 - 재고) / 조정_시간).clip(0), unit="개/주")
매장.flow("입고", 주문.delay(3, order=3), target=재고, unit="개/주")
매장.flow("판매", 수요, source=재고, unit="개/주")
매장.check()
예상_수요.equation   # 'SMOOTH(수요, 4)'
주문.equation        # '예상_수요 + MAX((목표_재고 - 재고) / 조정_시간, 0)'
```

메서드로 부를 수 있는 함수는 `smooth`, `delay`, `delay_fixed`, `trend`, `forecast`, `initial`, `npv`,
`sample_if`, `clip`이다. `clip`은 `numpy.clip`처럼 하한과 상한을 받으며 둘 중 하나는 생략해도 된다.
`x.clip(0)`이라고 쓰면 `x`가 0 아래로 내려가지 않는다.

`with_params`는 사본의 상수를 바꾸고 원래 모형은 그대로 둔다. 반면 `set`은 모형 자체를 바꾼다. 받는
인자는 두 메서드가 같다.

```python
신중한_매장 = 매장.with_params(목표_재고=600)
매장.params["목표_재고"], 신중한_매장.params["목표_재고"]   # (400.0, 600.0)
매장.with_params(조정_시간=4).run()[재고].iloc[-1]
```

보정, 최적화, 백캐스팅도 `sweep`, `monte_carlo`, `equilibrium`처럼 모형의 메서드로 부를 수 있다.
`m.calibrate(data, params)`는 `mn.calibrate(m, data, params)`와 같고 키워드 인자도 같다. 어떤 분석도
넘겨받은 모형을 바꾸지 않는다.

```python
fit = korea.calibrate(
    data, {rate: (0.005, 0.1), capacity: (30e6, 100e6), initial: (20e6, 30e6)}
)
fitted = korea.with_params(fit.params)   # korea의 값은 그대로다
best = solow.optimize("final:consumption", {s: (0.05, 0.9)}, maximize=True)
back = plan.backcast({"wealth": (95, 5000)}, {"annual_spending": (4000, 9000)})
```

이 분석들과 `equilibrium`의 결과 객체에는 같은 멤버 네 개가 있다. `summary()`는 한 줄 요약과 작은 표를
돌려주는데, 노트북에서는 HTML로 보인다. `to_frame()`은 분석이 찾은 값을 상수마다 한 행씩 범위와 함께
표로 돌려주고, `plot()`은 결과를 그림으로 그린다. `model`은 그 결과를 낸 모형이다.

```python
fit.summary()                # 추정값과 적합도 통계
best.to_frame()              # 상수마다 값, 하한, 상한
back.plot()                  # 정책을 적용한 실행과 목표(마름모)
solow.equilibrium().plot()   # 복소평면 위의 고유값
```

두 결과가 같은 것을 다른 이름으로 부르던 경우에는 이제 두 이름을 모두 쓸 수 있다. `fit.run`은 추정값으로
실행한 결과인 `fit.simulated`와 같고, `back.params`는 찾아낸 정책인 `back.controls`와 같다. 보정 결과의
`model`은 추정값을 넣은 사본이고, 다른 분석의 `model`은 분석한 모형 그대로다.

## 모형 검증

```python
mn.dt_test(solow)              # 타임스텝을 절반으로 줄여도 결과가 같은지
mn.extreme_conditions(solow)   # 극단적인 매개변수에서 NaN, 무한대, 음수 저량이 나오는지
```

## Claude로 모형 초안 만들기

`mn.llm.generate`는 Claude에게 모형을 요청한 뒤, 답을 읽고 실행하고 단위를 검사한다. 문제가 남으면
고쳐 달라고 다시 보낸다. `pip install "moniac[llm]"`로 설치하고, `ant auth login`으로 로그인하거나
`ANTHROPIC_API_KEY`를 설정해야 한다.

```python
from moniac import llm

draft = llm.generate("가계부채, 주택가격, 소비의 관계")
draft.problems           # 모형을 읽고 실행하고 단위 검사를 통과하면 []
draft.model.loops()
```

## 주피터

`%load_ext moniac`을 실행하면 셀 매직 두 개가 생긴다. `%%sd`는 SD-Markdown 셀을 모형으로, `%%cld`는
셀을 인과지도로 읽는다.

```text
%load_ext moniac

%%sd 욕조 --run
저량 물 = 50 [L]
유량 유입: -> 물 = 5 [L/분]
유량 배수: 물 -> = 물 / 10 [L/분]
@sim stop=60 dt=0.25
```

`--run`을 붙이면 모형을 실행해 저량을 그리고, `--diagram`을 붙이면 구조도를 그린다. 슬라이더와 게임에
필요한 추가 패키지는 `pip install "moniac[jupyter]"`로 설치한다.

## 명령줄

`moniac` 명령은 파이썬 코드 없이 쓸 수 있다.

```bash
moniac list                          # 라이브러리 모형 목록
moniac run solow_growth > solow.csv  # 실행 결과를 CSV로
moniac studio solow_growth           # 브라우저에서 스튜디오 열기
moniac studio 내_모형.md --lang ko --port 8800 --no-browser
uvx moniac studio bathtub            # 설치하지 않고 한 번 실행
```

## 오류

moniac이 정의한 오류는 모두 `mn.MoniacError`를 상속하고, 메시지에 문제가 된 변수나 줄을 적는다.

```python
try:
    mn.parse("stock x = y [units]").run()
except mn.MoniacError as error:
    print(type(error).__name__, error)   # UndefinedNameError 정의되지 않은 이름 'y' (사용 위치: 'x').
```

오류 클래스 전체는 [API 레퍼런스](reference.md#errors)에 있다.
