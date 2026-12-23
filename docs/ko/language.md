# SD-Markdown 레퍼런스

SD-Markdown은 moniac 모형 파일의 텍스트 형식이다. 파이썬 코드에서는 같은 모형을 변수와 연산자로
만들며, 방법은 [파이썬 가이드](python.md)에 있다. `m.save()`는 어떤 모형이든 SD-Markdown으로
저장하고, `mn.load()`는 그 파일을 다시 읽는다. 텍스트 형식은 파이썬 없이 모형을 읽어야 하는 곳에
알맞다. 풀 리퀘스트 검토, GitHub 페이지, 논문 부록, 언어 모형의 답변이 그런 곳이다.

SD-Markdown 모형은 모형 코드만 쓴 텍스트이거나, 모형 코드를 `sd` 코드 블록에 담은 마크다운 문서다.
`mn.parse(text)`와 `mn.load(path)`는 두 형식을 모두 읽는다. 이 문서에 나오는 시스템 다이내믹스
용어의 정의는 [용어집](glossary.md)에 영어와 한국어로 정리해 두었다. 이 페이지는 예를 들어 언어를
설명하고, [명세](spec/language.md)는 문법과 함께 규칙 하나하나로 언어를 정한다.

## 문서

````text
---                          ← 선택: YAML 머리말
title: {en: ..., ko: ...}
time: {start: 0, stop: 100, dt: 0.25, unit: 년}
---

독자를 위한 본문. 파서는 이 부분을 무시한다.

```sd                         ← 모형 코드. 한 문서에 sd 블록이 여러 개 있어도 된다
저량 인구 = 1000 [명]
...
```

```cld                        ← 선택: 인과지도(아래 참고)
출생 -> 인구 (+)
```
````

코드 블록이 하나도 없으면 텍스트 전체를 모형 코드로 읽는다.

## 정의

한 줄에 정의 하나를 쓴다. 괄호가 아직 닫히지 않았거나 줄이 쉼표나 역슬래시로 끝나면, 정의가 다음
줄로 이어진다.

| 형식 | 뜻 |
|---|---|
| `저량 이름 = 초기값 [단위]` | 저량. 순유량은 이 저량에 연결된 유량으로 정해진다. |
| `이름 = INTEG(순유량, 초기값) [단위]` | Vensim 방식의 저량. 유량을 따로 정의하지 않는다. |
| `유량 이름: 출발 -> 도착 = 식 [단위/시간]` | `출발`에서 `도착`으로 가는 유량. 한쪽을 비우면 모형 밖(구름)과 이어진다. `->` 대신 `→`를 써도 된다. |
| `상수 이름 = 값 [단위]` | 매개변수. 다른 상수로 이루어진 식도 쓸 수 있고, 그 상수가 바뀌면 다시 계산한다. |
| `보조 이름 = 식 [단위]` | 보조변수. 키워드를 생략한 `이름 = 식`도 보조변수가 된다. 다만 식이 숫자 하나면 상수가 된다. |
| `표 이름 = (x1, y1), (x2, y2), ... [단위]` | 선형 보간하는 표 함수. 범위 밖에서는 양 끝 값을 유지한다. `이름(x)`로 부른다. |
| `자료 이름 [단위]` | 외생 시계열. 실행할 때 `run(data={...})`로 넘긴다. |

영어 키워드 `stock`, `flow`, `aux`, `const`, `lookup`, `data`도 차례로 `저량`, `유량`, `보조`,
`상수`, `표`, `자료`와 뜻이 같다. `보조` 대신 `보조변수`라고 써도 되고, `constant`와 `table`은
`const`, `lookup`과 같다. 한 모형 안에서 두 언어의 키워드를 섞어 쓸 수 있다.

이름은 유니코드 식별자여서 문자, 숫자, 밑줄로 쓰고 숫자로 시작할 수 없다. 예를 들어 `3차_지연`은
오류가 나므로 `지연_3차`처럼 쓴다. `time`, `dt`, `TIME_STEP`, `INITIAL_TIME`, `FINAL_TIME`,
`SAVEPER`, `PI`, `INF`는 예약어라서 이름으로 쓸 수 없다.

