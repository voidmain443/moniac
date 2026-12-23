# SD-Markdown

언어 버전 0.2.

이 페이지는 영어 명세 [SD-Markdown](https://voidmain443.github.io/moniac/spec/language/)
페이지의 번역이다. 영어 원문과 번역이 다르면 영어 원문을 따른다.

이 페이지는 moniac 모형의 텍스트 형식을 정한다. 문서의 어느 부분이 모형 코드인지, 모형 코드를
어떻게 줄로 나누는지, 줄마다 무엇을 뜻하는지가 대상이다. 같은 언어를 예와 함께 설명한 문서는
[SD-Markdown 레퍼런스](../language.md)다. 정의가 무엇을 계산하는지는
[시뮬레이션](semantics.md)과 [내장 함수](functions.md) 페이지에 있다.

## 문서 { #documents }

**LANG-DOC-1**{ #LANG-DOC-1 } 문서는 유니코드 텍스트이고, 파일에서는 UTF-8로 읽는다. 문서는 줄바꿈(LF,
CR LF, CR)으로 나뉜 줄로 이루어진다. 줄 번호는 문서 맨 위에서 1부터 세며, 줄에 관한 오류는 모두 그
줄의 번호를 밝힌다.

**LANG-DOC-2**{ #LANG-DOC-2 } 공백이 아닌 첫 줄이 `---`이면, 그다음 줄부터 `---`나 `...`만 있는 줄 바로
앞까지가 YAML로 쓴 머리말이다. 여는 줄의 앞뒤 공백은 무시한다. 닫는 줄은 그 세 글자로 시작해야 하고 뒤에는
공백과 탭만 올 수 있다. 들여 쓴 `---`는 YAML에서 값을 잇는 줄이므로 머리말의 한 줄이다. 머리말은 YAML 매핑이어야
하고, 아니면 오류다. 머리말의 YAML에는 앵커와 별칭(`&name`, `*name`)이 없어야 한다. 별칭은 적힌
자리마다 값 전체를 뜻하므로, 앵커나 별칭이 있으면 오류다. YAML이 아닌 글과 숫자가 아닌 시간 설정도
오류이고, 오류는 해당 줄이나 설정의 이름을 알린다. 닫는 줄이 없으면 그 문서에는 머리말이 없다. 모형을 저장할 때는 머리말의 값을 모두 키와 같은
줄에 쓰고, 줄 바꿈이 든 글은 큰따옴표 안에 줄 바꿈을 이스케이프로 써서, 모형의 어떤 글도 닫는 줄을 만들 수 없게
한다.

**LANG-DOC-3**{ #LANG-DOC-3 } 머리말 뒤에서, 공백이나 탭 세 개 이하 다음에 백틱이나 물결표가 세 개 이상
이어지는 줄은 코드 블록을 연다. 펜스 뒤 첫 단어를 소문자로 바꾼 것이 블록의 언어다. 블록은 같은
문자로 된 펜스가 여는 펜스 이상의 길이로 나오고 그 뒤에 공백 말고는 아무것도 없는 줄에서 닫힌다.
닫히지 않은 블록은 문서 끝까지 이어진다.

**LANG-DOC-4**{ #LANG-DOC-4 } 언어가 `sd`, `moniac`, `stockflow`인 블록에는 모형 코드가, `cld`인 블록에는
인과지도가 들어 있다. 다른 블록과 블록 밖의 글은 본문이고, 모형을 바꾸지 않는다. 문서의 모형 코드는
모형 블록의 텍스트를 순서대로 이어 붙인 텍스트다.

**LANG-DOC-5**{ #LANG-DOC-5 } 코드 블록이 하나도 없는 문서는 머리말 다음 줄부터 끝까지가 모형 코드다.
코드 블록은 있지만 모형 블록이 없는 문서는 모형이 아니며, 모형으로 읽으면 오류다.

**LANG-DOC-6**{ #LANG-DOC-6 } 모형의 이름은 읽을 때 준 이름이다. 주지 않았으면 머리말의 `id`, 그다음
`name`이다. 둘 다 없으면 파일 이름에서 첫 마침표 앞부분이고, 파일도 없으면 `model`이다.

## 줄 { #lines }

**LANG-LEX-1**{ #LANG-LEX-1 } 모형 코드에서 `#`와 그 뒤 줄 끝까지는 주석이다. 이 언어에는 문자열이
없으므로 `#`는 언제나 주석을 시작한다.

**LANG-LEX-2**{ #LANG-LEX-2 } 모형 코드는 논리 줄 단위로 읽는다. 논리 줄은 (주석을 뺀 뒤) 비어 있지 않은
줄에서 시작한다. 주석을 뺀 줄이 다음 가운데 하나이면 논리 줄은 다음 줄로 이어진다.

- 줄이 `\`로 끝난다. 이 `\`는 지운다.
- 줄이 `,`로 끝난다.
- 논리 줄이 시작된 뒤 연 `(`와 `[`가 닫은 `)`와 `]`보다 많다.

한 논리 줄을 이루는 줄은 공백 하나를 사이에 두고 잇는다. 논리 줄 사이의 빈 줄은 건너뛴다.

**LANG-LEX-3**{ #LANG-LEX-3 } 논리 줄 안의 첫 주석은 그 줄이 정의하는 요소의 설명(`doc`)이 된다.

**LANG-LEX-4**{ #LANG-LEX-4 } 논리 줄은 모두 지시문, 제어 줄, 차원의 정의, 블록의
줄([LANG-MOD-1](#LANG-MOD-1), [LANG-MACRO-1](#LANG-MACRO-1)), 정의 가운데 하나이며, [문법](#grammar)의
시작 기호 `line`으로 읽는다. 문법이 받아들이지 않는 줄은 그 줄 번호를 밝히는 오류다.

**LANG-LEX-5**{ #LANG-LEX-5 } 이름은 NFKC로 정규화한 뒤 파이썬 식별자여야 하고, 파이썬 키워드가 아니어야
한다. 파이썬 식별자는 유니코드 글자, 숫자, 밑줄로 이루어지고 숫자로 시작하지 않는다. 이름은 대소문자를
구분해서 `Debt`와 `debt`는 서로 다른 이름이다. 정의가 새로 만드는 이름은 밑줄 두 개로 시작하지
않아야 하고 예약된 이름도 아니어야 한다. 예약된 이름은 대소문자와 관계없이 `time`, `dt`,
`time_step`, `initial_time`, `final_time`, `saveper`이고, 적힌 그대로 `PI`와 `INF`다.

**LANG-LEX-6**{ #LANG-LEX-6 } 숫자는 십진법으로 쓰며 소수 부분과 지수 부분은 있어도 되고 없어도 된다(`3`,
`0.25`, `.5`, `2.`, `1e-3`, `6.02E23`). 두 숫자 사이에는 밑줄을 넣을 수 있다(`1_000`). 숫자의 자리에는
0부터 9까지만 올 수 있어서, `٣`이나 `３`처럼 다른 문자 체계의 숫자로 쓴 수는 오류다. 숫자의 값은
가장 가까운 IEEE 754 배정밀도 실수다. 숫자 앞의 부호는 연산자다. 다만 표 함수의 점, 설정, 그리고
부호 붙은 숫자 하나만으로 된 정의의 오른쪽([LANG-DEF-3](#LANG-DEF-3))에서는 숫자의 일부다.

**LANG-LEX-7**{ #LANG-LEX-7 } `INF`는 무한대이고 `-INF`는 음의 무한대다. 배정밀도 실수로 나타내기에
너무 큰 숫자(`1e309`)도 무한대다. 숫자만 올 수 있는 표 함수의 점과 자료의 값에는 무한대를 이렇게
쓴다. SD-Markdown은 값이 무한대인 상수를 `INF`나 `-INF`로 쓴다. NaN은 쓸 방법이 없다. 그래서 상수의
값, 상수나 저량의 값 목록, 표 함수의 점, 자료 변수의 숫자에 NaN이 있으면 그 요소를 정의하는 곳에서
오류다. 실행할 때 주는 값은 NaN이어도 된다.

## 정의 { #definitions }

**LANG-DEF-1**{ #LANG-DEF-1 } 정의 하나는 모형의 요소 하나를 만든다. 요소마다 이름이 하나씩 있고, 같은
이름을 두 번 정의하면 두 줄을 모두 밝히는 오류다. 다만 한 변수의 부분 정의는
예외다([LANG-DIM-5](#LANG-DIM-5)). 요소는 정의한 순서를 유지한다.

**LANG-DEF-2**{ #LANG-DEF-2 } 정의는 요소의 종류를 밝히는 키워드로 시작할 수 있다. 키워드는 소문자로 쓰고
뒤에 공백이 온다. 한 모형에 영어 키워드와 한국어 키워드를 섞어 써도 된다.

| 종류 | 키워드 |
|---|---|
| 저량 | `stock`, `저량` |
| 유량 | `flow`, `유량` |
| 보조변수 | `aux`, `보조`, `보조변수` |
| 상수 | `const`, `constant`, `상수` |
| 표 함수 | `lookup`, `table`, `표` |
| 자료 변수 | `data`, `자료` |

**LANG-DEF-3**{ #LANG-DEF-3 } 키워드가 없으면 종류는 정의의 모양으로 정한다. 유량의 양 끝을 적은 정의는
유량이다. 오른쪽 전체가 `INTEG(...)`인 정의는 저량이다. 오른쪽이 숫자나 `INF` 하나이고 그 바로 앞에
부호가 많아야 하나 붙은 정의는 상수다. 오른쪽이 점의 목록인 정의는 표 함수다. 나머지는 모두 보조변수다.

**LANG-DEF-4**{ #LANG-DEF-4 } `stock NAME = initial`은 식으로 된 초기값을 가진 저량을 정의한다. 저량의
변화율은 그 저량을 채우는 유량의 합에서 비우는 유량의 합을 뺀 값이다.
`stock NAME = INTEG(rate, initial)`이나 `NAME = INTEG(rate, initial)`은 변화율을 직접 준다. 이때는
어떤 유량도 이 저량을 가리킬 수 없으며, 가리키면 오류다.

**LANG-DEF-5**{ #LANG-DEF-5 } `flow NAME: SOURCE -> TARGET = rate`는 저량 `SOURCE`를 비우고 저량
`TARGET`을 채우는 유량을 정의한다. `->` 대신 `→`를 써도 된다. 모형 밖에서 들어오거나 모형 밖으로
나가는 유량이면 한쪽 끝을 비워 두고, `flow NAME = rate`는 어떤 저량도 가리키지 않는 유량이다. 양
끝은 모형의 저량이어야 하며, 다른 것이면 오류다.

**LANG-DEF-6**{ #LANG-DEF-6 } `const NAME = value`는 상수를 정의한다. 숫자나 `INF`를 주면 그것이 값이다.
다른 식을 주면 계산된 상수가 되며, 이 식에는 숫자, 다른 상수, `dt`, `initial_time`, `final_time`,
`saveper`, `PI`, `INF`, 표 함수, 순수 함수, 표 함수를 읽는 함수, 차원에 대한 함수
([FN-CALL-3](functions.md#FN-CALL-3))만 쓸 수 있다. `time`이나 다른 요소를 쓰면 오류다.

**LANG-DEF-7**{ #LANG-DEF-7 } `aux NAME = expression`은 보조변수를 정의한다. 보조변수는 매
타임스텝에 자기가 쓰는 값으로 계산한다.

**LANG-DEF-8**{ #LANG-DEF-8 } `lookup NAME = (x1, y1), (x2, y2), ...`은 점이 하나 이상인 표 함수를
정의한다. 점 앞에는 Vensim의 범위 `[(x0, y0)-(x1, y1)]`를 써도 되며, 이 범위는 무시한다. 표 함수는
인수 하나로 `NAME(x)`처럼 호출한다. 이름을 값으로 쓰면 오류다.

**LANG-DEF-9**{ #LANG-DEF-9 } `data NAME`은 자료 변수, 곧 실행할 때 주는 입력 시계열을 정의한다
([SEM-RUN-4](semantics.md#SEM-RUN-4)). `data NAME = number`는 모든 시점에 같은 값 하나를 준다. 값이
없는 자료 변수가 있는 모형을 실행하면 오류다.

**LANG-DEF-10**{ #LANG-DEF-10 } 대괄호로 쓴 단위는 `=` 앞(이름이나 유량의 양 끝 뒤)이나, 공백을 둔 줄
끝에 올 수 있다. 그 텍스트가 요소의 단위다([UNIT-1](units.md#UNIT-1)). 정의 하나에는 단위가
많아야 하나 있다.

## 차원 { #dimensions }

차원은 한 나라의 지역이나 연령층처럼 이름이 붙은 원소의 목록이다. 차원이 있는 변수는 그 차원들의
원소 조합마다 값을 하나씩 가진다([SEM-DIM-1](semantics.md#SEM-DIM-1)).

```sd
차원 지역: 서울, 부산
차원 연령: "0-14", "15-64", "65+"

저량 인구[지역, 연령] = 10, 60, 30; 5, 30, 15
유량 사망[지역, 연령]: 인구 -> = 인구 * 사망률
상수 사망률[연령] = 0.001, 0.002, 0.05
보조 총인구 = SUM(인구[지역!, 연령!])
보조 고령인구[지역] = 인구["65+"]
```

**LANG-DIM-1**{ #LANG-DIM-1 } `dim NAME: a, b, c`는 차원 하나와 그 원소를 순서대로 정의한다. `dim`
대신 `차원`을 써도 된다. 원소는 이름이고, 이름이 아닌 텍스트는 따옴표 안에 쓴다. 원소의 텍스트는
공백 하나로 구분한 낱말들이고, 쉼표, 대괄호, 따옴표, 역슬래시와 `! # ; : =`는 들어갈 수 없다.
낱말의 문자는 모두 글자, 결합 기호, 숫자, 문장 부호, 기호(유니코드 범주 L, M, N, P, S)여야 한다.
탭, 줄바꿈, 폭 없는 공백, 글의 방향을 바꾸는 문자는 여기에 속하지 않는다. 유니코드가 사용자 정의
영역으로 남겨 두었거나 아직 배정하지 않은 문자도 마찬가지다. 원소는 이름처럼 NFKC로 정규화한 형태로
다루므로([LANG-LEX-5](#LANG-LEX-5)) 똑같이 읽히는 텍스트는 한 원소다. 차원에는 원소가 하나 이상 있고
같은 원소는 한 번만 나온다. 차원의 이름은 모형 요소의 이름과 달라야 하고, 어떤 차원의 원소도 차원의
이름과 같을 수 없다. 이를 어기거나 차원을 두 번 정의하면 오류다. 차원은 그것을 쓰는 정의의 앞이나
뒤 어디에서 정의해도 된다.

**LANG-DIM-2**{ #LANG-DIM-2 } 차원이 하나라도 있는 모형에서는 정의의 이름 바로 뒤에 공백 없이 오는
대괄호가 첨자를 담고, `=` 앞의 단위는 공백 뒤에 온다. 예: `stock population[region] [person] = 100`.
첨자가 모두 차원의 이름이면 변수는 그 차원들을 그 순서로 가진다. 차원 하나는 많아야 한 번 나온다.
첨자가 없는 정의는 값 하나를 정의한다. 차원도 차원의 원소도 아닌 첨자는 줄 번호를 밝히는 오류다.
표 함수와 자료 변수에는 차원이 없다. 차원이 없는 모형에서는 이 대괄호가 버전 0.1에서처럼 단위다.

**LANG-DIM-3**{ #LANG-DIM-3 } 차원이 있는 변수의 식은 그 변수의 모든 원소에 대한 식 하나다. 식에는
값 하나짜리 변수와, 차원이 모두 그 변수의 차원에 속하는 변수를 쓸 수 있다. 변수에 없는 차원이 식에
있으면 변수와 줄 번호를 밝히는 오류다. 다만 식이 원소 하나를 고르거나 그 차원을 없애면 괜찮다
([LANG-DIM-6](#LANG-DIM-6)). 저량의 초기값, `INTEG`의 변화율, 계산 상수에도 같은 규칙을 적용한다.

**LANG-DIM-4**{ #LANG-DIM-4 } 상수와 저량의 초기값은 숫자 둘 이상의 목록으로 줄 수 있다. 숫자는
쉼표나 세미콜론으로 나누고 원소 조합마다 하나씩 쓰며, 마지막 차원이 가장 빨리 바뀐다. 세미콜론은
쉼표와 뜻이 같고, 마지막 차원이 한 바퀴 끝나는 곳에 쓸 수 있다. `INTEG(rate, n1, n2, ...)`도 같은
방식으로 저량의 초기값을 준다. 목록의 길이가 조합의 수와 다르면 오류이고, 첨자가 없는 정의에
목록을 주어도 오류다.

**LANG-DIM-5**{ #LANG-DIM-5 } 변수는 부분별로 정의할 수 있다. 첨자에 차원 대신 원소를 쓴 정의는 그
원소에 해당하는 부분을 정의한다. 예: `aux weight[seoul] = 1`. 이때 같은 이름의 정의는 모두 부분
정의여야 하고, 종류와 차원과 유량의 양 끝이 같아야 하며 단위는 많아야 하나다. 부분들은 모든 원소
조합을 정확히 한 번씩 덮어야 한다. 빠진 부분이나 두 번 덮인 부분이 있으면 오류다. 상수나 저량
초기값의 모든 부분이 숫자나 숫자 목록이면 그 변수는 [LANG-DIM-4](#LANG-DIM-4)처럼 이 값들을
가진다. 부분 정의는 `INTEG`로 쓸 수 없다. 둘 이상의 차원에 속한 원소는 정의에서 차원을 대신할 수
없다.

**LANG-DIM-6**{ #LANG-DIM-6 } 식에서 이름 바로 뒤에 오는 대괄호는 첨자를 담는다. 예:
`population[seoul, age]`. 첨자는 그 변수의 차원 이름이거나 그 차원들 가운데 정확히 하나에 속한
원소다. 차원 이름을 쓰면 그 차원이 남고, 원소를 쓰면 그 원소를 골라 차원이 없어진다. 첨자에 쓰지
않은 차원은 남는다. 차원 뒤에 `!`를 붙이면 그 차원을 가장 안쪽에서 감싸는 `SUM`, `PROD`, `VMIN`,
`VMAX`가 없앤다([FN-DIM-1](functions.md#FN-DIM-1)). 차원이 없는 변수에 붙인 첨자, 알 수 없거나
어느 차원인지 정할 수 없는 첨자, 두 번 나온 차원, 원소에 붙인 `!`, 이 함수들 밖의 `!`는 오류다.
첨자는 숫자나 식이 될 수 없다.

**LANG-DIM-7**{ #LANG-DIM-7 } moniac은 차원이 있는 모형을 `dim` 줄 다음에 정의를 두는 순서로 쓴다.
변수마다 차원을 모두 첨자로 쓰고, 값은 목록으로, 부분은 줄마다 하나씩 쓴다. 이 텍스트를 다시 읽으면
같은 모형이 된다.

## 모듈 { #modules }

모듈은 모형 가운데 따로 이름이 있는 부분이다. 모듈의 요소는 모형의 요소이며, 모듈 이름과 점과 요소
이름으로 된 경로로 부른다. 같은 구조를 이름만 바꾸어 한 모형에 여러 번 둘 수 있다.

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
aux total_inventory = retailer.inventory + wholesaler.inventory [cases]
```

**LANG-MOD-1**{ #LANG-MOD-1 } `module NAME:`은 블록을 열고 `end`는 블록을 닫는다. `module` 대신
`모듈`, `end` 대신 `끝`이라고 써도 된다. 블록 안의 정의는 모듈의 요소를 정의한다. 모형에서 그
요소의 이름은 모듈의 경로, 점, 적힌 이름을 이은 `retailer.inventory`다. 블록 안의 블록은 모듈 안의
모듈이고, 경로는 `plant.line1`과 같다. 모듈 이름은 밑줄 두 개가 잇달아 나오지 않는
이름([LANG-LEX-5](#LANG-LEX-5))이며, 모듈이 놓인 자리에 있는 요소나 차원의 이름이 아니어야 한다. 같은
이름의 블록이 뒤에 또 나오면 그 모듈이 이어진다. `end`가 없는 블록과 블록이 없는 `end`는 줄 번호를
밝히는 오류다. 지시문, 제어 줄, `dim` 줄의 뜻은 블록 안에서도 블록 밖에서와 같다.

**LANG-MOD-2**{ #LANG-MOD-2 } 모듈 안에서 `input NAME = 식`은 입력 포트인 보조변수를
정의하고, `output NAME, NAME, ...`은 모듈의 요소 가운데 출력 포트를 늘어놓는다. `input` 대신 `입력`,
`output` 대신 `출력`이라고 써도 된다. 입력의 수식은 블록이 놓인 자리인 모듈 밖에서 읽는다. 모듈은
필요한 값을 이 수식으로 받는다. 입력에는 다른 정의처럼 단위와 설명을 붙일 수 있다. 포트는 모듈이 무엇을
받고 무엇을 내놓는지 알리며, 다이어그램이 포트를 그린다. 모듈의 요소는 포트가 아니어도 모두 경로로 밖에서 읽을 수 있다. 두 줄은 모듈 밖에서
오류이고, 모듈이 정의하지 않은 포트와 보조변수가 아닌 입력도 오류다.

**LANG-MOD-3**{ #LANG-MOD-3 } 모듈의 수식에 나오는 이름은 먼저 그 모듈에서 찾고, 다음에 그 모듈을 둘러싼
모듈에서 찾고, 그렇게 모형까지 나간다. 그 이름을 정의하는 첫 곳의 것을 뜻한다. 경로는 첫 부분을
이렇게 찾는다. 모듈의 유량이 가리키는 저량도 마찬가지다. 어디에도 정의가 없는 이름은 적힌 대로
읽으며, 모형을 컴파일할 때 오류가 된다.

**LANG-MOD-4**{ #LANG-MOD-4 } 식에서 점으로 이은 이름들은 변수 하나의 경로다. `labour.population`은
모듈 `labour`의 요소 `population`이고, `plant.line1.buffer`는 모듈 안 모듈의 요소다. 모듈의 표 함수는
경로로 호출하고, 유량은 모듈의 저량을 경로로 가리킨다. 점 앞뒤에는 공백을 둘 수 있다. 이름이 아닌 것
뒤의 점은 오류이고, `x.__class__`처럼 밑줄 두 개로 시작하는 부분도
오류다([LANG-EXPR-8](#LANG-EXPR-8)). 경로는 변수의 이름일 뿐이고 어떤 것의 속성도 읽지 않는다.

**LANG-MOD-5**{ #LANG-MOD-5 } moniac이 만드는 코드는 경로의 점을 밑줄 두 개로 써서
`retailer__inventory`로 적는다. 이렇게 적었을 때 같아지는 경로와 이름은 NFKC
정규화([LANG-LEX-5](#LANG-LEX-5)) 뒤에 같은 이름이다. `retailer.inventory`와 `retailer__inventory`를
둘 다 정의하면 이름을 두 번 정의했을 때처럼([LANG-DEF-1](#LANG-DEF-1)) 두 줄을 밝히는 오류다.

**LANG-MOD-6**{ #LANG-MOD-6 } `module NAME from "ID"`는 다른 곳에 정의된 모듈을 더한다. `ID`는
이름처럼 찾으며([LANG-MOD-3](#LANG-MOD-3)), 문서가 그 줄보다 위에서 정의한 모듈이면 새 모듈은 그
모듈의 사본이다. 사본에서는 원래 모듈 안을 가리키던 이름이 사본 안을 가리킨다. 그렇지 않으면 `ID`는
moniac 라이브러리에 있는 모형의 id이고, 새 모듈은 그 모형의 요소, 모듈, 차원, 매크로, 표시 이름을 받는다. 그
모형의 설정, 제목, 사고실험은 쓰지 않는다. `ID`는 파일 경로가 될 수 없다. 둘 가운데 어느 것도 아닌
글은 줄 번호를 밝히는 오류이고, 서로를 포함하는 라이브러리 모형도 그 이름들을 차례로 밝히는 오류다.
괄호 안에 `(이름 = 식, ...)`으로 인수를 붙일 수 있다. 인수는 새 모듈의 상수나 보조변수를 가리키며, 그
요소를 그 줄이 놓인 자리에서 읽은 식을 수식으로 하는 보조변수로 바꾸고 모듈의 입력으로 삼는다. 다른
것을 가리키는 인수는 오류다.
`from`으로 만든 모듈도 다른 모듈과 같은 모듈이다. 같은 이름의 블록이 뒤에 나오면 그 모듈을 이어 쓰고
([LANG-MOD-1](#LANG-MOD-1)), 그 블록에서는 사본이 가져온 요소를 모두 안다. 수식에서도, 유량의 양 끝에서도,
표 함수를 호출할 때도, 함수가 표나 자료로 가리킬 때도 그렇다([LANG-MOD-3](#LANG-MOD-3)). 사본의 요소를
바꾸는 것은 인수뿐이다. 사본이 가져온 이름을 다시 정의하는 줄은 [LANG-DEF-1](#LANG-DEF-1)의 오류이며,
`from` 줄과 정의한 줄의 번호를 밝힌다. 라이브러리 모형의 차원이나 매크로가 모형에 있는 것과 이름이 같을
때, 둘이 같으면 같은 차원이나 매크로이고 다르면 줄 번호를 밝히는 오류다. 라이브러리 모형이 호출하는 함수는
그 모형이 라이브러리에서 호출하던 함수다. 새 모듈은 이름을 자기를 둘러싼 모듈과 모형에서
찾는다([LANG-MOD-3](#LANG-MOD-3)). 문서의 표 함수가 그런 함수와 이름이 같고 그 자리에 있으면 줄 번호와
함수와 표 함수를 밝히는 오류다. 표 함수가 그 줄의 앞에 있든 뒤에 있든 같다. 문서에 있는 모듈의 사본은 이렇게 검사하지 않는다.

**LANG-MOD-7**{ #LANG-MOD-7 } moniac은 모듈을 블록으로 쓴다. 입력은 `input` 줄, 다른 요소는 정의,
출력은 `output` 한 줄이 된다. `from`으로 만든 모듈도 블록이 되므로, 쓴 글에는 다른 모형의 이름도
파일의 이름도 없다. 요소는 순서를 지킨다. 요소가 한데 모여 있지 않은 모듈은 블록 여러 개로 나뉜다.
이름은 [LANG-MOD-3](#LANG-MOD-3)이 되읽을 수 있는 가장 짧은 꼴로 적고, 쓴 글을 읽으면 같은 모형이 된다.
더 가까이에 같은 이름의 요소가 있어 가려지는 이름은 적을 수 없고, 두 이름을 밝히는 오류다.

**LANG-MOD-8**{ #LANG-MOD-8 } 모듈 안에는 그 모듈의 사본을 둘 수 없다. `module NAME from "ID"`의 새
모듈이 모듈 `ID` 안에 놓이면, 몇 단계 안쪽이든 줄 번호를 밝히는 오류다. 한 문서의 `from` 줄들이 더하는
요소와 모듈은 새 모듈까지 세어 모두 100,000개까지다. 그 요소의 수식은 모두 합쳐 노드
300,000개까지이며([IR-EXPR-1](ir.md#IR-EXPR-1)), 표 함수의 점과 배열의 값도 노드 하나로 센다. 더하는 것의
글자는 모두 합쳐 5,000,000자까지다. 글자로는 요소와 모듈의 경로, 단위와 설명과 표시 이름, 포트 이름, 수식 속
이름과 첨자와 수를 세고, 수식 속 이름은 경로까지 센다. 세 수는 사본을 만들기 전에 줄만 보고 세며, 사본에
실제로 들어가는 양보다 적지 않다. 수식 속 이름은 더 바깥의 변수를 가리킬 때도 그 줄이 놓인 모듈의 경로를
붙여 센다. 세 수 가운데 하나를 넘기는 줄은 오류이며, 메시지가 줄 번호와 한도와 센 수를 밝힌다. `Model.module`로
모듈을 더하는 프로그램에는 이 세 한도가 없다. 모듈은 가장 바깥 모듈부터 세어 20단계까지 중첩할 수 있고,
모듈의 경로는 200자까지다. 문서, 프로그램, IR 문서에서 모두 같으며, 블록으로 넣든 사본으로 넣든 호출로
넣든 같다. 더 깊이 놓이거나 경로가 더 긴 모듈은 오류이고, 문서에서는 줄 번호를 밝힌다.

## 매크로 { #macros }

매크로는 모형이 정의하는 함수다. 매크로에는 제 요소가 있고, `SMOOTH`를 호출할 때마다 저량이 따로
생기듯이 호출마다 그 요소의 사본이 따로 생긴다([SEM-MACRO-1](semantics.md#SEM-MACRO-1)).

```sd
macro ADJUST(x, tau):                    # 풀어서 쓴 1차 평활
  stock level = x
  flow change: -> level = (x - level) / tau
  return level
end

aux demand = 100 + STEP(20, 10)
aux expected = ADJUST(demand, 4)
aux slow = ADJUST(demand, 12)
```

**LANG-MACRO-1**{ #LANG-MACRO-1 } `macro NAME(a, b, ...):`은 매크로의 블록을 열고 `end`는 블록을
닫는다. `macro` 대신 `매크로`, `return` 대신 `반환`이라고 써도 된다. 블록의 줄은 매크로의 요소를
정의한다. 요소는 첨자가 없는 저량, 유량, 보조변수, 상수다. 마지막 줄은 `return 식`이고, 이 식이
호출의 값이다. 매크로의
수식은 매크로의 매개변수, 매크로의 요소, 예약 이름, 내장 함수, 다른 매크로만 쓰고 모형의 다른 것은
쓰지 않는다. 상수의 수식에는 숫자와 그 매크로의 다른 상수만 쓴다([SEM-MACRO-2](semantics.md#SEM-MACRO-2)).

매크로가 매개변수를 거치지 않고 호출하는 함수는 모형의 표 함수일 수 없다. 그런 함수와
이름이 같은 표 함수([FN-CALL-1](functions.md#FN-CALL-1))가 있는 모형은 매크로와 표 함수를 밝히는
오류다. 매크로와 매개변수와 요소의 이름은 밑줄 두 개가 잇달아 나오지 않는 이름이다. 한 매크로
안에서 이 이름들은 서로 달라야 하고, 매크로 이름은 대소문자와 관계없이 내장 함수의 이름이 아니어야
하며 다른 매크로나 요소의 이름도 아니어야 한다. 매크로는 모듈 밖에 두며, 매크로를 호출하는 줄의 앞에
정의해도 되고 뒤에 정의해도 된다. `return`이 없는 매크로, `return` 뒤의 줄, 매크로 안의 블록, 매크로
안의 첨자는 오류다.

**LANG-MACRO-2**{ #LANG-MACRO-2 } 매크로는 적힌 그대로의 이름으로, 매개변수와 같은 수의 인수를 주어
호출한다. 수가 다르면 매크로와 변수를 밝히는 오류다. 매크로는 기억이 있는 함수처럼 보조변수와 유량의
수식과 저량의 변화율에서 호출하고, 상수와 초기값에서는 호출하지 않는다. 매크로가 호출하거나
`LOOKUP_INVERT` 같은 함수의 표로 넘기는 매개변수는 표 함수를 나타내고([FN-CALL-1](functions.md#FN-CALL-1)),
`GET_DATA_AT_TIME`의 자료로 넘기는 매개변수는 자료 변수를 나타낸다. 호출할 때 그 자리에는 표 함수나 자료
변수의 이름을 주며, 다른 것을 주면 그 함수의 오류가 난다. moniac은 모형의 매크로를
정의들보다 앞에 블록으로 쓰고, 쓴 글을 읽으면 같은 모형이 된다.

## 식 { #expressions }

**LANG-EXPR-1**{ #LANG-EXPR-1 } 식에는 다음 연산자를 쓴다. 결합이 가장 느슨한 것부터 가장 단단한 것
순서다.

| 연산자 | 뜻 | 결합 방향 |
|---|---|---|
| `a if c else b` | `c`가 참인 곳은 `a`, 나머지는 `b` | 오른쪽 |
| `or` | 둘 중 하나가 참 | 왼쪽 |
| `and` | 둘 다 참 | 왼쪽 |
| `not` | 거짓 | (앞에 붙음) |
| `== != < <= > >=` | 비교 | 연쇄 |
| `+ -` | 덧셈, 뺄셈 | 왼쪽 |
| `* / // %` | 곱셈, 나눗셈, 내림 나눗셈, 나머지 | 왼쪽 |
| `+ -` | 부호 | (앞에 붙음) |
| `**` | 거듭제곱 | 오른쪽 |

거듭제곱은 왼쪽 부호보다 단단하게, 오른쪽 부호보다 느슨하게 결합한다. 그래서 `-2**2`는 −4이고
`2**-1`은 0.5다. 괄호는 보통처럼 묶는다.

**LANG-EXPR-2**{ #LANG-EXPR-2 } 연산자는 다음처럼 달리 써도 된다.

| 표기 | 뜻 |
|---|---|
| `^` | `**` |
| `×`, `·` | `*` |
| `÷` | `/` |
| `−`(빼기 기호) | `-` |
| `=`(식 안의 등호 하나) | `==` |
| `<>`, `≠` | `!=` |
| `≤`, `≥` | `<=`, `>=` |
| `:AND:`, `:OR:`, `:NOT:`(대소문자 무관) | `and`, `or`, `not` |

**LANG-EXPR-3**{ #LANG-EXPR-3 } 연쇄 비교 `a < b <= c`는 이웃한 쌍이 모두 성립할 때 참이다. 피연산자는
각각 한 번만 계산한다.

**LANG-EXPR-4**{ #LANG-EXPR-4 } 호출은 이름 뒤에 괄호를 두고 그 안에 인수를 쉼표로 나누어 쓴다. 인수에는
이름을 붙이지 않는다. 이름이 무엇을 가리키는지는 [FN-CALL-1](functions.md#FN-CALL-1)이 정한다.

**LANG-EXPR-5**{ #LANG-EXPR-5 } 점의 표는 `WITH_LOOKUP`의 둘째 인수로만 나온다. 표는 숫자 쌍 `(x, y)`를
괄호나 대괄호로 묶은 목록이며, 맨 앞에 Vensim의 범위를 둘 수 있다. 괄호로 묶은 점 하나짜리 표는
쉼표로 끝낸다(`((3, 7),)`).

**LANG-EXPR-6**{ #LANG-EXPR-6 } 다음 이름은 예약된 이름이며 실행의 값을 가리킨다
([SEM-TIME-4](semantics.md#SEM-TIME-4)). `time`, `dt`와 `time_step`과 `TIME STEP`, `initial_time`과
`INITIAL TIME`, `final_time`과 `FINAL TIME`, `saveper`는 대소문자와 관계없이 예약되어 있다. `PI`는
원주율 π이고, `INF`는 무한대다([LANG-LEX-7](#LANG-LEX-7)).

**LANG-EXPR-7**{ #LANG-EXPR-7 } 함수 이름은 대소문자를 구분하지 않는다. 공백을 넣어 쓴 Vensim 이름은
밑줄을 넣은 이름과 같다. `IF THEN ELSE`, `DELAY FIXED`, `RANDOM NORMAL`, `RANDOM UNIFORM`,
`PULSE TRAIN`, `SAMPLE IF TRUE`, `PINK NOISE`, `WITH LOOKUP`, 그리고 [함수 이름](#function-names)의
표에 공백을 넣어 적은 나머지 이름이 그렇다. 내장 함수의 이름은 [함수 이름](#function-names)에 있다.

**LANG-EXPR-8**{ #LANG-EXPR-8 } 그 밖의 것은 식이 아니다. 문자열, [LANG-MOD-4](#LANG-MOD-4)의 경로가
아닌 속성, [LANG-DIM-6](#LANG-DIM-6)의 첨자가 아닌 인덱싱, 이름 붙은 인수,
매크로([LANG-MACRO-1](#LANG-MACRO-1))가 아니면서 모형 텍스트 안에서 정의한 함수를 비롯해 프로그래밍
언어의 다른 구문은 모두 오류이며, 모형을 실행하기 전에 알린다.

## 시뮬레이션 설정 { #simulation-settings }

**LANG-SET-1**{ #LANG-SET-1 } 지시문은 `@`와 이름으로 시작하며 이름의 대소문자는 가리지 않는다.
`@sim key=value ...`(또는 `@time`, `@settings`)는 나열한 키를 설정한다.

| 키(대소문자 무관) | 값 |
|---|---|
| `start`, `stop`, `dt`, `saveper` | 숫자 |
| `method`, `integration` | 적분 방법([LANG-SET-4](#LANG-SET-4)) |
| `unit`, `time_unit`, `units` | 시간 단위. 따옴표로 묶으면 공백을 넣을 수 있다 |

`@method NAME`은 적분 방법을, `@title TEXT`는 모형의 제목을 정한다. 다른 지시문이나 다른 키는
오류다.

**LANG-SET-2**{ #LANG-SET-2 } Vensim의 제어 줄은 값 하나를 정한다. `INITIAL TIME = n`은 시작 시각을,
`FINAL TIME = n`은 종료 시각을, `TIME STEP = n`은 dt를, `SAVEPER = n`은 저장 간격을 정한다.
대소문자는 가리지 않고, 낱말 사이에는 공백이나 밑줄을 쓴다. 값은 숫자이거나, 그때까지 정한 타임스텝(없으면 1)을 뜻하는 `TIME STEP`이나
`DT`다. 시작 시각, 종료 시각, 타임스텝 뒤 대괄호에 쓴 단위는 시간 단위가 아직 정해지지 않았을 때 시간 단위를
정한다.

**LANG-SET-3**{ #LANG-SET-3 } 설정이 없으면 모형은 0부터 100까지 `dt` 1로 실행하고, 타임스텝마다 저장하며,
`euler`를 쓴다. 시간 단위는 없다. 머리말의 설정([LANG-FM-1](#LANG-FM-1))이 먼저 적용되고, 그다음
지시문과 제어 줄이 쓴 순서대로 적용되며 나중 것이 앞의 것을 바꾼다. 실행할 때 준 인수는 그
실행에서 이 모두를 바꾼다.

**LANG-SET-4**{ #LANG-SET-4 } 적분 방법은 `euler`, `rk2`, `rk4`, `rk45`, `rk23`, `dop853`, `radau`,
`bdf`, `lsoda`이며 대소문자는 가리지 않는다. 각 방법은 [SEM-INT-1](semantics.md#SEM-INT-1)부터
[SEM-INT-6](semantics.md#SEM-INT-6)까지가 정한다. 다른 이름으로 실행하면 오류다.

## 머리말 { #front-matter }

**LANG-FM-1**{ #LANG-FM-1 } 다음 머리말 키에는 뜻이 있다. 다른 키는 모형의 메타데이터로 보관할 뿐 아무것도
바꾸지 않는다.

| 키 | 값 | 뜻 |
|---|---|---|
| `id`, `name` | 텍스트 | 모형의 이름([LANG-DOC-6](#LANG-DOC-6)) |
| `title`, `description` | 텍스트, 또는 언어 코드에서 텍스트로 가는 매핑 | 독자에게 보여 준다 |
| `summary` | `description`과 같음 | `description`이 없을 때 독자에게 보여 준다 |
| `time` | `start`, `stop`, `dt`, `saveper`, `unit`(또는 `time_unit`), `method`가 든 매핑 | 시뮬레이션 설정 |
| `start`, `stop`, `dt`, `saveper`, `time_unit`, `method` | `time`과 같음 | 같은 설정. 둘 다 주면 `time`을 따른다 |
| `labels` | 언어 코드에서 '이름에서 표시 이름으로 가는 매핑'으로 가는 매핑 | 요소의 표시 이름 |
| `references` | 텍스트 목록 | 인용 문헌 |
| `experiments` | 사고실험 목록([LANG-FM-3](#LANG-FM-3)) | |
| `game` | 매핑([LANG-FM-4](#LANG-FM-4)) | 의사결정 게임 |
| `domain`, `pattern` | 텍스트나 목록 | 라이브러리의 분류어 |
| `layout` | 이름에서 위치로 가는 매핑([LANG-FM-5](#LANG-FM-5)) | 구조도에서 변수를 그리는 자리. 실행 결과의 숫자는 바꾸지 않는다 |

**LANG-FM-2**{ #LANG-FM-2 } `time`을 주면 매핑이어야 하며, 다른 것이면 오류다.

**LANG-FM-3**{ #LANG-FM-3 } `experiments`는 목록이고, 목록의 사고실험은 각각 다음 키가 든 매핑이다.
`id`는 반드시 있어야 하며, 다른 키는 보관할 뿐 아무것도 바꾸지 않는다. 사고실험을 실행하면 기준
시나리오와 시나리오를 같은 설정으로 실행한다.

- `id`: 시나리오의 이름인 텍스트. YAML이 정수나 날짜로 읽은 값은 그 텍스트가 된다(`2030`,
  `2030-01-01`). 그 밖의 값은 오류다. 두 사고실험의 `id`가 같거나, `id`가 기준 시나리오의
  이름인 `baseline`이어도 오류다.
- `question`: 물음. 텍스트, 또는 언어 코드에서 텍스트로 가는 매핑이다.
- `params`: 시나리오에서 바꿀 모형의 상수, 표 함수, 자료 변수와 그 값. 차원이 있는 상수는
  `capacity[provinces]`처럼 바꿀 원소를 대괄호에 적을 수 있다. 상수와 자료 변수의 값은 유한한
  숫자이거나, 이 언어의 숫자로 쓴 텍스트다([LANG-LEX-6](#LANG-LEX-6)). 표 함수의 값은
  `[[0, 0], [1, 3]]`처럼 그런 숫자의 쌍이 하나 이상 든 점의 목록이며, 원래의 점을 모두 대신한다.
- `baseline`: 기준 시나리오에서 바꿀 것. `params`처럼 쓴다.
- `run`: 두 실행의 설정. `start`, `stop`, `dt`, `saveper`, `method`는 `time`에서와
  같다([LANG-FM-1](#LANG-FM-1)). `seed`는 난수를 정하는 정수이고 `rng`는 그 다른 이름이며, 둘의 값이
  다르면 오류다. `data`는 자료 변수에서 유한한 숫자로 가는 매핑이고, 같은 변수가 `params`나
  `baseline`에도 있으면 그쪽 값을 따른다. 시간 단위와 상수는 모형에 속하므로 실행의 설정이 아니다.
  두 실행에서 모두 바꿀 상수는 `baseline`과 `params`에 각각 적는다.
- `watch`: 비교할 변수의 목록. 저량, 유량, 보조변수, 자료를 쓴다. 차원이 있는 변수의 이름은 모든
  원소를 뜻하고, `people[seoul]`은 그중 하나를 뜻한다.

그 밖의 것은 사고실험과 키를 밝히는 오류이며, 모형에 없는 상수나 변수도 그렇다. 문서는 읽을 때
검사하고, 프로그램이 만든 모형은 사고실험을 꺼낼 때 검사한다.

**LANG-FM-4**{ #LANG-FM-4 } `game`은 다음 키만 쓰는 매핑이다. `decision`은 반드시 있어야 한다.

- `decision`: 사람이 정하는 상수
- `switch`: 사람이 게임하는 동안 1로 두는 상수
- `observe`: 사람이 보는 변수의 목록
- `period`: 의사결정 사이의 시간. 모형의 타임스텝(`dt`) 하나 이상인 숫자다. 한 라운드는 이 시간에
  가장 가까운 정수 개의 타임스텝 동안 이어진다.
- `horizon`: 게임이 끝나는 시각. 유한한 숫자다.
- `score`: 마지막 값이 점수인 변수
- `minimize`: 점수가 낮을수록 좋은지 여부. `true`나 `false`이며 기본값은 `true`다.

`observe`와 `score`에서 차원이 있는 변수는 `people[seoul]`처럼 원소 하나를 가리켜야 한다. 그 밖의 것은
키를 밝히는 오류다. 문서는 읽을 때 검사하고, 프로그램이 만든 모형은 게임을 만들 때 검사한다. 게임은
타임스텝마다 값을 보관한다. 그래서 `period`가 타임스텝 하나보다 짧거나, `horizon`까지 보관할 값이 한
번의 실행이 저장하는 한도([SEM-RUN-5](semantics.md#SEM-RUN-5))를 넘으면 게임을 만들 때 오류가 난다.

**LANG-FM-5**{ #LANG-FM-5 } 위치는 유한한 숫자 두 개의 목록이며, 구조도에서 변수의 한가운데가
놓이는 자리를 뜻한다. 첫 수는 오른쪽으로, 둘째 수는 아래쪽으로 구조도의 단위로 잰다. 두 수는
-500,000에서 500,000 사이이고, 라이브러리가 변수 만 개를 스스로 배치한 구조도도 이 범위에 들어간다.

위치는 머리말의 `layout`과 모형 옆에 있는 파일 `<모형>.layout.json`의 `positions`에서 오며, 둘 다
있으면 파일을 따른다. 위치가 아닌 값은 무시하고 그 변수는 라이브러리가 스스로 배치한다. 매핑이 아닌
`layout`과 그런 표로 읽을 수 없는 파일에는 위치가 없는 것으로 본다.

## 인과지도 { #causal-loop-diagrams }

**LANG-CLD-1**{ #LANG-CLD-1 } 인과지도는 한 줄에 인과 연결 하나를 쓴다. 원인, 화살표, 결과, 그리고
선택 사항인 주석 순서이며, [문법](#grammar)의 `cld_line`으로 읽는다. 화살표는 `->`(`-` 하나 이상
뒤에 `>`), `→`, `⟶`다. 이름에는 공백과 어떤 글자든 넣을 수 있지만 화살표, 괄호, `#`, `:`, `|`는
넣을 수 없다. `#`는 주석을 시작하고, 빈 줄은 건너뛴다.

문서의 인과지도는 `cld` 블록의 텍스트다. 코드 블록이 없는 문서는 머리말 다음 줄부터 끝까지가
인과지도이고, 코드 블록은 있지만 `cld` 블록이 없는 문서에서 인과지도를 읽으면 오류다.

**LANG-CLD-2**{ #LANG-CLD-2 } 주석은 괄호 안의 텍스트, 쌍점 뒤의 텍스트, 또는 공백 뒤의 부호다. 주석이
`+/-`나 `±`로 시작하면 연결의 극성은 `±`다. 아니면 주석에 처음 나오는 `+`, `-`(또는 `−`), `?`가
극성이며, 그런 문자가 없으면 `+`다.

**LANG-CLD-3**{ #LANG-CLD-3 } 주석 안이나 그 뒤에 `||`, `delay`(대소문자 무관), `지연`이 있으면 지연이
있는 연결이다.

## 키워드 { #keywords }

SD-Markdown 0.2에서 뜻이 있는 낱말을 두 언어로 정리하면 다음과 같다.

| 쓰는 곳 | 낱말 |
|---|---|
| 요소의 종류([LANG-DEF-2](#LANG-DEF-2)) | `stock` `저량` · `flow` `유량` · `aux` `보조` `보조변수` · `const` `constant` `상수` · `lookup` `table` `표` · `data` `자료` |
| 차원([LANG-DIM-1](#LANG-DIM-1)) | `dim` `차원` |
| 모듈([LANG-MOD-1](#LANG-MOD-1), [LANG-MOD-2](#LANG-MOD-2), [LANG-MOD-6](#LANG-MOD-6)) | `module` `모듈` · `input` `입력` · `output` `출력` · `from` · `end` `끝` |
| 매크로([LANG-MACRO-1](#LANG-MACRO-1)) | `macro` `매크로` · `return` `반환` · `end` `끝` |
| 저량의 형식([LANG-DEF-4](#LANG-DEF-4)) | `INTEG` |
| 연산자([LANG-EXPR-1](#LANG-EXPR-1)) | `and` `or` `not` `if` `else` · `:AND:` `:OR:` `:NOT:` |
| 예약된 이름([LANG-EXPR-6](#LANG-EXPR-6)) | `time` `dt` `time_step` `initial_time` `final_time` `saveper` `PI` `INF` |
| 지시문([LANG-SET-1](#LANG-SET-1)) | `@sim` `@time` `@settings` `@method` `@title` |
| 제어 줄([LANG-SET-2](#LANG-SET-2)) | `INITIAL TIME` `FINAL TIME` `TIME STEP` `SAVEPER` |
| 코드 블록([LANG-DOC-4](#LANG-DOC-4)) | `sd` `moniac` `stockflow` · `cld` |
| 인과지도의 지연([LANG-CLD-3](#LANG-CLD-3)) | `delay` `지연` `\|\|` |

## 함수 이름 { #function-names }

버전 0.2의 내장 함수를 moniac이 `mn.functions`에 나열하는 이름으로 정리하고, 같은 함수를 뜻하는 다른
표기를 함께 적었다([LANG-EXPR-7](#LANG-EXPR-7)). 어떤 이름이든 대소문자를 바꿔 써도 된다. 함수마다의
정의는 [내장 함수](functions.md)에 있다.

| 이름 | 다른 표기 |
|---|---|
| `ABS`, `EXP`, `LN`, `LOG`, `LOG10`, `SQRT`, `SIN`, `COS`, `TAN`, `ARCSIN`, `ARCCOS`, `ARCTAN`, `TANH`, `SIGN` | |
| `MIN`, `MAX`, `POWER`, `MODULO`, `INTEGER`, `ROUND`, `QUANTUM`, `XIDZ`, `ZIDZ` | |
| `IF_THEN_ELSE` | `IF THEN ELSE` |
| `AND`, `OR`, `NOT` | |
| `STEP`, `PULSE`, `RAMP` | |
| `PULSE_TRAIN` | `PULSE TRAIN` |
| `SMOOTH`, `SMOOTHI`, `SMOOTH3`, `SMOOTH3I`, `SMOOTHN` | |
| `DELAY1`, `DELAY1I`, `DELAY3`, `DELAY3I`, `DELAYN` | |
| `DELAY_FIXED` | `DELAY FIXED` |
| `DELAY_CONVEYOR` | `DELAY CONVEYOR` |
| `QUEUE_FIFO` | `QUEUE FIFO` |
| `ACTIVE_INITIAL` | `ACTIVE INITIAL` |
| `TREND`, `FORECAST`, `INITIAL`, `NPV` | |
| `SAMPLE_IF_TRUE` | `SAMPLE IF TRUE` |
| `RANDOM_UNIFORM` | `RANDOM UNIFORM` |
| `RANDOM_NORMAL` | `RANDOM NORMAL` |
| `RANDOM_POISSON` | `RANDOM POISSON` |
| `RANDOM_EXPONENTIAL` | `RANDOM EXPONENTIAL` |
| `RANDOM_GAMMA` | `RANDOM GAMMA` |
| `RANDOM_BETA` | `RANDOM BETA` |
| `RANDOM_TRIANGULAR` | `RANDOM TRIANGULAR` |
| `RANDOM_BINOMIAL` | `RANDOM BINOMIAL` |
| `RANDOM_WEIBULL` | `RANDOM WEIBULL` |
| `PINK_NOISE` | `PINK NOISE` |
| `WITH_LOOKUP` | `WITH LOOKUP` |
| `LOOKUP_FORWARD` | `LOOKUP FORWARD` |
| `LOOKUP_BACKWARD` | `LOOKUP BACKWARD` |
| `LOOKUP_INVERT` | `LOOKUP INVERT` |
| `LOOKUP_AREA` | `LOOKUP AREA` |
| `GET_DATA_AT_TIME` | `GET DATA AT TIME` |
| `SUM`, `PROD`, `VMIN`, `VMAX`, `ELMCOUNT` | |
| `ALLOCATE_BY_PRIORITY` | `ALLOCATE BY PRIORITY` |
| `VECTOR_SELECT` | `VECTOR SELECT` |
| `VECTOR_SORT_ORDER` | `VECTOR SORT ORDER` |
| `VECTOR_RANK` | `VECTOR RANK` |
| `INTEG` | (저량 정의 전체로만, [LANG-DEF-4](#LANG-DEF-4)) |

## 문법 { #grammar }

아래 문법은 [`sd-markdown.lark`](sd-markdown.lark) 파일로도 공개한다. 표기법은
[Lark](https://github.com/lark-parser/lark) 파서의 것으로, EBNF의 한 형태이며 파일 첫머리에
설명이 있다. 문법 파일은 영어로 쓴 원문 하나뿐이다. moniac의 테스트는 이 문법으로 모든 예를 읽는다.

**LANG-GRAM-1**{ #LANG-GRAM-1 } 모형 코드가 SD-Markdown 0.2를 따르려면 세 가지를 갖춰야 한다. 논리 줄은
모두 문법의 `line`이 받아들이고, 인과지도의 줄은 모두 `cld_line`이 받아들이며, 코드는 이 페이지의
규칙을 지켜야 한다. moniac 문서의 SD-Markdown 예는 모두 이 언어를 따른다. 대상은 다음과 같다.

- `docs/en`과 `docs/ko` 아래 페이지와 README의 `sd`, `cld`, `markdown` 코드 블록
- 파이썬 예에서 `mn.parse`와 `mn.cld`에 준 텍스트. 오류를 보여 주려고 `try` 블록에 넣은 예는 뺀다
- 문서에 나오는 `%%sd` 셀
- 라이브러리와 `examples/`의 모든 모형

**LANG-GRAM-2**{ #LANG-GRAM-2 } moniac은 이 언어를 따르는 문서를 모두 읽는다.

````text
// SD-Markdown, language version 0.2: the grammar of model code and of causal loop
// diagram lines.
//
// Part of the moniac specification (https://voidmain443.github.io/moniac/spec/), under
// CC BY 4.0. The rules LANG-DOC-1 to LANG-DOC-6 say which parts of a document are model
// code, and LANG-LEX-1 to LANG-LEX-4 turn model code into logical lines: comments are
// removed and continued lines joined before this grammar reads a line. Rules of the
// specification that depend on meaning (which names exist, how many arguments a
// function takes) are not part of the grammar.
//
// The notation is Lark's (https://github.com/lark-parser/lark), a form of EBNF:
//
//   a b       a, then b                 a | b      a or b
//   a?        a, optional               [a]        a, optional
//   a*        zero or more a            a+         one or more a
//   "x"       the text x                /re/       a Python regular expression
//   ?rule     a rule that stands for its only part (no effect on what is accepted)
//   _name     a part left out of the parse tree (no effect on what is accepted)
//   r{x}      the template r with x filled in
//
// Rule names are lower case, token names upper case. Blanks (spaces and tabs) may
// separate any two tokens and are otherwise ignored. A logical line of model code is
// read from the start symbol `line`, a line of a causal loop diagram from `cld_line`.

line: directive
    | control_line
    | dimension
    | block_line
    | definition

// ---------------------------------------------------------------------------------
// Modules and macros (LANG-MOD-1 to LANG-MOD-7, LANG-MACRO-1 and LANG-MACRO-2)
// ---------------------------------------------------------------------------------

// The lines that open and close a block, and the lines that stand only inside one. The
// lines between "module NAME:" or "macro NAME(...):" and "end" are lines of this
// grammar themselves; which of them a block may hold is said by the rules.
?block_line: module_open
           | module_from
           | input
           | output
           | macro_open
           | result
           | END

module_open: MODULE BLOCK_NAME ":"
// A copy of a module of the document, or a model of the library, with arguments.
module_from: MODULE BLOCK_NAME FROM SOURCE ("(" [argument ("," argument)* ","?] ")")?
argument: member "=" expr
member: BLOCK_NAME ("." DEF_NAME)*
input: INPUT DEF_NAME subscripts? _rhs{expr}
output: OUTPUT BLOCK_NAME ("," BLOCK_NAME)* ","?
macro_open: MACRO BLOCK_NAME "(" [BLOCK_NAME ("," BLOCK_NAME)* ","?] ")" ":"
result: RETURN expr

// ---------------------------------------------------------------------------------
// Dimensions (LANG-DIM-1 to LANG-DIM-6)
// ---------------------------------------------------------------------------------

// A dimension and its elements. An element that is not a name is written in quotes.
dimension: DIM DEF_NAME ":" element ("," element)* ","?
element: NAME | STRING

// The subscripts of a variable: its dimensions or their elements. The bracket follows
// the name without a blank. In an expression a dimension may be marked with "!" for
// SUM, PROD, VMIN or VMAX to remove it (LANG-DIM-6).
subscripts: _SUB_OPEN element ("," element)* ","? "]"
marked_subscripts: _SUB_OPEN _marked ("," _marked)* ","? "]"
_marked: element | marked
marked: NAME "!"

// A list of numbers, one for each element (LANG-DIM-4). A ";" separates like a ",".
values: signed_number (_VALUE_SEP signed_number)+ _VALUE_SEP?

// ---------------------------------------------------------------------------------
// Definitions (LANG-DEF-1 to LANG-DEF-10)
// ---------------------------------------------------------------------------------

?definition: stock
           | flow
           | const
           | aux
           | lookup
           | data
           | plain

stock: STOCK _defined{_stock_body, _stock_values}
flow: FLOW DEF_NAME subscripts? ends? _rhs{expr}
    | DEF_NAME subscripts? ends _rhs{expr}
const: CONST _defined{expr, _const_values}
aux: AUX DEF_NAME subscripts? _rhs{expr}
lookup: LOOKUP DEF_NAME _rhs{points}
data: DATA DEF_NAME UNIT?
    | DATA DEF_NAME _rhs{signed_number}
plain: _defined{_plain_body, _stock_values}

// A name and what defines it. Only a name with subscripts takes a list of values.
_defined{body, listed}: DEF_NAME _rhs{body}
                      | DEF_NAME subscripts _rhs{listed}

_stock_body: integ | expr
_plain_body: integ | expr | points
_stock_values: integ | integ_values | expr | values
_const_values: expr | values

// The unit goes before the "=" or at the end of the line, not in both places; at the
// end it follows a blank.
_rhs{body}: UNIT? "=" body
          | "=" body UNIT_AFTER

// A flow's ends: the stock it drains, an arrow, the stock it fills. Either may be empty.
ends: ":" end? ARROW end?
?end: NAME | path

// A stock written in Vensim's style: INTEG(rate, initial value).
integ: INTEG "(" expr "," expr ")"
integ_values: INTEG "(" expr "," values ")"

// The points of a lookup, after an optional Vensim range [(x0,y0)-(x1,y1)].
points: (range ","?)? point ("," point)* ","?
point: "(" signed_number "," signed_number ")"
range: "[" point "-" point "]"

// ---------------------------------------------------------------------------------
// Expressions (LANG-EXPR-1 to LANG-EXPR-8), from the loosest binding to the tightest
// ---------------------------------------------------------------------------------

?expr: conditional

?conditional: or_test
            | or_test IF or_test ELSE conditional

?or_test: and_test (OR and_test)*
?and_test: not_test (AND not_test)*
?not_test: NOT not_test -> negation
         | comparison
?comparison: arith (COMPARE arith)*
?arith: term (ADD term)*
?term: factor (MUL factor)*
?factor: SIGN factor -> signed
       | power
?power: atom (POW factor)?

?atom: NUMBER
     | name
     | subscripted
     | call
     | with_lookup
     | "(" expr ")"

// A name with dots is the path of a member of a module (LANG-MOD-4).
name: NAME | path | RESERVED_PHRASE
path: PATH_PART ("." PATH_PART)+
subscripted: name marked_subscripts
call: (FUNCTION | path) "(" [expr ("," expr)* ","?] ")"

// WITH_LOOKUP(x, table) is the only place where a table of points may appear.
with_lookup: WITH_LOOKUP "(" expr "," table ")"
table: "(" _table_range? point "," ")"
     | "(" _table_range? point ("," _point_any)+ ","? ")"
     | "[" _table_range? _point_any ("," _point_any)* ","? "]"
_table_range: range ","?
_point_any: point | list_point
list_point: "[" signed_number "," signed_number "]"

signed_number: SIGN? NUMBER

// ---------------------------------------------------------------------------------
// Simulation settings (LANG-SET-1 to LANG-SET-4)
// ---------------------------------------------------------------------------------

directive: SIM_DIRECTIVE setting*
         | METHOD_DIRECTIVE METHOD
         | TITLE_DIRECTIVE TITLE_TEXT?
setting: TIME_KEY "=" signed_number
       | METHOD_KEY "=" METHOD
       | UNIT_KEY "=" SETTING_TEXT

control_line: CONTROL_NAME "=" _control_value UNIT?
_control_value: signed_number | DT_NAME

// ---------------------------------------------------------------------------------
// Causal loop diagrams (LANG-CLD-1 to LANG-CLD-3)
// ---------------------------------------------------------------------------------

cld_line: cld_name CLD_ARROW cld_name cld_mark? CLD_DELAY?
cld_name: CLD_WORD+
cld_mark: "(" CLD_TEXT? ")"
        | ":" CLD_TEXT
        | CLD_SIGN

// ---------------------------------------------------------------------------------
// Tokens
// ---------------------------------------------------------------------------------

// Element keywords, English and Korean (LANG-DEF-2). A keyword is followed by a blank.
STOCK: /(?:stock|저량)(?=[ \t])/
FLOW: /(?:flow|유량)(?=[ \t])/
AUX: /(?:aux|보조변수|보조)(?=[ \t])/
CONST: /(?:constant|const|상수)(?=[ \t])/
LOOKUP: /(?:lookup|table|표)(?=[ \t])/
DATA: /(?:data|자료)(?=[ \t])/
DIM: /(?:dim|차원)(?=[ \t])/

// The words of modules and macros, English and Korean. Each is followed by a blank and
// a name, so a variable may still be called "module" or "input".
MODULE: /(?:module|모듈)(?=[ \t]+[^\W\d])/
MACRO: /(?:macro|매크로)(?=[ \t]+[^\W\d])/
INPUT: /(?:input|입력)(?=[ \t]+[^\W\d])/
OUTPUT: /(?:output|출력)(?=[ \t]+[^\W\d])/
RETURN: /(?:return|반환)(?=[ \t]+\S)/
FROM: /from(?!\w)/
END: /(?:end|끝)(?!\w)/
// What "module NAME from" names: a module of the document or a model of the library,
// in quotes. It is a name and never a path of a file (LANG-MOD-6).
SOURCE: /"[^"]*"|'[^']*'/

// Names (LANG-LEX-5). A name is a Unicode identifier that is not a Python keyword.
// A defined name is also not reserved and does not start with two underscores.
NAME: /(?!(?:False|None|True|and|as|assert|async|await|break|class|continue|def|del|elif|else|except|finally|for|from|global|if|import|in|is|lambda|nonlocal|not|or|pass|raise|return|try|while|with|yield)(?!\w))[^\W\d]\w*/
// A part of a path: a name that does not start with two underscores (LANG-MOD-4).
PATH_PART: /(?!(?:False|None|True|and|as|assert|async|await|break|class|continue|def|del|elif|else|except|finally|for|from|global|if|import|in|is|lambda|nonlocal|not|or|pass|raise|return|try|while|with|yield)(?!\w))(?!__)[^\W\d]\w*/
DEF_NAME: /(?!(?:False|None|True|and|as|assert|async|await|break|class|continue|def|del|elif|else|except|finally|for|from|global|if|import|in|is|lambda|nonlocal|not|or|pass|raise|return|try|while|with|yield)(?!\w))(?!(?i:time|dt|time_step|initial_time|final_time|saveper)(?!\w))(?!(?:PI|INF)(?!\w))(?!__)[^\W\d]\w*/
// The name of a module, a port, a macro or a parameter: a defined name without two
// underscores in a row, which join the parts of a path in the model's code.
BLOCK_NAME: /(?!(?:False|None|True|and|as|assert|async|await|break|class|continue|def|del|elif|else|except|finally|for|from|global|if|import|in|is|lambda|nonlocal|not|or|pass|raise|return|try|while|with|yield)(?!\w))(?!(?i:time|dt|time_step|initial_time|final_time|saveper)(?!\w))(?!(?:PI|INF)(?!\w))(?!\w*__)[^\W\d]\w*/

// Reserved names written as two words, as Vensim writes them (LANG-EXPR-6).
RESERVED_PHRASE: /(?i:TIME[ \t]+STEP|INITIAL[ \t]+TIME|FINAL[ \t]+TIME)(?!\w)/

// A function: a name, or a Vensim function name written with blanks (LANG-EXPR-7).
FUNCTION: NAME
        | /(?i:IF[ \t]+THEN[ \t]+ELSE|DELAY[ \t]+FIXED|RANDOM[ \t]+NORMAL|RANDOM[ \t]+UNIFORM|PULSE[ \t]+TRAIN|SAMPLE[ \t]+IF[ \t]+TRUE|PINK[ \t]+NOISE|DELAY[ \t]+CONVEYOR|QUEUE[ \t]+FIFO|ACTIVE[ \t]+INITIAL|LOOKUP[ \t]+FORWARD|LOOKUP[ \t]+BACKWARD|LOOKUP[ \t]+INVERT|LOOKUP[ \t]+AREA|ALLOCATE[ \t]+BY[ \t]+PRIORITY|RANDOM[ \t]+POISSON|RANDOM[ \t]+EXPONENTIAL|RANDOM[ \t]+GAMMA|RANDOM[ \t]+BETA|RANDOM[ \t]+TRIANGULAR|RANDOM[ \t]+BINOMIAL|RANDOM[ \t]+WEIBULL|VECTOR[ \t]+SELECT|VECTOR[ \t]+SORT[ \t]+ORDER|VECTOR[ \t]+RANK|GET[ \t]+DATA[ \t]+AT[ \t]+TIME)(?!\w)/
WITH_LOOKUP: /(?i:WITH(?:[ \t]+|_)LOOKUP)(?!\w)/
INTEG: /(?i:INTEG)(?!\w)/

// Numbers (LANG-LEX-6): decimal, with an optional fraction and exponent; an
// underscore may separate two digits.
NUMBER: /(?:[0-9](?:_?[0-9])*(?:\.(?:[0-9](?:_?[0-9])*)?)?|\.[0-9](?:_?[0-9])*)(?:[eE][+-]?[0-9](?:_?[0-9])*)?(?!\w)/

// Operators (LANG-EXPR-2 to LANG-EXPR-5), with the typographic and Vensim spellings.
OR: /or(?!\w)/ | /:OR:/i
AND: /and(?!\w)/ | /:AND:/i
NOT: /not(?!\w)/ | /:NOT:/i
IF: /if(?!\w)/
ELSE: /else(?!\w)/
COMPARE: "==" | "!=" | "<>" | "<=" | ">=" | "<" | ">" | "=" | "≤" | "≥" | "≠"
ADD: "+" | "-" | "−"
SIGN: "+" | "-" | "−"
MUL: "*" | "/" | "//" | "%" | "×" | "÷" | "·"
POW: "**" | "^"
ARROW: "->" | "→"

// Subscripts (LANG-DIM-2): the bracket directly after a name, and an element in quotes.
// An element is words with one blank between them, without a comma, a square bracket,
// a quote, a backslash, one of ! # ; : = or a control character. LANG-DIM-1 also keeps
// out every character that is not a letter, a mark, a number, punctuation or a symbol.
_SUB_OPEN: /(?<=\w)\[/
STRING: /"[^\s,\[\]!"'#;:=\\\x00-\x1f\x7f-\x9f]+(?: [^\s,\[\]!"'#;:=\\\x00-\x1f\x7f-\x9f]+)*"|'[^\s,\[\]!"'#;:=\\\x00-\x1f\x7f-\x9f]+(?: [^\s,\[\]!"'#;:=\\\x00-\x1f\x7f-\x9f]+)*'/
_VALUE_SEP: "," | ";"

// A unit in square brackets; its text has its own grammar (UNIT-1).
UNIT: /\[[^\[\]]*\]/
UNIT_AFTER: /(?<=[ \t])\[[^\[\]]*\]/

// Settings
SIM_DIRECTIVE: /@(?i:sim|time|settings)(?!\w)/
METHOD_DIRECTIVE: /@(?i:method)(?!\w)/
TITLE_DIRECTIVE: /@(?i:title)(?!\w)/
TITLE_TEXT: /\S.*/
TIME_KEY: /(?i:start|stop|dt|saveper)(?!\w)/
METHOD_KEY: /(?i:method|integration)(?!\w)/
UNIT_KEY: /(?i:unit|time_unit|units)(?!\w)/
METHOD: /(?i:euler|rk2|rk4|rk45|rk23|dop853|radau|bdf|lsoda)(?!\w)/
SETTING_TEXT: /"[^"]*"|'[^']*'|[^\s"']\S*/
CONTROL_NAME: /(?i:INITIAL[ _]TIME|FINAL[ _]TIME|TIME[ _]STEP|SAVEPER)(?!\w)/
DT_NAME: /(?i:TIME[ _]STEP|DT)(?!\w)/

// Causal loop diagrams
CLD_ARROW: /-+>|→|⟶/
CLD_WORD: /(?:(?!-+>)[^\s()#:→⟶|>+\-−±?])(?:(?!-+>)[^\s()#:→⟶|>])*/
CLD_TEXT: /[^)]+/
CLD_SIGN: /[+\-−±?]/
CLD_DELAY: /\|\||(?i:delay)(?!\w)|지연/

%ignore /[ \t]+/
````

moniac의 파서는 이 문법이 받아들이는 줄을 모두 받아들이고, 그 밖의 줄은 거부한다.

## 버전 0.2의 한계 { #limits-of-version-02 }

**LANG-LIMIT-1**{ #LANG-LIMIT-1 } SD-Markdown 0.2는 유량과 저량의 연결을 유량의 끝으로 쓴다
(`flow out: a ->`). 모형에서 어느 쪽이 연결을 적었는지는 상관없다. 저량이 `inflows`나 `outflows`에
넣은 유량은 그 저량을 끝에 적어서 쓰고, 다시 읽은 모형은 연결과 결과가 같다.

[모형 IR](ir.md)과 파이썬 API가 담는 것 가운데 이 언어로 쓸 형식이 없는 부분이 있다. IR의 JSON
형식은 이 모두를 그대로 담는다.

- 모형의 숫자를 바꾸는 부분은 빼고 쓰지 않는다. 두 저량이 같은 쪽에서 가리키는 유량, 끝 구간을
  연장하는 표 함수(`extrapolate`), 여러 차원에 속한 원소에 대해 정의한 변수가 있으면
  `to_markdown()`, `to_text()`, `.md` 파일로의 `save()`가 `ModelError`를 낸다. 오류는 해당 요소의
  이름과 모형을 저장하는 방법을 알려 준다.
- 줄을 다시 읽을 수 없는 차원도 같은 방식으로 거부하고, 오류에서 차원과 원소의 이름을 알린다. 원소 이름의
  괄호는 그 이름 안에서 닫혀야 한다. `dim r = north, sou(th` 뒤에서는 다음 줄까지 이 차원의 줄이 되기
  때문이다([LANG-LEX-2](#LANG-LEX-2)). Vensim이나 XMILE 파일에는 이런 원소가 있을 수 있다.
- 다시 읽었을 때 같은 단위([UNIT-4](units.md#UNIT-4))가 되지 않는 단위도 같은 방식으로 거부한다.
  단위의 대괄호 안에는 `[`, `]`, `#`를 쓸 형식이 없고, 단위의 괄호는 닫혀야 한다. 단위 안의 줄바꿈과
  이어진 공백은 공백 하나로 쓰며, 그래도 같은 단위다.
- 다시 읽었을 때 다른 값이 되는 적분 방법과 시간 단위도 거부하고, 오류에서 설정의 이름을 알린다.
  예를 들어 `euler stop=7`이라는 텍스트를 `@sim` 줄에 쓰면 종료 시각이 바뀐다.
- 보여 주기만 하는 부분은 빼고 쓴다. 요소의 표시 이름(머리말의 `labels`가 대신 언어별 표시 이름을
  준다)과 여러 언어로 쓴 요소 설명이 그렇다. 설명은 그중 하나만 쓴다.
- 자료 변수의 시간별 값은 빼고 쓴다. 다시 읽은 모형에는 값이 없는 자료 변수가 있고, 이 모형을
  실행하면 오류가 난다.

SD-Markdown 0.2에는 차원의 부분 범위와 차원 사이의 대응이 없다. 원소가 같은 두 차원은 서로 다른
차원이고, 두 차원에 모두 속한 원소는 이름만으로 어느 한 차원의 원소를 고를 수 없다.
