# 모형 IR

IR 버전 0.2.

이 페이지는 영어 명세 [Model IR](https://voidmain443.github.io/moniac/spec/ir/) 페이지의
번역이다. 영어 원문과 번역이 다르면 영어 원문을 따른다.

모형을 쓰는 방법은 파이썬 API, SD-Markdown, Vensim 변환기로 여러 가지지만, 어느 방법으로 쓰든 같은
중간 표현(IR)이 나온다. IR은 모형의 설정과 요소로 이루어지며, 요소의 식은 식 트리다. moniac은 IR을
검사하고 실행하며, JSON으로 쓰고 다시 읽는다. 쓸 때는 `m.save("model.json")`이나
`m.to_ir().to_json()`을, 읽을 때는 `mn.read_json`이나 `mn.from_ir`을 쓴다. 이 페이지는 그 JSON 형식을 정한다. `moniac.ir`의 파이썬
클래스도 같은 필드를 같은 이름으로 가진다([API 레퍼런스](../reference/ir.md)).

이 형식의 JSON 스키마(JSON Schema 2020-12)는 [`ir-schema.json`](ir-schema.json)으로 공개한다. 이
파일은 패키지의 `src/moniac/ir/schema.json`과 같고, `mn.ir.schema()`가 그 내용을 돌려준다.

## 문서 { #the-document }

**IR-DOC-1**{ #IR-DOC-1 } JSON 형식의 모형은 스키마를 통과하는 JSON 객체 하나다. moniac이 쓰는 문서는
모두 스키마를 통과하며, moniac 라이브러리에 있는 모든 모형의 IR도 마찬가지다.

| 키 | 필수 | 뜻 |
|---|---|---|
| `moniac_ir` | 예 | IR 버전. `MAJOR.MINOR` 형식이다([IR-VER-1](#IR-VER-1)) |
| `name` | 예 | 모형의 이름 |
| `settings` | 예 | 시뮬레이션 설정([설정](#settings)) |
| `elements` | 예 | 요소. 정의한 순서대로 나열한다([요소](#elements)) |
| `meta` | 아니요 | JSON 값으로 된 그 밖의 정보. 모형 파일의 머리말(제목, 설명, 표시 이름, 참고 문헌, 사고실험)에서 `id`, `time`, 설정 키를 뺀 것이다 |
| `dims` | 아니요 | 모형의 이름 있는 차원([차원](#dimensions)). 차원이 없는 모형에는 없다 |
| `modules` | 아니요 | 모형의 모듈([IR-MOD-1](#IR-MOD-1)). 모듈이 없는 모형에는 없다 |
| `macros` | 아니요 | 모형의 매크로([IR-MOD-3](#IR-MOD-3)). 매크로가 없는 모형에는 없다 |

**IR-DOC-2**{ #IR-DOC-2 } moniac은 문서를 한 가지 모양으로만 쓴다. 그래서 모형이 바뀐 곳에서만 텍스트가
바뀐다. 키는 정렬하고, 들여쓰기는 공백 두 칸이며, 식 하나, 점 목록 하나, 이름 목록 하나는 각각 한
줄에 쓴다. 기본값인 필드는 쓰지 않고, 텍스트는 이스케이프 없이 UTF-8로 쓰며, 끝에 줄바꿈을 둔다.
숫자는 다시 읽었을 때 같은 배정밀도 실수가 되는 파이썬의 가장 짧은 표기로 쓰며, 이 표기는 어느
플랫폼에서나 같다.

**IR-DOC-3**{ #IR-DOC-3 } moniac이 쓴 문서를 읽으면 같은 IR이 나오고, 그 IR로 만든 모형은 원래 모형과
같은 결과를 낸다. SD-Markdown에서 읽은 모형을 다시 SD-Markdown으로 쓰면
[LANG-LIMIT-1](language.md#LANG-LIMIT-1)의 한계 안에서 IR이 같다.

**IR-DOC-4**{ #IR-DOC-4 } 숫자는 JSON 숫자로 쓴다. JSON이 담을 수 없는 값은 문자열 `"Infinity"`,
`"-Infinity"`, `"NaN"`으로 쓴다. 요소의 값과 점의 값은 무한대일 수는 있지만 NaN일 수는 없다
([LANG-LEX-7](language.md#LANG-LEX-7)). 이런 NaN이 든 문서로 모형을 만들면 오류다. 식 안의 정수 리터럴은
`2`처럼, 소수 리터럴은 `2.0`처럼 소수점을 넣어 쓰며, 둘의 값은 같다.

**IR-DOC-5**{ #IR-DOC-5 } 문서의 식은 100단계까지 중첩할 수 있다. 함수 호출, 조건식, 부호, 연산이 서로의
안에 들어 있는 것이 중첩이다. 식 전체에서 이름이나 숫자 하나에 이르는 길의 항은 250개까지다.
`a + b + c`처럼 이어진 항은 하나씩 세고, 호출과 조건식은 둘로, 차원에 대한 함수는 다섯으로 센다.
이보다 깊은 식이 든 문서로 모형을 만들면 오류이고, `m.save("model.json")`은 그런 식을 쓰지 않고
거부한다.

### 값 { #values }

| 값 | 형식 |
|---|---|
| `number` | JSON 숫자, 또는 문자열 `"Infinity"`, `"-Infinity"`, `"NaN"` 가운데 하나 |
| `text` | 문자열, 또는 `{"en": "Debt", "ko": "부채"}`처럼 언어 코드에서 문자열로 가는 객체 |
| `identifier` | 요소의 이름. NFKC로 정규화한 파이썬 식별자다([LANG-LEX-5](language.md#LANG-LEX-5)). 밑줄 두 개로 시작하는 이름은 확장된 IR의 숨은 요소에만 쓴다 |
| `points` | 숫자 쌍 `[x, y]`의 목록 |

## 설정 { #settings }

**IR-SET-1**{ #IR-SET-1 } 설정에는 시간 격자와 적분 방법이 들어 있다. 그 뜻은
[LANG-SET-3](language.md#LANG-SET-3)과 [시뮬레이션 규칙](semantics.md)이 정한다.

| 키 | 필수 | 뜻 |
|---|---|---|
| `start` | 예 | 처음 시각 |
| `stop` | 예 | 마지막 시각 |
| `dt` | 예 | 타임스텝 |
| `saveper` | 아니요 | 저장하는 시각 사이의 간격. 없으면 매 타임스텝에 저장한다 |
| `method` | 예 | 적분 방법. `euler`, `rk2`, `rk4`, 또는 `rk45` 같은 적응형 적분기 |
| `time_unit` | 아니요 | 시간 단위. 예: `year` |

## 요소 { #elements }

**IR-ELEM-1**{ #IR-ELEM-1 } 요소(스키마의 `element`)는 `name`과 `kind`가 있는 객체다. 다른 필드는 종류에
따라 다르며, 해당하지 않는 필드는 쓰지 않는다. 유량과 보조변수에는 `equation`이, 상수에는 `value`나
`equation`이, 표 함수에는 `points`가 있다.

| 필드 | 종류 | 뜻 |
|---|---|---|
| `name` | 모두 | 요소의 이름. 모형 안에서 하나뿐이다 |
| `kind` | 모두 | `stock`(변화율을 적분하는 값), `flow`(한 저량을 비우고 다른 저량을 채우는 변화율), `aux`(매 타임스텝 계산하는 보조변수), `const`(상수), `lookup`(표 함수), `data`(시계열) 가운데 하나 |
| `equation` | 저량, 유량, 보조변수, 상수 | 유량이나 보조변수의 식, 저량의 초기값, 계산된 상수의 식 |
| `rate` | 저량 | 직접 준 저량의 순변화율(`INTEG(rate, initial)`로 쓴 것). 없으면 유량이 변화율을 정한다. 확장된 IR에서는 모든 저량에 있다 |
| `value` | 상수 | 상수의 값. 실행할 때 바꿀 수 있다 |
| `unit` | 모두 | 쓴 그대로의 단위. 예: `people/year` |
| `doc` | 모두 | 설명(`text`) |
| `label` | 모두 | 표시 이름(`text`) |
| `source` | 유량 | 유량이 비우는 저량. 모형 밖에서 들어오는 유량에는 없다 |
| `target` | 유량 | 유량이 채우는 저량. 모형 밖으로 나가는 유량에는 없다 |
| `inflows` | 저량 | 저량 쪽에서 적은, 이 저량을 채우는 유량 |
| `outflows` | 저량 | 저량 쪽에서 적은, 이 저량을 비우는 유량 |
| `points` | 표 함수 | 표 함수의 점. 점 사이는 선형 보간한다 |
| `extrapolate` | 표 함수 | 점 바깥에서 첫 구간과 끝 구간을 연장할지 여부. 기본은 양 끝 값을 유지한다 |
| `data` | 자료 변수 | 모형이 함께 가지고 다니는 자료 변수의 값([자료](#data)) |
| `dims` | 모두 | 요소의 차원 이름([IR-DIM-2](#IR-DIM-2)). 값 하나인 요소에는 없다 |
| `values` | 저량, 상수 | 상수의 값이나 저량의 초기값을 원소 조합마다 하나씩 적은 것([IR-DIM-2](#IR-DIM-2)) |
| `cases` | 저량, 유량, 보조변수, 상수 | 부분별로 정의한 요소의 식([IR-DIM-3](#IR-DIM-3)) |
| `owner` | 모두 | 확장된 IR에만 있다([IR-EXP-1](#IR-EXP-1)). 상태 함수가 더한 요소에서, 그 함수를 호출한 식의 주인인 요소 |

**IR-ELEM-2**{ #IR-ELEM-2 } 요소의 이름은 서로 다르다. 두 요소가 같은 이름을 쓰는 문서를 읽으면 오류다.
요소의 순서는 정의한 순서이며, 실행 결과의 열 순서를 정할 뿐 결과는 바꾸지 않는다.

**IR-ELEM-3**{ #IR-ELEM-3 } 저량의 변화율은 `rate`가 있으면 `rate`이고, 없으면 유입량의 합에서 유출량의
합을 뺀 값이다. 저량의 유입량은 `target`이 그 저량인 유량과 저량의 `inflows`에 있는 유량이다. 유출량은
`source`가 그 저량인 유량과 `outflows`에 있는 유량이다. 유량 하나는 저량마다 한 번만 센다. 저량에
`rate`와 유량이 함께 있거나, 유량의 `source`나 `target`이 저량이 아니거나, `inflows`나 `outflows`에
유량이 아닌 것이 있으면 오류다.

**IR-ELEM-4**{ #IR-ELEM-4 } SD-Markdown을 읽으면 다음 필드가 나온다.

| SD-Markdown | IR |
|---|---|
| `stock NAME = initial` | `kind: stock`, `equation`: 초기값 |
| `stock NAME = INTEG(rate, initial)` | `kind: stock`, `rate`, `equation`: 초기값 |
| `flow NAME: SOURCE -> TARGET = rate` | `kind: flow`, `equation`, `source`, `target` |
| `const NAME = 0.03` | `kind: const`, `value` |
| `const NAME = a * b` | `kind: const`, `equation` |
| `aux NAME = expression` | `kind: aux`, `equation` |
| `lookup NAME = (x, y), ...` | `kind: lookup`, `points` |
| `data NAME` 또는 `data NAME = value` | `kind: data`. 값을 주면 `data: {value}`도 |
| `[unit]` | `unit` |
| `# comment` | `doc` |
| 머리말 | `name`, `settings`, `meta` |

### 차원 { #dimensions }

**IR-DIM-1**{ #IR-DIM-1 } 문서의 `dims`는 모형의 차원(스키마의 `dimension`)을 정의한 순서대로
나열한다. 차원마다 `name`과 `elements`가 있고, 원소는 텍스트(스키마의 `label`)다. 이름과 원소에는
[LANG-DIM-1](language.md#LANG-DIM-1)의 규칙을 적용하며, 둘 다 NFKC로 정규화한 형태로
다룬다([LANG-LEX-5](language.md#LANG-LEX-5)). 원소가 될 수 없는 텍스트가 `dims`나 첨자, 부분의 `subs`에
있는 문서와 같은 차원을 두 번 정의한 문서는 읽을 때 오류다. 그 밖의 규칙을 어긴 문서는 컴파일할 때
오류다.

| 키 | 뜻 |
|---|---|
| `name` | 차원의 이름 |
| `elements` | 차원의 원소 이름. 순서대로 나열한다 |

**IR-DIM-2**{ #IR-DIM-2 } 요소의 `dims`는 그 요소의 차원 이름을 순서대로 적는다. 이름은 모두 모형의
차원이고 한 번씩만 나온다. 저량, 유량, 보조변수, 상수가 차원을 가질 수 있다. `values`는 이
차원들의 원소 조합마다 숫자를 하나씩 담으며, 마지막 차원이 가장 빨리 바뀐다. 상수의 값이나 저량의
초기값을 `value`나 `equation` 대신 이렇게 적는다. IR은 요소의 차원을 항상 밝혀 적는다. 파이썬에서
차원을 주지 않고 만든 모형은 IR로 낮출 때 식의 차원을 받는다.

**IR-DIM-3**{ #IR-DIM-3 } `cases`는 부분별로 정의한 요소의 부분(스키마의 `case`)을 `equation` 대신
담는다. 부분마다 `subs`와 `equation`이 있다. `subs`는 요소의 차원마다 그 순서대로 첨자를 하나씩
적은 것이고, 첨자는 그 차원의 원소이거나 차원의 모든 원소를 뜻하는 차원 이름이다. 원소 조합은
모두 정확히 한 부분에 속한다.

| 키 | 뜻 |
|---|---|
| `subs` | 요소의 차원마다 하나씩 적은 첨자 |
| `equation` | 그 부분의 식. 저량에서는 초기값이다 |

| SD-Markdown | IR |
|---|---|
| `dim region: seoul, busan` | 문서의 `dims`: `{name, elements}` |
| `stock population[region] = 100` | `dims`, `equation` |
| `const mortality[age] = 0.001, 0.002, 0.05` | `dims`, `values` |
| `aux weight[seoul] = 1`과 `aux weight[busan] = 0.5` | `dims`, `cases` |
| `population[seoul]`, `population[region!]` | `subscript` 노드 |

### 자료 { #data }

| 키 | 뜻 |
|---|---|
| `value` | 모든 시점에 같은 값 하나 |
| `points` | `(time, value)` 쌍. 시각 순으로 정렬하고 사이는 선형 보간한다 |

`data`가 없는 자료 변수는 모형을 실행할 때 값을 받는다.

## 모듈과 매크로 { #modules-and-macros }

**IR-MOD-1**{ #IR-MOD-1 } 문서의 `modules`는 모형의 모듈(스키마의 `module`)을 정의한 순서대로 나열한다.
모듈이 없는 모형에는 없다. 모듈의 요소는 모형의 요소 가운데 이름이 모듈의 경로와 점과 이름으로 된
것이므로, 요소의 목록은 그대로 한 줄로 된 목록이다. 모듈 안의 모듈은 바깥 모듈의 경로와 점과 제 이름을
경로로 하며, 목록에서 바깥 모듈보다 뒤에 온다.

| 필드 | 필수 | 뜻 |
|---|---|---|
| `name` | 예 | 모듈의 경로. `retailer`, `plant.line1`과 같다 |
| `inputs` | 아니요 | 입력 포트의 모듈 안 이름. 모듈의 보조변수다 |
| `outputs` | 아니요 | 출력 포트의 모듈 안 이름. 모듈의 요소다 |
| `doc` | 아니요 | 설명(`text`) |

**IR-MOD-2**{ #IR-MOD-2 } 점이 있는 이름은 요소나 모듈의 경로다([LANG-MOD-4](language.md#LANG-MOD-4)).
`name` 노드는 경로를 이름 하나로 담으며, 속성을 읽는 노드는 없다. 점을 밑줄 두 개로 적었을 때 NFKC
정규화 뒤에 같아지는 두 이름은 같은 이름이다([LANG-MOD-5](language.md#LANG-MOD-5)). 두 요소, 두 모듈,
또는 요소와 모듈의 이름이 이렇게 같은 문서는 오류다. 바깥 모듈이 없거나 뒤에 나오는 모듈, 모듈에 없는
포트, 보조변수가 아닌 입력도 오류다.

**IR-MOD-3**{ #IR-MOD-3 } 문서의 `macros`는 모형의 매크로(스키마의 `macro`)를 나열한다. 매크로가 없는
모형에는 없다. 매크로의 요소는 모형의 요소와 같은 꼴의 객체이고 `result`는 식이다. `func`가 매크로의
이름인 `call` 노드는 그 매크로를 호출한다. 문서의 매크로에도 [LANG-MACRO-1](language.md#LANG-MACRO-1)의
규칙이 적용되며, 어기면 오류다.

| 필드 | 필수 | 뜻 |
|---|---|---|
| `name` | 예 | 매크로의 이름. 수식이 이 이름으로 호출한다 |
| `params` | 예 | 매개변수의 이름. 순서대로 나열한다 |
| `elements` | 예 | 매크로의 요소. 차원이 없는 저량, 유량, 보조변수, 상수다 |
| `result` | 예 | 호출이 나타내는 식 |
| `doc` | 아니요 | 설명(`text`) |

## 식 { #expressions }

**IR-EXPR-1**{ #IR-EXPR-1 } 식(스키마의 `expression`)은 아홉 가지 노드로만 이루어진 트리다. 노드는
객체이고, `type`이 노드의 종류를 밝힌다.

| `type` | 필드 | 뜻 |
|---|---|---|
| `number` | `value` | 숫자 리터럴. 식 안의 빼기 부호는 `unary` 노드다 |
| `name` | `id` | 쓴 그대로의 요소나 예약된 이름([LANG-EXPR-6](language.md#LANG-EXPR-6))에 대한 참조 |
| `subscript` | `value`, `subs`, `reduce` | 첨자가 붙은 변수([LANG-DIM-6](language.md#LANG-DIM-6)). `value`는 그 변수의 `name` 노드, `subs`는 쓴 그대로의 첨자, `reduce`는 그 가운데 `!`가 붙은 첨자다. `!`가 붙은 첨자가 없으면 `reduce`는 없다 |
| `call` | `func`, `args`, `site` | 내장 함수, 표 함수, 모형의 파이썬 함수 호출. `func`는 쓴 그대로의 이름, `args`는 순서대로 나열한 인수다. `site`는 확장된 IR에만 있다([IR-EXP-1](#IR-EXP-1)) |
| `unary` | `op`, `operand` | `+`, `-`, `not` |
| `binary` | `op`, `left`, `right` | `+`, `-`, `*`, `/`, `//`(내림 나눗셈), `%`(나머지), `**`(거듭제곱), 그리고 논리 연산 `and`와 `or`. `a and b and c` 같은 연쇄는 왼쪽으로 중첩한다 |
| `compare` | `ops`, `operands` | 연쇄할 수 있는 비교. `ops`는 `==`, `!=`, `<`, `<=`, `>`, `>=` 가운데에서 고르고, 피연산자는 연산자보다 하나 많다([LANG-EXPR-3](language.md#LANG-EXPR-3)) |
| `conditional` | `test`, `then`, `else` | `test`가 참인 곳은 `then`, 나머지는 `else`. `IF_THEN_ELSE(test, then, else)`의 인라인 형식이다 |
| `points` | `points` | 점의 표. `WITH_LOOKUP`의 둘째 인수로만 쓴다 |

**IR-EXPR-2**{ #IR-EXPR-2 } 모든 트리에는 다시 읽으면 같은 트리가 되는 SD-Markdown 텍스트가 있다. 연산자를
어떤 표기로 쓰든([LANG-EXPR-2](language.md#LANG-EXPR-2)) 트리는 같다. 구조가 같은 두 트리는 같다.

**IR-EXPR-3**{ #IR-EXPR-3 } 읽는 쪽은 트리를 적힌 그대로만 받아들인다. `unary`, `binary`, `compare`
노드의 연산자는 표가 그 노드에 든 것 가운데 하나다. 비교는 피연산자가 연산자보다 하나 많고, `points`는
수의 쌍이다. `name` 노드의 `id`와 호출의 `func`는 이름이거나 경로다([LANG-MOD-4](language.md#LANG-MOD-4)).
요소의 이름, 유량의 `source`와 `target`, 저량의 유량도 그렇다. 모형의 요소든 모듈의 요소든 매크로의
요소든 같다. 이 가운데 하나를 어기거나 다른 식으로 꼴이 틀린 문서는 읽을 때 오류이며, 다른 것으로
실행되거나 쓰이는 일이 없다. 프로그램이 그런 트리를 건네면 컴파일러와 SD-Markdown 작성기도 거부한다.

## 확장된 IR { #the-expanded-ir }

**IR-EXP-1**{ #IR-EXP-1 } 컴파일러는 모형을 실행하기 전에 IR을 확장한다. 상태 함수의 호출은 모두 숨은
요소가 되며([FN-STATE-1](functions.md#FN-STATE-1)), 숨은 요소마다 자기를 만든 식의 주인인 요소가
`owner`로 붙는다. 난수 함수와 `DELAY_FIXED`의 호출에는 난수 흐름이나 이력의 번호인 `site`가 1부터
붙고, `SAMPLE_IF_TRUE`의 호출에도 붙잡아 둔 값을 위한 `site`가 붙는다. `DELAY_CONVEYOR`와
`QUEUE_FIFO`의 호출에는 담고 있는 양을 위한 `site`가, `ACTIVE_INITIAL`의 호출에도 `site`가 붙는다.
모든 저량에는 `rate`가 붙는다. 매크로의 호출도 같은 방식으로 숨은 요소가
되며([SEM-MACRO-1](semantics.md#SEM-MACRO-1)), 확장된 IR에는 매크로가 없다. 숨은 이름은 밑줄 두 개로 시작한다.

결과는 `m.explain(stage="expanded")`로 볼 수 있다. 확장된 IR은 컴파일한 모형 하나를 설명할 뿐 다시 읽을 모형이 아니며, `mn.from_ir`은 이를 거부한다.

## 버전 { #versions }

**IR-VER-1**{ #IR-VER-1 } 문서는 IR 버전을 `"moniac_ir": "MAJOR.MINOR"`로 담는다. moniac 0.3은
`"0.2"`를 쓴다. moniac 0.2는 `"0.1"`을 썼다.

**IR-VER-2**{ #IR-VER-2 } 읽는 쪽은 주 버전이 자기와 같고 부 버전이 자기 것 이하인 문서를 받아들인다.
다른 버전과 읽을 수 없는 버전은 그 버전을 밝히는 오류로 거부한다.

부 버전은 선택 필드와 노드 종류를 더할 수 있되, 그것이 없을 때 버전 0.1의 뜻이 유지되어야 한다.
그런 것을 하나도 쓰지 않은 문서는 두 버전에서 똑같이 읽힌다. 그 밖의 변경은 새 주 버전이 된다.
버전 0.2는 문서의 `dims`, `modules`, `macros`, 요소의 `values`와 `cases` 필드, `subscript` 노드,
점이 있는 이름을 더했다.

## 버전 0.2의 한계 { #limits-of-version-02 }

파이썬 함수(`@mn.vectorize`)를 호출하는 모형의 IR에는 그 함수의 이름을 담은 `call` 노드가 있지만,
함수의 코드는 모형에 들어 있지 않다. 그래서 이런 모형을 파일로 저장하면 오류다. SD-Markdown 0.2로는
쓸 수 없지만 IR에는 담기는 부분도 있다([LANG-LIMIT-1](language.md#LANG-LIMIT-1)).
