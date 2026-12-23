<!-- scripts/conformance.py가 만든 페이지다. 이 페이지 대신 스크립트를 고친다. -->

# 적합성 점검

moniac은 [SDXorg test-models](https://github.com/SDXorg/test-models)의 모형을 실행하고, 각 모형 옆에 저장된 기준 결과와
비교한다. 모형은 작고, 대부분 내장 함수나 표 함수, 특수 문자가 들어간 이름처럼 기능 하나를
점검한다. 기준 결과는 Vensim, Stella, PySD 가운데 한 도구로 만든 것이어서 그 도구의 동작을
기록할 뿐이다. 정답은 아니므로 아래의 차이마다 어느 쪽에서 생긴 차이인지 밝혔다.

이 페이지는 test-models의 커밋 [`21aab02`](https://github.com/SDXorg/test-models/tree/21aab02739dc5187bc9564e4d3de14e575905d2f)(MIT 라이선스)를 대상으로
`python scripts/conformance.py --write`가 만든다. 그 저장소의 파일은 moniac에 복사하지
않는다. 매주 도는 워크플로 `conformance.yml`이 같은 비교를 실행하고, 전에 통과한 모형이
통과하지 못하면 실패한다.

## 비교 방법

- `.mdl` 파일은 `mn.read_vensim`으로, XMILE 파일(`.xmile`, `.stmx`)은
  `mn.read_xmile(path, strict=True)`로 하나씩 읽고, 파일에 적힌 시간 설정으로 실행하며,
  타임스텝마다 결과를 저장한다. `strict=True`이면 moniac이 나타낼 수 없는 부분(배열, 모듈,
  음수가 될 수 없는 저량)이 있는 파일을 그 부분만 빼고 읽지 않고, 지원하지 않는 모형으로
  센다. 모형 파일이 없는 폴더는 한 줄로 적는다.
- 폴더의 `output.csv`나 `output.tab`에 있는 모든 시각에서, 변수 이름이 붙은 모든 열을
  비교한다. 기준 결과와 다르면 폴더의 다른 결과 파일(`output_stella.csv` 등)과도 비교한다.
- `|moniac − 기준| ≤ rtol·|기준| + atol`이면 일치로 본다. `rtol`은 `1e-6`이고, `atol`은
  출력된 마지막 자리의 반 단위와 `rtol`에 그 열의 최대 절댓값을 곱한 값 가운데 큰 쪽이다.
- `random/` 아래의 폴더에는 Vensim 확률 함수의 통계가 있다. moniac은 호출마다 값을
  200,000개 뽑고, 평균과 분산이 기댓값에서 표준오차의 다섯 배 안에 있으면 일치로 본다.

아래 모형은 허용 오차를 넓혔다. 이유는 '차이' 절에 있다.

- [tests/subscript_2d_arrays/test_subscript_2d_arrays.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/subscript_2d_arrays/test_subscript_2d_arrays.mdl): `rtol = 2e-05`
- [tests/subscript_3d_arrays/test_subscript_3d_arrays.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/subscript_3d_arrays/test_subscript_3d_arrays.mdl): `rtol = 2e-05`
- [tests/subscript_individually_defined_1_of_2d_arrays/subscript_individually_defined_1_of_2d_arrays.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/subscript_individually_defined_1_of_2d_arrays/subscript_individually_defined_1_of_2d_arrays.mdl): `rtol = 2e-05`
- [tests/subscript_individually_defined_stocks/test_subscript_individually_defined_stocks.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/subscript_individually_defined_stocks/test_subscript_individually_defined_stocks.mdl): `rtol = 2e-05`
- [tests/subscripted_trend/test_subscripted_trend.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/subscripted_trend/test_subscripted_trend.mdl): `rtol = 2e-05`
- [tests/exp/test_exp.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/exp/test_exp.mdl): `rtol = 2e-05`
- [tests/exp/test_exp.stmx](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/exp/test_exp.stmx): `rtol = 2e-05`
- [tests/exp/test_exp.xmile](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/exp/test_exp.xmile): `rtol = 2e-05`
- [tests/lookups_with_expr/test_lookups_with_expr.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/lookups_with_expr/test_lookups_with_expr.mdl): `rtol = 2e-05`
- [samples/SIR/SIR.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/samples/SIR/SIR.mdl): `rtol = 2e-05`
- [samples/SIR/SIR.stmx](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/samples/SIR/SIR.stmx): `rtol = 2e-05`
- [samples/SIR/SIR.xmile](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/samples/SIR/SIR.xmile): `rtol = 2e-05`
- [samples/SIR/SIR_legacy.stmx](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/samples/SIR/SIR_legacy.stmx): `rtol = 2e-05`
- [samples/SIR/SIR_reciprocal-dt.xmile](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/samples/SIR/SIR_reciprocal-dt.xmile): `rtol = 2e-05`

## 요약

| 상태 | 모형 수 |
|---|---:|
| 통과 | 187 |
| 차이 | 17 |
| 지원 안 함 | 71 |
| 기준 결과 없음 | 6 |
| 모형 파일 없음 | 2 |
| 합계 | 283 |

지원하지 않는 요소별 모형 수:

| 요소 | 모형 수 |
|---|---:|
| 데이터 방정식과 `GET` 함수 | 16 |
| 변환기가 비워 둔 방정식(`???`) | 14 |
| 파일에 정의가 없는 매크로의 호출(Vensim에서 옮기면서 매크로가 빠졌다) | 8 |
| XMILE 밖의 형식으로 쓴 배열(한 변수에 방정식 여러 개, 차원이 있는 표, 차원에 없는 원소) | 4 |
| 첨자가 있는 표 함수 | 3 |
| 한 변수의 두 차원에 함께 있는 원소 | 3 |
| `COSH` 함수 | 2 |
| 방정식이 없는 변수 | 2 |
| 상수가 아닌 `SMOOTHN`의 차수 | 2 |
| 실행 중에 바뀌는 시간 설정 | 2 |
| 올바른 XML이 아닌 파일 | 2 |
| 음수가 될 수 있는 유입량이 있는, 음수가 될 수 없는 저량(XMILE은 유입량을 제한하지 않는다) | 2 |
| 한 변수에 두 번 쓴 첨자 범위 | 2 |
| 현실성 검사와 첨자가 있는 자료 변수 | 2 |
| XMILE 문법이 아닌 방정식 | 1 |
| `ALLOCATE AVAILABLE` 함수 | 1 |
| `INVERT MATRIX` 함수 | 1 |
| `TABBED ARRAY` 함수 | 1 |
| 결측값 `:NA:` | 1 |
| 동작이 5이거나 계산으로 정해지는 `VECTOR SELECT` | 1 |
| 상수가 아닌 `DELAYN`의 차수 | 1 |

## 차이

기준 결과와 다르거나 허용 오차를 넓힌 모형이다. 원인과 확인 방법을 적었다.

### tests/active_initial/test_active_initial.stmx

**도구 간 차이** (차이). 이 XMILE 파일은 Vensim 모형을 옮긴 것인데 `ACTIVE INITIAL`이 빠져 있다. 그래서 저량의 초기값이 Vensim으로 만든 기준 결과와 다르다. moniac의 결과는 Stella가 이 파일로 만든 `output_stella.csv`와 일치한다.

### tests/active_initial/test_active_initial.xmile

**도구 간 차이** (차이). 이 XMILE 파일은 Vensim 모형을 옮긴 것인데 `ACTIVE INITIAL`이 빠져 있다. 그래서 저량의 초기값이 Vensim으로 만든 기준 결과와 다르다. moniac의 결과는 Stella가 이 파일로 만든 `output_stella.csv`와 일치한다.

### tests/data_from_other_model/model_to_generate_data.mdl

**도구 간 차이** (차이). 이 폴더의 결과 파일은 다른 모형 `test_data_from_other_model.mdl`의 것이다. 그 모형은 이 모형의 실행 결과를 데이터로 읽는다. 두 모형에 함께 있는 이름은 `conflict var`뿐이다.

### tests/delay_fixed/test_delay_fixed.mdl

**정의의 차이** (차이). Vensim은 지연 시간을 초기값으로 고정하고 타임스텝의 정수배로 반올림한다. moniac은 보간하며, 바뀌는 지연 시간(`DT2 = DELAY FIXED(x, Time/2, 4)`)을 매번 다시 읽는다. 지연 시간이 간격의 정수배인 열은 일치한다.

### tests/delay_pipeline/test_pipeline_delays.mdl

**정의의 차이** (차이). 물질 지연은 Vensim과 일치한다. 다만 단계별 지연 시간이 타임스텝보다 짧은 3차 지연은 다르다. moniac은 단계별 지연 시간으로 그대로 나눈다. 2.5스텝의 `DELAY FIXED`는 `tests/delay_fixed`와 같은 이유로 다르다.

### tests/exp/test_exp.mdl

**도구 간 차이** (통과). 기준 결과는 단정밀도로 계산하는 Vensim 6.3 for Mac에서 나왔고, moniac은 배정밀도로 계산한다. 0.1을 단정밀도로 95번 더하면 4.4999957이 된다. 이 값의 `exp`가 기준 결과의 90.0167이고, 배정밀도로 계산한 값은 90.0171이다.

### tests/exp/test_exp.stmx

**도구 간 차이** (통과). 기준 결과는 단정밀도로 계산하는 Vensim 6.3 for Mac에서 나왔고, moniac은 배정밀도로 계산한다. 0.1을 단정밀도로 95번 더하면 4.4999957이 된다. 이 값의 `exp`가 기준 결과의 90.0167이고, 배정밀도로 계산한 값은 90.0171이다.

### tests/exp/test_exp.xmile

**도구 간 차이** (통과). 기준 결과는 단정밀도로 계산하는 Vensim 6.3 for Mac에서 나왔고, moniac은 배정밀도로 계산한다. 0.1을 단정밀도로 95번 더하면 4.4999957이 된다. 이 값의 `exp`가 기준 결과의 90.0167이고, 배정밀도로 계산한 값은 90.0171이다.

### tests/lookups_with_expr/test_lookups_with_expr.mdl

**도구 간 차이** (통과). 기준 결과는 단정밀도로 계산하는 Vensim PLE 7.1에서 나왔다. 가장 큰 차이인 3.7e-6은 단정밀도 반올림 오차 수준이다.

### tests/non_negative_all/test_non_negative_all1.xmile

**정의의 차이** (차이). 기준 결과는 PySD에서 나왔다. PySD는 음수가 될 수 없는 저량을 0에 묶어 두고 유량은 그대로 둔다. XMILE 1.0은 그 대신 이런 저량의 유출량을 제한하며(4.2절, 4.8.4절), moniac도 그렇게 한다. 유출량은 저량이 한 타임스텝 동안 가진 양까지만 가져간다. `TestStock2`가 비면 그 유출량 `if_else`는 아무것도 가져가지 않으므로, 같은 유출량을 쓰며 0 아래로 내려갈 수 있는 `TestStock3`도 잃는 것이 없다. PySD에서는 −1160까지 내려간다. `OutFlow`와 `if_else`에 이 제한이 보인다. `TestStock0`, `TestStock1`, `TestStock2`는 일치한다.

### tests/non_negative_all/test_non_negative_all2.xmile

**정의의 차이** (차이). 기준 결과는 PySD에서 나왔다. PySD는 음수가 될 수 없는 저량을 0에 묶어 두고 유량은 그대로 둔다. XMILE 1.0은 그 대신 이런 저량의 유출량을 제한하며(4.2절, 4.8.4절), moniac도 그렇게 한다. 유출량은 저량이 한 타임스텝 동안 가진 양까지만 가져간다. `TestStock2`가 비면 그 유출량 `if_else`는 아무것도 가져가지 않으므로, 같은 유출량을 쓰며 0 아래로 내려갈 수 있는 `TestStock3`도 잃는 것이 없다. PySD에서는 −1160까지 내려간다. `OutFlow`와 `if_else`에 이 제한이 보인다. `TestStock0`, `TestStock1`, `TestStock2`는 일치한다.

### tests/rounding/test_rounding.mdl

**정의의 차이** (차이). 음수의 `MODULO`: Vensim은 나뉘는 수의 부호를, moniac은 나누는 수의 부호를 따른다. `INTEGER`는 일치한다. `tests/subscripted_round`의 첨자를 손으로 풀어 써서 비교해도 (Vensim 7.3.4, 배정밀도) `MODULO`, `INTEGER`, `QUANTUM`, `ZIDZ` 열 가운데 음수의 `MODULO`만 다르다.

### tests/rounding/test_rounding.xmile

**도구 간 차이** (차이). 기준 결과는 Vensim에서 나왔다. Vensim의 `INTEGER`는 소수부를 버리고 `MODULO`는 나뉘는 수의 부호를 따른다. XMILE 1.0은 `INT`를 그 수보다 크지 않은 가장 큰 정수로, `MOD`를 내림 나머지로 정의하며(3.3.1절), moniac은 파일을 그 정의대로 읽는다. `INT(-9.9)`는 −10이고 `-9.1 MOD 3`은 2.9다.

### tests/smooth_and_stock/test_smooth_and_stock.stmx

**도구 간 차이** (차이). 기준 결과에는 `Input`, `Smoothed Input`, `Smoothing Time`이 있는데, XMILE 파일에는 이 변수들이 없다. 파일에 있는 변수의 열은 모두 일치한다.

### tests/smooth_and_stock/test_smooth_and_stock.xmile

**도구 간 차이** (차이). 기준 결과에는 `Input`, `Smoothed Input`, `Smoothing Time`이 있는데, XMILE 파일에는 이 변수들이 없다. 파일에 있는 변수의 열은 모두 일치한다.

### tests/subscript_2d_arrays/test_subscript_2d_arrays.mdl

**도구 간 차이** (통과). 기준 결과는 단정밀도로 계산됐다. 한 스텝에 0.1씩 느는 저량이 배정밀도 합 8.95 대신 8.95002로 적혀 있다. 가장 큰 차이인 5.3e-6은 단정밀도 반올림 오차 수준이다.

### tests/subscript_3d_arrays/test_subscript_3d_arrays.mdl

**도구 간 차이** (통과). 기준 결과는 단정밀도로 계산됐다. 한 스텝에 0.1씩 느는 저량이 배정밀도 합 8.95 대신 8.95002로 적혀 있다. 가장 큰 차이인 5.3e-6은 단정밀도 반올림 오차 수준이다.

### tests/subscript_individually_defined_1_of_2d_arrays/subscript_individually_defined_1_of_2d_arrays.mdl

**도구 간 차이** (통과). 기준 결과는 단정밀도로 계산됐다. 한 스텝에 0.1씩 느는 저량이 배정밀도 합 8.95 대신 8.95002로 적혀 있다. 가장 큰 차이인 5.3e-6은 단정밀도 반올림 오차 수준이다.

### tests/subscript_individually_defined_stocks/test_subscript_individually_defined_stocks.mdl

**도구 간 차이** (통과). 기준 결과는 단정밀도로 계산됐다. 한 스텝에 0.1씩 느는 저량이 배정밀도 합 8.95 대신 8.95002로 적혀 있다. 가장 큰 차이인 5.3e-6은 단정밀도 반올림 오차 수준이다.

### tests/subscripted_round/test_subscripted_round.mdl

**정의의 차이** (차이). `tests/rounding`과 같다. 음수의 `MODULO`가 Vensim에서는 나뉘는 수의 부호를, moniac에서는 나누는 수의 부호를 따른다. 다른 열은 모두 일치한다.

### tests/subscripted_trend/test_subscripted_trend.mdl

**도구 간 차이** (통과). 기준 결과는 단정밀도로 계산됐다. 한 스텝에 0.1씩 느는 저량이 배정밀도 합 8.95 대신 8.95002로 적혀 있다. 가장 큰 차이인 5.3e-6은 단정밀도 반올림 오차 수준이다.

### tests/zeroled_decimals/test_zeroled_decimals.xmile

**도구 간 차이** (차이). 파일은 `RK4`를 지정하고 moniac은 그대로 적분한다. 기준 결과는 오일러 방법으로 계산됐다. `stockmixed`의 유출 `Time`은 두 방법에서 적분값이 다르다. 적분 방법을 `euler`로 바꿔 읽으면 모든 열이 일치한다.

### samples/Query_file/Query_file.mdl

**도구 간 차이** (차이). `kWhPerStovePerDay`는 `RANDOM UNIFORM`인데, 난수열은 도구마다 다르므로 이 변수와 이 변수에 의존하는 변수가 다르다. 이 점검에서 moniac 버그도 하나 찾아 이번 변경에서 고쳤다. 반복 간격이 0인 `PULSE TRAIN`이 펄스를 전혀 내지 않았다. 기준 결과를 만든 도구는 기록돼 있지 않다.

### samples/Roessler_Chaos/roessler_chaos.mdl

**도구 간 차이** (차이). 기준 결과는 단정밀도로 계산됐다. 같은 방정식을 32비트 부동소수점으로 오일러 방법으로 풀면 시각 100까지 출력된 자릿수가 모두 일치한다. 이 계는 혼돈계여서 배정밀도 실행은 시각 30 무렵부터 기준 결과에서 멀어진다.

### samples/SIR/SIR.mdl

**도구 간 차이** (통과). 기준 결과는 `tests/exp`와 같이 Vensim 6.3 for Mac에서 나왔다. 가장 큰 차이인 5.8e-6은 단정밀도 반올림 오차 수준이다.

### samples/SIR/SIR.stmx

**도구 간 차이** (통과). 기준 결과는 `tests/exp`와 같이 Vensim 6.3 for Mac에서 나왔다. 가장 큰 차이인 5.8e-6은 단정밀도 반올림 오차 수준이다.

### samples/SIR/SIR.xmile

**도구 간 차이** (통과). 기준 결과는 `tests/exp`와 같이 Vensim 6.3 for Mac에서 나왔다. 가장 큰 차이인 5.8e-6은 단정밀도 반올림 오차 수준이다.

### samples/SIR/SIR_legacy.stmx

**도구 간 차이** (통과). 기준 결과는 `tests/exp`와 같이 Vensim 6.3 for Mac에서 나왔다. 가장 큰 차이인 5.8e-6은 단정밀도 반올림 오차 수준이다.

### samples/SIR/SIR_reciprocal-dt.xmile

**도구 간 차이** (통과). 기준 결과는 `tests/exp`와 같이 Vensim 6.3 for Mac에서 나왔다. 가장 큰 차이인 5.8e-6은 단정밀도 반올림 오차 수준이다.

### random/random_exponential

**정의의 차이** (차이). Vensim은 지수분포를 범위에서 자르고, moniac은 범위 밖의 값을 경계값으로 바꾼다([FN-RAND-5](spec/functions.md#FN-RAND-5)). 경계가 분포에서 멀면 두 결과는 일치한다. `RANDOM EXPONENTIAL(0, 10000, 0, 1)`과 `RANDOM EXPONENTIAL(0, 100, 2, 0.5)`의 평균과 분산은 기준과 같다. `RANDOM EXPONENTIAL(2, 100, 0, 1)`의 평균은 Vensim에서 3이고 moniac에서 2.14다. moniac에서는 뽑은 값의 86%가 아래쪽 경계값이다.

### random/random_normal

**정의의 차이** (차이). Vensim은 정규분포를 범위에서 자르고, moniac은 범위 밖의 값을 경계값으로 바꾼다. 경계가 평균에서 멀면 두 결과는 일치한다. `normal_vensim.tab`에는 Vensim PLE 10.1.4로 `RANDOM NORMAL(-100, 10, 5, 5)`를 50만 번 뽑은 표본이 있다. 그 가운데 경계값 10과 같은 표본은 3개뿐이지만, moniac에서는 15.8%가 경계값이다.

## 명세에 넣을 후보 규칙

명세(T51)가 정해야 할 선택이다. 일부는 위의 차이에서, 나머지는 `tests/functions/`의
단위 테스트를 쓰면서 찾았다.

1. `a`가 음수일 때의 `MODULO(a, b)`. moniac은 파이썬의 `%`처럼 내림 나머지를 돌려주므로 결과의 부호가 `b`를 따른다(`MODULO(-9.1, 3)`은 2.9). Vensim은 C의 `fmod`처럼 `a`의 부호를 유지한다(−0.1). 두 도구 모두 `INTEGER`는 0 쪽으로 버리므로, moniac에서는 `a`가 음수일 때 `a = b·INTEGER(a/b) + MODULO(a, b)`가 성립하지 않는다.
2. 지연 시간이 타임스텝의 정수배가 아니거나 실행 중에 바뀌는 `DELAY_FIXED`. Vensim은 지연 시간을 시작할 때 한 번만 읽고 타임스텝의 정수배로 반올림한다(dt가 1이면 0.5, 1.2, 1.5, 3.7이 각각 1, 1, 2, 4간격이 된다). moniac은 매 간격마다 지연 시간을 다시 읽고, 저장한 입력값 사이를 선형 보간한다. 지연 시간이 0이면 두 도구 모두 한 간격 전의 입력값을 돌려준다.
3. `RANDOM_NORMAL(lo, hi, mean, sd)`. Vensim은 `[lo, hi]`에서 잘린 정규분포에서 값을 뽑는다. moniac은 범위를 벗어난 값을 `lo`나 `hi`로 바꾸므로 양 끝에 확률이 몰리고 평균이 달라진다. `RANDOM NORMAL(-100, 10, 5, 5)`의 평균은 Vensim에서 3.56이고 moniac에서 4.58이다. `RANDOM_EXPONENTIAL`처럼 경계가 있는 다른 분포도 같은 방식으로 값을 바꾼다.
4. 반복 간격이 0 이하인 `PULSE_TRAIN`. 이제 moniac은 `Query_file`의 기준 결과처럼 `PULSE(start, width)`와 같은 펄스를 한 번 낸다. 이 점검 전에는 펄스가 전혀 나오지 않았다. 반복 간격이 양수이면 moniac은 마지막 펄스를 `end`에서 끊는다. `end`가 새 펄스의 시작만 막아야 하는지는 여기서 확인하지 않았다.
5. 지연 시간이 0 이하인 평활과 물질 지연(`SMOOTH`, `DELAY1`, `DELAY3`, `DELAYN`과 그 변형). moniac은 지연 시간으로 나누므로 0이면 `SimulationWarning`과 함께 유한하지 않은 값이 나오고, 음수이면 출력이 발산한다. 이런 값을 오류로 거부할지, 지연 없음으로 정의할지 규칙이 필요하다.
6. `STEP`, `PULSE`, `PULSE_TRAIN`은 `time + dt/2 > start`가 처음 참이 되는 간격에서 바뀐다. 그래서 시작 시각이 두 간격 사이에 있으면 가까운 간격에서 바뀌고, 펄스는 적어도 한 간격 동안 이어진다. `RAMP`는 `start`를 지난 뒤부터 오른다.
7. 두 정수의 한가운데 있는 값의 `ROUND`. moniac은 NumPy 규칙대로 짝수 쪽으로 반올림한다(`ROUND(2.5)`는 2, `ROUND(3.5)`는 4). 다른 도구와는 비교하지 않았다.
8. `NPV(stream, rate, init, factor)`는 `df' = -rate·df`로 할인한다. 오일러 방법에서는 `n`번째 간격의 할인 계수가 `(1 - rate·dt)^n`이 되고, 첫 간격부터 `stream·df·factor`를 더한다. 간격마다 복리로 할인하는 도구는 `(1 + rate·dt)^-n`을 쓰며, 둘은 `dt`가 0에 가까워지면 같아진다. 다른 도구와는 비교하지 않았다.
9. 확률 함수는 타임스텝마다 값을 한 번 뽑는다. 그래서 `dt`가 작을수록 더 많은 수를 뽑고, 같은 호출 위치는 그 간격 동안 같은 값을 쓴다(`rk2`, `rk4`의 중간 단계도 같은 값을 쓴다). `PINK_NOISE`는 오일러 방법에서 어떤 `dt`로 실행해도 표준편차가 `sd`가 되도록 백색잡음의 크기를 조정한다.
10. 식으로 정한 시간 설정(`FINAL TIME = IF THEN ELSE(...)`). 시작 시각, 종료 시각, 타임스텝, 저장 간격이 실행 중에 바뀔 수 있는지 명세가 정해야 한다. moniac은 실행 전에 이 값들을 고정한다.

## 전체 모형

| 모형 | 상태 | 내용 |
|---|---|---|
| [tests/abs/test_abs.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/abs/test_abs.mdl) | 통과 |  |
| [tests/abs/test_abs.stmx](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/abs/test_abs.stmx) | 통과 |  |
| [tests/abs/test_abs.xmile](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/abs/test_abs.xmile) | 통과 |  |
| [tests/active_initial/test_active_initial.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/active_initial/test_active_initial.mdl) | 통과 |  |
| [tests/active_initial/test_active_initial.stmx](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/active_initial/test_active_initial.stmx) | 차이 | `Stock A` (t=0): 0, 기준 45(상대 오차 1.0e+00); 일치하는 다른 결과 `output_stella.csv`; 도구 간 차이 |
| [tests/active_initial/test_active_initial.xmile](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/active_initial/test_active_initial.xmile) | 차이 | `Stock A` (t=0): 0, 기준 45(상대 오차 1.0e+00); 일치하는 다른 결과 `output_stella.csv`; 도구 간 차이 |
| [tests/active_initial_circular/test_active_initial_circular.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/active_initial_circular/test_active_initial_circular.mdl) | 통과 |  |
| [tests/allocate_available/test_allocate_available.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/allocate_available/test_allocate_available.mdl) | 지원 안 함 | `ALLOCATE AVAILABLE` 함수 |
| [tests/allocate_by_priority/test_allocate_by_priority.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/allocate_by_priority/test_allocate_by_priority.mdl) | 통과 |  |
| [tests/arguments/test_arguments.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/arguments/test_arguments.mdl) | 통과 |  |
| [tests/arithmetics/test_arithmetics.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/arithmetics/test_arithmetics.mdl) | 통과 |  |
| [tests/arithmetics_exp/test_arithmetics_exp.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/arithmetics_exp/test_arithmetics_exp.mdl) | 통과 |  |
| [tests/arithmetics_exp/test_arithmetics_exp.xmile](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/arithmetics_exp/test_arithmetics_exp.xmile) | 지원 안 함 | XMILE 밖의 형식으로 쓴 배열(한 변수에 방정식 여러 개, 차원이 있는 표, 차원에 없는 원소) |
| [tests/array_with_line_break/test_array_with_line_break.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/array_with_line_break/test_array_with_line_break.mdl) | 통과 |  |
| [tests/builtin_max/builtin_max.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/builtin_max/builtin_max.mdl) | 통과 |  |
| [tests/builtin_max/builtin_max.stmx](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/builtin_max/builtin_max.stmx) | 통과 |  |
| [tests/builtin_max/builtin_max.xmile](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/builtin_max/builtin_max.xmile) | 통과 |  |
| [tests/builtin_min/builtin_min.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/builtin_min/builtin_min.mdl) | 통과 |  |
| [tests/builtin_min/builtin_min.stmx](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/builtin_min/builtin_min.stmx) | 통과 |  |
| [tests/builtin_min/builtin_min.xmile](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/builtin_min/builtin_min.xmile) | 통과 |  |
| [tests/case_sensitive_extension/teacup-upper.MDL](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/case_sensitive_extension/teacup-upper.MDL) | 통과 |  |
| [tests/chained_initialization/test_chained_initialization.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/chained_initialization/test_chained_initialization.mdl) | 통과 |  |
| [tests/chained_initialization/test_chained_initialization.stmx](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/chained_initialization/test_chained_initialization.stmx) | 통과 |  |
| [tests/chained_initialization/test_chained_initialization.xmile](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/chained_initialization/test_chained_initialization.xmile) | 통과 |  |
| [tests/comparisons/comparisons.stmx](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/comparisons/comparisons.stmx) | 통과 |  |
| [tests/comparisons/comparisons.xmile](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/comparisons/comparisons.xmile) | 통과 |  |
| [tests/conditional_subscripts/test_conditional_subscripts.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/conditional_subscripts/test_conditional_subscripts.mdl) | 통과 |  |
| [tests/constant_expressions/test_constant_expressions.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/constant_expressions/test_constant_expressions.mdl) | 통과 |  |
| [tests/constant_expressions/test_constant_expressions.stmx](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/constant_expressions/test_constant_expressions.stmx) | 통과 |  |
| [tests/constant_expressions/test_constant_expressions.xmile](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/constant_expressions/test_constant_expressions.xmile) | 통과 |  |
| [tests/control_vars/test_control_vars.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/control_vars/test_control_vars.mdl) | 지원 안 함 | 실행 중에 바뀌는 시간 설정 |
| [tests/data_from_other_model/model_to_generate_data.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/data_from_other_model/model_to_generate_data.mdl) | 차이 | `conflict var[A,D]` (t=0): 6, 기준 0(상대 오차 6.0e+00); 값 없음: out1&#91;A&#93;, out1&#91;B&#93;, out1&#91;C&#93;; 도구 간 차이 |
| [tests/data_from_other_model/test_data_from_other_model.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/data_from_other_model/test_data_from_other_model.mdl) | 지원 안 함 | 현실성 검사와 첨자가 있는 자료 변수 |
| [tests/delay_fixed/test_delay_fixed.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/delay_fixed/test_delay_fixed.mdl) | 차이 | `DT2` (t=50): 625, 기준 2401(상대 오차 7.4e-01); 정의의 차이 |
| [tests/delay_numeric_error/test_delay_numeric_error.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/delay_numeric_error/test_delay_numeric_error.mdl) | 통과 |  |
| [tests/delay_parentheses/test_delay_parentheses.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/delay_parentheses/test_delay_parentheses.mdl) | 통과 |  |
| [tests/delay_pipeline/test_pipeline_delays.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/delay_pipeline/test_pipeline_delays.mdl) | 차이 | `Output Third order Delay` (t=2.5): -1.74144, 기준 -0.95296(상대 오차 8.3e-01); 정의의 차이 |
| [tests/delay_xmile/test_delay_xmile.xmile](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/delay_xmile/test_delay_xmile.xmile) | 통과 |  |
| [tests/delays/test_delays.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/delays/test_delays.mdl) | 지원 안 함 | 상수가 아닌 `DELAYN`의 차수. `DELAY N`을 빼면 `DELAY1`, `DELAY1I`, `DELAY3`, `DELAY3I`는 지연 시간이 바뀐 뒤에도 Vensim과 일치한다. 이 모형의 `DELAY N`은 실행 중에 차수가 바뀌는데, moniac은 이를 허용하지 않는다. |
| [tests/dynamic_final_time/test_dynamic_final_time.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/dynamic_final_time/test_dynamic_final_time.mdl) | 지원 안 함 | 실행 중에 바뀌는 시간 설정 |
| [tests/elm_count/test_elm_count.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/elm_count/test_elm_count.mdl) | 통과 |  |
| [tests/euler_step_vs_saveper/test_euler_step_vs_saveper.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/euler_step_vs_saveper/test_euler_step_vs_saveper.mdl) | 통과 |  |
| [tests/eval_order/eval_order.stmx](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/eval_order/eval_order.stmx) | 통과 |  |
| [tests/eval_order/eval_order.xmile](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/eval_order/eval_order.xmile) | 통과 |  |
| [tests/except/test_except.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/except/test_except.mdl) | 통과 |  |
| [tests/except_multiple/test_except_multiple.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/except_multiple/test_except_multiple.mdl) | 통과 |  |
| [tests/except_subranges/test_except_subranges.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/except_subranges/test_except_subranges.mdl) | 지원 안 함 | 한 변수의 두 차원에 함께 있는 원소 |
| [tests/exp/test_exp.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/exp/test_exp.mdl) | 통과 | 상대 허용 오차 2e-05; 도구 간 차이 |
| [tests/exp/test_exp.stmx](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/exp/test_exp.stmx) | 통과 | 상대 허용 오차 2e-05; 도구 간 차이 |
| [tests/exp/test_exp.xmile](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/exp/test_exp.xmile) | 통과 | 상대 허용 오차 2e-05; 도구 간 차이 |
| [tests/exponentiation/exponentiation.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/exponentiation/exponentiation.mdl) | 통과 |  |
| [tests/exponentiation/exponentiation.stmx](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/exponentiation/exponentiation.stmx) | 통과 |  |
| [tests/exponentiation/exponentiation.xmile](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/exponentiation/exponentiation.xmile) | 통과 |  |
| [tests/forecast/test_forecast.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/forecast/test_forecast.mdl) | 통과 |  |
| [tests/fully_invalid_names/test_fully_invalid_names.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/fully_invalid_names/test_fully_invalid_names.mdl) | 통과 |  |
| [tests/function_capitalization/test_function_capitalization.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/function_capitalization/test_function_capitalization.mdl) | 통과 |  |
| [tests/function_capitalization/test_function_capitalization.stmx](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/function_capitalization/test_function_capitalization.stmx) | 통과 |  |
| [tests/function_capitalization/test_function_capitalization.xmile](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/function_capitalization/test_function_capitalization.xmile) | 통과 |  |
| [tests/game/test_game.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/game/test_game.mdl) | 통과 |  |
| [tests/game/test_game.stmx](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/game/test_game.stmx) | 통과 |  |
| [tests/game/test_game.xmile](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/game/test_game.xmile) | 통과 |  |
| [tests/get_constants/test_get_constants.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/get_constants/test_get_constants.mdl) | 지원 안 함 | 데이터 방정식과 `GET` 함수 |
| [tests/get_constants_incomplete_subscript/test_get_constants_incomplete_subscript.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/get_constants_incomplete_subscript/test_get_constants_incomplete_subscript.mdl) | 지원 안 함 | 데이터 방정식과 `GET` 함수 |
| [tests/get_constants_subranges/test_get_constants_subranges.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/get_constants_subranges/test_get_constants_subranges.mdl) | 지원 안 함 | 데이터 방정식과 `GET` 함수 |
| [tests/get_data/test_get_data.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/get_data/test_get_data.mdl) | 지원 안 함 | 데이터 방정식과 `GET` 함수 |
| [tests/get_data_args_3d_xls/test_get_data_args_3d_xls.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/get_data_args_3d_xls/test_get_data_args_3d_xls.mdl) | 지원 안 함 | 데이터 방정식과 `GET` 함수 |
| [tests/get_lookups_data_3d_xls/test_get_lookups_data_3d_xls.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/get_lookups_data_3d_xls/test_get_lookups_data_3d_xls.mdl) | 지원 안 함 | 데이터 방정식과 `GET` 함수 |
| [tests/get_lookups_subscripted_args/test_get_lookups_subscripted_args.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/get_lookups_subscripted_args/test_get_lookups_subscripted_args.mdl) | 지원 안 함 | 첨자가 있는 표 함수 |
| [tests/get_lookups_subset/test_get_lookups_subset.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/get_lookups_subset/test_get_lookups_subset.mdl) | 지원 안 함 | 첨자가 있는 표 함수 |
| [tests/get_mixed_definitions/test_get_mixed_definitions.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/get_mixed_definitions/test_get_mixed_definitions.mdl) | 지원 안 함 | 데이터 방정식과 `GET` 함수 |
| [tests/get_subscript_3d_arrays_xls/test_get_subscript_3d_arrays_xls.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/get_subscript_3d_arrays_xls/test_get_subscript_3d_arrays_xls.mdl) | 지원 안 함 | 데이터 방정식과 `GET` 함수 |
| [tests/get_time_value/test_get_time_value.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/get_time_value/test_get_time_value.mdl) | 지원 안 함 | 데이터 방정식과 `GET` 함수 |
| [tests/get_time_value/test_get_time_value_simple.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/get_time_value/test_get_time_value_simple.mdl) | 지원 안 함 | 데이터 방정식과 `GET` 함수 |
| [tests/get_values_order/test_get_values_order.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/get_values_order/test_get_values_order.mdl) | 지원 안 함 | 데이터 방정식과 `GET` 함수 |
| [tests/get_with_missing_values_xlsx/test_get_with_missing_values_xlsx.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/get_with_missing_values_xlsx/test_get_with_missing_values_xlsx.mdl) | 지원 안 함 | 데이터 방정식과 `GET` 함수 |
| [tests/get_xls_cellrange/test_get_xls_cellrange.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/get_xls_cellrange/test_get_xls_cellrange.mdl) | 지원 안 함 | 데이터 방정식과 `GET` 함수 |
| [tests/if_stmt/if_stmt.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/if_stmt/if_stmt.mdl) | 통과 |  |
| [tests/if_stmt/if_stmt.stmx](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/if_stmt/if_stmt.stmx) | 통과 |  |
| [tests/if_stmt/if_stmt.xmile](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/if_stmt/if_stmt.xmile) | 통과 |  |
| [tests/initial_function/test_initial.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/initial_function/test_initial.mdl) | 통과 |  |
| [tests/initial_function/test_initial.stmx](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/initial_function/test_initial.stmx) | 통과 |  |
| [tests/initial_function/test_initial.xmile](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/initial_function/test_initial.xmile) | 통과 |  |
| [tests/input_functions/test_inputs.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/input_functions/test_inputs.mdl) | 통과 |  |
| [tests/invert_matrix/test_invert_matrix.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/invert_matrix/test_invert_matrix.mdl) | 지원 안 함 | `INVERT MATRIX` 함수 |
| [tests/limits/test_limits.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/limits/test_limits.mdl) | 통과 |  |
| [tests/limits/test_limits.stmx](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/limits/test_limits.stmx) | 통과 |  |
| [tests/limits/test_limits.xmile](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/limits/test_limits.xmile) | 통과 |  |
| [tests/line_breaks/test_line_breaks.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/line_breaks/test_line_breaks.mdl) | 통과 |  |
| [tests/line_breaks/test_line_breaks.stmx](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/line_breaks/test_line_breaks.stmx) | 통과 |  |
| [tests/line_breaks/test_line_breaks.xmile](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/line_breaks/test_line_breaks.xmile) | 통과 |  |
| [tests/line_continuation/test_line_continuation.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/line_continuation/test_line_continuation.mdl) | 통과 |  |
| [tests/line_continuation/test_line_continuation.stmx](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/line_continuation/test_line_continuation.stmx) | 통과 |  |
| [tests/line_continuation/test_line_continuation.xmile](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/line_continuation/test_line_continuation.xmile) | 통과 |  |
| [tests/ln/test_ln.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/ln/test_ln.mdl) | 통과 |  |
| [tests/ln/test_ln.stmx](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/ln/test_ln.stmx) | 통과 |  |
| [tests/ln/test_ln.xmile](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/ln/test_ln.xmile) | 통과 |  |
| [tests/log/test_log.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/log/test_log.mdl) | 통과 |  |
| [tests/log/test_log.stmx](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/log/test_log.stmx) | 통과 |  |
| [tests/log/test_log.xmile](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/log/test_log.xmile) | 통과 |  |
| [tests/logicals/test_logicals.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/logicals/test_logicals.mdl) | 통과 |  |
| [tests/logicals/test_logicals.stmx](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/logicals/test_logicals.stmx) | 지원 안 함 | XMILE 문법이 아닌 방정식 |
| [tests/logicals/test_logicals.xmile](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/logicals/test_logicals.xmile) | 통과 |  |
| [tests/logicals/test_logicals_caseinsensitive.xmile](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/logicals/test_logicals_caseinsensitive.xmile) | 통과 |  |
| [tests/lookups/test_lookups.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/lookups/test_lookups.mdl) | 통과 |  |
| [tests/lookups/test_lookups.stmx](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/lookups/test_lookups.stmx) | 통과 |  |
| [tests/lookups/test_lookups.xmile](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/lookups/test_lookups.xmile) | 통과 |  |
| [tests/lookups/test_lookups_no-indirect.stmx](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/lookups/test_lookups_no-indirect.stmx) | 통과 |  |
| [tests/lookups/test_lookups_no-indirect.xmile](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/lookups/test_lookups_no-indirect.xmile) | 통과 |  |
| [tests/lookups/test_lookups_xpts_sep.xmile](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/lookups/test_lookups_xpts_sep.xmile) | 통과 |  |
| [tests/lookups/test_lookups_xscale.xmile](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/lookups/test_lookups_xscale.xmile) | 통과 |  |
| [tests/lookups/test_lookups_ypts_sep.xmile](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/lookups/test_lookups_ypts_sep.xmile) | 통과 |  |
| [tests/lookups_funcnames/test_lookups_funcnames.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/lookups_funcnames/test_lookups_funcnames.mdl) | 통과 |  |
| [tests/lookups_inline/test_lookups_inline.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/lookups_inline/test_lookups_inline.mdl) | 통과 |  |
| [tests/lookups_inline/test_lookups_inline.stmx](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/lookups_inline/test_lookups_inline.stmx) | 통과 |  |
| [tests/lookups_inline/test_lookups_inline.xmile](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/lookups_inline/test_lookups_inline.xmile) | 통과 |  |
| [tests/lookups_inline_bounded/test_lookups_inline_bounded.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/lookups_inline_bounded/test_lookups_inline_bounded.mdl) | 통과 |  |
| [tests/lookups_inline_spaces/test_lookups_inline_spaces.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/lookups_inline_spaces/test_lookups_inline_spaces.mdl) | 통과 |  |
| [tests/lookups_with_expr/test_lookups_with_expr.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/lookups_with_expr/test_lookups_with_expr.mdl) | 통과 | 상대 허용 오차 2e-05; 도구 간 차이 |
| [tests/lookups_without_range/test_lookups_without_range.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/lookups_without_range/test_lookups_without_range.mdl) | 통과 |  |
| [tests/macro_cross_reference/test_macro_cross_reference.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/macro_cross_reference/test_macro_cross_reference.mdl) | 통과 |  |
| [tests/macro_expression/test_macro_expression.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/macro_expression/test_macro_expression.mdl) | 통과 |  |
| [tests/macro_expression/test_macro_expression.stmx](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/macro_expression/test_macro_expression.stmx) | 지원 안 함 | 파일에 정의가 없는 매크로의 호출(Vensim에서 옮기면서 매크로가 빠졌다) |
| [tests/macro_expression/test_macro_expression.xmile](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/macro_expression/test_macro_expression.xmile) | 지원 안 함 | 파일에 정의가 없는 매크로의 호출(Vensim에서 옮기면서 매크로가 빠졌다) |
| [tests/macro_multi_expression/test_macro_multi_expression.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/macro_multi_expression/test_macro_multi_expression.mdl) | 통과 |  |
| [tests/macro_multi_expression/test_macro_multi_expression.stmx](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/macro_multi_expression/test_macro_multi_expression.stmx) | 지원 안 함 | 파일에 정의가 없는 매크로의 호출(Vensim에서 옮기면서 매크로가 빠졌다) |
| [tests/macro_multi_expression/test_macro_multi_expression.xmile](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/macro_multi_expression/test_macro_multi_expression.xmile) | 지원 안 함 | 파일에 정의가 없는 매크로의 호출(Vensim에서 옮기면서 매크로가 빠졌다) |
| [tests/macro_multi_macros/test_macro_multi_macros.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/macro_multi_macros/test_macro_multi_macros.mdl) | 통과 |  |
| [tests/macro_multi_macros/test_macro_multi_macros.stmx](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/macro_multi_macros/test_macro_multi_macros.stmx) | 지원 안 함 | 파일에 정의가 없는 매크로의 호출(Vensim에서 옮기면서 매크로가 빠졌다) |
| [tests/macro_multi_macros/test_macro_multi_macros.xmile](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/macro_multi_macros/test_macro_multi_macros.xmile) | 지원 안 함 | 파일에 정의가 없는 매크로의 호출(Vensim에서 옮기면서 매크로가 빠졌다) |
| [tests/macro_stock/test_macro_stock.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/macro_stock/test_macro_stock.mdl) | 통과 |  |
| [tests/macro_stock/test_macro_stock.stmx](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/macro_stock/test_macro_stock.stmx) | 지원 안 함 | 파일에 정의가 없는 매크로의 호출(Vensim에서 옮기면서 매크로가 빠졌다) |
| [tests/macro_stock/test_macro_stock.xmile](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/macro_stock/test_macro_stock.xmile) | 지원 안 함 | 파일에 정의가 없는 매크로의 호출(Vensim에서 옮기면서 매크로가 빠졌다) |
| [tests/macro_trailing_definition/test_macro_trailing_definition.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/macro_trailing_definition/test_macro_trailing_definition.mdl) | 통과 |  |
| [tests/min_max_1arg/test_min_max_1arg.xmile](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/min_max_1arg/test_min_max_1arg.xmile) | 통과 |  |
| [tests/model_doc/model_doc.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/model_doc/model_doc.mdl) | 통과 |  |
| [tests/model_doc/model_doc.stmx](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/model_doc/model_doc.stmx) | 통과 |  |
| [tests/model_doc/model_doc.xmile](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/model_doc/model_doc.xmile) | 통과 |  |
| [tests/multiple_lines_def/test_multiple_lines_def.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/multiple_lines_def/test_multiple_lines_def.mdl) | 통과 |  |
| [tests/na/test_na.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/na/test_na.mdl) | 지원 안 함 | 결측값 `:NA:` |
| [tests/nested_functions/test_nested_functions.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/nested_functions/test_nested_functions.mdl) | 통과 |  |
| [tests/non_negative_all/test_non_negative_all1.xmile](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/non_negative_all/test_non_negative_all1.xmile) | 차이 | `TestStock3` (t=50): 0, 기준 -1160(상대 오차 1.0e+00); 정의의 차이 |
| [tests/non_negative_all/test_non_negative_all2.xmile](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/non_negative_all/test_non_negative_all2.xmile) | 차이 | `TestStock3` (t=50): 0, 기준 -1160(상대 오차 1.0e+00); 정의의 차이 |
| [tests/non_negative_flows/test_non_negative_flows.xmile](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/non_negative_flows/test_non_negative_flows.xmile) | 지원 안 함 | 올바른 XML이 아닌 파일 |
| [tests/non_negative_flows/test_non_negative_flows_behavior.xmile](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/non_negative_flows/test_non_negative_flows_behavior.xmile) | 지원 안 함 | 올바른 XML이 아닌 파일 |
| [tests/non_negative_stocks/test_non_negative_stocks.xmile](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/non_negative_stocks/test_non_negative_stocks.xmile) | 지원 안 함 | 음수가 될 수 있는 유입량이 있는, 음수가 될 수 없는 저량(XMILE은 유입량을 제한하지 않는다) |
| [tests/non_negative_stocks/test_non_negative_stocks_behavior.xmile](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/non_negative_stocks/test_non_negative_stocks_behavior.xmile) | 지원 안 함 | 음수가 될 수 있는 유입량이 있는, 음수가 될 수 없는 저량(XMILE은 유입량을 제한하지 않는다) |
| [tests/number_handling/test_number_handling.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/number_handling/test_number_handling.mdl) | 통과 |  |
| [tests/number_handling/test_number_handling.stmx](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/number_handling/test_number_handling.stmx) | 통과 |  |
| [tests/number_handling/test_number_handling.xmile](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/number_handling/test_number_handling.xmile) | 통과 |  |
| [tests/odd_number_quotes/teacup_3quotes.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/odd_number_quotes/teacup_3quotes.mdl) | 통과 |  |
| [tests/parentheses/test_parens.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/parentheses/test_parens.mdl) | 통과 |  |
| [tests/parentheses/test_parens.stmx](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/parentheses/test_parens.stmx) | 통과 |  |
| [tests/parentheses/test_parens.xmile](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/parentheses/test_parens.xmile) | 통과 |  |
| [tests/partial_range_definitions/test_partial_range_definitions.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/partial_range_definitions/test_partial_range_definitions.mdl) | 지원 안 함 | 데이터 방정식과 `GET` 함수 |
| [tests/pi/test_pi.xmile](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/pi/test_pi.xmile) | 통과 |  |
| [tests/power/power.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/power/power.mdl) | 통과 |  |
| [tests/reality_checks/test_reality_checks.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/reality_checks/test_reality_checks.mdl) | 지원 안 함 | 현실성 검사와 첨자가 있는 자료 변수 |
| [tests/reference_capitalization/test_reference_capitalization.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/reference_capitalization/test_reference_capitalization.mdl) | 통과 |  |
| [tests/reference_capitalization/test_reference_capitalization.stmx](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/reference_capitalization/test_reference_capitalization.stmx) | 통과 |  |
| [tests/reference_capitalization/test_reference_capitalization.xmile](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/reference_capitalization/test_reference_capitalization.xmile) | 통과 |  |
| [tests/repeated_subscript/test_repeated_subscript.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/repeated_subscript/test_repeated_subscript.mdl) | 지원 안 함 | 한 변수에 두 번 쓴 첨자 범위 |
| [tests/rounding/test_rounding.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/rounding/test_rounding.mdl) | 차이 | `test modulo` (t=9): 2.9, 기준 -0.1(상대 오차 3.0e+01); 정의의 차이 |
| [tests/rounding/test_rounding.xmile](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/rounding/test_rounding.xmile) | 차이 | `test modulo` (t=9): 2.9, 기준 -0.1(상대 오차 3.0e+01); 도구 간 차이 |
| [tests/sample_if_true/test_sample_if_true.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/sample_if_true/test_sample_if_true.mdl) | 통과 |  |
| [tests/smaller_range/test_smaller_range.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/smaller_range/test_smaller_range.mdl) | 지원 안 함 | 한 변수에 두 번 쓴 첨자 범위 |
| [tests/smooth/test_smooth.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/smooth/test_smooth.mdl) | 지원 안 함 | 상수가 아닌 `SMOOTHN`의 차수. 차수를 고정하면 모든 열이 Vensim과 일치한다. |
| [tests/smooth_and_stock/test_smooth_and_stock.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/smooth_and_stock/test_smooth_and_stock.mdl) | 통과 |  |
| [tests/smooth_and_stock/test_smooth_and_stock.stmx](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/smooth_and_stock/test_smooth_and_stock.stmx) | 차이 | 값 없음: Input, Smoothed Input, Smoothing Time; 도구 간 차이 |
| [tests/smooth_and_stock/test_smooth_and_stock.xmile](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/smooth_and_stock/test_smooth_and_stock.xmile) | 차이 | 값 없음: Input, Smoothed Input, Smoothing Time; 도구 간 차이 |
| [tests/special_characters/test_special_variable_names.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/special_characters/test_special_variable_names.mdl) | 통과 |  |
| [tests/special_characters_xmile/test_special_variable_names.stmx](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/special_characters_xmile/test_special_variable_names.stmx) | 통과 |  |
| [tests/special_characters_xmile/test_special_variable_names.xmile](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/special_characters_xmile/test_special_variable_names.xmile) | 통과 |  |
| [tests/sqrt/test_sqrt.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/sqrt/test_sqrt.mdl) | 통과 |  |
| [tests/sqrt/test_sqrt.stmx](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/sqrt/test_sqrt.stmx) | 통과 |  |
| [tests/sqrt/test_sqrt.xmile](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/sqrt/test_sqrt.xmile) | 통과 |  |
| [tests/subrange_merge/test_subrange_merge.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/subrange_merge/test_subrange_merge.mdl) | 통과 |  |
| [tests/subscript_1d_arrays/test_subscript_1d_arrays.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/subscript_1d_arrays/test_subscript_1d_arrays.mdl) | 통과 |  |
| [tests/subscript_1d_arrays/test_subscript_1d_arrays.stmx](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/subscript_1d_arrays/test_subscript_1d_arrays.stmx) | 지원 안 함 | 변환기가 비워 둔 방정식(`???`) |
| [tests/subscript_1d_arrays/test_subscript_1d_arrays.xmile](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/subscript_1d_arrays/test_subscript_1d_arrays.xmile) | 지원 안 함 | 변환기가 비워 둔 방정식(`???`) |
| [tests/subscript_2d_arrays/test_subscript_2d_arrays.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/subscript_2d_arrays/test_subscript_2d_arrays.mdl) | 통과 | 상대 허용 오차 2e-05; 도구 간 차이 |
| [tests/subscript_3d_arrays/test_subscript_3d_arrays.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/subscript_3d_arrays/test_subscript_3d_arrays.mdl) | 통과 | 상대 허용 오차 2e-05; 도구 간 차이 |
| [tests/subscript_3d_arrays_lengthwise/test_subscript_3d_arrays_lengthwise.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/subscript_3d_arrays_lengthwise/test_subscript_3d_arrays_lengthwise.mdl) | 통과 |  |
| [tests/subscript_3d_arrays_widthwise/test_subscript_3d_arrays_widthwise.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/subscript_3d_arrays_widthwise/test_subscript_3d_arrays_widthwise.mdl) | 통과 |  |
| [tests/subscript_aggregation/test_subscript_aggregation.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/subscript_aggregation/test_subscript_aggregation.mdl) | 통과 |  |
| [tests/subscript_constant_call/test_subscript_constant_call.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/subscript_constant_call/test_subscript_constant_call.mdl) | 통과 |  |
| [tests/subscript_constant_call/test_subscript_constant_call.stmx](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/subscript_constant_call/test_subscript_constant_call.stmx) | 지원 안 함 | 변환기가 비워 둔 방정식(`???`) |
| [tests/subscript_constant_call/test_subscript_constant_call.xmile](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/subscript_constant_call/test_subscript_constant_call.xmile) | 지원 안 함 | 변환기가 비워 둔 방정식(`???`) |
| [tests/subscript_copy/test_subscript_copy.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/subscript_copy/test_subscript_copy.mdl) | 통과 |  |
| [tests/subscript_copy/test_subscript_copy2.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/subscript_copy/test_subscript_copy2.mdl) | 통과 |  |
| [tests/subscript_definition/test_subscript_definition.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/subscript_definition/test_subscript_definition.mdl) | 통과 |  |
| [tests/subscript_docs/subscript_docs.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/subscript_docs/subscript_docs.mdl) | 통과 |  |
| [tests/subscript_element_name/test_subscript_element_name.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/subscript_element_name/test_subscript_element_name.mdl) | 통과 |  |
| [tests/subscript_exceptions/](https://github.com/SDXorg/test-models/tree/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/subscript_exceptions) | 모형 파일 없음 | 모형 파일 없음 |
| [tests/subscript_individually_defined_1_of_2d_arrays/subscript_individually_defined_1_of_2d_arrays.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/subscript_individually_defined_1_of_2d_arrays/subscript_individually_defined_1_of_2d_arrays.mdl) | 통과 | 상대 허용 오차 2e-05; 도구 간 차이 |
| [tests/subscript_individually_defined_1_of_2d_arrays_from_floats/subscript_individually_defined_1_of_2d_arrays_from_floats.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/subscript_individually_defined_1_of_2d_arrays_from_floats/subscript_individually_defined_1_of_2d_arrays_from_floats.mdl) | 통과 |  |
| [tests/subscript_individually_defined_1d_arrays/subscript_individually_defined_1d_arrays.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/subscript_individually_defined_1d_arrays/subscript_individually_defined_1d_arrays.mdl) | 통과 |  |
| [tests/subscript_individually_defined_1d_arrays/subscript_individually_defined_1d_arrays.stmx](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/subscript_individually_defined_1d_arrays/subscript_individually_defined_1d_arrays.stmx) | 통과 |  |
| [tests/subscript_individually_defined_1d_arrays/subscript_individually_defined_1d_arrays.xmile](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/subscript_individually_defined_1d_arrays/subscript_individually_defined_1d_arrays.xmile) | 통과 |  |
| [tests/subscript_individually_defined_stocks/test_subscript_individually_defined_stocks.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/subscript_individually_defined_stocks/test_subscript_individually_defined_stocks.mdl) | 통과 | 상대 허용 오차 2e-05; 도구 간 차이 |
| [tests/subscript_logicals/test_subscript_logicals.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/subscript_logicals/test_subscript_logicals.mdl) | 통과 |  |
| [tests/subscript_mapping_simple/test_subscript_mapping_simple.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/subscript_mapping_simple/test_subscript_mapping_simple.mdl) | 통과 |  |
| [tests/subscript_mapping_vensim/test_subscript_mapping_vensim.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/subscript_mapping_vensim/test_subscript_mapping_vensim.mdl) | 통과 |  |
| [tests/subscript_mixed_assembly/test_subscript_mixed_assembly.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/subscript_mixed_assembly/test_subscript_mixed_assembly.mdl) | 통과 |  |
| [tests/subscript_mixed_assembly/test_subscript_mixed_assembly.stmx](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/subscript_mixed_assembly/test_subscript_mixed_assembly.stmx) | 지원 안 함 | XMILE 밖의 형식으로 쓴 배열(한 변수에 방정식 여러 개, 차원이 있는 표, 차원에 없는 원소) |
| [tests/subscript_mixed_assembly/test_subscript_mixed_assembly.xmile](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/subscript_mixed_assembly/test_subscript_mixed_assembly.xmile) | 지원 안 함 | XMILE 밖의 형식으로 쓴 배열(한 변수에 방정식 여러 개, 차원이 있는 표, 차원에 없는 원소) |
| [tests/subscript_multiples/test_multiple_subscripts.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/subscript_multiples/test_multiple_subscripts.mdl) | 통과 |  |
| [tests/subscript_multiples/test_multiple_subscripts.stmx](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/subscript_multiples/test_multiple_subscripts.stmx) | 지원 안 함 | 변환기가 비워 둔 방정식(`???`) |
| [tests/subscript_multiples/test_multiple_subscripts.xmile](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/subscript_multiples/test_multiple_subscripts.xmile) | 지원 안 함 | 변환기가 비워 둔 방정식(`???`) |
| [tests/subscript_numeric_range/test_subscript_numeric_range.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/subscript_numeric_range/test_subscript_numeric_range.mdl) | 통과 |  |
| [tests/subscript_selection/subscript_selection.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/subscript_selection/subscript_selection.mdl) | 통과 |  |
| [tests/subscript_subranges/test_subscript_subrange.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/subscript_subranges/test_subscript_subrange.mdl) | 통과 |  |
| [tests/subscript_subranges/test_subscript_subrange.stmx](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/subscript_subranges/test_subscript_subrange.stmx) | 지원 안 함 | 변환기가 비워 둔 방정식(`???`) |
| [tests/subscript_subranges/test_subscript_subrange.xmile](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/subscript_subranges/test_subscript_subrange.xmile) | 지원 안 함 | 변환기가 비워 둔 방정식(`???`) |
| [tests/subscript_subranges_equal/test_subscript_subrange_equal.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/subscript_subranges_equal/test_subscript_subrange_equal.mdl) | 통과 |  |
| [tests/subscript_subranges_equal/test_subscript_subrange_equal.stmx](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/subscript_subranges_equal/test_subscript_subrange_equal.stmx) | 지원 안 함 | 변환기가 비워 둔 방정식(`???`) |
| [tests/subscript_subranges_equal/test_subscript_subrange_equal.xmile](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/subscript_subranges_equal/test_subscript_subrange_equal.xmile) | 지원 안 함 | 변환기가 비워 둔 방정식(`???`) |
| [tests/subscript_switching/subscript_switching.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/subscript_switching/subscript_switching.mdl) | 통과 |  |
| [tests/subscript_transposition/test_subscript_transposition.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/subscript_transposition/test_subscript_transposition.mdl) | 지원 안 함 | 한 변수의 두 차원에 함께 있는 원소 |
| [tests/subscript_updimensioning/test_subscript_updimensioning.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/subscript_updimensioning/test_subscript_updimensioning.mdl) | 통과 |  |
| [tests/subscript_updimensioning/test_subscript_updimensioning.stmx](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/subscript_updimensioning/test_subscript_updimensioning.stmx) | 지원 안 함 | 변환기가 비워 둔 방정식(`???`) |
| [tests/subscript_updimensioning/test_subscript_updimensioning.xmile](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/subscript_updimensioning/test_subscript_updimensioning.xmile) | 지원 안 함 | 변환기가 비워 둔 방정식(`???`) |
| [tests/subscripted_delays/test_subscripted_delays.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/subscripted_delays/test_subscripted_delays.mdl) | 통과 |  |
| [tests/subscripted_eqns/](https://github.com/SDXorg/test-models/tree/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/subscripted_eqns) | 모형 파일 없음 | 모형 파일 없음 |
| [tests/subscripted_flows/test_subscripted_flows.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/subscripted_flows/test_subscripted_flows.mdl) | 통과 |  |
| [tests/subscripted_flows/test_subscripted_flows.stmx](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/subscripted_flows/test_subscripted_flows.stmx) | 지원 안 함 | 변환기가 비워 둔 방정식(`???`) |
| [tests/subscripted_flows/test_subscripted_flows.xmile](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/subscripted_flows/test_subscripted_flows.xmile) | 지원 안 함 | 변환기가 비워 둔 방정식(`???`) |
| [tests/subscripted_if_then_else/test_subscripted_if_then_else.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/subscripted_if_then_else/test_subscripted_if_then_else.mdl) | 통과 |  |
| [tests/subscripted_logicals/test_subscripted_logicals.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/subscripted_logicals/test_subscripted_logicals.mdl) | 통과 |  |
| [tests/subscripted_lookups/test_subscripted_lookups.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/subscripted_lookups/test_subscripted_lookups.mdl) | 지원 안 함 | 첨자가 있는 표 함수 |
| [tests/subscripted_ramp_step/test_subscripted_ramp_step.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/subscripted_ramp_step/test_subscripted_ramp_step.mdl) | 통과 |  |
| [tests/subscripted_round/test_subscripted_round.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/subscripted_round/test_subscripted_round.mdl) | 차이 | `var modulo[A,E]` (t=99): 2.99, 기준 -0.01(상대 오차 3.0e+02); 정의의 차이 |
| [tests/subscripted_smooth/test_subscripted_smooth.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/subscripted_smooth/test_subscripted_smooth.mdl) | 지원 안 함 | 상수가 아닌 `SMOOTHN`의 차수 |
| [tests/subscripted_trend/test_subscripted_trend.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/subscripted_trend/test_subscripted_trend.mdl) | 통과 | 상대 허용 오차 2e-05; 도구 간 차이 |
| [tests/subscripted_trig/test_subscripted_trig.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/subscripted_trig/test_subscripted_trig.mdl) | 지원 안 함 | `COSH` 함수 |
| [tests/subscripted_trig/test_subscripted_trig.xmile](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/subscripted_trig/test_subscripted_trig.xmile) | 지원 안 함 | `COSH` 함수 |
| [tests/subscripted_xidz/test_subscripted_xidz.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/subscripted_xidz/test_subscripted_xidz.mdl) | 통과 |  |
| [tests/subset_duplicated_coord/test_subset_duplicated_coord.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/subset_duplicated_coord/test_subset_duplicated_coord.mdl) | 지원 안 함 | 한 변수의 두 차원에 함께 있는 원소 |
| [tests/tabbed_arrays/tabbed_arrays.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/tabbed_arrays/tabbed_arrays.mdl) | 지원 안 함 | `TABBED ARRAY` 함수 |
| [tests/time/test_time.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/time/test_time.mdl) | 통과 |  |
| [tests/trend/test_trend.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/trend/test_trend.mdl) | 통과 |  |
| [tests/trig/test_trig.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/trig/test_trig.mdl) | 통과 |  |
| [tests/trig/test_trig.stmx](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/trig/test_trig.stmx) | 통과 |  |
| [tests/trig/test_trig.xmile](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/trig/test_trig.xmile) | 통과 |  |
| [tests/unchangeable_constant/test_unchangeable_constant.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/unchangeable_constant/test_unchangeable_constant.mdl) | 통과 |  |
| [tests/unicode_characters/unicode_test_model.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/unicode_characters/unicode_test_model.mdl) | 통과 |  |
| [tests/variable_ranges/test_variable_ranges.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/variable_ranges/test_variable_ranges.mdl) | 통과 |  |
| [tests/vector_order/test_vector_order.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/vector_order/test_vector_order.mdl) | 지원 안 함 | 데이터 방정식과 `GET` 함수 |
| [tests/vector_select/test_vector_select.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/vector_select/test_vector_select.mdl) | 지원 안 함 | 동작이 5이거나 계산으로 정해지는 `VECTOR SELECT` |
| [tests/with_lookup/test_with_lookup.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/with_lookup/test_with_lookup.mdl) | 지원 안 함 | 데이터 방정식과 `GET` 함수 |
| [tests/xidz_zidz/xidz_zidz.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/xidz_zidz/xidz_zidz.mdl) | 통과 |  |
| [tests/xidz_zidz/xidz_zidz.stmx](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/xidz_zidz/xidz_zidz.stmx) | 통과 |  |
| [tests/xidz_zidz/xidz_zidz.xmile](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/xidz_zidz/xidz_zidz.xmile) | 통과 |  |
| [tests/zeroled_decimals/test_zeroled_decimals.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/zeroled_decimals/test_zeroled_decimals.mdl) | 통과 |  |
| [tests/zeroled_decimals/test_zeroled_decimals.xmile](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/zeroled_decimals/test_zeroled_decimals.xmile) | 차이 | `stockmixed` (t=9): -46.5993, 기준 -42.0993(상대 오차 1.1e-01); 도구 간 차이 |
| [samples/Lotka_Volterra/Lotka_Volterra.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/samples/Lotka_Volterra/Lotka_Volterra.mdl) | 기준 결과 없음 | 실행됨. 기준 결과 파일 없음 |
| [samples/Population/Subscripted Population Model.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/samples/Population/Subscripted%20Population%20Model.mdl) | 기준 결과 없음 | 실행됨. 기준 결과 파일 없음 |
| [samples/Query_file/Query_file.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/samples/Query_file/Query_file.mdl) | 차이 | `kWhPerStovePerDay` (t=504): 0.529705, 기준 0.238384(상대 오차 1.2e+00); 도구 간 차이 |
| [samples/Roessler_Chaos/roessler_chaos.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/samples/Roessler_Chaos/roessler_chaos.mdl) | 차이 | `dzdt` (t=92.1562): 12.614, 기준 12.5759(상대 오차 3.0e-03); 도구 간 차이 |
| [samples/SIR/SIR.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/samples/SIR/SIR.mdl) | 통과 | 상대 허용 오차 2e-05; 도구 간 차이 |
| [samples/SIR/SIR.stmx](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/samples/SIR/SIR.stmx) | 통과 | 상대 허용 오차 2e-05; 도구 간 차이 |
| [samples/SIR/SIR.xmile](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/samples/SIR/SIR.xmile) | 통과 | 상대 허용 오차 2e-05; 도구 간 차이 |
| [samples/SIR/SIR_legacy.stmx](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/samples/SIR/SIR_legacy.stmx) | 통과 | 상대 허용 오차 2e-05; 도구 간 차이 |
| [samples/SIR/SIR_reciprocal-dt.xmile](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/samples/SIR/SIR_reciprocal-dt.xmile) | 통과 | 상대 허용 오차 2e-05; 도구 간 차이 |
| [samples/Workforce/workforce.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/samples/Workforce/workforce.mdl) | 기준 결과 없음 | 실행됨. 기준 결과 파일 없음 |
| [samples/arrays/a2a/a2a.stmx](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/samples/arrays/a2a/a2a.stmx) | 기준 결과 없음 | 실행됨. 기준 결과 파일 없음 |
| [samples/arrays/non-a2a/non-a2a-gf.stmx](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/samples/arrays/non-a2a/non-a2a-gf.stmx) | 지원 안 함 | XMILE 밖의 형식으로 쓴 배열(한 변수에 방정식 여러 개, 차원이 있는 표, 차원에 없는 원소) |
| [samples/arrays/non-a2a/non-a2a.stmx](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/samples/arrays/non-a2a/non-a2a.stmx) | 기준 결과 없음 | 실행됨. 기준 결과 파일 없음 |
| [samples/bpowers-hares_and_lynxes_modules/model.stmx](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/samples/bpowers-hares_and_lynxes_modules/model.stmx) | 통과 |  |
| [samples/bpowers-hares_and_lynxes_modules/model.xmile](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/samples/bpowers-hares_and_lynxes_modules/model.xmile) | 통과 |  |
| [samples/bpowers-hares_and_lynxes_modules/model_legacy.stmx](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/samples/bpowers-hares_and_lynxes_modules/model_legacy.stmx) | 통과 |  |
| [samples/display/1style.stmx](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/samples/display/1style.stmx) | 지원 안 함 | 방정식이 없는 변수 |
| [samples/display/multipoint-connection.stmx](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/samples/display/multipoint-connection.stmx) | 지원 안 함 | 방정식이 없는 변수 |
| [samples/pendulum/Single_Pendulum.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/samples/pendulum/Single_Pendulum.mdl) | 기준 결과 없음 | 실행됨. 기준 결과 파일 없음 |
| [samples/simple_harmonic_oscillator/simple_harmonic_oscillator.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/samples/simple_harmonic_oscillator/simple_harmonic_oscillator.mdl) | 통과 |  |
| [samples/teacup/teacup.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/samples/teacup/teacup.mdl) | 통과 |  |
| [samples/teacup/teacup.stmx](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/samples/teacup/teacup.stmx) | 통과 |  |
| [samples/teacup/teacup.xmile](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/samples/teacup/teacup.xmile) | 통과 |  |
| [samples/teacup/teacup_legacy.stmx](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/samples/teacup/teacup_legacy.stmx) | 통과 |  |
| [samples/teacup/teacup_mdl.mdl](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/samples/teacup/teacup_mdl.mdl) | 통과 |  |
| [samples/teacup/teacup_w_diagram.xmile](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/samples/teacup/teacup_w_diagram.xmile) | 통과 |  |
| [random/random_exponential/](https://github.com/SDXorg/test-models/tree/21aab02739dc5187bc9564e4d3de14e575905d2f/random/random_exponential) | 차이 | `mean of RANDOM EXPONENTIAL(3, 6.9, 5, 5, 0)`: 6.58036, 기준 5.88998(상대 오차 1.2e-01); 호출 6개 비교; 정의의 차이 |
| [random/random_normal/](https://github.com/SDXorg/test-models/tree/21aab02739dc5187bc9564e4d3de14e575905d2f/random/random_normal) | 차이 | `variance of RANDOM NORMAL(3, 6.9, 5, 5, 0)`: 3.02413, 기준 1.24198(상대 오차 1.4e+00); 호출 10개 비교; 정의의 차이 |
| [random/random_uniform/](https://github.com/SDXorg/test-models/tree/21aab02739dc5187bc9564e4d3de14e575905d2f/random/random_uniform) | 통과 | 호출 3개 비교. 지원하지 않음: `RANDOM 0 1()` |