숫자는 십진수로 쓰며, 소수부와 지수를 붙이거나 자릿수 사이에 밑줄을 넣을 수 있다(`0.03`, `2e6`,
`1_000`). `INF`는 무한대다. `const cap = INF`로 `MIN(cap, demand)` 같은 상한을 없앨 수 있고,
`m.const("cap", math.inf)`도 이렇게 저장된다. `1e309`처럼 부동소수점으로 나타낼 수 없을 만큼 큰 수도
무한대다. NaN은 적을 방법이 없으므로 상수의 값이 될 수 없다.

`#` 뒤는 주석이며, 정의와 같은 줄에 쓴 주석은 그 변수의 설명이 된다.

## 단위

단위는 정의 뒤의 대괄호 안에 `명/년`, `원/(명*년)`, `개/주^2`, `1/년`처럼 쓴다. 단위 이름을 곱하고
나눈 꼴이며, 정수 거듭제곱을 붙일 수 있다.

`1`, `dmnl`, `dimensionless`, `%`, `fraction`, `ratio`는 무차원이고, 한국어로는 `무차원`과 `비율`을
쓴다. 목록에 없는 단어는 Vensim처럼 그 자체로 기본 단위가 된다. 흔한 복수형과 한국어 표기는 같은
단위로 합친다. 예를 들어 `years`, `yr`, `년`은 모두 `year`다.

`m.check()`는 모든 식을 따라 단위를 추론하고 다음 문제를 보고한다.

- 단위가 '저량 단위/시간 단위'와 다른 유량
- 단위가 서로 다른 항의 합
- `EXP`, `LN` 같은 함수에 들어간 무차원이 아닌 인수

## 식

| 문법 | 뜻 |
|---|---|
| `+ - * / ^ **` | 산술 연산. `^`는 거듭제곱이다. `×`, `÷`, `−`, `·`는 각각 `*`, `/`, `-`, `*`로 읽는다. |
| `< <= > >= == != <> =` | 비교. 식 안의 `=` 하나는 Vensim처럼 비교로 읽는다. `≤ ≥ ≠`도 쓸 수 있다. |
| `and or not`, `:AND: :OR: :NOT:` | 논리 연산. |
| `IF_THEN_ELSE(cond, a, b)` | 조건식. 앙상블에서는 원소별로 계산한다. |
| `time`, `dt` | 현재 시각과 타임스텝. |

Vensim 모형에서 공백이 든 이름은 밑줄로 잇는다. 예를 들어 `평균 수명`은 `평균_수명`으로 쓴다.
함수 이름은 대소문자를 가리지 않으며, 공백을 넣은 `IF THEN ELSE`도 받아들인다.

## 차원 { #dimensions }

`dim` 줄은 차원과 그 원소에 이름을 붙인다. 이름 뒤 대괄호에 차원을 적은 변수는 원소마다 값을 하나씩
가지며, 식은 한 번만 쓴다.

```sd
dim region: seoul, busan
dim age: "0-14", "15-64", "65+"

stock population[region, age] = 1.0, 6.5, 1.8; 0.3, 2.2, 0.8   [million people]
flow deaths[region, age]: population -> = population * mortality   [million people/year]
const mortality[age] = 0.0003, 0.002, 0.04   [1/year]
aux by_region[region] = SUM(population[age!])   [million people]
aux total = SUM(population[region!, age!])   [million people]
aux old_share[region] = population["65+"] / by_region
```

