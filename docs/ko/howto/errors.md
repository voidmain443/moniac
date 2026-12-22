# 자주 만나는 오류와 그 뜻

이 페이지는 moniac을 쓰면서 가장 자주 만나는 오류와 경고를, 그때 나오는 메시지와 흔한 해결 방법과 함께
정리한다. 메시지에는 문제가 된 줄이나 변수나 함수가 적힌다. `mn.set_lang("ko")`를 실행하면 메시지가
한국어로 나온다.

## 오류의 종류

moniac이 정의한 오류는 모두 `mn.MoniacError`를 상속하므로 `except` 하나로 모두 잡을 수 있다.

| 클래스 | 나는 때 |
|---|---|
| `mn.ParseError` | 모형 파일의 한 줄을 읽을 수 없을 때. `error.line`에 줄 번호가 있다 |
| `mn.EquationError` | 식에 문법 오류가 있거나, moniac이 받지 않는 문법을 쓰거나, 인수의 개수가 틀렸을 때 |
| `mn.UndefinedNameError` | 식에 없는 이름이나 없는 함수를 썼을 때 |
| `mn.AlgebraicLoopError` | 변수가 저량을 거치지 않고 서로를 참조할 때 |
| `mn.ModelError` | 변수를 쓰는 상수처럼 그 밖의 구조 문제가 있을 때 |
| `mn.SimulationError` | 실행을 시작하거나 이어 갈 수 없을 때. 필요한 자료 시계열이 없는 경우 등 |
| `mn.SimulationWarning` | 오류가 아닌 경고. 실행 결과에 NaN이나 무한대가 생겼을 때 |
| `mn.data.DataSourceError` | 자료 서비스가 응답하지 않거나, 요청을 거절하거나, API 키를 받아들이지 않을 때 |

모형 파일은 줄 단위로 읽으므로 `mn.load`와 `mn.parse`는 읽을 수 없는 줄과 문법이 틀린 식을 바로
알린다. 그 줄의 번호는 메시지와 `error.line`에 있다. 이름과 인수의 개수는 모형을 컴파일할 때, 즉 처음
`m.run()`, `m.check()`, `m.loops()`를 부를 때 검사한다. 파이썬으로 만든 모형은 식도 이때 검사하므로,
문법이나 이름을 잘못 써도 그때까지는 오류가 나지 않는다.

```python
import warnings

import moniac as mn

mn.set_lang("ko")
```

## 읽기 오류

```python
try:
    mn.parse("""
stock inventory = 100 [units]
flow production -> inventory = 10 [units/week]
@sim stop=10
""")
except mn.ParseError as error:
    print(error)    # 3번째 줄: 정의를 읽을 수 없습니다: flow production -> inventory = ...
```

유량은 이름 뒤에 쌍점이 있어야 한다. `flow production: -> inventory = 10 [units/week]`로 고친다. `=`가
빠졌거나, 단위가 대괄호 밖에 있거나, 키워드의 철자가 틀려도 같은 메시지가 나온다. 이름을 두 번
정의하면 메시지에 두 줄이 모두 나온다. `'demand' 정의가 두 번 나옵니다 (2번째 줄, 4번째 줄)` 같은
식이다.

설정, 단위, 표 함수의 점에는 따로 메시지가 있다. 예를 들어 `@sim method=fast`는
`1번째 줄: 'fast'라는 적분법은 없습니다. euler, rk2, ... 가운데 하나를 쓰십시오`라는 메시지를 낸다.

## 식 오류

```python
m = mn.Model("shop", stop=10, time_unit="week")
inventory = m.stock("inventory", 100, unit="units")
m.aux("gap", "desired - (inventory", unit="units")
try:
    m.run()
except mn.EquationError as error:
    print(error)    # 'gap' 식에 문법 오류가 있습니다: desired - (inventory ('(' was never closed)
```

