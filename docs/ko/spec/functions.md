# 내장 함수

이 페이지는 영어 명세 [Built-in functions](https://voidmain443.github.io/moniac/spec/functions/)
페이지의 번역이다. 영어 원문과 번역이 다르면 영어 원문을 따른다.

이 페이지는 모든 내장 함수를 정한다. 식에서 `t`는 계산하고 있는 시각, `dt`는 타임스텝,
`start`는 실행의 시작 시각이다. 기억이 있는 함수는 모형에 더하는 숨은 저량으로 정의한다. 숨은
저량도 다른 저량처럼 모형의 적분 방법으로 적분한다.

## 호출 { #calls }

**FN-CALL-1**{ #FN-CALL-1 } 호출 `f(...)`는 모형에 `f`라는 표 함수가 있으면 그 표 함수를 호출한다. 없으면
대소문자와 관계없이 이름이 `f`인 내장 함수를, 그것도 없으면 이름이 `f`인
매크로를([LANG-MACRO-2](language.md#LANG-MACRO-2)), 그것도 없으면 모형에 `f`라는 이름으로 준 파이썬
함수를 호출한다. 그 밖의 것을 호출하면 오류다. 모르는 이름이면 비슷한 이름을 제안하고, 표 함수가 아닌
변수를 호출하면 그렇다고 알린다.

**FN-CALL-2**{ #FN-CALL-2 } 내장 함수는 아래 항목에 적은 개수의 인수를 받는다. `MIN`, `MAX`, `AND`,
`OR`은 적은 개수 이상이면 몇 개든 받고, 대괄호 안에 적은 인수는 생략할 수 있다. 개수가 다르면 함수
이름을 밝히는 오류다. 표 함수는 인수를 하나 받는다.

**FN-CALL-3**{ #FN-CALL-3 } 순수 함수, 표 함수, 표 함수를 읽는 함수([FN-LOOKUP-5](#FN-LOOKUP-5)부터
[FN-LOOKUP-7](#FN-LOOKUP-7)까지), 차원에 대한 함수는 모든 식, 초기값, 계산된 상수에 쓸 수 있다. 시간
함수와 `GET_DATA_AT_TIME`은 식과 초기값에 쓸 수 있다. 난수 함수, 상태 함수, `WITH_LOOKUP`은
보조변수와 유량의 식, 그리고 `INTEG`의 변화율에만 쓸 수 있다. `INTEG`는 저량 정의 전체로만 쓴다. 그
밖의 곳에 쓰면 오류다. 상태 함수는 [FN-STATE-1](#FN-STATE-1)에 적은 함수다.

**FN-CALL-4**{ #FN-CALL-4 } 지수 평활 함수와 지연 함수, `DELAY_FIXED`, `DELAY_CONVEYOR`,
`QUEUE_FIFO`, `TREND`, `FORECAST`, `NPV`에는 시간, 초기값, 차수, 비율, 수용량, 계수 자리에 비교를 쓸 수 없다. 그 자리에 비교가 있으면 오류이며, 오류는
인수를 순서대로 보여 준다. 인수에는 이름이 없으므로([LANG-EXPR-4](language.md#LANG-EXPR-4))
`SMOOTH(x, time=3)`은 `SMOOTH(x, time == 3)`이 되어 거부된다. 다른 자리에서는 비교도 인수로 쓸 수
있다. 조건, 입력, 산술식 안이 그렇다.

**FN-CALL-5**{ #FN-CALL-5 } `LOOKUP_FORWARD`, `LOOKUP_BACKWARD`, `LOOKUP_INVERT`, `LOOKUP_AREA`의 첫
인수는 표 함수의 이름이고, `GET_DATA_AT_TIME`의 첫 인수는 자료 변수의 이름이다. 그 자리에 다른 것이
있으면 함수 이름을 밝히고 그 인수를 보여 주는 오류다. 표 함수의 이름을 입력 없이 쓸 수 있는 곳은
여기뿐이다.

## 순수 함수 { #pure-functions }

**FN-MATH-1**{ #FN-MATH-1 } 다음 함수는 정의대로 IEEE 배정밀도 실수로 계산한다. 정의역 밖에서는
결과가 NaN이나 무한대다([SEM-VAL-1](semantics.md#SEM-VAL-1)). `ABS`, `SQRT`, `SIGN`, `INTEGER`,
`MIN`, `MAX`는 정확한 결과를 가장 가까운 배정밀도 실수로 반올림한 값을 낸다. 로그 함수, `EXP`,
`POWER`, 삼각함수는 그 값과 마지막 자리 단위(ulp) 몇 개 안쪽으로 차이 나는 값을 낸다. 이 값은 플랫폼의
수학 라이브러리가 계산하므로 마지막 자릿수가 플랫폼마다 다를 수 있다.

| 함수 | 결과 | 파이썬 API |
|---|---|---|
| `ABS(x)` | `\|x\|` | `abs(x)` |
| `EXP(x)` | `e^x` | `mn.exp` |
| `LN(x)` | 자연로그 | `mn.log(x)` |
| `LOG(x, b)` | `LN(x) / LN(b)` | `mn.log(x, b)` |
| `LOG10(x)` | 밑이 10인 로그 | `mn.log10` |
| `SQRT(x)` | 제곱근 | `mn.sqrt` |
| `SIN`, `COS`, `TAN`, `ARCSIN`, `ARCCOS`, `ARCTAN`, `TANH` | 라디안 단위의 삼각함수 | `mn.sin` 등 |
| `SIGN(x)` | −1, 0, 1 가운데 하나 | `mn.sign` |
| `INTEGER(x)` | 0 쪽으로 소수 부분을 버린 `x` | `mn.trunc` |
| `POWER(a, b)` | 배정밀도로 계산한 `a ** b` | `a ** b` |
| `MIN(a, b, ...)`, `MAX(a, b, ...)` | 가장 작은 인수, 가장 큰 인수 | `mn.minimum`, `mn.maximum` |

**FN-MATH-2**{ #FN-MATH-2 } `XIDZ(a, b, x)`는 `b`가 0인 곳에서는 `x`이고 나머지에서는 `a / b`다.
`ZIDZ(a, b)`는 `XIDZ(a, b, 0)`이다. 파이썬: `mn.xidz`, `mn.zidz`.

**FN-MATH-3**{ #FN-MATH-3 } `QUANTUM(x, q)`는 `q`가 0보다 크면 `q * INTEGER(x / q)`이고, 아니면 `x`다.
파이썬: `mn.quantum`.

**FN-MATH-4**{ #FN-MATH-4 } *잠정.* `MODULO(a, b)`는 `a % b`다([SEM-VAL-5](semantics.md#SEM-VAL-5)). 부호가
`b`와 같으므로 `MODULO(-9.1, 3)`은 2.9다. 파이썬: `a % b`.

**FN-MATH-5**{ #FN-MATH-5 } *잠정.* `ROUND(x)`는 가장 가까운 정수로 반올림하며, 두 정수의 한가운데인 값은
짝수 쪽으로 간다. 그래서 `ROUND(2.5)`는 2이고 `ROUND(3.5)`는 4다. 파이썬: `mn.round`.

**FN-MATH-6**{ #FN-MATH-6 } `MIN`과 `MAX`는 인수 가운데 하나라도 NaN이면 NaN이다. 인수의 개수나 순서와
관계없고, 단일 실행과 앙상블과 차원이 있는 모형에서 모두 같다. `VMIN`과 `VMAX`([FN-DIM-1](#FN-DIM-1))도
값 가운데 NaN이 있으면 NaN이다. 그래서 `MAX(0, x)`처럼 쓴 식은 `x`의 NaN을 0으로 바꾸지 않고 그대로
드러낸다.

0과 음의 0 가운데 `MIN`과 `VMIN`은 음의 0을, `MAX`와 `VMAX`는 0을 고른다. 이것도 인수의 순서나 실행의
형태와 관계없으며, IEEE 754-2019의 `minimum`, `maximum`과 같다. 부호는 나눗셈에서 드러난다. `x = 0`이면
`1 / MIN(x, -x)`는 음의 무한대다.

**FN-LOGIC-1**{ #FN-LOGIC-1 } `IF_THEN_ELSE(c, a, b)`는 [SEM-VAL-4](semantics.md#SEM-VAL-4)가 정한다.
`AND(a, ...)`는 인수가 모두 참일 때, `OR(a, ...)`는 하나라도 참일 때, `NOT(a)`는 `a`가 참이 아닐 때
참이다([SEM-VAL-3](semantics.md#SEM-VAL-3)). 파이썬: `mn.where`, `&`, `|`, `~`.

## 시간 함수 { #time-functions }

**FN-TIME-1**{ #FN-TIME-1 } `STEP(h, t0)`는 `t + dt/2 > t0`이면 `h`이고, 아니면 0이다. 그래서 두 타임스텝
사이에 있는 시작 시각은 더 가까운 타임스텝으로 간다. 파이썬: `mn.step`.

**FN-TIME-2**{ #FN-TIME-2 } `PULSE(t0, w)`는 `t + dt/2 > t0`이고 `t + dt/2 < t0 + max(w, dt)`이면 1이고,
아니면 0이다. 펄스는 적어도 한 타임스텝 동안 이어진다. 파이썬: `mn.pulse`.

**FN-TIME-3**{ #FN-TIME-3 } `every`가 0보다 큰 `PULSE_TRAIN(t0, w, every, end)`는 `end` 전에
([FN-TIME-4](#FN-TIME-4)) `t + dt/2 > t0`이고 `(t + dt/2 - t0) % every < max(w, dt)`이면 1이고,
아니면 0이다. `every`가 0 이하이면 `end`와 관계없이 `PULSE(t0, w)`다. 파이썬: `mn.pulse_train`.

**FN-TIME-4**{ #FN-TIME-4 } *잠정.* `every`가 0보다 큰 `PULSE_TRAIN`은 `t >= end`이면 0이다. `end` 전에
시작한 펄스도 `end`에서 멈춘다.

**FN-TIME-5**{ #FN-TIME-5 } `RAMP(slope, t0, t1)`는 `t > t0`이면 `slope * (min(t, t1) - t0)`이고, 아니면
0이다. `t1`이 없으면 계속 올라간다. `slope`나 `t1`이 NaN이면 `t0`를 지난 첫 시각부터 NaN이다. `t0`가
NaN이면 어떤 시각도 `t0`보다 뒤가 아니므로 0이다. 파이썬: `mn.ramp`.

**FN-TIME-6**{ #FN-TIME-6 } *잠정.* `rk2`와 `rk4`에서는 시간 함수를 각 단계의 시각에서 계산한다. 그래서
펄스가 저량에 주는 효과는 적분 방법에 따라 다르다. `dt = 0.25`에서 `100 * PULSE(3, 1)`이 저량으로
흘러들면 `euler`와 `rk2`에서는 100이, `rk4`에서는 83.3이 더해진다.

**FN-TIME-7**{ #FN-TIME-7 } *잠정.* 적응형 적분기에서는 시간 함수의 `dt/2`를 실행 길이의 1e-9배로 바꾼다.
이 값은 적어도 1e-9이며, 그래서 시간 함수는 정한 시각에 바뀐다. 풀이기는 자기가 고른 시각에서만 변화율을
계산하므로, 펄스와 실행 길이에 따라 펄스 전체를 건너뛸 수 있다. 0부터 10까지 `dt = 0.25`로
실행하면, 저량으로 흘러드는 `100 * PULSE(3, 0.25)`는 `rk45`에서 25 대신 아무것도 더하지 않는다.
`100 * PULSE(3, 1)`은 `rk45`에서는 100을 더하고 `lsoda`에서는 아무것도 더하지 않는다.

## 표 함수 { #lookups }

**FN-LOOKUP-1**{ #FN-LOOKUP-1 } 표 함수는 점을 `x` 순으로 정렬한다. `x`에서의 값은 이웃한 두 점 사이를 선형
보간한 값이다. 첫 점보다 작은 곳에서는 첫 `y`, 마지막 점보다 큰 곳에서는 마지막 `y`다. 점이 하나인
표 함수는 어디서나 그 점의 `y`다.

**FN-LOOKUP-2**{ #FN-LOOKUP-2 } `extrapolate`가 있는 표 함수는 양 끝 값을 유지하지 않고 첫 구간과 마지막
구간을 연장한다. `extrapolate`는 IR과 파이썬 API에서만 쓸 수 있다.

**FN-LOOKUP-3**{ #FN-LOOKUP-3 } `WITH_LOOKUP(x, table)`은 표의 점으로 만든 표 함수의 `x`에서의 값이다.
파이썬: `mn.interp(x, xs, ys)`.

**FN-LOOKUP-4**{ #FN-LOOKUP-4 } 실행할 때 표 함수에 다른 점을 줄 수 있다. 그러면 그 실행은 모형의 점 대신
준 점을 쓴다([SEM-RUN-2](semantics.md#SEM-RUN-2)).

**FN-LOOKUP-5**{ #FN-LOOKUP-5 } `LOOKUP_FORWARD(table, x)`는 표 함수 `table`의 점 가운데 `x`와 같거나 그
뒤에 있는 첫 점의 `y`다. `x`가 마지막 점보다 뒤이면 마지막 `y`다. `LOOKUP_BACKWARD(table, x)`는 `x`와
같거나 그 앞에 있는 마지막 점의 `y`이고, `x`가 첫 점보다 앞이면 첫 `y`다. 둘 다 보간하지 않는다. 두
점 사이에서 앞의 함수는 뒤쪽 점의 `y`를, 뒤의 함수는 앞쪽 점의 `y`를 내고, 점 위에서는 둘 다 그 점의
`y`를 낸다. `x`가 무한대이면 마지막 점보다 뒤, 음의 무한대이면 첫 점보다 앞이며, `x`가 NaN이면
결과도 NaN이다. 파이썬: `mn.lookup_forward(table, x)`, `mn.lookup_backward(table, x)`.

**FN-LOOKUP-6**{ #FN-LOOKUP-6 } `LOOKUP_INVERT(table, y)`는 표 함수의 점과 그 사이를 이은 직선이 `y`가
되는 가장 작은 `x`다. 평평한 구간이 `y`를 내면 그 구간이 시작하는 `x`다. `y`가 가장 높은 점보다 크면
가장 높은 점 가운데 첫 점의 `x`를, 가장 낮은 점보다 작으면 가장 낮은 점 가운데 첫 점의 `x`를 낸다.
무한대와 음의 무한대도 이런 값이다. `y`가 NaN이면 결과도 NaN이다. 이 함수는 점만 읽으므로
`extrapolate`([FN-LOOKUP-2](#FN-LOOKUP-2))는 결과를 바꾸지 않는다. 파이썬:
`mn.lookup_invert(table, y)`.

**FN-LOOKUP-7**{ #FN-LOOKUP-7 } `LOOKUP_AREA(table, a, b)`는 [FN-LOOKUP-1](#FN-LOOKUP-1)과
[FN-LOOKUP-2](#FN-LOOKUP-2)가 정한 표 함수를 `a`에서 `b`까지 적분한 값이다. 점 사이에서는 직선 아래의
넓이이고, 점 밖에서는 유지하거나 연장한 끝 아래의 넓이다. `a`와 `b`가 같으면 0이고, `b`가 `a`보다
작으면 `b`에서 `a`까지의 넓이에 음의 부호를 붙인 값이다. 한쪽 끝이 무한대일 때, 표 함수가 0이 아닌
높이로 끝나면 넓이는 무한대이고 0으로 끝나면 유한하다. 끝이 NaN이면 결과도 NaN이다. 파이썬:
`mn.lookup_area(table, a, b)`.

## 자료 { #data }

**FN-DATA-1**{ #FN-DATA-1 } `GET_DATA_AT_TIME(data, t)`는 자료 변수 `data`의 시각 `t`에서의 값이다. 자료
변수 자체는 타임스텝의 시각에서의 값이다. 이 값은 시계열에서 이웃한 두 시각 사이를 선형 보간한
값이며, 첫 시각보다 앞에서는 첫 값, 마지막 시각보다 뒤에서는 마지막 값이다. `t`가 무한대이거나 음의
무한대일 때도 그렇다. `t`가 NaN이면 결과도 NaN이다. 실행할 때 시간의 파이썬 함수로 준 자료
변수이면 그 함수의 `t`에서의 값이고, 숫자로 준 자료 변수이면 그 숫자다. 파이썬:
`mn.get_data_at_time(data, t)`.

## 기억이 있는 함수 { #functions-with-memory }

**FN-STATE-1**{ #FN-STATE-1 } `SMOOTH`, `SMOOTHI`, `SMOOTH3`, `SMOOTH3I`, `SMOOTHN`, `DELAY1`, `DELAY1I`,
`DELAY3`, `DELAY3I`, `DELAYN`, `TREND`, `FORECAST`, `INITIAL`, `NPV`, `PINK_NOISE`는 호출마다
숨은 저량을 더한다. 숨은 저량은 아래에 정의하며, 함수의 값은 그 저량으로 계산한다. `DELAY_FIXED`, `SAMPLE_IF_TRUE`, `DELAY_CONVEYOR`,
`QUEUE_FIFO`의 호출은 그 대신 저마다 값을 저장해 둔다. `ACTIVE_INITIAL`은 아무것도 저장하지 않으며, 쓸 수
있는 곳([FN-CALL-3](#FN-CALL-3))이 같아서 이 함수들과 함께 둔다. 두 호출이 상태를 나누어 쓰는 일은 없다. 이름이나 숫자가
아닌 인수는 매 타임스텝 계산하는 숨은 보조변수가 된다. 초기값을 주는 인수는 시작 시각에 쓴다.

**FN-STATE-2**{ #FN-STATE-2 } 이 함수들의 호출이 한 모형에 더하는 숨은 요소는 모두 합쳐 20,000개까지다.
수는 확장된 IR([IR-EXP-1](ir.md#IR-EXP-1))에서 세며, 호출이 더하는 숨은 저량과 숨은 보조변수가 모두 든다.
차수가 `n`인 `SMOOTHN`은 `n`개를 더하고, `DELAYN`은 단계마다 저량과 그 단계가 내보내는 양을 두어
`2n`개를 더한다. 인수의 숨은 보조변수는 따로 센다. 이 수를 넘기는 호출은 변수와 함수와 한도를 밝히는
오류이며, `SMOOTHN`과 `DELAYN`의 단계는 차수로 미리 세므로 호출이 요소를 더하기 전에 난다. 매크로의
호출이 복사하는 요소에는 한도가 따로 있다([SEM-MACRO-3](semantics.md#SEM-MACRO-3)).

**FN-SMOOTH-1**{ #FN-SMOOTH-1 } `SMOOTHN(x, τ, init, n)`은 저량 `S1 ... Sn`을 `n`개 더한다. 저량은 모두
`init`에서 시작하고, 변화율은 `(S(i-1) - Si) / (τ / n)`이며, `S0`는 `x`다. 값은 `Sn`이다.
`SMOOTH(x, τ)`는 `SMOOTHN(x, τ, x, 1)`, `SMOOTHI(x, τ, init)`은 `SMOOTHN(x, τ, init, 1)`,
`SMOOTH3(x, τ)`은 `SMOOTHN(x, τ, x, 3)`, `SMOOTH3I(x, τ, init)`은 `SMOOTHN(x, τ, init, 3)`이다.
파이썬: `mn.smooth(x, τ, initial=, order=)`.

**FN-SMOOTH-2**{ #FN-SMOOTH-2 } `SMOOTHN`과 `DELAYN`의 차수 `n`은 1 이상의 정수다. 숫자로 쓰거나, 값이
숫자인 상수의 이름으로 쓴다. 다른 것이면 오류다. 차원이 있는 상수는 모든 원소의 값이 같을 때 차수가 될
수 있다.

실행할 때 이 상수에 다른 값을 주면([SEM-RUN-2](semantics.md#SEM-RUN-2)) 그 값이 그 실행의 차수이고,
결과는 그 차수로 쓴 모형의 숫자와 같다. 이때 준 값도 [FN-STATE-2](#FN-STATE-2)의 한도를 포함해 같은
조건을 지켜야 하며, 어기면 상수와 함수를 밝히는 오류다. 차수는 숨은 저량의 수이므로 구조에 속한다.
그래서 시간에 따라 바뀔 수 없고, 시뮬레이션 도중에 바꿀 수도 없다.

**FN-DELAY-1**{ #FN-DELAY-1 } `DELAYN(x, τ, init, n)`은 저량 `L1 ... Ln`을 `n`개 더한다. 저량은 모두 시작
시각의 `τ`로 계산한 `init * τ / n`에서 시작한다. 단계 `i`는 `Oi = Li / (τ / n)`을 내보내고, 변화율은
`O(i-1) - Oi`이며, `O0`는 `x`다. 값은 `On`이다. 들어갔지만 아직 나오지 않은 양은 저량의 합이므로,
물질 지연은 아무것도 잃지 않는다.

`DELAY1(x, τ)`은 `DELAYN(x, τ, x, 1)`,
`DELAY1I(x, τ, init)`은 `DELAYN(x, τ, init, 1)`, `DELAY3(x, τ)`은 `DELAYN(x, τ, x, 3)`,
`DELAY3I(x, τ, init)`은 `DELAYN(x, τ, init, 3)`이다. 파이썬: `mn.delay(x, τ, initial=, order=)`.

**FN-DELAY-2**{ #FN-DELAY-2 } *잠정.* 지수 평활 함수와 지연 함수는 쓴 그대로 `τ / n`으로 나눈다. 지연
시간이 0이면 경고와 함께 무한대나 NaN이 나온다. 지연 시간이 음수이면 경고 없이 값이 입력에서
멀어진다.

**FN-FIXED-1**{ #FN-FIXED-1 } `DELAY_FIXED(x, τ, init)`는 타임스텝마다 한 번 입력 `x`를 저장한다. `rk2`와
`rk4`에서는 첫 단계의 입력을 저장한다. `t`에서의 값은 `t - τ`가 시작 시각보다 앞인 동안 `init`이고,
그 뒤에는 `t - τ`에서의 입력이다. `τ`는 매 타임스텝 읽는다. 파이썬: `mn.delay_fixed`.

**FN-FIXED-2**{ #FN-FIXED-2 } *잠정.* `t - τ`가 두 타임스텝 사이에 오면 값은 그 두 타임스텝에 저장한 입력을
선형 보간한 값이다. 실행 중에 바뀌는 `τ`는 매 타임스텝 그때의 값을 읽는다. 이 함수는 그 타임스텝의
입력을 읽지 않으며, 그래서 이 함수를 거치는 순환은 대수 루프가
아니다([SEM-LOOP-1](semantics.md#SEM-LOOP-1)). 따라서 가장 짧은 지연은 한 타임스텝이다. `τ`가 0보다
크고 한 타임스텝보다 짧을 때와, 음의 무한대를 포함해 0 이하일 때는 바로 앞 타임스텝의 입력이 값이다.
`dt = 0.25`이고 `x = TIME`이면 `DELAY_FIXED(x, 0.1, -1)`은 -1, 0, 0.25, 0.5, 0.75다.

`τ`가 무한대이면 값은 언제나 `init`이고, `τ`가 NaN이면 NaN이다. 첫 타임스텝에는 그보다 앞에 저장한 입력이
없으므로 `τ`가 무엇이든 값이 `init`이다.

**FN-CONVEYOR-1**{ #FN-CONVEYOR-1 } `DELAY_CONVEYOR(x, τ, init[, capacity])`는 물질이 정해진 시간 동안
타고 가는 컨베이어다. 함수의 값은 유출로, 단위 시간에 컨베이어에서 나오는 양이다. 컨베이어의
길이는 타임스텝 `n`개다([FN-CONVEYOR-2](#FN-CONVEYOR-2)). 타임스텝 `k`의 유출은 `k < n`이면 `init`이고,
아니면 타임스텝 `k - n`에 컨베이어가 단위 시간에 받아들인 양이다. 수용량이 없으면 컨베이어는 `x`를
받아들인다. 컨베이어는 타임스텝마다 한 번 받아들이며, `rk2`와 `rk4`에서는 첫 단계에서 받아들인다.
그래서 한 타임스텝의 모든 단계가 같은 유출을 보고, 이 함수를 거치는 순환은 대수 루프가
아니다([SEM-LOOP-1](semantics.md#SEM-LOOP-1)). `x`가 0보다 작거나 무한대이거나 NaN이면 그 값 그대로
컨베이어를 타고 간다. 파이썬: `mn.delay_conveyor(x, time, initial=0, capacity=None)`.

이 함수는 유출을 내며, 컨베이어 위에 있는 양을 내지 않는다. 컨베이어 위와 그 앞에 있는 양은
모형을 만드는 사람이 쓰는 저량이다. 유입은 `x`, 유출은 이 함수이고, `init * τ`에서 시작한다. 물질이
머무는 시간은 이 저량에서 나온다.

```
stock in_transit = start_rate * transit_time
flow arriving: -> in_transit = orders
flow leaving: in_transit -> = DELAY_CONVEYOR(orders, transit_time, start_rate)
aux time_in_transit = ZIDZ(in_transit, leaving)
```

**FN-CONVEYOR-2**{ #FN-CONVEYOR-2 } *잠정.* 컨베이어의 길이는 시작 시각에 한 번 읽는다. `τ / dt`를 가장
가까운 정수로 반올림하고(정확히 중간이면 짝수 쪽으로), 1보다 작으면 1로 한다. 그래서 타임스텝의
정수배가 아닌 `τ`는 반올림되고, 0 이하인 `τ`는 한 타임스텝이 되며, 실행 중에 바뀌는 `τ`는 시작 뒤에는
영향이 없다. 길이가 10,000,000 타임스텝을 넘거나 `τ`가 0보다 큰 무한대이거나 NaN이면
`DELAY_CONVEYOR`를 밝히는 오류이며, 오류는 컨베이어를 만들기 전에 난다. 앙상블에서, 그리고 차원이 있을 때, 실행과 원소마다
자기 길이의 컨베이어가 있다.

**FN-CONVEYOR-3**{ #FN-CONVEYOR-3 } `capacity`가 있으면 컨베이어 위에 있는 양은 그보다 커지지 않는다. 이
양의 단위는 `x`의 단위에 시간을 곱한 단위다. 컨베이어는 `init * n * dt`를 싣고 시작하고, 그 앞에서
기다리는 양은 없다. 타임스텝마다 그 타임스텝의 유출을 `out`이라 하면 빈자리는
`max((capacity - belt) / dt + out, 0)`이고, 컨베이어는 `taken = min(x + waiting / dt, room)`을
받아들이며, 그 뒤 `belt`는 `dt * (taken - out)`만큼, `waiting`은 `dt * (x - taken)`만큼 늘어난다.
들어가지 못한 양은 기다리다가 자리가 나는 대로 나중에 온 입력보다 먼저 들어간다. 수용량보다 많이
싣고 시작한 컨베이어는 유출이 나간 뒤 수용량까지 채우는 만큼만 받아들인다.

수용량이 0 이하이고 `init`과 입력이 0보다 작지 않으면 아무것도 받아들이지 않으므로, 처음 실은 양이 나간
뒤 유출은 0이다. `init`이 0보다 작으면 컨베이어 위의 양이 0보다 작은 값에서 시작하므로, 다른
컨베이어처럼 수용량까지 빈자리가 있다. 수용량이 무한대이면 수용량이 없는 것과 같다. 수용량이 NaN이면
타임스텝 `n`부터 유출이 NaN이다. 수용량은 매 타임스텝 읽는다.

**FN-CONVEYOR-4**{ #FN-CONVEYOR-4 } 수용량이 없고 `τ`가 타임스텝의 정수배이면 `DELAY_CONVEYOR(x, τ, init)`는
`DELAY_FIXED(x, τ, init)`와 같은 값을 낸다([FN-FIXED-1](#FN-FIXED-1)).

**FN-QUEUE-1**{ #FN-QUEUE-1 } `QUEUE_FIFO(x, rate[, init])`는 단위 시간에 `rate`까지만 내보내는
대기열이다. 값은 유출이다. 대기열은 `init`이 기다리는 상태로 시작하고, 생략하면 0이다. 타임스텝마다
유출은 `min(max(rate, 0), waiting / dt + x)`이고, 그 뒤 `waiting`은 `dt * (x - outflow)`만큼 늘어난다.
그래서 빈 대기열은 그 타임스텝에 도착한 양을 `rate`까지 그대로 내보내고, 이 함수를 거치는 순환은
대수 루프다. 대기열은 타임스텝마다 한 번 갱신한다. `rk2`와 `rk4`에서는 첫 단계에서 갱신하고, 나머지
단계는 타임스텝을 시작할 때 기다리던 양으로 유출을 계산한다. `rate`는 매 타임스텝 읽는다. `rate`가 0
이하이면 아무것도 내보내지 않고, 무한대이면 기다리는 양을 한 타임스텝에 모두 내보내며, NaN이면
결과가 NaN이다. `x`가 0보다 작으면 기다리는 양이 줄어든다. 파이썬:
`mn.queue_fifo(x, rate, initial=0)`.

이 함수는 유출을 내며, 기다리는 양을 내지 않는다. 기다리는 양은 모형을 만드는 사람이 쓰는
저량이다. 유입은 `x`, 유출은 이 함수이고, `init`에서 시작한다. 기다리는 시간은 이 저량에서 나온다.

```
stock waiting = 20
flow arriving: -> waiting = calls
flow served: waiting -> = QUEUE_FIFO(calls, capacity, 20)
aux waiting_time = ZIDZ(waiting, served)
```

**FN-CONSERVE-1**{ #FN-CONSERVE-1 } `DELAY_CONVEYOR`는 수용량이 있든 없든, 그리고 `QUEUE_FIFO`는 아무것도
잃거나 더하지 않는다. `x`가 채우고 함수가 비우는 저량이 컨베이어에서는 `init * n * dt`, 대기열에서는
`init`에서 시작한다고 하자. `euler`에서 이 저량은 매 타임스텝 컨베이어 위와 그 앞에 있는 양, 또는
대기열에서 기다리는 양과 같다. 단일 실행에서도 앙상블의 모든 실행에서도 그렇다.

**FN-AINIT-1**{ #FN-AINIT-1 } `ACTIVE_INITIAL(active, initial)`은 초기값을 계산하는 동안
([SEM-INIT-3](semantics.md#SEM-INIT-3))에는 `initial`이고, 첫 타임스텝을 포함한 모든 타임스텝에서는
`active`다. 시작 시각에 기록되는 값은 `active`다. 이 함수로 정의한 변수는 시작할 때 `initial`에만
의존하므로 초기값의 순환([SEM-INIT-5](semantics.md#SEM-INIT-5))이 끊어진다. 타임스텝 안에서는
`active`에 의존하므로, `active`를 거치면서 저량을 거치지 않는 순환은 그대로 대수 루프다. 두 인수는
쓴 그대로 계산하며, NaN과 무한대도 그대로 나온다. 파이썬: `mn.active_initial(active, initial)`.

**FN-TREND-1**{ #FN-TREND-1 } `TREND(x, τ, g0)`는 `x / (1 + g0 * τ)`에서 시작하고 변화율이 `(x - S) / τ`인
저량 `S`를 더한다. 값은 `ZIDZ(x - S, S * τ)`, 곧 단위 시간당 `x`의 증가율이다. 파이썬: `mn.trend`.

**FN-FORECAST-1**{ #FN-FORECAST-1 } `FORECAST(x, τ, h)`는 `x`에서 시작하고 변화율이 `(x - S) / τ`인 저량
`S`를 더한다. 값은 `x * (1 + ZIDZ(x - S, S * τ) * h)`, 곧 입력을 그 추세대로 `h`만큼 앞으로 연장한
값이다. 파이썬: `mn.forecast`.

**FN-INITIAL-1**{ #FN-INITIAL-1 } `INITIAL(x)`는 `x`에서 시작하고 변화율이 0인 저량을 더한다. 값은 시작
시각의 `x` 값이다. 파이썬: `mn.initial`.

**FN-NPV-1**{ #FN-NPV-1 } *잠정.* `NPV(stream, r, init, factor)`는 1에서 시작하고 변화율이 `-r * D`인 할인
계수 `D`와, `init`에서 시작하고 변화율이 `stream * D * factor`인 저량 `N`을 더한다. 값은 `N`이다.
`euler`에서 타임스텝 `k`의 할인 계수는 `(1 - r * dt)^k`다. 파이썬: `mn.npv`.

**FN-SAMPLE-1**{ #FN-SAMPLE-1 } `SAMPLE_IF_TRUE(c, x, init)`는 값을 붙잡아 둔다. 시작 시각에는 `c`가 참이면
`x`, 아니면 `init`이다. 그 뒤 매 타임스텝에는 `c`가 참이면 `x`가 되고, 아니면 값을 유지한다. 값은
어느 적분 방법에서나 타임스텝마다 한 번, 첫 단계에서 갱신한다. `rk2`와 `rk4`의 나머지 단계는 `c`가
참이면 `x`를, 아니면 그 단계가 출발한 타임스텝에서 붙잡아 둔 값을 본다. 파이썬:
`mn.sample_if_true`.

## 난수 { #random-numbers }

**FN-RAND-1**{ #FN-RAND-1 } `RANDOM_UNIFORM(lo, hi, seed)`는 `[lo, hi)`에서 균등하게 뽑는다.
`RANDOM_NORMAL(lo, hi, mean, sd, seed)`는 평균이 `mean`이고 표준편차가 `sd`인 정규분포에서 뽑는다.
`seed` 인수는 생략할 수 있고, 생략하면 0이다. 파이썬: `mn.random_uniform`, `mn.random_normal`.

**FN-RAND-2**{ #FN-RAND-2 } 모형 안의 난수 함수 호출은 저마다 타임스텝마다 수 하나를 뽑는다. 그
타임스텝 안에서 그 호출을 쓰는 곳은 모두 같은 수를 보며, `rk2`와 `rk4`의 모든 단계도 마찬가지다.
호출마다 자기 난수 흐름에서 뽑는다. `seed` 인수가 다르면 다른 흐름이 된다.

**FN-RAND-3**{ #FN-RAND-3 } 실행의 `rng`가 난수를 정한다. 정수를 주면 실행을 되풀이할 때마다 같은 수가
나온다. NumPy `Generator`를 주면 거기서 뽑은 정수 하나를 실행에 쓴다. `None`을 주면 실행마다 새
수가 나온다. 실제로 쓴 정수는 결과의 `df.attrs["rng"]`에 들어 있다. 기본값은 `rng=0`이다.

난수 흐름은 NumPy에서 온다. 모형의 `i`번째 호출은 `numpy.random.default_rng([|rng|, i, |seed|])`에서
뽑는다. `i`는 확장된 IR의 순서로 1부터 센다([IR-EXP-1](ir.md#IR-EXP-1)). 모형, `rng`, moniac 버전,
NumPy 버전이 같으면 같은 수가 나온다.

**FN-RAND-4**{ #FN-RAND-4 } 실행 `n`개로 된 앙상블에서, 그리고 `replicates=n`에서, 호출은 저마다
타임스텝마다 자기 흐름에서 실행당 하나씩 수 `n`개를 뽑는다. 그래서 실행마다 다른 수를 뽑고,
앙상블의 실행은 같은 값으로 한 단일 실행을 되풀이하지 않는다.

**FN-RAND-5**{ #FN-RAND-5 } *잠정.* `RANDOM_NORMAL`과 [FN-RAND-6](#FN-RAND-6)의 함수는 `[lo, hi]` 밖으로
뽑힌 값을 가까운 경계로 자른다. 그래서 경계값 자체에 확률이 생긴다. 값은 `min(max(draw, lo), hi)`다.
`lo`가 `hi`보다 크면 `hi`이고, 경계가 NaN이면 NaN이다.

**FN-RAND-6**{ #FN-RAND-6 } 다음 함수는 `shift + stretch * X`를 뽑고 결과를 `[lo, hi]` 안에 둔다
([FN-RAND-5](#FN-RAND-5)). `X`는 표에 적은 분포에서 나온다. `-INF`와 `INF`는 아무것도 자르지 않는
경계다. 인수의 순서는 Vensim을 따르고, 생략할 수 있는 `seed`는 [FN-RAND-1](#FN-RAND-1)처럼 마지막에
온다. 유한한 수가 아닌 `seed`는 0으로 친다. 이 함수에도 [FN-RAND-2](#FN-RAND-2)부터
[FN-RAND-4](#FN-RAND-4)까지가 적용된다. `stretch`가 0이면 `shift`가 나오고, 0보다 작으면 분포가
뒤집힌다.

| 함수 | `X` | 매개변수의 범위 | 파이썬 API |
|---|---|---|---|
| `RANDOM_EXPONENTIAL(lo, hi, shift, stretch[, seed])` | 평균이 1인 지수분포 | | `mn.random_exponential(mean)` |
| `RANDOM_POISSON(lo, hi, mean, shift, stretch[, seed])` | 평균이 `mean`인 푸아송 분포 | `0 <= mean <= 1e18` | `mn.random_poisson(mean)` |
| `RANDOM_GAMMA(lo, hi, order, shift, stretch[, seed])` | 모양이 `order`이고 척도가 1인 감마분포 | `order > 0`이고 유한 | `mn.random_gamma(shape, scale)` |
| `RANDOM_BETA(lo, hi, alpha, beta, shift, stretch[, seed])` | 모양이 `alpha`와 `beta`인 베타분포 | 둘 다 `> 0`이고 유한 | `mn.random_beta(a, b)` |
| `RANDOM_BINOMIAL(lo, hi, p, n, shift, stretch[, seed])` | 확률이 `p`인 시행 `n`번 가운데 성공한 횟수. `n`은 가장 가까운 정수로 반올림한다 | `0 <= p <= 1`이고 `0 <= n <= 1e18` | `mn.random_binomial(n, p)` |
| `RANDOM_WEIBULL(lo, hi, shape, shift, stretch[, seed])` | 모양이 `shape`이고 척도가 1인 베이불 분포 | `shape > 0`이고 유한 | `mn.random_weibull(shape, scale)` |
| `RANDOM_TRIANGULAR(lo, hi, start, peak, end[, seed])` | `[start, end]` 위에서 최빈값이 `peak`인 삼각분포. `shift`와 `stretch`가 없다 | `start <= peak <= end`이고 `start`와 `end`가 유한 | `mn.random_triangular(left, mode, right)` |

푸아송 분포의 평균 0, 이항분포의 `n` 0, `start`와 `end`가 같은 삼각형은 범위 안이며 각각 0, 0,
`start`를 낸다. 파이썬 함수는 경계를 `low=`와 `high=`로, 시드를 `seed=`로 받는다.

**FN-RAND-7**{ #FN-RAND-7 } [FN-RAND-6](#FN-RAND-6)의 함수에서 매개변수가 표의 범위 밖이면, NaN인 경우를
포함해, 그 타임스텝의 값은 NaN이다. 그런 매개변수가 있는 실행과, 차원이 있는 변수라면 그런 원소만
NaN이 되고 다른 실행과 원소는 그대로다. 오류가 나는 일은 없다. `shift`, `stretch`, 경계가 NaN일 때도
같은 방식으로 NaN이 나온다.

**FN-RAND-8**{ #FN-RAND-8 } `RANDOM_UNIFORM`은 `lo`가 `hi`보다 크거나, 경계나 경계 사이의 거리
`hi - lo`가 NaN이거나 무한대이면 NaN이다. `RANDOM_NORMAL`은 `sd`가 0보다 작거나 NaN이면 NaN이다.
[FN-RAND-7](#FN-RAND-7)처럼 그 타임스텝에 그런 인수가 있는 실행과 원소만 NaN이 되고, 나머지는 그런 인수가
없을 때와 같은 수를 뽑는다. 오류가 나는 일은 없다. `RANDOM_UNIFORM(a, a)`는 `a`이고, `sd`가 0이면
`mean`을 경계 안에 둔 값이다.

**FN-NOISE-1**{ #FN-NOISE-1 } `PINK_NOISE(mean, sd, τ, seed)`는 `mean`에서 시작하고 변화율이 `(W - P) / τ`인
저량 `P`를 더한다. `W`는 타임스텝마다 한 번 `mean + sd * sqrt((2 - a) / a) * Z`로 뽑는다. 여기서
`a = dt / τ`이고 `Z`는 표준정규분포를 따른다([FN-RAND-2](#FN-RAND-2)). 값은 `P`다. `euler`에서 `P`는
`dt`와 관계없이 평균 `mean`을 유지하고 표준편차 `sd`에 다가간다. 파이썬: `mn.pink_noise`.

## 차원에 대한 함수 { #functions-over-dimensions }

**FN-DIM-1**{ #FN-DIM-1 } `SUM(x)`, `PROD(x)`, `VMIN(x)`, `VMAX(x)`는 `x`에서 `!`를 붙인 차원
([LANG-DIM-6](language.md#LANG-DIM-6))에 걸쳐 `x`의 합, 곱, 최솟값, 최댓값을 구하고 `x`의 나머지
차원은 남긴다. `SUM(population[region!, age])`의 차원은 `age`다. `!`는 그것을 가장 안쪽에서 감싸는
이 함수에 속하고, 그 함수의 인수 전체에 적용된다. 인수 안의 변수에 `!`를 붙인 차원이 있으면 그
변수에 `!`를 쓰지 않았어도 그 차원에 걸쳐 합한다. `!`가 없는 호출은 오류다. 파이썬:
`x.sum("region")`, `x.prod()`, `x.min()`, `x.max()`. `x.mean()`은 합을 원소 수로 나눈 값이다.

**FN-DIM-2**{ #FN-DIM-2 } `ELMCOUNT(d)`는 차원 `d`의 원소 수다. 인수는 차원의 이름이어야 하며, 다른
것을 넣으면 오류다.

**FN-DIM-3**{ #FN-DIM-3 } 기억이 있는 함수([FN-STATE-1](#FN-STATE-1))를 차원이 있는 값으로 호출하면
원소마다 상태를 따로 둔다. 숨은 저량, 저장한 값, 숨은 보조변수의 차원은 호출의 차원과 같고, 원소마다
그 원소만으로 함수를 호출했을 때와 같은 숫자가 나온다. 이런 함수의 인수 안에 쓴 `!`는 호출을 감싼
`SUM`에 닿지 않는다. 보조변수에서 먼저 합하거나 함수의 결과를 합한다.

**FN-DIM-4**{ #FN-DIM-4 } 차원이 있는 식에 쓴 난수 함수는 타임스텝마다 그 식이 정의하는 변수의
원소마다 독립인 수를 뽑는다. 모두 그 호출의 난수열에서 나온다([FN-RAND-2](#FN-RAND-2)). 변수의 한
부분을 정의하는 식([LANG-DIM-5](language.md#LANG-DIM-5))에서는 그 부분의 원소마다 하나씩 뽑는다. 그래서 이
숫자는 원소를 하나하나 변수로 풀어 쓴 모형의 숫자와 다르다. 풀어 쓴 모형에서는 호출마다 난수열이
따로 있기 때문이다.

**FN-DIM-5**{ #FN-DIM-5 } `VECTOR_SELECT(selection, x, missing, action[, error])`는 `selection`이 0이 아닌
원소에서 `x`의 값을 모아 하나로 만든다. `SUM`처럼([FN-DIM-1](#FN-DIM-1)) `!`를 붙인 차원에 걸쳐 모으고
나머지 차원은 남긴다. `action`은 호출에 숫자로 쓴다. 0은 고른 값의 합, 1은 곱, 2는 최솟값, 3은
최댓값, 4는 평균이다. 다른 값이거나 숫자로 쓰지 않았으면 오류다. 고른 것이 없는 곳의 값은
`missing`이며, `missing`에는 남는 차원만 있을 수 있다. NaN은 0이 아니므로 `selection`이 NaN인 원소는
고른 것이고, 고른 값에 NaN이 있으면 결과가 NaN이다. 다섯째 인수는 고른 값이 여럿이거나 없을 때
어떻게 할지 정하는 Vensim의 인수다. 받기는 하지만 쓰지 않는다. `!`가 없는 호출은 오류다. 파이썬:
`mn.vector_select(selection, x, dim, missing=0, action="sum")`.

**FN-DIM-6**{ #FN-DIM-6 } `VECTOR_SORT_ORDER(x, direction)`와 `VECTOR_RANK(x, direction)`는 차원 하나를
따라 계산하고 그 차원을 남긴다. 그 차원은 `x`에서 `!`를 붙인 차원이고, `!`가 없으면 `x`의 하나뿐인
차원이다. `!`가 둘 이상이거나, 차원이 여럿인 `x`에 `!`가 없으면 오류다. 값은 `direction`이 0보다 크면
오름차순으로, 아니면 내림차순으로 정렬한다. 같은 값은 원소의 순서를 유지하고, NaN은 어느 방향에서나
마지막에 온다. `VECTOR_SORT_ORDER`의 원소 `i`는 정렬한 순서에서 `i`번째에 오는 원소의 위치이며, 위치는
0부터 센다. `VECTOR_RANK`의 원소 `i`는 원소 `i`의 순위이며, 순위는 1부터 센다. `direction`이 NaN이면
결과가 NaN이다. 이 함수의 `!`는 이 함수만의 것이어서 호출을 감싼 `SUM`에 닿지 않는다. 파이썬:
`mn.vector_sort_order(x, dim, ascending=True)`, `mn.vector_rank(x, dim, ascending=True)`.

**FN-ALLOC-1**{ #FN-ALLOC-1 } `ALLOCATE_BY_PRIORITY(request, priority, width, supply)`는 `supply`를 차원
하나에 놓인 요청자들에게 나눈다. 그 차원은 [FN-DIM-6](#FN-DIM-6)처럼 `request`에서 찾는다. 수준 `v`에서
요청자 `i`는 `request[i] * clip((priority[i] + width / 2 - v) / width, 0, 1)`을 요구한다.
`priority[i] - width / 2` 아래에서는 요청 전부를, `priority[i] + width / 2` 위에서는 0을 요구한다.
결과는 이 양의 합이 공급과 같아지는 수준에서 요청자마다 요구하는 양이다. 공급은 먼저 0과 요청의 합
사이로 맞춘다. 우선순위가 `width` 이상 차이 나는 요청자는 차례로 받고, 그보다 가까운 요청자는
나누어 받는다. 인수가 다섯인 Vensim의 형식
`ALLOCATE_BY_PRIORITY(request, priority, size, width, supply)`도 받으며, `size`는 쓰지 않는다. 파이썬:
`mn.allocate_by_priority(request, priority, width, supply, dim)`.

**FN-ALLOC-2**{ #FN-ALLOC-2 } `width`가 0이면 요청자는 우선순위 순서대로만 받고, 우선순위가 같은
요청자는 요청에 비례해 나누어 받는다. 다음 경우에는 그 묶음의 모든 요청자가 NaN을 받는다.
`width`가 0보다 작거나 무한대이거나 NaN인 경우, `supply`가 NaN인 경우, 요청이 0보다 작은 경우, 요청이나
우선순위가 유한한 수가 아닌 경우다. 공급이 0보다 작으면 모두 0을 받고, 공급이 요청의 합보다 크면(무한대 포함) 모두 요청한 만큼
받는다. `width`와 `supply`는 모든 요청자에게 같다. 요청자의 차원이 있으면 오류다.
