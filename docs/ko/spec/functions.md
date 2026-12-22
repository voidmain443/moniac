# 내장 함수

이 페이지는 영어 명세 [Built-in functions](https://voidmain443.github.io/moniac/spec/functions/)
페이지의 번역이다. 영어 원문과 번역이 다르면 영어 원문을 따른다.

이 페이지는 버전 0.2의 모든 내장 함수를 정한다. 식에서 `t`는 계산하고 있는 시각, `dt`는 타임스텝,
`start`는 실행의 시작 시각이다. 기억이 있는 함수는 모형에 더하는 숨은 저량으로 정의한다. 숨은
저량도 다른 저량처럼 모형의 적분 방법으로 적분한다.

## 호출 { #calls }

**FN-CALL-1**{ #FN-CALL-1 } 호출 `f(...)`는 모형에 `f`라는 표 함수가 있으면 그 표 함수를 호출한다. 없으면
대소문자와 관계없이 이름이 `f`인 내장 함수를, 그것도 없으면 이름이 `f`인
매크로를([LANG-MACRO-2](language.md#LANG-MACRO-2)), 그것도 없으면 모형에 `f`라는 이름으로 준 파이썬
함수를 호출한다. 그 밖의 것을 호출하면 오류다. 모르는 이름이면 비슷한 이름을 제안하고, 표 함수가 아닌
변수를 호출하면 그렇다고 알린다.

**FN-CALL-2**{ #FN-CALL-2 } 내장 함수는 아래 항목에 적은 개수의 인수를 받는다. `MIN`, `MAX`, `AND`,
`OR`은 적은 개수 이상이면 몇 개든 받는다. 개수가 다르면 함수 이름을 밝히는 오류다. 표 함수는 인수를
하나 받는다.

**FN-CALL-3**{ #FN-CALL-3 } 순수 함수와 표 함수는 모든 식, 초기값, 계산된 상수에 쓸 수 있다. 시간 함수는
식과 초기값에 쓸 수 있다. 난수 함수, 상태 함수, `WITH_LOOKUP`은 보조변수와 유량의 식, 그리고
`INTEG`의 변화율에만 쓸 수 있다. `INTEG`는 저량 정의 전체로만 쓴다. 그 밖의 곳에 쓰면 오류다.

**FN-CALL-4**{ #FN-CALL-4 } 지수 평활 함수와 지연 함수, `DELAY_FIXED`, `TREND`, `FORECAST`, `NPV`에는
시간, 초기값, 차수, 비율, 계수 자리에 비교를 쓸 수 없다. 그 자리에 비교가 있으면 오류이며, 오류는
인수를 순서대로 보여 준다. 인수에는 이름이 없으므로([LANG-EXPR-4](language.md#LANG-EXPR-4))
`SMOOTH(x, time=3)`은 `SMOOTH(x, time == 3)`이 되어 거부된다. 다른 자리에서는 비교도 인수로 쓸 수
있다. 조건, 입력, 산술식 안이 그렇다.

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
0이다. `t1`이 없으면 계속 올라간다. 파이썬: `mn.ramp`.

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

## 기억이 있는 함수 { #functions-with-memory }

**FN-STATE-1**{ #FN-STATE-1 } `SMOOTH`, `SMOOTHI`, `SMOOTH3`, `SMOOTH3I`, `SMOOTHN`, `DELAY1`, `DELAY1I`,
`DELAY3`, `DELAY3I`, `DELAYN`, `TREND`, `FORECAST`, `INITIAL`, `NPV`, `PINK_NOISE`는 호출마다
숨은 저량을 더한다. 숨은 저량은 아래에 정의하며, 함수의 값은 그 저량으로 계산한다. `DELAY_FIXED`와 `SAMPLE_IF_TRUE`의
호출은 그 대신 저마다 값을 저장해 둔다. 두 호출이 상태를 나누어 쓰는 일은 없다. 이름이나 숫자가
아닌 인수는 매 타임스텝 계산하는 숨은 보조변수가 된다. 초기값을 주는 인수는 시작 시각에 쓴다.

**FN-SMOOTH-1**{ #FN-SMOOTH-1 } `SMOOTHN(x, τ, init, n)`은 저량 `S1 ... Sn`을 `n`개 더한다. 저량은 모두
`init`에서 시작하고, 변화율은 `(S(i-1) - Si) / (τ / n)`이며, `S0`는 `x`다. 값은 `Sn`이다.
`SMOOTH(x, τ)`는 `SMOOTHN(x, τ, x, 1)`, `SMOOTHI(x, τ, init)`은 `SMOOTHN(x, τ, init, 1)`,
`SMOOTH3(x, τ)`은 `SMOOTHN(x, τ, x, 3)`, `SMOOTH3I(x, τ, init)`은 `SMOOTHN(x, τ, init, 3)`이다.
파이썬: `mn.smooth(x, τ, initial=, order=)`.

**FN-SMOOTH-2**{ #FN-SMOOTH-2 } `SMOOTHN`과 `DELAYN`의 차수 `n`은 1 이상의 정수다. 숫자로 쓰거나, 값이
숫자인 상수의 이름으로 쓴다. 다른 것이면 오류다.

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
선형 보간한 값이다. 실행 중에 바뀌는 `τ`는 매 타임스텝 그때의 값을 읽는다. `τ`가 0 이하이면 바로
앞 타임스텝의 입력이 값이다.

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

**FN-RAND-5**{ #FN-RAND-5 } *잠정.* `RANDOM_NORMAL`은 `[lo, hi]` 밖으로 뽑힌 값을 가까운 경계로 자른다.
그래서 경계값 자체에 확률이 생긴다.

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
원소마다 상태를 따로 둔다. 숨은 저량, 저장한 값, 숨은 보조변수는 호출의 차원을 가지며, 원소마다
그 원소만으로 함수를 호출했을 때와 같은 숫자가 나온다. 이런 함수의 인수 안에 쓴 `!`는 호출을 감싼
`SUM`에 닿지 않는다. 보조변수에서 먼저 합하거나 함수의 결과를 합한다.

**FN-DIM-4**{ #FN-DIM-4 } 차원이 있는 식에 쓴 난수 함수는 타임스텝마다 그 식이 정의하는 변수의
원소마다 독립인 수를 뽑는다. 모두 그 호출의 난수열에서 나온다([FN-RAND-2](#FN-RAND-2)). 그래서 이
숫자는 원소를 하나하나 변수로 풀어 쓴 모형의 숫자와 다르다. 풀어 쓴 모형에서는 호출마다 난수열이
따로 있기 때문이다.