| 메시지 | 뜻과 해결 방법 |
|---|---|
| `문법 오류가 있습니다` | 올바른 식이 아니다. 괄호나 연산자나 쉼표가 빠졌다. |
| `십진수로 쓰지 않은 수가 있습니다: 0x10` | 수는 `16`, `0.25`, `1_000`, `1e-3`처럼 십진수로 쓴다. 16진수, 8진수, 2진수와 밑줄을 겹쳐 쓴 수(`1__0`)는 받지 않는다. |
| `지원하지 않는 문법이 있습니다 (call)`, `(Attribute)` 등 | 모형의 식이 받지 않는 파이썬 문법을 썼다. 메서드(`inventory.max()`), 키워드 인자, 문자열, 리스트 컴프리헨션이 그 예다. 식에는 숫자, 이름, 사칙연산, 비교, 내장 함수와 표 함수의 호출만 쓸 수 있다. 이 규칙의 이유는 [모형을 텍스트로 두는 이유](../explanation/models-as-text.md#safe)에 있다. |
| `SMOOTH() 함수의 인수는 2개인데 1개를 넣었습니다` | 함수에 넣은 인수의 개수가 틀렸다. 함수마다 받는 인수는 [SD-Markdown 레퍼런스](../language.md)의 '내장 함수' 절에 있다. |
| `'y'의 SMOOTH() 함수는 2번째 인수(시간) 자리에 비교식을 받을 수 없습니다` | 식에는 키워드 인수가 없다. 그래서 `SMOOTH(x, time=3)`은 비교식이 든 `SMOOTH(x, time = 3)`으로 읽힌다. 메시지가 보여 주는 대로 `SMOOTH(x, 3)`처럼 인수를 순서대로 쓴다. 평활 함수와 지연 함수, `TREND`, `FORECAST`, `NPV`는 시간, 초기값, 차수, 할인율 자리에 비교식을 받지 않는다. |
| `알 수 없는 함수 'SMOTH'가 있습니다. 혹시 'SMOOTH', ...?` | 그런 이름의 함수가 없다. 메시지가 가장 비슷한 이름을 알려 준다. |
| `정의되지 않은 이름 'coverage_tme' (사용 위치: 'sales'). 혹시 'coverage_time'?` | 변수 이름의 철자가 틀렸거나, 정의하지 않은 변수다. |

## 파이썬으로 쓴 식

파이썬 연산자로 쓴 식은 모형을 만드는 동안에는 값이 없다. 그래서 파이썬의 `if`, `and`, `or`, `min`,
`max`, `math` 모듈을 쓰면 대신 쓸 함수를 알려 주는 `TypeError`가 난다.

```python
try:
    if inventory > 50:
        pass
except TypeError as error:
    print(error)    # 'inventory > 50'는 모형을 만드는 동안에는 참·거짓 값이 없습니다. ...
```

`if` 대신 `mn.where(조건, a, b)`를, `and`, `or`, `not` 대신 `&`, `|`, `~`를 쓴다(비교식마다 괄호를
씌운다). `min`과 `max` 대신 `mn.minimum`과 `mn.maximum`을, `math` 대신 `mn.exp`, `mn.log` 같은 함수나
NumPy의 함수를 쓴다. 진짜 파이썬 코드가 필요한 규칙은 `@mn.vectorize`로 모형 안에서 실행할 수 있다.
[파이썬 가이드](../python.md)의 '식 안의 파이썬 함수' 절을 본다.

## 대수 루프

대수 루프는 보조변수가 저량을 거치지 않고 서로를 참조하는 구조다. 한 걸음에서 다음 걸음으로 값을
넘겨 줄 저량이 없다. 아래 예에서는 소득이 소비에, 소비가 소득에 달려 있다.

```python
econ = mn.Model("economy", stop=20, time_unit="year")
investment = econ.const("investment", 20, unit="dollars/year")
mpc = econ.const("propensity_to_consume", 0.8, unit="1")
income = econ.aux("income", "consumption + investment", unit="dollars/year")
econ.aux("consumption", "propensity_to_consume * income", unit="dollars/year")
try:
    econ.run()
except mn.AlgebraicLoopError as error:
    print(error)    # 저량 없이 서로를 참조하는 연립방정식(대수 루프)이 있습니다: ...
```

해결 방법은 두 가지다. 라이브러리의 Godley–Lavoie SIM 모형처럼 연립방정식을 직접 풀어 축약형으로 쓰는
방법이 있다. 여기서는 `income = investment / (1 - mpc)`다.

또는 루프에 지연을 넣는다. 가계가 소득에 맞춰
소비를 시간을 두고 조정한다고 보는 것이니, 이쪽이 더 현실적인 모형일 때가 많다. 지연에는 초기값을 따로
줘야 한다. 루프를 계산하기 전에는 지연의 입력값을 알 수 없기 때문이다.

```python
econ.aux("consumption", mpc * mn.smooth(income, 1, initial=100), unit="dollars/year")
econ.run()["income"].iloc[-1]     # 100.0
```

메시지가 `초기값끼리 서로를 참조하는 순환이 있습니다`이면 초기값 사이에 이런 순환이 있다. 그중
하나에 숫자를 준다.

## 그 밖의 구조 오류

| 메시지 | 뜻과 해결 방법 |
|---|---|
| `상수 'c'에는 숫자와 다른 상수만 쓸 수 있는데 's'를 썼습니다` | 상수는 실행 중에 바뀔 수 없다. `m.aux`로 선언한다. |
| `'drain_tme'는 이 모형의 상수, 표 함수, 자료 변수가 아닙니다. 혹시 'drain_time'?` | `m.run(...)`에 설정할 수 없는 이름을 넣었다. 오타이거나 상수가 아닌 변수다. |
| `자료 변수 'demand'에 값이 없습니다` | 모형에 `data` 변수가 있는데 실행에 그 시계열을 주지 않았다. `m.run(data={"demand": series})`로 준다. |
| `유량 'f'가 저량이 아닌 'x'에 연결되어 있습니다` | 유량의 `source`와 `target`은 저량이어야 한다. |
| `method 'rk45' cannot run a model with random functions` | 적응형 적분기는 걸음을 기준으로 정의된 함수가 없는 모형만 실행한다. [적분 방법과 타임스텝 고르기](integrator.md)를 본다. |

## 단위 문제

단위 문제는 실행을 멈추지 않는다. `m.check()`가 문제를 목록으로 돌려주고, 목록이 비어 있으면 단위가
맞는다.

```python
shop = mn.Model("shop", stop=10, dt=0.25, time_unit="week")
stock_on_hand = shop.stock("stock_on_hand", 50, unit="units")
demand = shop.const("demand", 10, unit="units/week")
coverage_time = shop.const("coverage_time", 4, unit="week")
shop.aux("desired_stock", demand * coverage_time, unit="units/week")
shop.flow("sales", demand, source=stock_on_hand, unit="units")
for issue in shop.check():
    print(issue.level, issue.code, issue.message)
```

`desired_stock`은 주당 개수로 선언했지만, 수요에 시간을 곱하면 개수가 된다. `sales`는 개수로 선언했지만,
개수 단위인 저량에서 나가는 유량은 주당 개수여야 한다. 문제마다 `level`(`warning`이나 `info`), `code`,
변수 이름 `name`, `message`가 있다.

| 코드 | 뜻 |
|---|---|
| `unit_mismatch` | 선언한 단위와 식에서 나오는 단위가 다르다. |
| `unit_add` | 단위가 다른 두 항을 더하거나 빼거나 비교한다. |
| `unit_flow` | 유량의 단위가 저량의 단위를 시간 단위로 나눈 것이 아니다. |
| `unit_dimensionless` | `EXP`나 `LN` 같은 함수에 단위가 있는 값을 넣었다. |
| `unit_expect` | 지연 시간이나 평활 시간이 시간 단위가 아니다. |
| `unit_missing` | (info) 변수에 단위가 없어서 그 주변의 검사를 건너뛰었다. |
| `flow_unconnected` | (info) 유량이 어느 저량에도 연결되어 있지 않다. |

단위가 실제 실수를 가리키면 식을 고치고, 식이 옳으면 선언한 단위를 고친다.
`const days_per_week = 7 [day/week]`처럼 고유한 단위를 가진 환산 상수를 두면 숨어 있던 환산이 드러난다.

## NaN과 무한대

실행 결과에 NaN(숫자가 아닌 값)이나 무한대가 생겨도 실행은 계속된다. 대신 moniac은 처음 문제가 생긴
변수와 시간을 밝힌 `SimulationWarning`을 낸다.

```python
store = mn.Model("store", stop=10, dt=0.25, time_unit="week")
on_hand = store.stock("on_hand", 50, unit="units")
orders = store.aux("orders", mn.step(10, 2), unit="units/week")      # 2주 전에는 0
store.aux("coverage", on_hand / orders, unit="week")
with warnings.catch_warnings(record=True) as caught:
    warnings.simplefilter("always")
    store.run()
print(caught[0].message)    # 시뮬레이션 값이 NaN 또는 무한대가 되었습니다: 'coverage', 시간 0
```

흔한 원인은 0이 되는 값으로 나누기, 음수의 로그나 제곱근, 넘쳐 버리는 지수 함수다. 모형에 비해 너무
긴 타임스텝도 원인이 되는데, 이때는 실행이 끝없이 커진다. 분모가 0이 될 수 있는 비율에는 `mn.xidz`로
그때 쓸 값을 정하거나, `mn.zidz`로 0을 쓴다.

```python
store.aux("coverage", mn.xidz(on_hand, orders, 99), unit="week")   # 주문이 0인 동안은 99주
store.run()["coverage"].iloc[0]     # 99.0
```

실행을 끝까지 하지 않고 첫 NaN에서 멈추려면 경고를 오류로 바꾼다.

```python
with warnings.catch_warnings():
    warnings.simplefilter("error", mn.SimulationWarning)
    store.run()
```

`mn.extreme_conditions(m)`은 모든 상수를 0으로, 또 원래 값의 10배로 바꿔 모형을 실행하고, NaN이나
무한대나 음수 저량이 생기는 경우를 보여 준다. 이 시험을 통과한 모형이라야 학생들에게 슬라이더와 함께
건네기에 더 안전하다.

## 자료 서비스

`mn.data`의 함수는 네트워크로 FRED, 세계은행, ECOS, KOSIS를 호출하므로, 이 함수들의 오류는 모형 밖에서
생긴다.

| 메시지 | 뜻 |
|---|---|
| `FRED API 키가 없습니다. 키는 사람마다 따로 발급받습니다. ...` | `ValueError`. moniac이 키를 찾지 못해 요청을 보내지 않았다 |
| `FRED에서 API 키를 받아들이지 않았습니다(...). ...` | `DataSourceError`. 서비스에 등록되지 않은 키다 |
| `FRED에서 요청을 받아들이지 않았습니다(...): 400 Bad Request, https://...` | `DataSourceError`. 없는 시계열 코드처럼 요청이 틀렸다 |
| `api.worldbank.org에서 응답이 없습니다. 3번 요청했습니다(...).` | `DataSourceError`. 서비스가 멈췄거나 느리고, 이 컴퓨터의 연결이 막혔을 수도 있다 |
| `ECOS 오류: INFO-200 ...` | `ValueError`. 서비스에 그런 자료가 없다 |

moniac에는 키가 들어 있지 않고, 각자 서비스에서 무료로 발급받는다. 키를 발급받는 곳과 설정하는 방법,
오류마다 할 일은 [자료 서비스의 API 키 발급받기](data-keys.md)에 있다.

## 브라우저 커널에서

[실습 가이드](../guides.md)는 JupyterLite에서도 실행된다. 이때 파이썬은 브라우저 안에서 도는
Pyodide다. 브라우저 커널은 네트워크에 접속하거나 서버를 띄울 수 없으므로, 아래 세 기능은 대신 쓸
방법을 알려 주는 `mn.MoniacError`를 낸다.

| 호출 | 메시지 | 대신 쓸 것 |
|---|---|---|
| `mn.data.worldbank(...)`, `fred`, `ecos`, `kosis` | `브라우저에서 실행되는 커널에서는 세계은행에 접속할 수 없습니다. ...` | 저장해 둔 파일을 pandas로 읽는다. 실습은 `examples/data/`의 자료를 쓰며, 브라우저 사이트에서는 `data/` 폴더에 있다 |
| `m.studio()` | `스튜디오는 내 컴퓨터에서 띄우는 서버여서 브라우저에서 실행되는 커널에서는 시작할 수 없습니다. ...` | 슬라이더는 `m.explore()`, 실행 결과가 들어간 저량-유량도는 `m.diagram(run=m.run())` |
| `moniac.llm.generate(...)`, `LLMAgent` | `브라우저에서 실행되는 커널에서는 moniac.llm이 Claude를 호출할 수 없습니다. ...` | 내 컴퓨터에서 실행하거나, 직접 만든 클라이언트를 `client=`로 넘긴다 |

그 밖의 기능은 컴퓨터에서와 똑같이 동작한다. 모형, 실행, 분석, 그래프, 슬라이더, 게임 모두 그렇다.
