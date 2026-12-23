# Vensim과 Stella

이 페이지는 영어 명세 [Vensim and Stella](https://voidmain443.github.io/moniac/spec/differences/)
페이지의 번역이다. 영어 원문과 번역이 다르면 영어 원문을 따른다.

이 페이지는 참고용이다. 이 명세와 Vensim, Stella 사이의 차이 가운데 확인한 것만 적었다. 각 차이는
[SDXorg 테스트 모형](https://github.com/SDXorg/test-models/tree/21aab02739dc5187bc9564e4d3de14e575905d2f)의
모형과 그 기준 결과, 또는 moniac의 테스트로 확인했다. 비교 전체는 [적합성 점검](../conformance.md)
페이지에 있다. 이 페이지를 쓰면서 두 도구를 실행하지는 않았고, 확인하지 않은 차이는 적지 않았다.

테스트 모형의 XMILE 파일도 읽는다. 대부분 Vensim 모형을 옮긴 것이고 기준 결과도 Vensim에서 나왔다.
XMILE과 Vensim 사이의 차이 하나를 확인해 아래에 적었다. Stella의 실행 결과와는 비교하지 않았다.

## 명세가 고른 의미 { #semantic-choices }

다음 차이는 명세가 고른 의미에서 생긴다. 모두 잠정 규칙이고, 버전 1.0을 위한
[열린 질문](open-questions.md)에도 들어 있다.

| 주제 | 이 명세 | Vensim | 확인에 쓴 것 |
|---|---|---|---|
| 음수의 `MODULO` | 나누는 수의 부호를 따른다. `MODULO(-9.1, 3)`은 2.9다([FN-MATH-4](functions.md#FN-MATH-4)) | 나뉘는 수의 부호를 따른다. 결과는 −0.1 | [`tests/rounding/test_rounding.mdl`](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/rounding/test_rounding.mdl), `tests/subscripted_round`(Vensim 7.3.4) |
| 지연 시간이 타임스텝의 정수배가 아니거나 바뀌는 `DELAY FIXED` | 저장한 입력 사이를 보간하고, 한 타임스텝보다 짧은 지연은 한 타임스텝으로 하며, 지연 시간을 매 타임스텝 읽는다([FN-FIXED-2](functions.md#FN-FIXED-2)) | 지연 시간을 시작할 때 한 번 읽고 타임스텝의 정수배로 반올림한다 | [`tests/delay_fixed/test_delay_fixed.mdl`](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/delay_fixed/test_delay_fixed.mdl) |
| 경계 밖의 `RANDOM NORMAL` | 뽑은 값을 가까운 경계로 자른다([FN-RAND-5](functions.md#FN-RAND-5)) | 경계에서 잘린 정규분포에서 뽑는다. `RANDOM NORMAL(-100, 10, 5, 5)`의 평균은 3.56이고, 이 명세로는 4.58이다 | `random/random_normal`. Vensim PLE 10.1.4로 50만 번 뽑은 `normal_vensim.tab` |
| 경계 밖의 `RANDOM EXPONENTIAL`과 다른 분포 | 뽑은 값을 가까운 경계로 자른다([FN-RAND-5](functions.md#FN-RAND-5)) | 경계에서 잘린 분포에서 뽑는다. `RANDOM EXPONENTIAL(2, 100, 0, 1)`의 평균은 3이고, 이 명세로는 2.14다 | `random/random_exponential`. `exponential_expected.tab`의 통계 |
| `DELAY CONVEYOR`와 `QUEUE FIFO` | 컨베이어와 대기열의 유출을 내는 함수다([FN-CONVEYOR-1](functions.md#FN-CONVEYOR-1), [FN-QUEUE-1](functions.md#FN-QUEUE-1)). 안에 있는 양은 모형을 만드는 사람이 쓰는 저량이다 | Vensim의 `DELAY CONVEYOR`와 `QUEUE FIFO`는 컨베이어 변수와 대기열 변수에 딸린 함수이고 인수가 다르다 | 기준 출력 없음 |
| `VECTOR SELECT`의 동작과 다섯째 인수 | 동작은 호출에 숫자로 쓴 0부터 4까지의 값이고, 다섯째 인수는 받지만 쓰지 않는다([FN-DIM-5](functions.md#FN-DIM-5)) | 동작은 실행 중에 바뀌는 식일 수 있고 4보다 큰 값도 있다. 다섯째 인수는 고른 값이 여럿이거나 없을 때 어떻게 할지 정한다. Vensim의 동작 0~4는 고른 값마다 선택 값을 곱하고 6~10은 곱하지 않는다. Vensim 리더는 앞의 다섯에는 그 곱을 써 넣고, 뒤의 다섯은 moniac의 0~4로 읽는다 | [`tests/vector_select/test_vector_select.mdl`](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/vector_select/test_vector_select.mdl) |

## 도구 사이의 차이 { #differences-between-tools }

다음 차이는 규칙에서 생기지 않는다. moniac이 무엇을 계산하는지는 명세가 이미 정해 두었다.

| 주제 | 이 명세 | Vensim | 확인에 쓴 것 |
|---|---|---|---|
| 정밀도 | IEEE 754 배정밀도 실수([SEM-VAL-1](semantics.md#SEM-VAL-1)) | 맥용 Vensim 6.3과 Vensim PLE 7.1은 이 기준 결과를 단정밀도로 계산했다 | [`tests/exp/test_exp.mdl`](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/exp/test_exp.mdl), [`tests/lookups_with_expr/test_lookups_with_expr.mdl`](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/lookups_with_expr/test_lookups_with_expr.mdl), [`samples/SIR/SIR.mdl`](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/samples/SIR/SIR.mdl), [`samples/Roessler_Chaos/roessler_chaos.mdl`](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/samples/Roessler_Chaos/roessler_chaos.mdl) |
| 난수 | 호출마다 자기 NumPy 난수 흐름에서 뽑는다([FN-RAND-3](functions.md#FN-RAND-3)) | 자체 생성기를 쓰므로 같은 모형에서도 다른 수가 나온다 | [`samples/Query_file/Query_file.mdl`](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/samples/Query_file/Query_file.mdl) |
| 시간 설정 | 실행 전에 정해진다([SEM-TIME-1](semantics.md#SEM-TIME-1)) | 실행 중에 바뀌는 식일 수 있다 | [`tests/control_vars/test_control_vars.mdl`](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/control_vars/test_control_vars.mdl) |

## 이름 { #names }

Vensim은 일부 함수 이름을 `DELAY FIXED`, `IF THEN ELSE`처럼 공백을 넣어 쓰며, SD-Markdown도 이런
이름을 읽는다([LANG-EXPR-7](language.md#LANG-EXPR-7)). 테스트 모형
[`tests/arguments/test_arguments.mdl`](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/arguments/test_arguments.mdl)은
`SMOOTHN`을 `SMOOTH N`으로 쓰는데, SD-Markdown 0.1은 이 이름을 읽지 못한다. Vensim 리더가
`SMOOTH N`과 `DELAY N`을 `SMOOTHN`과 `DELAYN`으로 바꾸며, 그러면 모든 열이 Vensim과 일치한다.

## 이어 쓴 비교 { #comparisons-in-a-row }

SD-Markdown에서 `a > b > c`는 연쇄 비교다. `a > b`와 `b > c`가 모두 참일 때
참이므로([LANG-EXPR-3](language.md#LANG-EXPR-3)) `3 > 2 > 1`은 1이다. XMILE 1.0은 같은 단계의 연산자를
왼쪽부터 묶으므로(표준 3.3.1절) 같은 글이 `(3 > 2) > 1`이 된다. 첫 비교의 값 1이 1보다 크지 않으므로
전체의 값은 0이다. XMILE 리더는 표준이 뜻하는 괄호를 적어 넣고 가져오기 보고서에 `changed` 항목을 남긴다.

Vensim의 [연산자 문서](https://www.vensim.com/documentation/operators.html)는 비교 연산자를 한 단계로
두고 이어 쓴 비교를 어떻게 묶는지는 밝히지 않으며, 이 페이지를 위해 Vensim을 실행하지도 않았다. 그래서
Vensim 리더는 이어 쓴 비교를 읽지 않고, 괄호를 적어 달라는 `ParseError`를 낸다. 둘 다 moniac의
테스트(`tests/test_xmile.py`, `tests/test_vensim_functions.py`)로 확인했다.

## XMILE

XMILE 1.0은 `INT`를 그 수보다 크지 않은 가장 큰 정수로, `MOD`를 내림 나머지로 정의한다(표준 3.3.1절).
Vensim의 `INTEGER`는 소수부를 버리고 `MODULO`는 나뉘는 수의 부호를 따른다. moniac은 XMILE 파일을
표준대로 읽는다. `INT(x)`는 `x // 1`이 되고 `a MOD b`는 `MODULO(a, b)`가 된다. 그래서 반올림 테스트의
XMILE 번역본
[`tests/rounding/test_rounding.xmile`](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/rounding/test_rounding.xmile)은
Vensim이 계산한 기준 결과와 다르다.
