# 단위

이 페이지는 영어 명세 [Units](https://voidmain443.github.io/moniac/spec/units/) 페이지의
번역이다. 영어 원문과 번역이 다르면 영어 원문을 따른다.

단위는 정의 뒤 대괄호 안에 쓴 텍스트다([LANG-DEF-10](language.md#LANG-DEF-10)). moniac은 단위를
기본 단위의 거듭제곱을 곱한 것으로 읽고, 모든 식의 단위를 추론해 서로 맞지 않는 곳을 알린다. 단위는
결과를 바꾸지 않고 실행을 멈추지도 않는다. 단위 검사는 알리기만 하고, 판단은 모형을 만드는 사람이
한다.

## 단위 텍스트 { #unit-text }

**UNIT-1**{ #UNIT-1 } 단위 텍스트는 단위 인자를 곱하거나 나누어 쓴다. `people/year`,
`USD/(person*year)`, `units/week^2`, `1/year`가 그 예다. 단위 인자는 낱말, 숫자, 괄호로 묶은 단위이며, `^`나 `**`와 십진수로
거듭제곱할 수 있다. 이 십진수에는 빼기 부호를 붙여도 된다(`week^2`, `year^-1`, `hour^0.5`). `*`,
`·`, `×`는 곱하고 `/`는 나누며, 나란히 놓인 두 단위 인자도 곱한다(`person year`). 숫자 하나만 있으면
무차원이므로 `1/year`는 연의 역수다.

**UNIT-2**{ #UNIT-2 } 다음 낱말은 무차원이다: `1`, `dmnl`, `dimensionless`, `unitless`, `%`, `percent`,
`fraction`, `ratio`, `무차원`, `비율`. 다음 낱말은 같은 기본 단위를 가리킨다.

| 기본 단위 | 낱말 |
|---|---|
| `year` | `year`, `yr`, `y`, `annum`, `년`, `연` |
| `quarter` | `quarter`, `qtr`, `분기` |
| `month` | `month`, `mo`, `mon`, `개월`, `월`, `달` |
| `week` | `week`, `wk`, `주` |
| `day` | `day`, `일` |
| `hour` | `hour`, `hr`, `h`, `시간` |
| `minute` | `minute`, `min`, `분` |
| `second` | `second`, `sec`, `초` |
| `period` | `period`, `기` |
| `person` | `person`, `people`, `capita`, `명`, `인` |
| `USD` | `USD`, `usd`, `$`, `dollar`, `달러` |
| `KRW` | `KRW`, `krw`, `won`, `원` |

낱말은 소문자로 바꾸어 비교한다. ASCII 글자 네 개 이상으로 되어 있고 `s` 하나로 끝나는 낱말은 그
`s`를 뺀 낱말과 같은 단위다. `years`, `dollars`, `units`가 그렇고 `class`는 아니다. 그 밖의 낱말은
저마다 하나의 기본 단위다.

**UNIT-3**{ #UNIT-3 } [UNIT-1](#UNIT-1)대로 읽을 수 없는 단위 텍스트는 그 텍스트 전체를 이름으로 하는
하나의 기본 단위다. 지수가 유한한 숫자가 아닌 단위(`m^` 뒤에 숫자 309자리)와 괄호가 100겹보다 깊은
단위도 그렇다.

**UNIT-4**{ #UNIT-4 } 기본 단위와 그 거듭제곱이 같으면 어떻게 썼든 같은 단위다. `people/year`,
`person/yr`, `명/년`은 한 단위다.

## 단위 추론 { #unit-inference }

**UNIT-5**{ #UNIT-5 } moniac은 식이 쓰는 것의 단위로 모든 식의 단위를 추론한다. 숫자는 그 자리에 필요한
단위를 따른다. 이름의 단위는 그 요소에 선언한 단위다. `time`, `dt`를 비롯한 예약된 시간 이름의 단위는
모형의 시간 단위이고, `PI`는 무차원이며, `INF`는 숫자처럼 그 자리에 필요한 단위를 따른다. 그다음은
다음 표를 따른다.

| 식 | 단위 |
|---|---|
| `a + b`, `a - b`, `a % b`, `MIN`, `MAX`, `MODULO`, `QUANTUM`, 조건식의 두 갈래 | 피연산자의 단위. 피연산자의 단위가 서로 맞아야 한다 |
| 비교 | 무차원. 피연산자의 단위가 서로 맞아야 한다 |
| `and`, `or`, `not`, `AND`, `OR`, `NOT`, `SIGN`, `PULSE`, `PULSE_TRAIN` | 무차원 |
| `a * b`, `a / b`, `a // b` | 두 단위를 곱하거나 나눈 단위 |
| 숫자 `n`으로 거듭제곱한 `a ** n`, `POWER(a, n)` | 단위의 `n` 제곱 |
| 다른 `b`로 거듭제곱한 `a ** b`, `POWER(a, b)` | `a`가 무차원이면 무차원, 아니면 알 수 없음 |
| `SQRT(a)` | 단위의 1/2 제곱 |
| `ABS`, `INTEGER`, `ROUND`, `INITIAL` | 인수의 단위 |
| `EXP`, `LN`, `LOG`, `LOG10`, `SIN`, `COS`, `TAN`, `ARCSIN`, `ARCCOS`, `ARCTAN`, `TANH` | 무차원. 인수가 무차원이어야 한다 |
| `XIDZ(a, b, x)` | `a / b`의 단위. `x`와 맞아야 한다 |
| `ZIDZ(a, b)` | `a / b`의 단위 |
| `STEP(h, t0)` | `h`의 단위. `t0`는 시간이다 |
| `RAMP(slope, ...)` | `slope`의 단위에 시간 단위를 곱한 것 |
| `SMOOTH...`, `DELAY...` | 입력의 단위. 초기값과 맞아야 하고, 지연 시간은 시간이다 |
| `DELAY_FIXED(x, τ, init)` | `x`의 단위. `init`과 맞아야 하고, `τ`는 시간이다 |
| `DELAY_CONVEYOR(x, τ, init[, capacity])` | `x`의 단위. `init`과 맞아야 하고, `τ`는 시간이다. 수용량은 검사하지 않는다 |
| `QUEUE_FIFO(x, rate[, init])` | `x`의 단위. `rate`와 맞아야 한다. `init`은 검사하지 않는다 |
| `ACTIVE_INITIAL(active, initial)` | 인수의 단위. 서로 맞아야 한다 |
| `TREND(x, τ, g0)` | 시간 단위당 1. `τ`는 시간이다 |
| `FORECAST(x, τ, h)` | `x`의 단위. `τ`는 시간이다 |
| `NPV(stream, r, init, factor)` | `stream`의 단위에 시간 단위를 곱한 것. `init`과 맞아야 한다 |
| `RANDOM_UNIFORM`, `RANDOM_NORMAL`, `PINK_NOISE` | 경계나 평균의 단위. 서로 맞아야 한다 |
| 나머지 `RANDOM_` 함수 | 경계 `lo`와 `hi`의 단위. 서로 맞아야 한다. 다른 인수는 검사하지 않는다 |
| `SAMPLE_IF_TRUE(c, x, init)` | `x`의 단위. `init`과 맞아야 한다 |
| 표 함수 호출, `LOOKUP_FORWARD`, `LOOKUP_BACKWARD` | 표 함수에 선언한 단위 |
| `LOOKUP_INVERT`, `LOOKUP_AREA` | 알 수 없음 |
| `GET_DATA_AT_TIME(data, t)` | 자료 변수의 단위. `t`는 시간이다 |
| `VECTOR_SELECT(selection, x, missing, action)` | `x`의 단위. `missing`과 맞아야 한다 |
| `VECTOR_SORT_ORDER`, `VECTOR_RANK` | 무차원 |
| `ALLOCATE_BY_PRIORITY(request, priority, width, supply)` | `request`의 단위. `supply`와 맞아야 한다 |
| 파이썬 함수 호출 | 알 수 없음 |

단위가 없는 피연산자, 곧 단위를 선언하지 않은 요소가 있으면 결과의 단위는 알 수 없다. 알 수 없는
단위는 어떤 단위와도 맞는다.

## 단위 검사 { #the-unit-check }

**UNIT-6**{ #UNIT-6 } `m.check()`는 다음 문제를 해당 요소와 함께 알린다.

| 코드 | 수준 | 알리는 경우 |
|---|---|---|
| `unit_mismatch` | 경고 | 요소의 추론한 단위가 선언한 단위와 다르다. `INTEG` 저량이면 변화율의 단위가 '저량의 단위 나누기 시간 단위'가 아닐 때도 알린다 |
| `unit_add` | 경고 | 서로 맞아야 하는 단위가 맞지 않는다([UNIT-5](#UNIT-5)) |
| `unit_flow` | 경고 | 유량에 선언한 단위가 그 유량이 채우거나 비우는 저량의 '단위 나누기 시간 단위'가 아니다 |
| `unit_dimensionless` | 경고 | 무차원 인수가 필요한 함수에 단위가 있는 인수를 주었다 |
| `unit_expect` | 경고 | 시간이어야 하는 인수의 단위가 시간 단위가 아니다 |
| `unit_missing` | 정보 | 저량, 유량, 보조변수, 상수에 단위가 없다 |
| `flow_unconnected` | 정보 | 유량이 어떤 저량도 채우거나 비우지 않는다 |

시간 단위가 필요한 검사는 모형에 시간 단위가 있을 때만 한다. 문제가 없는 모형은 빈 목록을 돌려준다.

**UNIT-7**{ #UNIT-7 } 단위는 어떤 값도 바꾸지 않는다. 단위 문제가 있는 모형도 문제가 없는 모형과 똑같이
실행한다.

**UNIT-8**{ #UNIT-8 } 차원이 있는 변수는 모든 원소의 단위가 같고, 첨자는 단위를 바꾸지 않는다. `SUM`,
`VMIN`, `VMAX`의 단위는 인수의 단위이고 `ELMCOUNT`는 무차원이다. `PROD`의 단위는 인수가 무차원일
때만 알 수 있다. 부분별로 정의한 변수는 부분마다 변수의 단위와 맞는지 검사한다.