- 원소는 이름이다. 이름으로 쓸 수 없는 글자가 있으면 따옴표로 묶는다(`"0-14"`). 따옴표 안에는 낱말을
  공백 하나로 구분해 쓰고, 쉼표, 대괄호, 따옴표, 역슬래시는 쓸 수 없다. 전체 규칙은
  [LANG-DIM-1](spec/language.md#LANG-DIM-1)에 있다. `dim` 대신 `차원`이라고 써도 된다.
- 첨자의 대괄호는 이름에 붙여 쓴다. 차원이 있는 모형에서 이름 뒤에 단위를 쓰려면 앞에 공백을 둔다:
  `stock x[region] [people] = 1`.
- 숫자를 나열하면 상수의 값이나 저량의 초기값을 원소마다 하나씩 준다. 순서는 차원의 순서를 따르고,
  행의 끝에 `;`를 쓸 수 있다.
- 값은 차원의 이름으로 맞춘다. `population * mortality`는 모든 지역에 연령대별 사망률을 곱한다.
- `population[seoul]`은 원소 하나를 고르며, 첨자의 순서는 상관없다. `SUM`, `PROD`, `VMIN`, `VMAX`는
  `!`를 붙인 차원에 걸쳐 계산하고, `ELMCOUNT(region)`은 원소 수다.
- 변수에는 식에 있는 차원이 모두 있어야 한다. 그래서 `aux total = population`은 오류이고, 메시지에
  `total`과 줄 번호가 나온다.

차원 자리에 원소를 적으면 변수를 원소별로 따로 정의한다.

```sd
dim region: seoul, busan
stock population[region] = 9, 3
aux weight[seoul] = 1
aux weight[busan] = population[busan] / 10
```

결과에는 `population[seoul,65+]`처럼 원소마다 열이 하나씩 있다. 결과를 읽는 방법은
[파이썬 안내서](python.md#dimensions)에, 규칙은 [명세](spec/language.md#dimensions)에 있다. 표 함수와
자료 변수에는 차원이 없고, 차원의 부분 범위나 차원 사이의 대응도 없다.

## 모듈과 매크로 { #modules-and-macros }

`module` 블록은 모형의 한 부분에 이름을 붙인다. 블록 안의 변수는 모듈 이름과 점과 제 이름으로 부른다.
블록 안에서는 이름을 먼저 모듈에서 찾고 그다음에 모듈 밖에서 찾는다.

```sd
aux customer_demand = 4 + STEP(4, 5) [cases/week]

module retailer:                                   # 공급망의 한 단계
  input demand = customer_demand [cases/week]
  stock inventory = 12 [cases]
  flow arrivals: -> inventory = orders [cases/week]
  flow shipments: inventory -> = MIN(demand, inventory) [cases/week]
  aux orders = MAX(0, demand + (12 - inventory) / 4) [cases/week]
  output orders, inventory
end

module wholesaler from "retailer" (demand = retailer.orders)
module labour from "population" (birth_rate = 0.02)
aux total_inventory = retailer.inventory + wholesaler.inventory [cases]
```

`input`은 모듈이 받는 값을 정의하며, 그 수식은 블록 밖에서 읽는다. `output`은 모듈이 내놓는 변수를
적는다. 다이어그램은 둘을 포트로 그린다. `module NAME from "ID"`는 위에서 정의한 모듈의 사본이나
[라이브러리](library.md) 모형을 id로 더하고, 괄호 안의 인수는 그 모듈의 상수나 보조변수를 바꾼다.
따옴표 안의 글은 이름이며 파일이 될 수 없다. 파일의 모형을 더하려면 파이썬에서
[`Model.module`](python.md#modules-and-macros)을 쓴다. 블록 안에 블록을 둘 수 있고(`plant.line1.buffer`),
한국어 키워드 `모듈`, `입력`, `출력`, `끝`도 쓸 수 있다.

`macro` 블록은 제 변수가 있는 함수를 정의한다. 호출마다 그 변수의 사본이 따로 생긴다.

```sd
macro ADJUST(x, tau):                    # 풀어서 쓴 1차 평활
  stock level = x
  flow change: -> level = (x - level) / tau
  return level
end

aux expected = ADJUST(customer_demand, 4)
aux slow = ADJUST(customer_demand, 12)
```

매크로의 수식은 매개변수, 매크로의 변수, 내장 함수, 다른 매크로만 쓴다. 매크로는 자기를 호출할 수
없고, 호출 한 번은 매크로 사본 1000개까지만 펼쳐진다. 규칙은 명세의
[모듈](spec/language.md#modules)과 [매크로](spec/language.md#macros)에 있다.

## 내장 함수

| 함수 | 결과 |
|---|---|
| `ABS`, `EXP`, `LN`, `LOG(x, base)`, `LOG10`, `SQRT`, `SIN`, `COS`, `TAN`, `ARCSIN`, `ARCCOS`, `ARCTAN`, `TANH`, `SIGN` | 수학 함수 |
| `MIN(a, b, ...)`, `MAX(a, b, ...)`, `POWER(a, b)`, `MODULO(a, b)`, `INTEGER(x)`, `ROUND(x)`, `QUANTUM(x, q)` | 산술 보조 함수 |
| `XIDZ(a, b, x)`, `ZIDZ(a, b)` | `a / b`. `b`가 0이면 `x`(`ZIDZ`는 `0`) |
| `AND`, `OR`, `NOT`, `IF_THEN_ELSE(c, a, b)` | 논리 |
| `STEP(height, t0)` | `t0` 전에는 `0`, `t0`부터는 `height` |
| `PULSE(start, width)` | `start`부터 `width` 시간 동안 `1`(최소 한 타임스텝) |
| `PULSE_TRAIN(start, width, interval, end)` | 되풀이되는 펄스 |
| `RAMP(slope, start[, end])` | `start`부터 기울기 `slope`로 오르고, `end` 뒤로는 일정 |
| `SMOOTH(x, τ)`, `SMOOTHI(x, τ, init)` | 1차 지수 평활(정보 지연) |
| `SMOOTH3(x, τ)`, `SMOOTH3I(x, τ, init)`, `SMOOTHN(x, τ, init, n)` | 3차, n차 평활 |
| `DELAY1(x, τ)`, `DELAY1I(x, τ, init)` | 1차 물질 지연 |
| `DELAY3(x, τ)`, `DELAY3I(x, τ, init)`, `DELAYN(x, τ, init, n)` | 3차, n차 물질 지연 |
| `DELAY_FIXED(x, τ, init)` | 파이프라인 지연. 정확히 `τ` 시간 전의 입력 |
| `DELAY_CONVEYOR(x, τ, init[, capacity])` | 컨베이어의 유출. `τ` 시간 전에 들어온 양이고, 그 전에는 `init`이다. 수용량이 있으면 컨베이어에 들어가지 못한 양은 그 앞에서 기다린다 |
| `QUEUE_FIFO(x, rate[, init])` | `rate`까지만 내보내는 대기열의 유출. 나머지는 기다리고, 처음에는 `init`이 기다린다 |
| `TREND(x, τ, init_trend)` | 시간 단위당 `x`의 증가율 |
| `FORECAST(x, τ, horizon)` | 추세를 `horizon` 시간 뒤까지 외삽한 예측값 |
| `INITIAL(x)` | 실행을 시작할 때의 `x` 값 |
| `ACTIVE_INITIAL(active, initial)` | 실행 중에는 `active`, 초기값을 계산하는 동안에는 `initial`. 초기값이 서로 물고 도는 순환을 끊는다 |
| `SAMPLE_IF_TRUE(cond, x, init)` | `cond`가 참이면 `x`를 저장하고, 거짓이면 마지막으로 저장한 값을 유지 |
| `NPV(stream, rate, init, factor)` | 흐름의 순현재가치(연속 할인) |
| `RANDOM_UNIFORM(lo, hi[, seed])` | 타임스텝마다 한 번 추출하는 균등분포 난수 |
| `RANDOM_NORMAL(lo, hi, mean, sd[, seed])` | 타임스텝마다 한 번 추출하는 정규분포 난수(`[lo, hi]` 범위로 제한) |
| `RANDOM_EXPONENTIAL(lo, hi, shift, stretch[, seed])` | `shift + stretch * X`. `X`는 평균이 1인 지수분포를 따른다. 아래 함수와 함께 `[lo, hi]` 범위로 제한한다 |
| `RANDOM_POISSON(lo, hi, mean, shift, stretch[, seed])` | `X`는 평균이 `mean`인 푸아송 분포의 횟수 |
| `RANDOM_GAMMA(lo, hi, order, shift, stretch[, seed])`, `RANDOM_WEIBULL(lo, hi, shape, shift, stretch[, seed])` | `X`는 모양이 그 값이고 척도가 1인 감마분포나 베이불 분포를 따른다 |
| `RANDOM_BETA(lo, hi, alpha, beta, shift, stretch[, seed])` | `X`는 베타분포를 따른다 |
| `RANDOM_BINOMIAL(lo, hi, p, n, shift, stretch[, seed])` | `X`는 확률이 `p`인 시행 `n`번 가운데 성공한 횟수 |
| `RANDOM_TRIANGULAR(lo, hi, start, peak, end[, seed])` | `[start, end]` 위에서 꼭대기가 `peak`인 삼각분포에서 뽑은 값 |
| `PINK_NOISE(mean, sd, τ[, seed])` | 표준편차가 `sd`인 1차 자기상관 잡음 |
| `WITH_LOOKUP(x, ((x1, y1), (x2, y2), ...))` | 식 안에 바로 쓰는 표 함수 |
| `LOOKUP_FORWARD(table, x)`, `LOOKUP_BACKWARD(table, x)` | 표 함수 `table`에서 다음 점이나 이전 점의 `y`. 보간하지 않는다 |
| `LOOKUP_INVERT(table, y)` | 표 함수가 `y`가 되는 가장 작은 `x` |
| `LOOKUP_AREA(table, a, b)` | `a`에서 `b`까지 표 함수 아래의 넓이 |
| `GET_DATA_AT_TIME(data, t)` | 자료 변수 `data`의 지금이 아닌 시각 `t`에서의 값 |
| `SUM(x[d!])`, `PROD(x[d!])`, `VMIN(x[d!])`, `VMAX(x[d!])`, `ELMCOUNT(d)` | `!`를 붙인 [차원](#dimensions)에 걸친 합, 곱, 최솟값, 최댓값과 차원의 원소 수 |
| `VECTOR_SELECT(selection, x[d!], missing, action)` | `selection`이 0이 아닌 곳의 `x` 값의 합(동작 0), 곱(1), 최솟값(2), 최댓값(3), 평균(4). 고른 것이 없으면 `missing` |
| `VECTOR_SORT_ORDER(x, direction)`, `VECTOR_RANK(x, direction)` | 차원 하나를 따라, 정렬한 순서로 늘어놓은 원소의 위치(0부터 센다)와 원소마다의 순위(1부터 센다). `direction`이 0보다 크면 오름차순 |
| `ALLOCATE_BY_PRIORITY(request, priority, width, supply)` | `supply`를 차원의 원소들에게 우선순위가 높은 순서로 나눈다. 우선순위가 `width`보다 가까운 요청자는 나누어 받는다 |

평활 함수, 지연 함수(`DELAY1`, `DELAY3`, `DELAYN`과 끝에 `I`가 붙은 형태), `TREND`, `FORECAST`, `INITIAL`, `NPV`,
`PINK_NOISE`는 모형에 내부 저량을 더한다. 따라서 이 저량도 모형에 정의한 저량과 같은 적분 방법으로 계산한다.
반면 `DELAY_FIXED`는 저량 대신 과거 입력값을 버퍼에 보관한다. `SAMPLE_IF_TRUE`는 마지막 값을 보관해 타임스텝마다
한 번 갱신한다. 따라서 고정 타임스텝 방법(`euler`, `rk2`, `rk4`) 가운데 어느 것으로 계산해도 같은 값을 유지한다.
`DELAY_CONVEYOR`와 `QUEUE_FIFO`는 컨베이어 위에 있는 양과 기다리는 양을 보관하고 타임스텝마다 한 번 옮긴다.

컨베이어와 대기열은 유출을 낸다. 그 안에 있는 양은 직접 쓰는 저량이다. 입력이 이 저량을 채우고 함수가
비운다. 기다리는 시간은 이 저량에서 나온다.

```sd
aux calls = 12 + STEP(6, 5)
const capacity = 15
stock waiting = 20
flow arriving: -> waiting = calls
flow served: waiting -> = QUEUE_FIFO(calls, capacity, 20)
aux waiting_time = ZIDZ(waiting, served)
```

난수 함수의 매개변수가 범위를 벗어나면(예를 들어 푸아송 분포의 평균이 음수이면) 그 타임스텝의 값은
NaN이다. 모든 함수의 정의와 경계 사례는 [명세](spec/functions.md)에 있다.
전체 함수 이름은 `mn.functions`에 있다.

## 시뮬레이션 설정

```sd
@sim start=0 stop=100 dt=0.25 method=rk4 saveper=1 time_unit=년
```

Vensim 제어 줄(`INITIAL TIME = 0`, `FINAL TIME = 100`, `TIME STEP = 0.25`, `SAVEPER = 1`)과 머리말의
`time`, `method` 키로도 같은 값을 정할 수 있다. `m.run(...)`의 인수는 이 모든 설정보다 우선한다.

| 적분 방법 | 종류 |
|---|---|
| `euler`(기본값), `rk2`, `rk4` | 고정 타임스텝. 모든 함수와 함께 쓸 수 있다. |
| `rk45`, `rk23`, `dop853`, `radau`, `bdf`, `lsoda` | SciPy의 적응형 적분기. 결과는 `saveper` 간격으로 기록한다. 난수 함수, `DELAY_FIXED`, `DELAY_CONVEYOR`, `QUEUE_FIFO`, `SAMPLE_IF_TRUE`가 있거나 식에 `TIME_STEP`을 쓴 모형에는 쓸 수 없다. |

## 머리말

| 키 | 뜻 |
|---|---|
| `id`, `title`, `description` | 식별 정보. `title`과 `description`은 `{en: ..., ko: ...}`로 쓸 수 있다. |
| `domain`, `pattern` | 라이브러리 목록에 쓰는 분류 키워드. |
| `time: {start, stop, dt, unit, saveper}` | 시뮬레이션 시간. |
| `method` | 적분 방법. |
| `labels: {en: {name: label}, ko: {...}}` | 그래프와 표에 표시할 이름. |
| `references` | 인용 목록. 항목마다 문자열 하나이며, DOI가 있으면 링크를 단다. |
| `experiments` | 사고실험(아래). |
| `game` | 의사결정 게임(아래). |
| `summary` | `description`이 없을 때 설명으로 보여 준다. |
| `layout: {name: [x, y]}` | 구조도에서 변수를 그리는 자리([LANG-FM-5](spec/language.md#LANG-FM-5)). |

### 사고실험

```yaml
experiments:
  - id: debt_crisis
    question: {en: "...", ko: "출발 시점의 고용률을 75%에서 70%로 낮추면 ..."}
    params: {initial_employment: 0.70}   # 비교 시나리오
    baseline: {}                          # 선택: 기준 시나리오에서 바꿀 값
    run: {stop: 300}                      # 선택: 실행 설정
    watch: [employment_rate, debt_ratio]  # 요약 표에 넣을 열
```

`m.experiment("debt_crisis")`는 기준 시나리오와 비교 시나리오를 실행하고 결과를 돌려준다. 결과에서는
`question`, `table()`, `plot(column)`을 쓸 수 있다. `params`와 `baseline`에는 상수와 자료 변수의
숫자, 그리고 표 함수의 점을 적는다.

```yaml
    params: {growth_rate: 0.03, effect_of_crowding: [[0, 1], [1, 0.5], [2, 0]]}
```

`watch`에는 변수를 적는다. `run`의 설정은 `start`, `stop`, `dt`, `saveper`, `method`, `seed`(또는
`rng`)와, 자료 변수의 숫자를 적는 `data`다. 상수는 `run`에 적지 않는다. 두 실행에서 모두 바꾸려면
`baseline`과 `params`에 각각 적는다. `id`는 사고실험마다 달라야 하며 `baseline`은 쓸 수 없다. 그 밖의 것은 사고실험과 키와 줄
번호를 밝히는 `ParseError`다([LANG-FM-3](spec/language.md#LANG-FM-3)).

### 의사결정 게임

```yaml
game:
  decision: manual_orders     # 참가자가 매 회차 정하는 상수
  switch: use_manual_orders   # 선택: 사람이 하는 동안 1로 둔다
  observe: [net_inventory, supply_line, customer_demand]
  period: 1                   # 결정과 결정 사이의 시간
  score: total_cost           # 최종값이 점수가 되는 변수
  minimize: true
```

`mn.DecisionGame.from_model(m)`으로 게임을 만든다. `game.widget()`은 주피터에서 사람이 직접 게임을
하게 하고, `game.play(rule)`은 관측값과 시각을 받는 함수에 결정을 맡긴다.

## 인과지도

`cld` 블록, `mn.cld(text)`, `%%cld` 매직은 정성적인 인과지도를 읽는다.

```cld
소득 -> 소비 (+)
소비 -> 소득 (+)
금리 -> 투자 (-)
투자 -> 소득 (+)
소득 -> 금리 (+, 지연)
```

극성은 괄호 안이나 쌍점 뒤, 빈칸 뒤에 쓰며 `(+)`, `(-, delay)`, `: -`, `+`처럼 적는다. 지연이 있는
연결은 극성 표기에 `delay`, `||`, `지연` 가운데 하나를 더해 나타낸다. 읽은 결과에서 `loops()`는
강화 루프와 균형 루프의 목록을 돌려준다. `diagram()`은 변수를 원 위에 놓고 극성을 붙인 곡선 화살표와
지연 표시, 루프 표시로 인과지도를 그린다. 결과는 SVG이며, Mermaid 문법이 필요하면 `style="mermaid"`를 준다.

## Vensim 호환

`mn.read_vensim(path)`나 `mn.load("model.mdl")`로 Vensim 모형의 방정식, `INTEG`, 범위가 있거나 없는
표 함수, 제어 설정, 변수 설명을 가져온다. `INTEG`의 순유량이 이름 붙은 유량의 합이면 유량도
복원한다. 첨자, 매크로, 데이터 방정식은 아직 지원하지 않으며, 이런 요소가 있으면 무엇이 문제인지
밝힌 오류가 난다.
