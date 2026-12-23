# Vensim, Stella, XMILE 모형 가져오기

교재와 논문에 실린 모형은 대부분 Vensim이나 Stella로 만들었다. moniac은 Vensim의 `.mdl` 파일과 XMILE
파일(`.xmile`, Stella의 `.stmx`와 `.itmx`)을 읽으므로 이런 모형을 파이썬에서 살펴보고, 시험하고, 고쳐 쓸
수 있다. 가져온 모형은 그 뒤로 SD-Markdown 파일이 되고, 모형의 뜻은 원래 도구의 동작이 아니라 moniac의
명세가 정한다.

Vensim 파일은 한 방향이다. moniac은 `.mdl` 파일을 쓰지 않는다. Stella를 비롯한 여러 도구가 읽는 교환
형식인 XMILE은 양방향이다. [`m.to_xmile`](#to-xmile)이 XMILE을 쓰고, [`m.to_pysd`](#pysd)는 XMILE을
거쳐 모형을 PySD로 넘긴다.

## 파일 읽기

따라 해 보려면 아래의 작은 Vensim 모형을 `population.mdl`로 저장한다. 저량 하나, 변화율 둘, 따옴표로
감싼 이름, 표 함수 하나, 제어 구역이 들어 있다.

```python
from pathlib import Path

Path("population.mdl").write_text(r"""{UTF-8}
Population= INTEG (births-deaths, 1000)
	~	people
	~	The stock.	|
births= Population*"birth rate"*effect of crowding(Population/1000)
	~	people/Year
	~		|
deaths= Population/average lifetime
	~	people/Year
	~		|
"birth rate"= 0.03
	~	1/Year
	~		|
average lifetime= 50
	~	Year
	~		|
effect of crowding([(0,0)-(4,2)],(0,1),(1,1),(4,0.5))
	~	Dmnl
	~		|
INITIAL TIME = 0
	~	Year
	~		|
FINAL TIME = 50
	~	Year
	~		|
TIME STEP = 0.25
	~	Year
	~		|
SAVEPER = TIME STEP
	~	Year
	~		|
\\\---/// Sketch information - do not modify anything except names
V300  Do not put anything below this section - it will be ignored
""", encoding="utf-8")
```

`mn.load`는 이 파일을 다른 모형 파일처럼 읽는다. `mn.read_vensim`도 같은 일을 하면서 모형에 이름을
붙인다.

```python
import moniac as mn

mn.set_lang("ko")

m = mn.load("population.mdl")
m = mn.read_vensim("population.mdl", name="population")
m.stocks, m.flows                # (['Population'], ['births', 'deaths'])
df = m.run()
```

모형의 텍스트는 `mn.read_vensim(text=...)`로 읽는다. 경로 자리에 여러 줄짜리 문자열을 넣어도 텍스트로
읽는다. 한 줄짜리 문자열은 그 이름의 파일이 있든 없든 경로로 읽으므로, 다른 사람이 쓴 텍스트가 읽을 파일을
지정하지 못한다. 파일은 UTF-8이나, 한국어 윈도가 쓰는 CP949로 저장되어 있으면 된다.

## 읽는 것과 읽지 않는 것

| 읽는 것 | 읽지 않는 것 |
|---|---|
| 저량(`INTEG`), 상수, 보조변수, 그리고 [매크로](#macros)와 그 호출 | 첨자가 있는 매크로, 저량의 초기값에서 부르는 매크로 |
| 표 함수. 따로 정의한 것과 `WITH LOOKUP`, 범위가 있든 없든 | 첨자가 있는 표 함수 |
| [첨자](#subscripts): 첨자 범위, 첨자가 있는 상수와 방정식, `SUM`, `PROD`, `VMIN`, `VMAX`, `ELMCOUNT` | moniac 모형에 담을 수 없는 첨자 용법. 보고서에 적는다 |
| [파이썬 가이드](../python.md)의 함수 표에 있는 함수, Vensim 이름 그대로 | 자료 방정식(`:=`, `GET XLS DATA` 같은 `GET` 함수) |
| 공백이나 따옴표가 든 이름, 한글 이름 | moniac에 없는 함수(`ALLOCATE AVAILABLE`, `VECTOR REORDER` 등)와 [Vensim에서 뜻이 다른 함수](#vensim-functions) |
| 단위, 그리고 설명으로 쓰이는 주석 | 그림 정보: 위치, 화면, 색 |
| `INITIAL TIME`, `FINAL TIME`, `TIME STEP`, `SAVEPER`. 값이 숫자이거나 모형의 상수일 때 | 방정식으로 계산하는 시간 설정, Vensim 대화 상자에서 고른 적분 방법과 그 밖의 설정 |

이름은 식별자로 바뀐다. 공백은 밑줄이 되고 따옴표는 빠지므로 `"birth rate"`는 `birth_rate`가,
`effect of crowding`은 `effect_of_crowding`이 된다. 표의 점들 앞에 붙은 범위 `[(0,0)-(4,2)]`와 단위
뒤에 붙은 범위는 버린다. 모형은 Vensim의 기본값인 오일러 방법으로 실행한다.

따옴표로 감싼 이름은 방정식에서도 따옴표로 감싸
쓴 곳에서만 그 이름으로 읽는다. 파일에 변수 `"x-y"`가 있어도 방정식의 `x-y`는 `x`에서 `y`를 뺀 값이다.
Vensim이 이름의 일부로 읽지 않는 문자가 든 이름은 정의할 때 따옴표로 감싸야 한다. 따옴표가 없으면 그
이름을 보여 주는 `ParseError`로 가져오기가 멈춘다.

표 함수에는 함수의 이름을 붙이지 않는다. 표 `"ABS+"`는 `ABS_`가 되고 보고서에 항목이 남으며,
`ABS(x)`는 그대로 함수다. 표 함수가 아닌 변수에는 함수의 이름이 붙을 수 있고, 그래도 그 이름의 호출은
함수다.

식별자에 쓸 수 없는 문자는 밑줄이 된다. 글자나 숫자처럼 보이기만 하는 문자(타밀 숫자 `௰`)도 밑줄이
된다. `y = 1 +`처럼 방정식이 되지 않는 글을 만나면 그 줄을 알리는 `ParseError`로 가져오기가 멈춘다.

주석 `{…}`는 어디에나 쓸 수 있고 주석 안에 주석을 넣을 수도 있다. 닫지 않은 주석이 방정식에 있으면 그
줄을 알리는 `ParseError`가 난다. 단위나 설명에 있으면 그 칸이 끝나는 곳에서 주석도 끝난 것으로 읽고
`comment_open` 항목을 남긴다. 단위나 설명에서 연 주석이 그 방정식이 끝난 뒤에야 닫히면 그 사이의
방정식이 주석에 들어가므로 `comment_long` 항목으로 알린다.

시간 설정은 `"FINAL TIME" = 4`처럼 따옴표로 감싸도 된다. 같은 설정을 다른 값으로 두 번 정의하면
`control_twice` 항목을 남기고 마지막 값을 쓴다. 방정식이 하나도 없는 글은 0부터 100까지 1씩 실행하는
빈 모형이 된다.

`DELAY N`과 `SMOOTH N`은 `DELAYN`과 `SMOOTHN`으로 읽는다. moniac에는 게임 모드가 없으므로 `GAME(x)`는
`x`로 읽는다.

`a > b > c`나 `a = b > c`처럼 비교를 이어 쓸 때는 괄호가 필요하다. Vensim의
[연산자 문서](https://www.vensim.com/documentation/operators.html)는 비교 연산자를 한 단계로 두고
이어 쓴 비교를 어떻게 묶는지는 밝히지 않는다. moniac에서는 같은 글이 연쇄 비교 `a > b and b > c`다.
그래서 리더는 어느 쪽도 고르지 않고, 줄과 변수를 알리는 `ParseError`로 가져오기를 멈춘다.
`(a > b) > c`나 `a > b :AND: b > c`로 쓴다.

### Vensim과 이름이 같은 함수 { #vensim-functions }

moniac에는 Vensim과 이름이 같은 함수가 있다. 리더는 두 함수의 뜻이 같을 때만 호출을 moniac의 함수로
읽는다.

- `VECTOR SORT ORDER`, `VECTOR RANK`, `ALLOCATE BY PRIORITY`는 Vensim에서처럼 첫 인수의 마지막 첨자를
  따라 계산한다. 첫 인수는 변수여야 하고, 그 마지막 첨자는 좌변에도 있는 범위 전체여야 한다.
- `VECTOR SELECT`는 동작을 호출에 숫자로 썼을 때 읽는다. Vensim의 동작 0~4는 선택된 값마다 선택 값을
  곱하므로 `VECTOR SELECT(s[r!], x[r!], m, 0, 0)`은 `VECTOR_SELECT(s[r!], s[r!] * x[r!], m, 0)`이 된다.
  동작 6~10은 같은 다섯 가지를 곱하지 않고 계산하는 것이어서 moniac의 0~4가 된다. 동작이 5이거나 계산으로
  정해지는 변수, 오류 동작이 0이 아닌 변수는 뺀다.
- `DELAY CONVEYOR`와 `QUEUE FIFO`는 뺀다. Vensim에서 이 이름의 함수는 컨베이어 변수와 대기열 변수에 딸린
  것이고 인수가 [moniac의 함수](../spec/differences.md)와 다르다.
- 난수 함수는 뽑은 값을 한계 안으로 잘라 넣는다. Vensim은 한계에서 잘린 분포에서 값을 뽑는다.

인수의 개수가 Vensim의 함수와 다른 호출도 뺀다. 뺀 것은 모두 가져오기 보고서에 적는다. 파일에 이런
함수와 이름이 같은 변수가 있어도 달라지지 않는다. 함수 대신 호출되는 것은 파일의 표 함수뿐이고, 표
함수에는 함수의 이름을 붙이지 않는다.

자료 방정식이나 상수가 아닌 시간 설정을 만나면 가져오기가 멈추고 해당 줄을 밝힌 `ParseError`가
난다. 따옴표로 묶은 글을 받는 함수도 마찬가지다. 모르는 함수는 `ALLOCATE AVAILABLE`처럼 이름이 여러
낱말이어도 가져오기를 통과하지만, 첫 실행에서 함수와 변수를 밝힌 오류가 난다. 함수의 이름은 여섯
낱말까지다. 괄호 앞에 낱말이 더 많으면 연산자가 빠진 방정식으로 보아 `ParseError`가 난다.

이런 기능이 필요한 모형이라면 별도 패키지인 PySD가 Vensim 언어 전체를 실행한다. 모듈은 추가할 계획이다.

## 매크로 { #macros }

`:MACRO: 이름(입력1, 입력2 : 출력1)`에서 `:END OF MACRO:`까지의 블록은 모형의
[매크로](../python.md#modules-and-macros)가 된다. 블록은 파일의 어느 자리에 두어도 된다. Vensim에서처럼
호출마다 매크로의 저량이 따로 생긴다.

```python
macros = mn.read_vensim(text="""
:MACRO: ADJUST(goal, tau : gap)
ADJUST = INTEG(gap / tau, 0) ~~|
gap = goal - ADJUST + shift$ ~~|
:END OF MACRO:
shift = 2 ~~|
level = ADJUST(10, 4 : distance) ~~|
INITIAL TIME = 0 ~~|
FINAL TIME = 8 ~~|
TIME STEP = 1 ~~|
SAVEPER = TIME STEP ~~|
""")
list(macros.macros)                          # ['ADJUST', 'ADJUST_gap']
str(macros["level"].equation)                # 'ADJUST(10, 4, shift)'
str(macros["distance"].equation)             # 'ADJUST_gap(10, 4, shift)'
```

| Vensim 파일에 있는 것 | 모형에서 |
|---|---|
| 매크로와 이름이 같은 변수의 방정식 | 매크로의 요소 `result`. 이 값이 호출의 값이다 |
| 콜론 뒤의 출력, `ADJUST(goal, tau : gap)` | moniac의 매크로는 값 하나를 돌려준다. 그래서 출력마다 매크로를 하나씩 더 만들고(`ADJUST_gap`), 호출에 적힌 변수는 그 매크로를 호출하는 변수가 된다 |
| `Time$`, `TIME STEP$`, `INITIAL TIME$`, `FINAL TIME$`, `SAVEPER$` | 시간과 시간 설정. 매크로 안에서는 `$` 없이 써도 같은 뜻으로 읽는다 |
| `$`가 붙은 다른 이름(모형의 변수) | 매크로의 매개변수 하나. 호출할 때마다 그 변수를 인수로 넣는다 |
| 매크로 안에서 정의한 표 함수 | 모형의 표 함수. 같은 방법으로 매크로에 넘긴다 |

뒤에 괄호가 오는 이름은 파일의 매크로를 뜻한다. 같은 이름의 함수나 변수가 있어도 그렇다. 이때 매크로는
모형에서 다른 이름을 받고(`SMOOTH`는 `SMOOTH_`가 된다) 보고서에 항목이 남는다. `GAME(x)`는 `x`로 읽는다.
다만 파일에 이름이 `GAME`인 매크로나 표 함수가 있으면 그것을 호출한다.

매크로 안에서 호출할 수 있는 것 둘의 이름이 같을 수 있다. 이때 호출의 뜻은 아래 표를 따르며, 표에 따라
오류가 나거나 보고서에 항목이 남기도 한다. 아무 말 없이 호출의 뜻이 바뀌는 일은 없다. Vensim 이름은
대소문자, 빈칸, 밑줄을 구별하지 않으므로 `my tab`과 `MY_TAB`은 같은 이름이다.

| 이름이 같은 둘 | 매크로 안의 호출 `이름(…)` |
|---|---|
| 파일의 매크로와 함수 | 매크로 |
| 파일의 매크로와 그 매크로 안의 변수나 출력 | 매크로. 괄호가 없으면 변수를 뜻한다 |
| 파일의 매크로와 그 매크로 안의 입력 | 매크로를 여는 줄을 밝힌 `ParseError`. 매크로가 호출하지 않는 입력은 다른 매크로와 이름이 같아도 된다 |
| 파일의 매크로와 표 함수(매크로 안의 것과 모형의 것 모두) | 호출이 없어도 `ParseError` |
| 함수와 매크로 안의 표 함수 | 표 함수 |
| 함수와 매크로 안의 변수나 출력 | 함수. 괄호가 없으면 변수를 뜻한다 |
| 함수와 매크로의 입력 | 매크로를 빼고 보고서에 `macro_parameter_function`을 남긴다 |
| 한 매크로의 입력, 출력, 표 함수, 변수 가운데 둘 | 이름을 두 번 정의했다는 `ParseError` |
| 매크로 안의 이름과 모형의 변수나 표 함수 | 매크로 안의 것. 모형의 것은 `이름$`로 쓴다 |

호출에 적힌 출력은 모형의 변수가 된다. 그래서 `Time`이나 시간 설정(`INITIAL TIME`, `FINAL TIME`,
`TIME STEP`, `SAVEPER`)을 출력의 이름으로 쓰면 `ParseError`가 나고, 출력에 `:EXCEPT:`를 붙여도 그렇다.

moniac의 매크로에 담을 수 없는 것은 빼고 보고서에 적는다. 그것을 호출하는 매크로와 변수도 함께 뺀다.

| 항목 | 파일에 있는 것 |
|---|---|
| `macro_subscript` | 첨자가 있거나, `SUM`처럼 첨자에 대한 함수를 쓰거나, 모형의 첨자 범위나 원소의 이름을 쓰는 매크로. 인수에 첨자가 있는 호출 `y[region] = ADJUST(x[region], 4 : gap[region])`은 읽는다 |
| `macro_outside` | 첨자가 있는 변수, 첨자 범위, 원소를 가리키는 `이름$` |
| `macro_initial` | 저량의 초기값에서 부르는 매크로 |
| `macro_sum` | 표시한 첨자를 인수에 쓴 호출, `SUM(ADJUST(x[region!], 4))` |
| `macro_random`, `macro_random_argument` | 출력이 있는 매크로나 그 인수에 든 난수 함수. 출력마다 사본을 따로 계산하므로 사본마다 다른 수를 뽑는다 |
| `macro_parameter_function` | 매크로가 호출하는 함수와 이름이 같은 입력 |
| `macro_order` | 매크로 안의 변수에서 차수를 가져오는 `SMOOTH N`이나 `DELAY N`. 숫자나 매크로의 입력으로 쓴 차수는 읽는다 |
| `macro_left_out`, `macro_call` | 뺀 변수가 들어 있는 매크로, 뺀 매크로를 호출하는 매크로나 변수 |

두 번 정의한 매크로, 다른 매크로 안에서 정의한 매크로, 끝나지 않는 블록은 줄을 밝힌 `ParseError`가 된다.
매크로 안에서 아무것도 가리키지 않는 이름, 자기 자신을 호출하는 매크로, 입력이나 출력의 개수가 맞지 않는
호출도 마찬가지다.

## Vensim의 표기가 아닌 것 { #not-vensim }

moniac의 방정식에는 쓸 수 있지만 Vensim에는 없는 표기가 있다. 파일에 이런 표기가 있으면 줄과 함께
Vensim에서 대신 쓰는 표기를 알리는 `ParseError`가 난다. 따옴표 밖의 `#`, `)` 바로 앞의 쉼표, `1_000`,
`//`, `%`가 그렇고, Vensim에서 차례로 `^`, `=`, `<>`인 `**`, `==`, `!=`도 그렇다. `if`, `else`,
`and`, `or`, `not`도 파일에 그런 이름의 변수가 없으면 마찬가지다. Vensim에서 이에 해당하는 표기는
`IF THEN ELSE`, `:AND:`, `:OR:`, `:NOT:`이다. 문자 U+0000은 파일의 어디에 있든 오류다.

## 첨자는 차원이 된다 { #subscripts }

Vensim 파일의 첨자 범위는 모형의 [차원](../language.md#dimensions)이 되고, 첨자가 붙은 변수는 `dims`가
있는 변수 하나가 된다.

```python
regions = mn.read_vensim(text="""
region: north, south ~~|
age: (age1-age3) ~~|
grown: age2, age3 ~~|
population[region, age] = INTEG(growth[region, age], 100) ~ people ~ |
growth[region, age1] = 3 ~ people/Year ~ |
growth[region, grown] = population[region, grown] * rate[grown] ~ people/Year ~ |
rate[age] = 0, 0.01, -0.02 ~ 1/Year ~ |
total = SUM(population[region!, age!]) ~ people ~ |
INITIAL TIME = 0 ~ Year ~ |
FINAL TIME = 10 ~ Year ~ |
TIME STEP = 1 ~ Year ~ |
SAVEPER = TIME STEP ~ Year ~ |
""")
regions.dims["age"].elements             # ('age1', 'age2', 'age3')
regions["population"].dims               # ('region', 'age')
regions.run()["population[north,age3]"].iloc[-1]    # 81.7...
```

| Vensim 파일 | 모형 |
|---|---|
| `region: north, south`, 번호 범위 `(age1-age3)`, 범위 안의 범위 | 차원. 그 범위를 첨자로 가진 변수가 있을 때만 만든다. 차원 이름은 식별자로 바뀌고 원소 이름은 그대로 둔다. `(a01-a03)`의 0도 그대로여서 원소는 `a01`, `a02`, `a03`이다 |
| `rate[age] = 0, 0.01, -0.02`. 표는 행 사이에 `;`를 쓴다 | 원소마다 값이 하나씩 있는 상수 |
| 첨자가 변수의 범위 그대로인 방정식 `births[region] = population[region] * rate` | 모든 원소에 쓰는 방정식 하나. 첨자는 적지 않는다 |
| 원소 하나나 부분 범위에 대한 방정식 `growth[region, grown] = …` | 그 방정식이 가리키는 원소마다 변수의 부분 하나 |
| `SUM`, `PROD`, `VMIN`, `VMAX` 안의 `x[region!]`, `ELMCOUNT(region)` | moniac에서도 같다. 부분 범위에 대한 함수는 풀어 쓴다. `SUM(x[grown!])`은 `x[age2] + x[age3]`이 된다 |
| 좌변의 범위와 같은 범위에 표시를 한 첨자 `x[r] = v[r] * SUM(w[r!])` | 표시한 첨자는 그 함수의 것이다. 방정식이 어느 원소의 것이든 범위 전체를 계산한다 |
| 자리 순서로 짝짓는 대응 `from: f1, f2 -> to`, `a <-> b` | 부분마다 같은 자리의 원소 |
| `:EXCEPT:` | 제외하고 남은 부분. 예외에는 좌변의 첨자마다 하나씩, 그 첨자 안에 드는 첨자를 쓴다. 그렇지 않은 예외는 `ParseError`다 |
| 숫자로 쓴 범위나 원소 `IF THEN ELSE(region = south, 1, 0)` | 원소의 번호. 그 원소가 든 가장 큰 범위에서 몇 번째인지다 |
| 부분별로 정의한 저량 | 저량 하나와, 변화율을 담은 `<저량>_net_flow` 유량 하나 |

moniac 모형에서는 변수가 차원의 모든 원소에 정의돼 있어야 하고, 원소는 이름으로 고른다. 여기에 맞지 않는
것은 빼고 보고서에 적는다. `strict=True`이면 가져오기가 멈춘다.

| 항목 | 파일에 있는 것 |
|---|---|
| `subscript_cover` | 범위의 일부에만 정의된 변수 |
| `subscript_twice` | 한 변수에 같은 범위를 두 번 쓴 것 `matrix[dim, dim]` |
| `subscript_shared` | 변수의 두 차원에 함께 있는 이름으로 고른 원소 |
| `subscript_use` | 방정식 왼쪽에 없는 차원을 가리키는 첨자, 또는 빠진 변수를 쓰는 식 |
| `subscript_value` | 어느 원소인지 정해지지 않은 곳에서 숫자로 쓴 범위 |
| `element_reserved` | `Time`, `FINAL TIME`, `PI`처럼 따로 뜻이 있는 이름의 원소. 방정식에서는 이름을 원래 뜻으로 읽고, `x[Time]`처럼 첨자로 쓰면 원소로 읽는다 |
| `subscript_lookup` | 첨자가 있는 표 함수 |
| `mapping` | 원소를 하나씩 나열한 대응 `from: f1, f2 -> (to: t2, t1)` |

원소 이름은 moniac 언어가 받는 이름이어야 한다. 낱말을 빈칸 하나로 이은 이름이고, 쉼표, 대괄호, 따옴표,
역슬래시와 `! # ; : =`는 쓸 수 없다. 파일에 그 밖의 이름이 있거나 범위에 적은 이름 안에 줄바꿈이나 탭이
있으면 그 이름을 보여 주는 `ParseError`가 난다. 리더가 다른 이름으로 바꿔 넣는 일은 없다. 방정식의
첨자는 파일에 있는 원소나 범위이며, 따옴표까지 적힌 그대로 읽는다. 대괄호 안에 그 밖의 글이 있으면
`ParseError`다.

크기에는 [한도](#limits)가 있다.

moniac은 계산 순서를 변수 단위로 정하고 원소 단위로는 정하지 않는다. 그래서 원소끼리 의존하는 변수
(`x[south] = 2 * x[north]`)는 읽기는 하지만, 실행하면 저량 없는 순환이라는 오류가 난다. 이런 부분은 별도
변수로 옮겨 적는다.

## 가져오기 보고서 { #report }

두 리더는 빼거나 바꾼 것을 `m.meta["import"]`에 적어 둔다. 항목마다 처리 방식, 파일 안의 위치(`.mdl`
파일은 줄 번호, XMILE 문서는 경로), 관련된 이름, 영어와 한국어 메시지가 있다.

```python
for entry in m.meta["import"]["entries"]:
    print(entry["action"], entry["where"], entry["message"]["ko"])
# ignored line 32 파일의 그림 배치는 읽지 않습니다. moniac이 구조도를 새로 그립니다
# changed line 11 'birth rate'은(는) moniac에서 birth_rate(으)로 부릅니다
# changed line 14 'average lifetime'은(는) moniac에서 average_lifetime(으)로 부릅니다
# changed line 17 'effect of crowding'은(는) moniac에서 effect_of_crowding(으)로 부릅니다
```

| 처리 방식 | 뜻 |
|---|---|
| `skipped` | 모형의 일부를 뺐거나, 파일이 정한 동작을 재현하지 않는다. 결과가 원래 도구와 다를 수 있다 |
| `changed` | 뜻은 같게 두고 다르게 적었다. 새 이름, 한 방향 유량의 `MAX(…, 0)`, 유출량에 적은 음수가 될 수 없는 저량의 제한 등이다 |
| `ignored` | 결과에 영향이 없는 것을 보존하지 않았다. 구조도, 값의 범위 등이다 |

`strict=True`를 주면 `skipped` 항목이 하나라도 있을 때 `ParseError`가 난다. 오류는 처음 세 항목과
나머지 항목의 수를 보여 준다. 따라서 이 옵션으로 읽힌 모형에는 방정식이 모두 들어 있다.

```python
m = mn.read_vensim("population.mdl", strict=True)
```

보고서의 항목에는 이름이 400자까지 파일에 있는 그대로 들어간다. 400자는 메시지가 이름을 보여 주는 최대
길이다. 이보다 긴 이름은 항목과 XML 경로에서 줄여 쓰므로, 파일이 긴 이름 하나를 보고서에 여러 번 담게 할 수
없다.
보고서는 모형을 JSON으로 저장할 때(`m.save("population.json")`) 함께 저장되고, SD-Markdown에는 들어가지
않는다.

## Stella와 XMILE { #xmile }

Stella는 모형을 XMILE로 저장하고, Vensim, Simlin, Insight Maker 같은 도구도 XMILE로 내보낸다. 아래
모형을 `teacup.xmile`로 저장한다.

```python
Path("teacup.xmile").write_text("""<?xml version="1.0" encoding="utf-8"?>
<xmile version="1.0" xmlns="http://docs.oasis-open.org/xmile/ns/XMILE/v1.0">
  <header><name>Teacup</name><vendor>example</vendor><product version="1.0">by hand</product></header>
  <sim_specs method="Euler" time_units="Minute">
    <start>0</start><stop>30</stop><dt reciprocal="true">8</dt>
  </sim_specs>
  <model>
    <variables>
      <stock name="Teacup Temperature">
        <eqn>180</eqn>
        <outflow>Heat_Loss_to_Room</outflow>
        <units>Degrees</units>
      </stock>
      <flow name="Heat Loss to Room">
        <eqn>(Teacup_Temperature - Room_Temperature) / Characteristic_Time</eqn>
        <non_negative/>
        <units>Degrees/Minute</units>
      </flow>
      <aux name="Room Temperature"><eqn>70</eqn><units>Degrees</units></aux>
      <aux name="Characteristic Time"><eqn>10</eqn><units>Minute</units></aux>
    </variables>
  </model>
</xmile>
""", encoding="utf-8")

tea = mn.load("teacup.xmile")                      # mn.read_xmile("teacup.xmile")도 같다
tea.stocks, tea.flows, tea.dt, tea.method          # (['Teacup_Temperature'], ['Heat_Loss_to_Room'], 0.125, 'euler')
tea.run()["Teacup_Temperature"].iloc[-1]           # 75.37...
```

`mn.read_xmile`은 경로나 문서의 텍스트, 그리고 `name`과 `strict`를 받는다. 모형의 이름은 파일 이름을
따르고, 머리말의 이름은 모형의 제목이 된다. 태그(`<`)가 있는 문자열은 문서의 텍스트로 읽고, 나머지
문자열은 그 이름의 파일이 있든 없든 경로로 읽는다. `mn.read_xmile(text=...)`는 언제나 텍스트로 읽는다.
문서 형식 선언(`<!DOCTYPE`)이나 엔티티 선언이 있는 문서는 읽지 않는다. 모형에는 둘 다 필요하지 않다.

파일은 UTF-8, UTF-16, UTF-32로 읽고, 바이트 순서 표시(BOM)는 있어도 되고 없어도 된다. moniac이
바이트를 직접 해석하므로, 첫 줄에 인코딩을 적었다면 파일의 실제 인코딩과 같아야 한다. 선언의
`encoding`을 읽을 수 없거나 그 이름이 실제 바이트의 인코딩이나 바이트 순서와 다르면 `ParseError`가 난다. EUC-KR이나
Shift JIS 같은 다른 인코딩의 파일은 `ParseError`가 나므로 UTF-8로 다시 저장한다. 숫자는 XMILE이 정한
대로 0부터 9까지의 숫자로 쓴다. `1_0`이나 다른 문자 체계의 숫자는 숫자로 읽지 않는다.

| 읽는 것 | 빼고 보고서에 적는 것 |
|---|---|
| 저량과 그 유입·유출, 유량, 보조변수 | 차원이 있는 표 함수, 식으로 쓴 첨자(`x[i + 1]`) |
| [배열](#xmile-arrays): `<dimensions>`, 배열 변수, `<element>`, 첨자와 배열 함수 | 파일이 정의하지 않은 차원을 가진 변수, `<eqn>`이 여러 개인 변수. 차원이 없는 변수는 첫 `<eqn>`만 읽고 `twice` 항목을 남긴다 |
| 표 함수(`<gf>`). 따로 정의한 것과 변수 안에 든 것, `<xpts>`나 `<xscale>`. 종류는 `continuous`, 그리고 따로 정의한 `extrapolate` | 종류가 `discrete`인 표 함수 |
| 한 방향 유량(`<non_negative/>`). `MAX(방정식, 0)`으로 읽는다. [음수가 될 수 없는 저량](#xmile-non-negative)은 유출량을 제한해 읽는다 | 음수가 될 수 없는 저량에 들어가는, 음수가 될 수 있는 유입량. XMILE은 이 유입량을 제한하지 않으므로 저량이 이 유입량 때문에 0 아래로 내려갈 수 있다. 차원이 다른 유출량이 있는 음수가 될 수 없는 저량. 이 저량의 유출량은 하나도 제한하지 않는다. `true`나 `false`가 아닌 글이 든 `<non_negative>` |
| 단위, 설명, 시뮬레이션 설정과 적분 방법. 루트 모형 안에 `<sim_specs>`가 또 있으면 거기에 적은 설정이 파일의 설정을 대신한다 | 데이터 부분(`<data>`). moniac은 모형을 읽을 때 다른 파일을 읽지 않는다 |
| [모듈](#xmile-modules): `<module>`, `<connect>`, 같은 파일에 이름을 붙여 둔 `<model>`, `access="input"`과 `"output"`, 한정된 이름(`.x`, `m.x`) | 다른 파일의 모듈(`resource=`)과 파일에 모형이 없는 모듈, 모듈의 모형에 따로 있는 `<sim_specs>`(모듈은 읽고 전체 모형의 설정으로 실행한다), 표 함수나 유량이 달린 저량에 잇는 연결, 차원이 다른 변수 사이의 연결, 이름 없는 두 번째 모형. 어느 모듈도 쓰지 않는, 이름이 있는 모형은 무시한다 |
| [매크로](#xmile-macros): `<parm>`, `<eqn>`, `<doc>`이 있고 `<variables>`에 저량, 유량, 보조변수가 든 `<macro>` | 옵션 필터(`filter=`), 네임스페이스에 속하거나 자체 `<sim_specs>`가 있는 매크로, 정의가 여럿인 이름, 자기 자신을 호출하는 매크로, 매크로 안의 표 함수와 배열과 모듈, 매개변수의 기본값이 필요한 호출 |
| XMILE의 방정식 문법: `IF … THEN … ELSE`, `=`, `<>`, `^`, `MOD`, `AND`, `OR`, `NOT`, 따옴표로 감싼 이름, 중괄호 주석 | 유량의 `<multiplier>`. 유량은 읽고, 양쪽에서 같은 양을 옮긴다. 컨베이어, 대기열, 방정식이 없는 변수 |

비교한 값을 다시 비교하는 식은 표준(3.3.1절)대로 묶는다. 같은 단계의 연산자는 왼쪽부터 묶고,
`=`와 `<>`는 `<`, `<=`, `>`, `>=`보다 한 단계 아래다. 그래서 `a > b > c`는 `(a > b) > c`로 읽어, 첫
비교의 값인 0이나 1을 `c`와 비교한다. `a = b < c`는 `a = (b < c)`로 읽는다. moniac에서는 같은
글이 연쇄 비교이므로, 리더는 괄호를 적어 넣고 보고서에 그 변수의 `changed` 항목을 남긴다.

자기 표 함수가 있는 변수를 다른 방정식이 `g(x)`로 호출하면, 그 점들로 `g_table`이라는 표 함수를 만들고
호출은 이 이름을 쓴다. 보고서에 `changed` 항목이 남는다. 변수 자체는 전과 같이 읽는다.

moniac에 없는 함수(`LOGNORMAL`, `PREVIOUS`, `SELF`, 특정 도구만의 함수)를 만나면 함수와
변수를 밝힌 오류가 난다. 파일의 어느 변수에도 없는 이름을 쓰면 방정식에
적힌 그대로 그 이름을 보여 주는 오류가 난다. 함수와 이름이 같은 표 함수에는 다른 이름을 붙이고(`ABS`는
`ABS_`) 보고서에 적는다. `ABS(x)`는 함수이고, 따옴표로 감싼 `"ABS"(x)`는 표 함수다.
구조도(`<views>`)는 읽지 않는다.

XMILE의 함수는 moniac의 함수로 이렇게 옮긴다.

| XMILE | moniac |
|---|---|
| `SMTH1(x, t)`, `SMTH1(x, t, initial)`, `SMTH3`, `SMTHN(x, t, n)` | `SMOOTH(x, t)`, `SMOOTHI(x, t, initial)`, `SMOOTH3`, `SMOOTHN(x, t, x, n)` |
| `DELAY1`, `DELAY3`, `DELAYN(x, t, n)`. 초기값이 있든 없든 | `DELAY1`, `DELAY1I`, `DELAY3`, `DELAY3I`, `DELAYN(x, t, x, n)` |
| `DELAY(x, t)`, `DELAY(x, t, initial)` | `DELAY_FIXED(x, t, INITIAL(x))`, `DELAY_FIXED(x, t, initial)` |
| `FORCST(x, t, horizon)`, `TREND(x, t)`, `INIT(x)` | `FORECAST(x, t, horizon)`, `TREND(x, t, 0)`, `INITIAL(x)` |
| `PULSE(volume, time)`, `PULSE(volume, time, interval)` | `volume / dt * PULSE(time, dt)`, `volume / dt * PULSE_TRAIN(time, dt, interval, INF)`. XMILE의 펄스는 한 스텝 안에 volume만큼을 내보낸다 |
| `RANDOM(low, high)`, `NORMAL(mean, sd)` | `RANDOM_UNIFORM(low, high)`, `RANDOM_NORMAL(-INF, INF, mean, sd)` |
| `EXPRND(mean)`, `POISSON(mean)` | `RANDOM_EXPONENTIAL(-INF, INF, 0, mean)`, `RANDOM_POISSON(-INF, INF, mean, 0, 1)` |
| `INT(x)`, `a MOD b`, `SAFEDIV(a, b)` | `x // 1`(그 수보다 크지 않은 가장 큰 정수), `MODULO(a, b)`, `ZIDZ(a, b)` |
| `TIME`, `DT`, `STARTTIME`, `STOPTIME`, `PI` | `time`, `dt`, `initial_time`, `final_time`, `PI` |

`STEP`, `RAMP`, `MIN`, `MAX`, `ABS`, `EXP`, `LN`, `LOG10`, `SQRT`와 삼각함수는 이름이 그대로다. Vensim이
XMILE로 내보낸 파일에는 시간 설정이 변수(`TIME STEP`, `FINAL TIME`)로 한 번 더 들어 있는 일이 많다.
리더는 이 변수를 빼고, 방정식에서 그 이름을 시간 설정으로 읽는다. `SAVEPER = FINAL_TIME`처럼 값이
설정과 다른 변수도 빼지만, 이때는 `skipped` 항목 `control_value`를 남긴다.

### 음수가 될 수 없는 저량 { #xmile-non-negative }

XMILE은 음수가 될 수 없는 저량을 0 이상에 머물게 한다(4.2절, 4.8.4절). `<non_negative/>`를 표시한
저량과, 모형이나 파일의 `<behavior>`가 그렇게 정한 저량이 여기에 든다(2.6절). 저량에 적힌 순서대로, 유출량마다 저량이 한 타임스텝 동안
가진 양에서 앞의 유출량이 가져가는 양을 뺀 만큼까지만 가져간다. 리더는 이 제한을 유출량의 방정식에
`MIN(방정식, 저량 / DT - 앞의 유출량)`으로 적고 유출량마다 `changed` 항목을 남긴다. 그래서 모형에
계산하는 내용이 그대로 보이고, `m.to_xmile()`은 `<non_negative/>` 없이 이 제한을 그대로 쓴다.

`<non_negative>false</non_negative>`는 저량이나 유량 하나에 대해 `<behavior>`의 기본값을 끈다.
`0`이나 `no`처럼 `true`도 `false`도 아닌 글은 표시로 보고 `skipped` 항목 `non_negative_text`를
남긴다. 파일은 반대를 뜻했을 수 있다.

- 유입량은 세지 않는다. 같은 타임스텝에 들어오는 양이 제한을 늘리지 않는다(Stella는 센다). 음수가 될 수
  있는 유입량은 전혀 제한하지 않으므로, 저량이 이 유입량 때문에 0 아래로 내려갈 수 있다. 이 항목은
  `skipped`이고, `strict=True`는 파일을 거부한다. 리더는 파일에 적힌 방정식의 형태로 판단한다. 한 방향
  유량이거나 0 이상인 숫자가 아니면 모두 음수가 될 수 있는 유입량으로 보므로, `2 + TIME`이나 상수의
  이름도 여기에 든다.
- 0보다 작은 값에서 시작하는 저량에서는, XMILE이 정한 제한이 양방향 유출량을 음수로 만든다. 이 유출량은
  저량이 0이 될 때까지 거꾸로 흘러 들어온다. 그런 유량이 채우는 음수가 될 수 없는 저량은 줄어들고, 같은
  `skipped` 항목을 받는다. 리더는 0 이상인 숫자가 아닌 초기값은 모두 0보다 작을 수 있다고 본다. 한 방향
  유출량은 0에 머문다.
- 그 자체도 음수가 될 수 없는 유출량은 `MAX(MIN(방정식, 제한), 0)`으로 쓴다.
- 음수가 될 수 없는 저량 두 개에서 나가는 유량은 두 저량이 모두 제한한다. 그런 저량 둘 사이의 유량은
  유량이 빼 가는 쪽 저량이 제한한다.
- 차원이 있는 저량은 유출량을 원소마다 제한한다. 유출량 가운데 하나라도 저량과 차원이 다르면 어느
  유출량도 제한하지 않고 `skipped` 항목을 남긴다.
- 저량에 적혀 있지만 파일에 없는 유출량은 앞의 유출량으로 세지 않는다.
- euler, RK2, RK4는 단계마다 같은 `DT`로 이 제한을 적용한다. 스스로 스텝을 정하는 방법(`rk45`, `rk23`,
  `dop853`, `radau`, `bdf`, `lsoda`)은 방정식에 `DT`가 든 모형을 실행하지 않고, 그 오류가 다른 방법을
  알려 준다. 파일이 이런 방법을 지정하면 `changed` 항목 `non_negative_method`를 남기며,
  `m.run(method="rk4")`로 실행할 수 있다.
- 저량을 줄이는 유량이 없으면 표시가 아무것도 바꾸지 않으며, 보고서에도 그렇게 적힌다.

PySD는 이런 저량을 0에 묶어 두고 유량은 그대로 둔다. 그래서 유출량이 제한되는 곳에서는 결과가 moniac과
다르다. [적합성 페이지](../conformance.md)에 그런 모형 두 개가 있다.

### 모듈 { #xmile-modules }

`<module>`은 같은 파일의 `<model>`을 가리키며, 이 모형은 `<module>`이 있는 자리에서
[moniac의 모듈](../language.md#modules-and-macros)이 된다(3.7.4절, 4.7절). 그 변수에는 `hares.births`처럼
모듈의 경로가 붙는다. `<connect to="area" from=".area"/>`는 모듈의 입력에 다른 변수의 값을 준다.
그 변수는 모듈을 담은 모형의 `area`, 루트 모형의 `.area`, 다른 모듈의 `lynxes.lynxes`처럼 쓴다. 이 입력은
그 이름을 방정식으로 하는 보조변수가 된다.

연결로 값을 받는 유량은 유량으로 남는다. 한 방향 유량이면
`MAX(area, 0)`처럼 0 이상에 머물고 `non_negative_flow` 항목을 남긴다.

`access="input"`이 있거나 연결된 보조변수는 모듈의 입력이고, `access="output"`이 있는 변수는 출력이다.
연결된 유량은 입력이 아니다. 방정식은 다른 모형의 변수를 한정된 이름으로 읽는다. 루트 모형의 변수는
`.x`, 모형 `m`의 변수는 `m.x`다. Stella가 연결을 기다리는 입력에 쓰는 것처럼 주석만 있는 방정식은
방정식이 없는 것으로 본다.

모듈이 있는 파일에서는 어떤 이름에도 밑줄 두 개가 잇달아 들어가지 않는다. moniac은 모듈의 경로를 이렇게
쓰므로, 그대로 두면 루트 모형의 `a__b`가 모듈 `a`의 요소 `b`와 구별되지 않는다. 어느 모듈도 쓰지 않는,
이름이 있는 모형은 읽지 않고 `ignored` 항목을 남긴다. 파일의 루트 모형은 하나다. 이름 없는 모형이
여럿이면 첫 번째를 읽고, 나머지는 하나마다 `skipped` 항목 `model_unnamed`를 남기고 뺀다.

| 항목 | 파일에 있는 것 |
|---|---|
| `module_resource` | 다른 파일의 모듈(`resource="other.stmx"`). moniac은 그 파일을 열지 않는다. 그 파일의 `<model>`을 모듈 이름으로 이 파일에 옮겨 넣은 뒤 다시 읽는다 |
| `module_missing` | 파일에 모형이 없는 모듈 |
| `module_sim_specs` | 자체 시뮬레이션 설정이 있는 모듈의 모형. moniac은 모든 모듈을 전체 모형의 설정으로 실행한다 |
| `connect_missing`, `connect_kind` | 한쪽 끝이 파일에 없는 연결, 표 함수나 유량이 달린 저량에 잇는 연결, 차원이 다른 변수 사이의 연결. 입력은 자기 방정식을 그대로 쓴다 |
| `input_stock`(`changed`) | 입력을 대신하며 연결된 값을 받는 저량. 보조변수로 읽는다 |
| `module_reference` | 파일의 어느 변수도 가리키지 않거나, 빠진 모듈의 변수를 가리키는 한정된 이름 |

두 모듈이 함께 쓰는 모형, 자기 모형 안에 든 모듈, 입력 하나에 두 번 잇는 연결은 위치를 밝힌
`ParseError`가 된다. 모듈은 moniac과 같이 20단계까지 중첩된다.

### 매크로 { #xmile-macros }

`<macro>`는 [moniac의 매크로](../language.md#modules-and-macros)가 된다(3.6.1절, 4.8절). `<parm>`은
매개변수, `<eqn>`은 결과, `<doc>`은 설명이 되고, `<variables>`에 든 저량, 유량, 보조변수는 호출할 때마다
복사되는 매크로의 요소가 된다. 방정식의 호출은 같은 이름의 함수보다 매크로를 먼저 뜻한다.

매크로 안의 이름은 그 매크로 안에서만 통한다. 매크로는 자기 매개변수와 변수만 읽으며, 그 밖의 이름은
오류다. 매크로에는 함수나
루트 모형 변수의 이름을 붙이지 않고, 매크로의 매개변수와 변수에는 함수, 차원, 매크로의 이름을 붙이지
않는다. 리더가 이름을 바꾸고 하나마다 항목을 남긴다. 매크로 안의 음수가 될 수 없는 저량은 모형에서처럼
유출량을 제한한다. 매크로에는 Vensim 매크로와 같은 [한도](#limits)가 있다.

moniac의 매크로가 담지 못하는 것이 있으면 매크로를 빼고 항목을 남긴다. 그 매크로를 호출하는 변수와
매크로도 `macro_call` 항목과 함께 뺀다.

| 항목 | 파일에 있는 것 |
|---|---|
| `macro_filter` | 옵션 필터(`filter="stock"`). 모형의 저량이나 유량을 모두 바꾼다 |
| `macro_namespace` | 자기 네임스페이스에 속한 매크로 |
| `macro_sim_specs` | 자체 시뮬레이션 설정이 있는 매크로 |
| `macro_overload` | 정의가 여럿인 이름. XMILE은 매개변수 개수마다 정의를 하나씩 둘 수 있다. 정의를 모두 뺀다 |
| `macro_recursive` | 직접 또는 다른 매크로를 거쳐 자기 자신을 호출하는 매크로 |
| `macro_graphical`, `macro_subscript`, `element` | 매크로 안의 표 함수, 배열, 모듈 |
| `macro_default` | 기본값이 있는 매개변수를 빠뜨린 호출. moniac의 매크로에는 기본값이 없다. 매개변수를 모두 주는 호출은 읽고, 매크로에는 `ignored` 항목 `macro_default_value`를 남긴다 |
| `macro_initial` | 저량의 초기값에서 하는 매크로 호출. moniac에서는 초기값에 매크로를 쓸 수 없다. 매크로를 호출하는 상수는 보조변수가 된다 |

인수의 개수가 다른 호출, 같은 이름의 표 함수를 뜻할 수도 있는 호출은 `ParseError`가 된다.

### 배열 { #xmile-arrays }

차원은 문서 맨 위의 `<dimensions>`에 있다. `<dim name="region">` 안에 원소마다 `<elem name="…"/>`를
적거나, `<dim name="age" size="3"/>`으로 원소 `1`, `2`, `3`을 만든다. `<dimensions>`가 있는 저량, 유량,
보조변수는 `dims`가 있는 변수가 된다. 방정식은 모든 원소에 쓰는 `<eqn>` 하나이거나, 원소마다 따로 적은
`<element subscript="north, 2">`다. 모든 원소의 값이 숫자인 보조변수는 상수로 읽는다.

방정식 안의 첨자는 변수의 차원 순서대로 적는다. 차원 이름을 적으면 그 차원이 그대로 남고, 원소 이름을
적으면 그 원소를 고른다. `*`나 `!`를 붙인 이름은 배열 함수가 계산할 차원을 표시한다.

| XMILE | moniac |
|---|---|
| `SUM(x[*])`, `SUM(x)`, `PROD(x[*])` | `SUM(x[region!])`, `PROD(x[region!])` |
| 인수가 하나인 `MIN(x[*])`, `MAX(x[*])` | `VMIN(x[region!])`, `VMAX(x[region!])` |
| `MEAN(x[*])`, `SIZE(x[*])` | `SUM(x[region!]) / ELMCOUNT(region)`, `ELMCOUNT(region)` |

`MEAN`과 `SIZE`는 자신이 없애는 차원의 원소만 센다. `x`의 원소가 2개, `y`의 원소가 3개이면
`MEAN(x[*] * SUM(y[*]))`는 2로 나눈다. `SUM(x[*] * y[region])`처럼 함수가 없애는 차원과 좌변의 같은
차원을 함께 쓴 변수는 뺀다. moniac에서는 둘의 이름이 같아 구별할 수 없다.

원소 이름의 규칙은 [Vensim 리더](#subscripts)와 같고 [한도](#limits)도 같다. 한 변수의 두 차원에 함께
있는 원소는 이름으로 고를 수 없으므로, 그런 식을 쓴 변수는 빼고 `subscript_shared` 항목으로 적는다.

moniac은 차원 전체에 대한 부분을 `moniac:part`와 `moniac:eqn` 속성으로 적는다([아래](#to-xmile)).
리더는 원소마다 그 원소의 `<eqn>`이 이 부분과 같은 식일 때만 두 속성을 쓴다. 다르면 다른 도구처럼
원소마다 그 원소의 방정식으로 읽고, 보고서에 `moniac_part` 항목을 적는다.

아래의 [확인 단계](#checklist)는 XMILE 모형에도 그대로 쓴다. 숫자는 Stella가 CSV 파일로 내보낸 실행
결과와 비교한다.

## 한도 { #limits }

파일에 무엇이 들어 있든, 읽기는 파일이 적은 대로 계산하는 모형으로 끝나거나 무엇이 잘못됐는지 알리는
`ParseError`로 끝난다. 두 리더는 같은 숫자로 센다. 파일이 아래 한도 가운데 하나라도 넘으면 그 크기의
목록을 만들기 전에 읽기를 거부한다.

| 한도 | 세는 것 |
|---|---|
| 100,000 | 차원 하나의 원소 |
| 200,000 | 파일 하나에 있는 모든 차원의 원소를 합친 수 |
| 20,000 | Vensim 파일에서 변수 하나의 부분. 그 변수의 정의를 모두 합쳐 센다. 원소별 방정식과, 리더가 부분 범위에 대한 함수를 풀어 쓴 항이 여기에 든다 |
| 100,000 | Vensim 파일에서 변수 하나의 목록에 있는 숫자. XMILE 파일에서는 변수 하나의 `<element>` |
| 1,000,000 | 변수 하나의 원소 수. 모든 차원을 곱한 값이다 |
| 16 | 변수 하나의 차원 수. 방정식에서 변수 하나에 붙인 첨자의 수도 같다 |
| 50,000 | Vensim 리더가 원소별로 풀어 쓰는 양. 파일 전체를 합쳐 센다. 풀어 쓴 방정식과 항에 든 이름, 숫자, 부호, 호출을 세고, 방정식과 항마다 1을 더한다. `SMOOTH`(하나)나 `DELAY3`(셋)처럼 숨은 저량이 있는 함수는 숨은 저량마다 3을 더한다. 매크로 호출에는 3과 매크로에 든 것을 더한다 |
| 2,000,000 | Vensim 파일의 목록이 변수에 주는 숫자. 파일 전체를 합쳐 센다 |
| 5,000,000 | 리더가 파일에 없는데도 쓰는 글자를 파일 전체에서 센 수. 이름은 처음 32자 다음의 글자만 센다. 원소마다 이름을 다시 쓸 때, 이름을 두 번 쓸 때(마지막 줄), 매크로 때문에 이름을 쓸 때마다 센다. 32자까지의 이름은 여기에 들지 않는다. 매크로에서는 출력마다 다시 쓰는 호출의 인수도 세고, 매크로에 든 단위와 설명, 수의 처음 32자리 다음 숫자도 출력마다 센다. 매크로와 이름이 같은 변수의 설명은 매크로의 설명이기도 하므로 두 번 센다. 출력이 99개이면 이 설명은 25,000자까지 쓸 수 있다. 이름, 단위, 설명을 짧게 하거나 매크로의 출력을 줄인다 |
| 11 | 번호 범위 `(a1-a99999999999)`에 쓴 숫자의 자릿수 |
| 100 | 범위 안에 범위가 든 깊이. 자기 자신 안에 든 범위도 오류다 |
| 1000 | 파일 하나의 매크로. Vensim 파일에서는 콜론 뒤의 출력도 매크로 하나로 센다 |
| 100 | 매크로의 매개변수. XMILE 매크로에서는 `<parm>`, Vensim 매크로에서는 매크로를 여는 줄에 있는 입력과 출력에 리더가 더한 매개변수까지 합친 것 |
| 20 | 매크로가 매크로를 호출하며 이어지는 단계 |
| 300,000 | Vensim 리더가 매크로 때문에 파일에 없는데도 쓰는 변수, 이름, 수, 연산자. 출력마다 만드는 매크로에 든 것, 출력마다 다시 쓰는 호출의 인수, 호출에 더하는 모형의 변수를 센다. XMILE 매크로는 결과가 하나뿐이므로 XMILE 리더는 이런 사본을 만들지 않는다 |
| 80과 250 | 방정식 하나가 중첩된 단계(함수 호출, `IF` 안의 `IF`, 연산 안의 연산, 값 앞의 부호. 없어도 뜻이 같은 괄호는 세지 않는다)와, `a + b + c + …`처럼 한 줄로 이은 항의 수. 방정식 전체에서 이름이나 숫자 하나에 이르는 길에 놓인 단계와 항은 합쳐서 250까지다. 이때 함수 안의 한 단계는 항 두 개로, 차원에 대한 함수(`SUM`, `VECTOR SELECT`) 안의 한 단계는 항 다섯 개로 센다. 더 긴 방정식은 변수 여러 개로 나눈다 |
| 20,000 | 리더가 두 번째로 쓰는 항. 파일 전체를 합쳐 센다. moniac이 인수를 두 번 적어야 하는 함수에서 생긴다. 초기값이 없는 XMILE의 `DELAY`, `DELAYN`, `SMTHN`(`DELAY(x, t)`는 `DELAY_FIXED(x, t, INITIAL(x))`가 된다)과 값에 선택을 곱하는 Vensim의 `VECTOR SELECT`가 그렇다. 항이 일곱 개 이하인 인수는 세지 않는다. 긴 인수는 별도 변수로 만든다 |

끝에서 둘째 줄의 숫자를 지킨 파일은 moniac을 부르는 프로그램의 호출이 이미 150단계 깊어도 컴파일되고
실행된다. 지원하는 모든 파이썬 버전에서 그렇다. 호출이 그보다 더 깊으면 이런 모형을 읽거나 쓰거나
실행할 때 그 사실을 알리는 moniac의 오류가 나고, 파이썬의 `RecursionError`는 나지 않는다.

`m.to_xmile()`에는 한도가 따로 있다. XMILE에는 `INTEGER`, `XIDZ`, `ZIDZ`, `PULSE(시작, 폭)`, 연쇄
비교(`a < b < c`)를 인수를 한 번만 적어 나타낼 함수가 없어서, 이들은 인수를 두세 번 적어 쓴다. 문서
하나가 이렇게 되풀이하는 글자는 1,000,000자까지이고, 넘으면 `to_xmile()`이 `ModelError`를 낸다.
되풀이되는 인수를 별도 변수로 만들거나 모형을 JSON으로 저장한다.

매크로 호출이 복사하는 양에는 모형의 한도([SEM-MACRO-3](../spec/semantics.md#SEM-MACRO-3))가 그대로
적용된다. 이 한도를 넘는 Vensim 파일은 읽을 때 `ParseError`가 난다. 평활과 지연 함수가 한 모형에 더하는 숨은
요소는 20,000개까지다([FN-STATE-2](../spec/functions.md#FN-STATE-2)). `DELAY3`은 부분마다 일곱 개를
더하므로, 그런 부분이 2900개인 파일은 읽히지만 첫 실행이 변수와 함수를 밝힌 `ModelError`로 멈춘다.

작은 파일도 이 한도에 이를 수 있고, 그때는 읽을 때보다 처음 실행할 때 시간과 메모리가 더 든다. 아래는
한도 하나에 이른 2~50KB 크기의 파일을 애플 노트북에서 측정한 값이다.

| 한도에 이른 것 | 읽기 | 첫 실행 |
|---|---|---|
| 풀어 쓴 양 50,000: 범위를 숫자로 쓴 부분 8000개 | 0.2초 | 1.5초, 340MB |
| 풀어 쓴 양 50,000: 저량의 부분 16,000개 | 0.4초 | 2.2초, 600MB |
| 숨은 요소 20,000개(FN-STATE-2): `DELAY3`이 하나씩 있는 부분 2800개 | 0.1초 | 1.3초, 530MB |
| 풀어 쓴 양 50,000: 방정식이 긴 부분 2300개 | 0.5초 | 2.8초, 360MB |
| 부분 범위에 대한 합 하나의 항 20,000개 | 0.4초 | 2.6초, 240MB |
| 목록의 숫자 1,000,000개 | 0.8초 | 0.3초, 310MB |
| 호출이 복사하는 이름, 수, 연산자 300,000개(SEM-MACRO-3), 짧은 방정식 58,000개 | 0.01초 | 1.8초, 500MB |
| 같은 개수, 긴 방정식 620개 | 0.04초 | 5.0초, 280MB |
| 호출이 복사하는 변수 100,000개(SEM-MACRO-3) | 0.03초 | 2.4초, 910MB |
| 출력마다 만드는 매크로의 300,000개 | 0.6초, 1MB | 더 들지 않는다. 모형의 JSON은 12MB다 |
| 되풀이해 쓰는 인수의 300,000개 | 2.9초, 20MB | 4.9초, 300MB |
| 호출에 더하는 인수의 300,000개 | 0.3초, 3MB | 2.5초, 190MB |
| 매개변수를 99개씩 더한 매크로 1000개 | 0.7초, 50MB | 더 들지 않는다 |
| 설명 5,000,000자 | 0.06초, 1MB | 더 들지 않는다. 모형의 SD-Markdown은 5MB, JSON은 6MB다 |

SD-Markdown 문서도 이만큼 들 수 있다. `module NAME from "ID"` 줄로 사본 안에 사본을 넣으면 1.1KB
문서가 [LANG-MOD-8](../spec/language.md#LANG-MOD-8)의 한도 안에서 요소를 약 80,000개 만든다. 이런
문서를 읽는 데는 1.1초와 110MB가, 처음 실행하는 데는 3~4초와 최대 860MB가 든다.

첫 실행에 드는 메모리의 대부분은 파이썬의 컴파일러가 쓰고, 컴파일이 끝나면 풀린다. 모르는 사람의 모형을
실행하는 서버라면 메모리 한도를 둔 프로세스에서 실행마다 따로 돌리는 것이 좋다.

어디서 읽은 모형이든, 모형에는 한도가 네 가지 더 있다. 차원이 있는 변수가 담는 값은 변수마다 원소
하나에 하나씩 세어 모두 합쳐 2,000,000개까지다([SEM-DIM-8](../spec/semantics.md#SEM-DIM-8)). 변수
하나하나가 위 표의 한도를 지켜도 합계는 이 한도를 넘을 수 있고, 그때는 모형을 처음 실행할 때 오류가 난다.
변수 하나의 차원은 16개까지이고, 방정식의 한 표현식에서 만나는 차원도
16개까지다([SEM-DIM-9](../spec/semantics.md#SEM-DIM-9)). 방정식 하나가 한 번에 계산하는 숫자는
10,000,000개까지다([SEM-DIM-7](../spec/semantics.md#SEM-DIM-7)). 또한 한 번의 실행이 저장하는 값은
100,000,000개까지이며([SEM-RUN-5](../spec/semantics.md#SEM-RUN-5)), 이보다 많으면 `saveper`를 키운다.

`SAVEPER = INF`처럼 실행이 셀 수 없는 시간 설정은 실행할 때 그 설정의 이름을 알리는 오류가 난다([SEM-TIME-7](../spec/semantics.md#SEM-TIME-7)). `TIME STEP = 0`은 적힌 대로 읽고,
실행할 때 오류로 알린다.

## XMILE 쓰기 { #to-xmile }

`m.to_xmile`은 모형을 XMILE 1.0으로 쓴다. Stella를 비롯한 다른 도구에서 읽을 수 있다.

```python
m.to_xmile("population.xmile")          # 파일을 쓰고 텍스트를 돌려준다
print(m.to_xmile()[:38])                # <?xml version="1.0" encoding="utf-8"?>

back = mn.read_xmile("population.xmile", strict=True)
(back.run() - df).abs().max().max()     # 0.0
```

같은 모형은 언제나 같은 텍스트가 되므로 파일을 버전 관리에 넣을 수 있다. `to_xmile()`이 쓴
문서를 다시 읽으면 결과가 같다. 그렇게 쓸 수 없는 모형이면 무엇을 바꿔야 하는지 알리는 `ModelError`가
난다. 차원이 있는 모형은 변수와 방정식, 값까지 같다. XMILE에 담을 수 있는 것은 moniac 모형보다 적다.
나머지는 다음과 같이 된다.

| 모형에 있는 것 | XMILE 파일에서 |
|---|---|
| XMILE에 없는 함수. `TANH`, `QUANTUM`, `PULSE_TRAIN`, `NPV`, `SAMPLE_IF_TRUE`, 범위가 있는 `RANDOM_NORMAL` 등 | moniac의 이름 공간에 `moniac.TANH(x)`처럼 쓴다. 머리말에 `<options namespace="std, moniac"/>`를 선언한다. moniac은 다시 읽고, 다른 도구는 모르는 함수라고 알린다 |
| `PULSE`, `XIDZ`, `ZIDZ`, `LOG(x, base)`, `INTEGER` | `IF … THEN … ELSE`와 표준 함수로 풀어 쓴다. 어느 도구에서나 같은 값이 나온다. 일부는 인수를 두 번 적으며, 문서 하나가 이렇게 되풀이하는 글자는 1,000,000자까지다([한도](#limits)) |
| 연쇄 비교 `a < b < c` | `(a < b) AND (b < c)`. XMILE은 `a < b < c`를 `(a < b) < c`로 읽는다 |
| 컴파일되지 않는 모형: 정의가 없는 이름, 인수 개수가 틀린 함수 | 아무것도 쓰기 전에 컴파일러의 오류가 난다 |
| 방정식 안의 표(`WITH_LOOKUP`) | 표 함수. 더 긴 방정식 안에 든 표에는 `<변수>_table`이라는 이름을 붙인다 |
| `INTEG(rate, initial)`로 쓴 저량 | 저량 하나와 `<저량>_net_flow`라는 유량 하나 |
| 식으로 계산하는 상수 | `moniac:kind="const"` 속성이 붙은 보조변수. 다른 도구는 이 속성을 무시한다 |
| 값이 있는 자료 변수 | 보조변수. 숫자 하나이거나 시간의 표 함수다. 실행할 때 값을 받는 자료 변수는 오류다 |
| 저장 간격 | `<sim_specs>`의 `moniac:saveper` 속성 |
| 라벨, 참고 문헌, 사고실험, 구조도 배치 | 쓰지 않는다. XMILE에는 둘 자리가 없고, 파일에 `<views>`도 없다. 다른 도구가 구조도를 새로 그린다 |
| 파이썬 함수(`mn.vectorize`) | 오류. SD-Markdown 언어로 쓴 것만 내보낸다 |
| [차원](../language.md#dimensions) | `<dimensions>`와 배열 변수. 차원이 있는 변수에는 `population[region]`처럼 첨자를 적고, 표시한 첨자는 `SUM(population[*])`처럼 `*`로 쓴다. `VMIN`과 `VMAX`는 인수가 하나인 `MIN`과 `MAX`가 된다 |
| 변수의 부분별 값과 방정식 | 원소마다 `<element>` 하나. 차원 전체에 대한 부분은 원소마다 풀어 쓰고, 그 첫 원소에 moniac이 가진 형태를 `moniac:part`와 `moniac:eqn` 속성으로 적는다. 다른 도구는 이 속성을 무시한다 |
| XML 문서에 쓸 수 없는 문자. 탭과 줄바꿈을 뺀 제어 문자 등 | 그 문자를 알리는 오류. JSON(`m.save("model.json")`)에는 모든 문자를 쓸 수 있다 |
| `ELMCOUNT` | `moniac.ELMCOUNT(region)` |
| 대소문자나 빈칸, 밑줄만 다른 두 이름(`a_b`와 `a__b`) | 오류. XMILE은 둘을 구별하지 않는다 |
| XMILE이 스스로 쓰는 이름의 변수. `pi`, `dt`, `starttime`, `time_` 등 | 그대로 쓴다. 다만 어느 방정식이 XMILE의 그 이름도 함께 쓰면 읽는 프로그램이 둘을 혼동하므로, 변수 이름을 바꾸라는 오류가 난다. `time__step`처럼 시간 설정의 이름이면 언제나 오류다. 루트 모형, 각 모듈의 모형, 각 매크로를 따로 검사하며, 저마다 그 안에 쓴 이름과 방정식을 본다. 루트 모형의 이름은 모든 방정식과 비교한다 |
| `MIN_`, `ABS_`, `THEN`, `MOD`처럼 XMILE의 함수나 낱말과 이름이 같은 매크로 | 매크로 이름을 바꾸라는 오류. 읽는 프로그램은 같은 이름의 함수보다 문서의 매크로를 먼저 부르는데, XMILE에서 `MIN_`과 `MIN`은 같은 이름이다 |
| 값이 셋 이상인 `MIN`과 `MAX`, 잇달아 쓴 부호 두 개, 연산자 옆의 `not` | `MIN(a, MIN(b, c))`, `-(-a)`, `(NOT (a > b)) * c`. XMILE을 읽는 프로그램은 모두 이 식을 똑같이 묶는다 |
| 바깥 함수가 없애는 차원을 안쪽 함수가 쓰는 `SUM(x[r!] * SUM(m[r, k!]))` | 오류. XMILE로는 그 차원이 어느 함수의 것인지 나타낼 수 없다. 안쪽 함수를 별도 변수로 만든다 |
| XMILE로 쓰면 [리더의 한도](#limits)보다 깊게 중첩되는 방정식 | 오류. 방정식의 일부를 별도 변수로 만든다 |
| [모듈](../language.md#modules-and-macros) | 모듈마다 `<model>` 하나. 모형 이름은 파일의 다른 모형과 겹치지 않게 짓고, 모듈의 첫 요소가 있는 자리에 그 이름의 `<module>`을 둔다. 모형에 다른 이름이 필요하면 `moniac:name`에 모듈의 이름을 적고, `moniac:inputs`와 `moniac:outputs`에 포트의 순서를 적는다. 입력과 출력에는 `access`를 붙인다. 방정식이 다른 모형의 변수 하나인 입력에는 `<connect>`를 쓰고, 그 밖의 입력은 시간이나 `PI`인 것도 자기 방정식을 그대로 쓴다. 다른 모형의 변수는 `.x`나 `m.x`처럼 한정된 이름으로 쓴다 |
| 한 모듈의 저량과 다른 모듈을 잇는 유량 | 오류. XMILE의 저량에는 같은 모형의 유량만 이을 수 있다 |
| [매크로](../language.md#modules-and-macros) | `<parm>`, 결과를 담은 `<eqn>`, `<variables>`에 든 저량, 유량, 보조변수로 된 `<macro>`. 자기 표 함수(`WITH_LOOKUP`)가 있는 매크로나 매개변수를 `f(x)`처럼 표 함수로 부르는 매크로는 오류다. XMILE의 매크로에는 moniac이 다시 읽을 수 있는 표 함수를 담을 수 없다. 매개변수를 `LOOKUP_INVERT(f, x)`처럼 함수에 넘기기만 하는 매크로는 그대로 쓴다 |

## 모형을 PySD로 넘기기 { #pysd }

[PySD](https://pysd.readthedocs.io/)는 Vensim과 XMILE 모형을 파이썬에서 실행한다. `m.to_pysd()`는
모형을 XMILE로 쓰고 PySD가 그것을 읽게 한다. PySD의 XMILE 리더가 실행할 수 있는 모형이라면 두 구현의
결과를 비교할 수 있다. 추가 설치
항목 `interop`이 필요하다.

```bash
pip install "moniac[interop]"
```

```python
theirs = m.to_pysd().run()
ours = m.run(method="euler")            # PySD는 오일러 방법으로 적분한다
(theirs[ours.columns] - ours).abs().max().max()    # 0.0
```

PySD의 XMILE 리더는 XMILE 함수 가운데 일부만 실행한다. moniac 이름 공간의 함수는 모두 모르고, PySD
3.15에는 XMILE 함수인 `LOG10`, `MOD`(`MODULO`와 `%`), `RANDOM`(`RANDOM_UNIFORM`), `NORMAL`(`RANDOM_NORMAL`),
`EXPRND`(`RANDOM_EXPONENTIAL`), `POISSON`(`RANDOM_POISSON`)과 이름 `INF`도 없다. 이런 함수를 쓰는 모형은
PySD를 부르기 전에 그 이름을 밝힌 `ModelError`가 난다. `VMAX(m[r, k!])`처럼 차원이 남는 `VMIN`과
`VMAX`도 마찬가지다. PySD는 이것을 숫자 하나로 계산한다. XMILE의 `DT`, `STARTTIME`, `STOPTIME`을 PySD는
`time_step`, `initial_time`, `final_time`이라고 부르므로 `m.to_pysd()`는 PySD의 이름을 쓰고, 원주율은
숫자로 쓴다.

둘 다 실행할 수 있는 모형이라면 결과가 같다. 예외는 파이썬의 산술에서 오는 두 가지다. moniac이 무한대를
계산하는 곳(`x = 0`일 때의 `1 / x`나 `x ** -1`)에서 PySD는 `ZeroDivisionError`나 `OverflowError`로
멈춘다. 음수를 정수가 아닌 수로 거듭제곱하면 PySD에서는 복소수가 되고 moniac에서는 숫자가 아닌 값(NaN)이
된다.

결과를 같게 하려고 `m.to_pysd()`는 일부 방정식을 `m.to_xmile()`과 다른 형태로 쓴다. 숫자로 쓴 비교는
`IF … THEN 1 ELSE 0`이 된다. 방정식 안의 `VMIN`과 `VMAX`는 `<변수>_vmax` 같은 별도 변수가 되고, `ramp`나
`int`처럼 PySD의 함수와 이름이 같은 표 함수는 `<이름>_table`이 된다. 그래서 PySD의 결과에는 moniac의
결과보다 열이 많을 수 있다. `time__step`처럼 PySD가 시간 설정으로 읽을 이름의 변수가 있으면
`ModelError`가 난다.

차원이 있는 모형도 PySD로 넘길 수 있고, 결과의 열 이름(`population[north]`)도 같다. PySD는 차원과 원소의
이름을 자신이 만드는 파이썬 프로그램에 써 넣는데, 차원 이름은 이스케이프하지 않는다. 그래서 moniac은 ASCII
영문자, 숫자, 밑줄로만 되어 있고 숫자로 시작하지 않는 이름만 넘긴다. 원소 `0-14`처럼 그 밖의 이름이 있는
모형에서는 `m.to_pysd()`가 그 이름들을 밝힌 `ModelError`를 낸다. PySD 3.15는 차원 이름의 밑줄을 빈칸으로
읽고 그 뒤에는 그 차원을 찾지 못한다. 그래서 차원 이름에는 영문자와 숫자만 쓴다(`age_group` 대신
`AgeGroup`).

PySD가 문서를 읽다가 오류를 내면 `m.to_pysd()`는 그 종류와 첫 줄을 담은 `ModelError`를 낸다. 변수 이름이
`component`처럼 PySD 프로그램 자체의 이름과 겹칠 때가 그렇다. PySD의 오류는 `__cause__`에 들어 있다. PySD는 배열 저량의 방정식을 저량 자체에서
읽으므로, 그런 저량의 초기값은 `<저량>_initial`이라는 변수에 담아 넘긴다.

JSON 형식의 모형이 받는 것보다 깊거나 긴 방정식은 PySD에 넘기기 전에 `ModelError`가 난다
([IR-DOC-5](../spec/ir.md#IR-DOC-5)). 중첩이 100단계를 넘거나 항이 250개를 넘는 방정식이다.

모듈이나 매크로가 있는 모형은 PySD에 넘기지 않는다. PySD(3.15)의 XMILE 리더는 파일의 `<model>`을 모두
하나로 합치고 `<module>`과 `<connect>`를 무시하며 `<macro>`를 읽지 않는다. 모듈의 입력이 자기 방정식을
그대로 쓰므로 PySD는 알리지 않고 다른 모형을 실행하며, 한정된 이름(`a.x`)이나 매크로 호출은 PySD의 오류가
된다. `m.to_pysd()`는 그 모듈과 매크로를 밝힌 `ModelError`를 낸다. 이런 모형은 moniac으로 실행하거나,
다른 도구를 위해 `m.to_xmile()`로 쓴다.

PySD가 문서를 읽는 시간은 PySD에 달려 있다. PySD 3.15에서는 `SMOOTH`, `SMOOTH3`, `DELAY1`, `DELAY3` 안에
이런 함수를 다시 넣을 때마다 시간이 두 배 넘게 늘어난다. 12단계를 중첩한 방정식은 5.5초와 0.4 GB가 들었고,
15단계는 2 GB를 넘었다. moniac은 이런 방정식을 바로 실행한다. 단계마다 변수를 하나씩 두면 PySD도 60단계를
0.1초에 읽는다.

PySD는 문서를 파이썬 프로그램으로 옮긴다. 모형은 사람들이 주고받는 텍스트이므로, moniac은 PySD에 변수와
방정식, 단위만 넘기고 설명과 레이블, 제목은 넘기지 않는다. 사람이 적은 글이 프로그램에 들어가지 않게
하기 위해서다. `m.to_xmile()`로 쓰는 파일에는 설명과 제목이 그대로 들어간다.

## 가져온 모형 확인하기 { #checklist }

실행된다고 해서 확인을 마친 모형은 아니다. 결과를 쓰기 전에 아래 단계를 차례로 밟는다.

**1. 시간 설정.** Vensim의 제어판과 비교한다. `.mdl` 파일에는 적분 방법이 없다. Vensim 모형이 다른 방법을
썼다면 그 방법으로 바꾼다(`m.method = "rk4"`나 `m.run(method="rk4")`). XMILE 파일에는 적분 방법이 적혀
있고, moniac은 그 방법을 쓴다.

```python
m.start, m.stop, m.dt, m.saveper, m.time_unit, m.method   # (0.0, 50.0, 0.25, 0.25, 'Year', 'euler')
```

**2. 단위.** `m.check()`는 문제의 목록을 돌려주고, `[]`이면 단위가 맞는다. `Year`, `Dmnl` 같은 Vensim의
단위 이름은 적힌 그대로 남는다.

```python
m.check()                        # []
```

**3. 저량과 유량.** `INTEG(births - deaths, ...)`의 첫 인자가 이름 붙은 변수의 합이나 차이면
moniac은 그 변수를 유량으로 바꾼다. 단, 각 변수가 한 방향으로 저량 하나에만 들어가야 한다. `INTEG` 안에 더
긴 식이 있는 저량은 그 식을 그대로 간직한다. 실행은 되지만, 구조도에는 유량 파이프 없이 저량만
보인다. 이런 변화율을 유량으로 보고 싶으면 가져오기 전에 Vensim에서, 또는 moniac에서 `m.flow`로 따로
이름을 붙인다.

XMILE 파일에서는 저량이 자기 유량을 적고(`<inflow>`, `<outflow>`), 모형도 그대로 간직한다.
SD-Markdown으로 저장하면 이 연결을 유량의 끝으로 쓰고(`flow out: a -> b`), 다시 읽은 모형은 연결이
같다. 반면 SD-Markdown으로 쓸 형식이 없고 빼면 숫자가 달라지는 것이 세 가지 있다. 두 저량이 같은
쪽에서 가리키는 유량, 종류가 `extrapolate`인 표 함수, 두 범위에 모두 속한 원소에 대해 정의한
변수(부분 범위에 대해 쓴 `z[sub] = …`)다. 이 가운데 하나라도 있는 모형에서는 `m.to_markdown()`과
`m.save("model.md")`가 해당 요소의 이름을 알리는 `ModelError`를 낸다. 이런 모형은 모든 것을 그대로
담는 JSON으로 저장한다(`m.save("model.json")`).

**4. 피드백 루프.** 모형에 알려진 루프와 비교한다.

```python
m.loops()[["type", "path"]]      # births를 지나는 R1, deaths를 지나는 B1
```

**5. 숫자.** Vensim의 실행 결과를 시간이 아래로 흐르는 탭 구분 파일로 내보내고, 같은 모형을 moniac에서
실행한 결과와 비교한다. 적분 방법과 `dt`가 같으면 반올림 오차 안에서 일치해야 한다.

```python
import re

import pandas as pd


def compare_with_vensim(model, path):
    """moniac 실행과 Vensim 내보내기(탭 구분, 시간이 아래로)의 적합도 통계량."""
    vensim = pd.read_csv(path, sep="\t", index_col=0)
    vensim.columns = [re.sub(r"\W+", "_", c.strip().strip('"')).strip("_") for c in vensim.columns]
    return mn.fit_table(model.run(), vensim)[["n", "rmse", "mape"]]
```

`compare_with_vensim(m, "population.tab")`은 양쪽에 다 있는 변수마다 한 행을 돌려준다. 난수 함수는
예외다. moniac과 Vensim이 뽑는 수가 다르므로, 실행 하나씩이 아니라 여러 실행의 평균을 비교한다.

**6. 모형 파일.** 모형을 SD-Markdown으로 저장한다. 이제부터는 `.md` 파일이 모형이다.

```python
m.save("population.md")
```

SD-Markdown이 담지 못하는 모형은 저장하지 않는다. `save()`가 해당 요소의 이름과 할 일을 알리는
`ModelError`를 낸다. `#/year`나 `1/(year`처럼 다시 읽으면 같은 단위가 되지 않는 단위가 그런 경우다.
이 언어는 단위의 대괄호 안에 `[`, `]`, `#`를 쓸 수 없고, 단위의 괄호는 닫혀야 한다. 단위를 바꾸거나
모형을 JSON으로 저장한다(`m.save("population.json")`). JSON과 `m.to_xmile()`은 이런 단위를 그대로
담는다.

다시 읽어서 같은 결과가 나오는지 확인한다.

```python
again = mn.load("population.md")
(again.run() - df).abs().max().max()    # 0.0
```

그다음 Vensim에 없던 것을 채운다. `title`과 `description`, 영어와 한국어 `labels`, `references`,
사고실험이다([SD-Markdown 레퍼런스](../language.md)의 '머리말' 절). Vensim의 구조도 배치는 가져오지
않는다. [스튜디오](studio.md)에서 변수를 배치하고 그 배치를 모형 파일 옆에 저장한다.
