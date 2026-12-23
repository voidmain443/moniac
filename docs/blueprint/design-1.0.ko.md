# moniac 1.0 설계

작성일 2026년 12월 16일 · 상태: 결정(2026년 12월 16~17일), 1단계 완료 · 결정 내용은 [개발 청사진](blueprint.ko.md)
14·15절과 [`tasks/`](tasks/README.md)에 반영했다.

## 요약

moniac의 목표는 시스템 다이내믹스(SD)를 공부하는 사람의 표준 라이브러리다. 학생이 SD를 처음 배울 때 여는
도구이자, 연구자가 논문 모형을 재현하고 데이터로 검증할 때 계속 활용하는 도구가 되려 한다. Vensim과 Stella는
예전 세대의 상용 데스크톱 도구로 보고, 그 모형은 가져오기 경로로만 지원한다. 경제학은 주력 분야로 남는다.

문법은 NumPy·pandas·polars를 쓰던 데이터 분석가의 습관을 따른다. 0.1.0에서 모형은 이미 파이썬 객체와 연산자로
만든다. 1.0까지 이 문법을 첨자(이름 있는 차원)와 모듈로 넓히고, SD에서 되풀이되는 구조와 개념을 라이브러리 안에
갖춘다. 표준 도구가 되려면 설치 없이 시작할 수 있어야 하고, 모형 언어와 계산 방식이 명세와 적합성 시험으로
정해져 있어야 한다. 둘 다 로드맵에 넣었다.

설계의 중심은 모형 IR(중간 표현)이다. 파이썬 API, SD-Markdown, XMILE·Vensim 파일, LLM 초안이 모두 같은 IR을
만든다. 그리고 단위·차원 검사와 코드 생성은 IR에서 한 번만 한다. polars가 식에서 실행 계획을 만들어 실행기에
넘기는 구조와 같다.

결과는 pandas를 기본으로 돌려주되 polars·pyarrow 입력도 받고, xarray로 차원을 살려 내보낸다. 핵심을 Rust로
다시 작성하지는 않는다. 변수 35개인 원자재 모형을 1,000번 실행하는 데 46ms면 충분했다. 대신 기울기 계산과
대규모 첨자 모형에는 선택 설치 JAX 실행기로 대응한다.

## 1. 출발점

2026년 12월 16일에 점검한 결과다.

| 항목 | 상태 |
|---|---|
| 문법 | 변수는 파이썬 객체, 식은 연산자와 NumPy 함수, 구조는 `for` 반복문과 함수로 만든다 |
| 내장 함수 | 53개(수학 27, 시간 4, 난수 3, 상태 함수 17, 특수 2) |
| 분석 | 단위 검사, 루프 극성, 균형점, 몬테카를로, 보정, 최적화, 백캐스팅, 극한 조건 시험 |
| 빠진 것 | 첨자, 매크로와 모듈, SD 함수 일부(ACTIVE INITIAL, ALLOCATE BY PRIORITY 등), XMILE |
| 품질 | 시험 180건 통과, 커버리지 85%. 시험이 없는 내장 함수 7개, 적합성 시험 없음, mypy 오류 73건 |
| 구조 | `core`가 함수 안에서 `viz`·`analysis`를 부르는 역방향 의존이 남아 있다(T04) |

실행 속도는 개발용 맥에서 측정했다. 여러 번 실행할 때는 매개변수를 배열로 넘겨 NumPy 계산 한 번으로
처리한다.

| 모형 | 변수 | 단계 | 1회 | 100회 | 1,000회 |
|---|---|---|---|---|---|
| 원자재와 자본 순환 | 35 | 960 | 3ms | 17ms | 46ms |
| 재고 관리 | 23 | 160 | 1ms | 2ms | 4ms |

원자재 모형을 1만 단계로 늘려도 한 번 실행에 0.04초가 걸렸다.

## 2. 다른 라이브러리에서 가져올 설계

| 라이브러리 | 그 라이브러리의 설계 | moniac에 적용할 것 |
|---|---|---|
| polars | 지연 쿼리를 실행 계획으로 바꿔 최적화한 뒤 `collect(engine=...)`로 메모리·스트리밍·GPU 실행기에 넘긴다. 실행기가 처리하지 못하는 계획은 메모리 실행기가 맡는다 | 모형 IR, 계획을 보여 주는 `m.explain()`, `m.run(engine=...)` |
| pandas 3.0 | 2026년 1월 Copy-on-Write를 유일한 동작으로 정했다. 접근자로 기능을 붙인다 | 분석 함수는 받은 모형을 바꾸지 않는다. 매개변수만 바꾼 사본은 `m.with_params()`. `df.sd` 접근자는 유지 |
| NumPy | ufunc 프로토콜, 배열 API 표준 | ufunc 연동은 이미 있다. 내장 함수와 적분기를 배열 API로 작성해 JAX로 넘어갈 길을 연다 |
| xarray | 차원에 이름을 붙이고, 연산할 때 축을 이름으로 맞춘다. `sel`·`sum(dim)`으로 고르고 합친다 | 첨자를 이름 있는 차원으로 구현한다 |
| scikit-learn | 모든 추정기에 같은 메서드(`fit`, `predict`)가 있고, 외부 추정기를 검사하는 도구를 제공한다 | 분석 결과 객체의 공통 메서드, 외부 모형과 구조를 검사하는 `mn.testing` |
| Narwhals | 데이터프레임 라이브러리 사이의 얇은 호환 층. Plotly 6, Altair, Bokeh, marimo가 필수 의존성으로 채택했다 | pandas·polars·pyarrow 입력을 모두 받고 결과도 원하는 형식으로 돌려준다 |
| JAX, PyMC | 함수 변환(`jit`, `vmap`, `grad`)과 확률 프로그래밍 | 선택 설치 실행기. 기울기 기반 보정과 베이즈 보정 |
| Scientific Python SPEC | SPEC 0(의존성 지원 기간), SPEC 7(난수 인자 `rng`) | 버전 정책과 난수 인자 이름을 생태계 관례에 맞춘다 |

polars에서 가져올 것은 식, 실행 계획, 실행기를 나눈 구조다. 핵심을 Rust로 옮기면 속도는 오르지만 1절의
측정대로 지금 속도는 병목이 아니다. 오히려 파이썬만 아는 연구자가 핵심 코드에 기여하기 어려워진다. 다만
첨자로 원소가 수만 개로 늘어난 모형, 수천 번 반복하는 보정, 베이즈 추론에서는 속도가 필요하다. 이때는 같은
IR을 JAX 실행기에 넘겨 처리한다.

## 3. SD 도구와 moniac의 위치

| 도구 | 성격 | moniac과의 관계 |
|---|---|---|
| Vensim, Stella | 그래픽 편집기 중심의 상용 데스크톱 도구. 교재와 논문에 실린 기존 모형 대부분이 이 형식이다 | 예전 도구로 본다. 모형은 `.mdl`과 XMILE 가져오기로 받고, 기능을 맞추려고 따라가지는 않는다 |
| PySD 3.15 | Vensim·XMILE 모형을 파이썬 코드로 번역해 실행한다. 첨자 변수는 xarray DataArray로 돌려준다 | 연결 대상. PySD의 번역기를 가져오기 경로로 활용하는 방안을 T12에서 검토 |
| Reno 0.16(ORNL) | SD 모형을 PyMC 모형으로 다시 만들어 베이즈 추론을 한다. SciPy 2026에서 발표했다 | 베이즈 보정의 참고 사례 |
| OpenCLD 0.3 | 요소마다 파이썬 클래스를 두고 Pint로 단위를 검사한다. 2026년 SD 학회에서 발표했다 | 비슷한 객체 API. 라이선스가 CC BY-NC-ND 4.0이라 코드를 가져다 쓰기는 어렵다 |

moniac만의 영역은 NumPy식 식 API, 경제학 모형과 국내외 통계 연결, 사고실험 중심의 문서와 노트북, 한국어와
영어 병행이다. 따라서 Vensim 번역의 정확도로 PySD와 겨루기보다 PySD가 읽은 모형을 moniac에서 분석하게 하는
편이 사용자에게 낫다. 가져오기 기능은 학습자가 교재와 논문의 모형을 moniac으로 옮겨 오는 통로라서 계속 유지한다.

## 4. 목표 구조

```text
작성      파이썬 API · SD-Markdown · XMILE · Vensim(.mdl, 가져오기만) · LLM 초안
              │  모두 같은 IR을 만든다
모형 IR    요소, 식(AST), 단위, 차원, 모듈 경계, 메타데이터 · JSON으로 저장하고 비교
              │  이름 해석 → 차원 검사 → 단위 추론 → 상태 함수 전개 → 정렬 → 루프 탐지
실행기     NumPy(기준) · JAX(선택: jit, vmap, grad) · 이후 C·WASM 코드 생성
              │
결과       Results(시간 × 실행 × 차원) → pandas(기본) · polars · xarray · Arrow
              │
분석       루프와 루프 지배력 · 균형점 · 보정(최소제곱, 베이즈) · 최적화 · 민감도 · 게임 · 스튜디오
```

지금도 컴파일러 안에는 요소 목록과 식의 AST가 있다. 이것을 공개 자료 구조로 정리하고 버전 번호를 붙여 JSON으로
저장한다. 그러면 작성 방식이 늘어나도 검사와 코드 생성은 한곳에서 관리하고, 두 모형의 차이를 IR 수준에서
비교할 수 있다. `m.explain()`은 polars의 `LazyFrame.explain()`처럼 계산 순서, 상태 함수가 만든 숨은 저량,
단위를 보여 준다. 생성된 파이썬 코드를 보여 주는 `m.source()`는 그대로 둔다. JAX 실행기가 처리하지 못하는
함수가 있으면 polars처럼 NumPy 실행기로 돌아간다.

외부 패키지는 파이썬 진입점(entry point)으로 기능을 등록한다. pandas의 `register_dataframe_accessor`, polars의
`register_expr_namespace`처럼 실행 중에 등록하는 함수도 함께 둔다.

| 진입점 그룹 | 등록하는 것 | 예 |
|---|---|---|
| `moniac.models` | 모형 라이브러리 | 전염병, 에너지, 공급망 모형 묶음 |
| `moniac.patterns` | 구조(모듈) | 분야별 의사결정 구조 |
| `moniac.functions` | 내장 함수 | 업계에서 관행으로 쓰는 지연 함수 |
| `moniac.io` | 가져오기와 내보내기 | 다른 SD 도구의 파일 형식 |
| `moniac.engines` | 실행기 | JAX, Numba |

## 5. 사용자가 작성할 코드

아래 코드는 계획한 문법이며 아직 동작하지 않는다. 문서 예제 시험에서 빠지도록 코드 블록에 `py` 표시를
붙였다.

### 5.1 상태 함수를 메서드로 잇기

pandas의 `s.rolling(4).mean()`처럼 상태 함수를 변수의 메서드로도 부른다. 지금의 함수 형태
(`mn.smooth(demand, 4)`)도 그대로 둔다.

```py
expected = demand.smooth(4)                  # mn.smooth(demand, 4)와 같다
arrivals = orders.delay(3, order=3)          # 3차 물질 지연
signal = price.smooth(2).trend(5)            # 인지한 가격의 추세
shortfall = (desired - inventory).clip(0)    # NumPy처럼 하한을 0으로
```

### 5.2 이름 있는 차원(첨자)

첨자는 xarray처럼 이름 있는 차원으로 표현한다. pandas Series·DataFrame의 인덱스가 차원의 원소가 되고, 연산할
때 축은 이름으로 맞춘다. 내부에서는 [T10](tasks/T10-subscripts.md) 명세대로 NumPy 배열의 축을 하나 더 둔다.

```py
region = mn.Dim("region", ["seoul", "busan", "rest"])
age = mn.Dim("age", ["0-14", "15-64", "65+"])

pop = m.stock("population", init, dims=(region, age), unit="people")   # init: (region, age) 인덱스 Series
deaths = m.flow("deaths", pop * mortality, source=pop, unit="people/year")  # mortality는 age 차원만 있어도 된다
working = m.aux("working_age", pop.sel(age="15-64"))                       # region 차원만 남는다
national = m.aux("national", pop.sum(("region", "age")))

res = m.run()                                # pandas DataFrame, 열 이름은 population[seoul,0-14] 꼴
res.sd.get("population")                     # 열이 (region, age) 다중 인덱스인 DataFrame
res.sd.to_xarray()["population"].sel(region="seoul")   # xarray로 차원을 살려 고른다
```

결과의 기본 형식은 pandas이므로(결정 3) `m.run()`은 지금처럼 DataFrame을 돌려준다. 첨자 변수의 열 이름은 PySD와
같은 꼴로 펼친다.

SD-Markdown에서는 대괄호 표기를 사용한다(`stock population[region, age] = ...`). 이 부분은 T10 명세의 문법을
따른다.

### 5.3 모듈과 구조 카탈로그

SD에서 되풀이되는 구조는 `mn.patterns`의 함수로 제공한다. 함수는 변수 묶음을 모형에 더하고, 입력과 출력을
속성으로 꺼낼 수 있는 모듈을 돌려준다. 변수 이름은 `retailer.inventory`처럼 모듈 이름 아래에 들어가므로 같은
구조를 여러 번 넣어도 겹치지 않는다. 아래는 맥주 게임의 공급망 4단계다.

```py
from moniac import patterns as pt

m = mn.Model("beer_game", stop=40, time_unit="week")
incoming = m.aux("customer_demand", 4 + mn.step(4, 5), unit="cases/week")

stages = []
for name in ["retailer", "wholesaler", "distributor", "factory"]:
    stage = pt.stock_management(m, name, demand=incoming, delay=2, adjustment_time=4)
    stages.append(stage)
    incoming = stage.orders              # 다음 단계는 이 단계의 주문을 수요로 받는다

m.run()[[s.inventory for s in stages]].plot()
```

`mn.Module`을 상속하면 사용자도 같은 방식으로 구조를 만든다. 지금은 파이썬 함수로 변수 묶음을 재사용한다
(영어 파이썬 가이드의 `pipeline` 예). 이 방식을 이름 공간과 입출력이 있는 정식 기능으로 올리는 작업이다.

### 5.4 실험과 결과 형식

```py
grid = m.sweep(saving_rate=[0.1, 0.2, 0.3], depreciation=[0.03, 0.05])   # 3 × 2 = 6회
grid.to_xarray()                     # 차원: time, saving_rate, depreciation
grid.sel(saving_rate=0.2).plot("consumption")
grid.to_polars()                     # 긴 형식(tidy) 표

mn.options.dataframe = "polars"      # 이후 결과를 polars로 받는다
```

### 5.5 분석 결과 객체

보정, 최적화, 민감도 분석, 루프 분석의 결과에는 모두 같은 메서드가 있다. 지금의 함수
`mn.calibrate(m, data, params)`는 그대로 두고, 같은 기능을 모형의 메서드로도 부른다.

```py
fit = m.calibrate(gdp, params={"saving_rate": (0.05, 0.4)}, rng=0)  # gdp는 pandas·polars 모두 가능
fit.summary()        # 추정값과 적합 통계(타일 통계 포함)
fit.plot()           # 관측값과 모의값
fit.to_frame()       # 표
fitted = m.with_params(**fit.params)   # 추정값을 넣은 사본, 원래 모형은 그대로
```

## 6. 라이브러리 안에 갖출 SD 개념

### 6.1 내장 함수

함수 목록은 SD 교육과 연구에 필요한지를 기준으로 정한다. 파이썬 이름 `mn.delay_conveyor`가 기본이고, Vensim
이름 `DELAY CONVEYOR`는 SD-Markdown과 가져오기에서 별칭으로 받는다.

| 범주 | 지금 | 추가 |
|---|---|---|
| 지연과 대기열 | DELAY1·3·N, DELAY FIXED, SMOOTH 계열 | DELAY CONVEYOR, QUEUE FIFO |
| 초기값과 표본 | INITIAL, SAMPLE IF TRUE | ACTIVE INITIAL |
| 표 함수 | WITH LOOKUP, 끝값 외삽 선택 | LOOKUP FORWARD·BACKWARD·INVERT·AREA |
| 배분 | 없음 | ALLOCATE BY PRIORITY(시장·공급망의 배분 문제) |
| 난수 | 균등, 정규, 분홍 잡음 | 포아송, 지수, 감마, 베타, 삼각, 이항, 와이블(NumPy `Generator` 기반) |
| 배열(첨자 도입 뒤) | 없음 | SUM, PROD, VMIN, VMAX, ELMCOUNT, VECTOR SELECT, VECTOR SORT ORDER |
| 자료 | 자료 변수, pandas 시계열 | GET DATA AT TIME |

함수마다 해석해나 손으로 계산한 값과 비교하는 시험을 붙이고, 정의는 명세(8절)에 적는다.

### 6.2 구조 카탈로그

교재 9장의 패턴과 SD 교과서에서 되풀이되는 구조를 묶음으로 나눠 제공한다. 각 항목에는 인과지도, 저량·유량
구조, 전형적인 행태, 사고실험 하나, 해석해나 논문 결과와 비교하는 시험을 붙인다. 구조 목록을 정리한
선행 작업으로는 Hines의 *Molecules of Structure*가 있다. 구현과 설명은 moniac에서 새로 작성한다.

| 묶음 | 구조 | 가까운 교재 절 |
|---|---|---|
| 성장과 조정 | 지수 성장·감소, 목표 추구, 로지스틱 성장, 과잉 성장과 붕괴 | 9.3 지수, 9.5 점근, 9.6 제한 |
| 지연과 기대 | 물질 지연(파이프라인), 정보 지연, 적응적 기대, 추세 외삽 | 9.7 파동 |
| 사슬 | 연령 사슬(코호트), 공동 흐름(평균 연령·숙련도 같은 속성 추적) | 9.4 천이 |
| 의사결정 | 재고 관리(목표와 조정, 공급선), 생산 능력 확충, 가격 조정, 우선순위 배분 | 9.8 재고 |
| 확산 | 배스 확산, SIR·SEIR, 입소문 | 9.9 배스 확산 |
| 경쟁과 학습 | 학습 곡선, 매력도와 시장 점유율, 로트카-볼테라 | 9.11 경쟁과 학습 |
| 경제 | 자본 축적, 승수-가속도, 필립스 곡선, 부채 동학, 부문별 SFC 계정 | 9.13 통합 |
| 연결 | 지역 사이 이동(네트워크), 모듈 결합 | 9.12 네트워크, 9.14 모듈 |

SIR 전염병, 포식자-피식자, 공유 자원, 프로젝트 재작업 순환 같은 경제학 밖의 고전 교육 모형은 T54에서
라이브러리 모형으로 더한다.

### 6.3 개념과 분석

| 개념 | 기능 | 상태 |
|---|---|---|
| 피드백 루프와 극성 | `m.loops()` | 있음 |
| 루프 지배력 | Loops That Matter 방식의 루프 점수 | T25. Stella에는 있으나 파이썬 오픈소스 구현은 검색에서 찾지 못했다 |
| 행태 유형 | 지수 성장, 목표 추구, S자 성장, 진동, 과잉 성장과 붕괴를 판별하는 `res.sd.mode()` | T19 |
| 균형점과 안정성 | `m.equilibrium()`, 고윳값 분류 | 있음 |
| 시스템 원형 | 성장의 한계, 문제 전가, 공유지의 비극, 성공의 대물림, 단기 처방의 역효과. 인과지도·모형·사고실험 묶음 | T19 |
| 검증 | 단위, 극한 조건, 적분 오차, 행태 재현, 민감도를 한 번에 돌려 보고서를 만드는 `m.validate()` | 개별 기능은 있음, 묶음은 T19 |
| 연립방정식 | 대수 루프를 반복법으로 푸는 선택 기능(경제 모형의 소득 결정식) | T21과 함께 |
| SFC 회계 | 거래 흐름표와 대차대조표의 행·열 합이 0인지 검사 | T21 |

연립방정식은 경제학 사용자에게 필요하다. 예를 들어 지금 고들리-라부아 SIM 모형의 국민소득 식은 손으로 풀어
닫힌 식으로 넣었다.

## 7. 품질 기준

- 적합성 시험: moniac의 계산 방식은 명세(8절)로 정하고 시험으로 확인한다. 기준값은 해석해, 논문에 실린 결과,
  SDXorg test-models의 표준 출력(`output.csv`)이다. README에 적힌 절차를 보면 표준 출력은 STELLA로 만들었다. 다른
  도구와 결과가 다르면 명세를 기준으로 판단하고 차이를 문서에 남긴다. 시험 묶음은 공개해 다른 도구도 moniac
  명세에 맞춰 검사할 수 있게 한다.
- 성질 시험: 저량의 변화가 유량의 적분과 같은지(질량 보존), 앙상블과 단독 실행이 같은지, 단위가 맞는지를
  무작위로 만든 모형으로 검사한다(hypothesis).
- 성능: 라이브러리 모형의 실행 시간을 CI에서 기록하고, 10% 넘게 느려지면 실패로 처리한다.
- 타입: 타입 검사기를 CI에 넣는다. T04에서 pyright 기본 모드로 `core`, `dsl`, `analysis`의 오류부터 없애고,
  1.0까지 모든 공개 API에 타입 힌트를 단다. `py.typed`는 0.1.0부터 배포하고 있다.
- 난수: SPEC 7에 따라 API 함수의 난수 인자를 `rng`로 통일한다. 모형 식 안의 난수 함수가 받는 `seed`는 모형
  정의의 일부라서 그대로 둔다.
- 하위 호환: 1.0부터 공개 API를 바꿀 때는 부 버전 하나 동안 경고를 낸 뒤 다음 주 버전에서 바꾼다.

## 8. SD 학습의 표준이 되기 위한 일

표준 도구가 되려면 배우는 사람이 쉽게 시작하고, 가르치는 사람이 수업 자료를 그대로 활용하고, 다른 도구가 형식과
계산 방식을 참조할 수 있어야 한다.

| 영역 | 할 일 | 작업 |
|---|---|---|
| 설치 없는 시작 | 문서 사이트에서 JupyterLite(브라우저 안 파이썬)로 실습 노트북을 바로 실행한다. 실습 페이지마다 Colab 열기 단추를 단다 | T50 |
| 공개 강의 | 실습 가이드를 단원별 강의로 묶는다. 단원마다 학습 목표, 노트북, 자동 확인 연습문제, 교수자용 해답을 둔다 | T53 |
| 명세 | SD-Markdown 문법, IR 스키마, 계산 방식(초기화 순서, 적분법, 상태 함수 정의)을 버전을 붙여 공개한다. 명세 문서는 CC BY 4.0으로 배포한다 | T51 |
| 용어 | 한국어·영어 SD 용어집을 만들고, 메시지·그래프·문서가 같은 용어를 쓰는지 시험으로 확인한다 | T52 |
| 교육 모형 | 경제학 밖의 고전 교육 모형과 시스템 원형을 라이브러리에 둔다 | T54, T19 |
| 가져오기 | 교재와 논문의 Vensim·Stella 모형을 `.mdl`과 XMILE 가져오기로 옮겨 온다 | T12 |
| 설치 경로 | PyPI에 더해 conda-forge에 올린다 | T40 |
| 확장 | 진입점과 `mn.testing`으로 분야별 모형 묶음을 그 분야 연구자가 따로 관리한다 | T28 |
| 기여 | 논문 모형 재현, 구조 카탈로그 항목, 함수와 시험, 번역, 연습문제를 기여 단위로 안내한다 | T53 |
| 검토와 인용 | 1.0 전에 pyOpenSci 검토를 받고 JOSS 논문을 낸다 | T40 |
| 수업과 학회 | 한국시스템다이내믹스학회, System Dynamics Society, SciPy에서 발표하고 시범 수업을 연다 | 운영 |

JupyterLite 0.9(2026년 12월)는 Pyodide 커널로 브라우저 안에서 파이썬을 실행한다. moniac은 순수 파이썬 휠이다.
필수 의존성인 NumPy, pandas, SciPy, matplotlib, PyYAML도 모두 Pyodide 배포판에 들어 있다. 따라서 브라우저에서도
설치될 가능성이 크다. 스튜디오 서버, 네트워크 데이터 연결, LLM 기능은 브라우저에서 동작하지 않으므로 안내 문구를
띄운다. 실제 동작은 T50에서 확인한다.

## 9. 로드맵

| 단계 | 버전·시기 | 작업 | 완료 조건 |
|---|---|---|---|
| 1 기반(완료) | 0.2.0, 2026년 12월 | T04 경계 정리와 타입 검사, T13 적합성 시험, T14 모형 IR과 `explain`, T15 결과 층, T16 메서드 형태, T51 명세 초안, T52 용어집. 0단계에서 넘어온 T01, T02, T06 | 함수별 시험과 적합성 보고서, `core`·`dsl`·`analysis` 타입 검사 오류 0, 파이썬 → IR → SD-Markdown → IR 왕복 후 같은 모형 |
| 2 차원과 모듈 | 0.3, 2분기 | T10 이름 있는 차원, T11 모듈과 매크로, T17 구조 카탈로그 1차, T18 내장 함수 보강, T12 XMILE·가져오기, T50 브라우저 실습, T05 | 교재 8~10장 기능, 맥주 게임 4단계를 모듈 4개로 구성, 브라우저에서 실습 1 실행 |
| 3 분석과 생태계 | 0.4, 3분기 | T25 루프 지배력, T19 검증·행태 유형·시스템 원형, T28 확장점, T29 JAX 실행기(실험), T53 공개 강의, T54 교육 모형, T20~T24, T26, T27 | 외부 패키지 하나가 진입점으로 모형을 등록, JAX와 NumPy 결과 일치, 강의 4단원 |
| 4 안정화 | 1.0, 4분기 | T40(API 안정화, conda-forge, pyOpenSci, JOSS), 명세 1.0 | 하위 호환 정책과 명세 1.0 공표 |

다인 게임과 oTree 연동, LLM 기능 확대, 실습 4~8(T30~T33)은 2단계가 끝난 뒤 별도 흐름으로 진행한다. T10과 T11
명세는 5.2절과 5.3절에 맞춰, T12 명세는 결정 7에 맞춰 고쳤다. 새로 만든 작업은 아래와 같다.

| 작업 | 내용 | 선행 작업 |
|---|---|---|
| T13 | 내장 함수 단위 시험, SDXorg test-models 적합성 시험과 보고서 | 없음 |
| T14 | 모형 IR 공개, JSON 저장, `m.explain()` | T04 |
| T15 | 결과 층: polars·pyarrow 입력, `to_xarray()`, `mn.options`, `rng` 인자 | T04 |
| T16 | 상태 함수의 메서드 형태, `m.with_params()` | T04 |
| T17 | 구조 카탈로그 1차(6.2절 묶음별 대표 구조) | T11 |
| T18 | 내장 함수 보강(6.1절) | T13, T10(배열 함수) |
| T19 | 검증 보고서, 행태 유형, 시스템 원형 | T17 |
| T28 | 진입점과 `mn.testing` | T14, T11 |
| T29 | JAX 실행기(실험 단계) | T14 |
| T50 | 브라우저 실습(JupyterLite)과 Colab 단추 | T01 |
| T51 | SD-Markdown·IR·계산 방식 명세 | T14 |
| T52 | 한국어·영어 SD 용어집과 용어 시험 | 없음 |
| T53 | 공개 강의와 자동 확인 연습문제 | T17, T50, T52 |
| T54 | 경제학 밖의 고전 교육 모형 | 없음 |

## 10. 결정 사항

2026년 12월 16일 유지자가 아래 권고안을 승인했다. 그날 학습 표준을 목표로 정하면서 5번의 범위를 넓히고 7번을
더했다. 8번과 9번은 작업을 나눠 맡기기 전까지 남아 있던 문제인데, 이것도 권고대로 정했다.

| 항목 | 결정 |
|---|---|
| 1. 핵심 구현 언어 | NumPy를 유지하고 JAX는 선택 설치 실행기로 둔다. Rust로 옮기지 않는다 |
| 2. xarray | 선택 설치. 내부는 NumPy 배열과 차원 이름만 관리한다 |
| 3. 결과 기본 형식 | pandas. `mn.options`로 polars 등으로 바꾼다 |
| 4. SD-Markdown | 파이썬 API와 동등한 작성 언어로 유지한다. 차원은 대괄호로 표기한다 |
| 5. 라이브러리 범위 | 경제학 모형, 학습용 고전 모형, 시스템 원형은 본체에 둔다. 다른 연구 분야의 전문 모형은 확장 패키지로 관리한다 |
| 6. 난수 인자 | API 함수는 1.0 전에 `seed`에서 `rng`로 바꾼다(SPEC 7) |
| 7. Vensim의 위치 | 예전 도구로 본다. `.mdl`은 가져오기만 지원하고 모형 교환 형식은 XMILE이다. 계산 방식의 기준은 moniac 명세다 |
| 8. 문서 라이선스 | `docs/` 아래의 글은 명세와 강의 페이지를 포함해 CC BY 4.0이다. 문서에 실린 코드 예시와 `examples/`의 노트북은 MIT다 |
| 9. Narwhals | 필수 의존성에 넣지 않는다. 쓰더라도 선택 설치로 두고, 없을 때는 입력 객체의 `to_pandas()`로 처리한다 |

12월 17일 1단계 작업을 마친 뒤 유지자가 작업자들이 남긴 문제에 대한 권고안도 승인했다. 아래 10~17번이다.

| 항목 | 결정 |
|---|---|
| 10. 한국어 용어와 메시지 | 표준어는 "정상 상태", "타임스텝", "고유값·초기값"으로 정한다. 솔로 모형 설명에만 경제학 용어 "균제상태"를 한 번 덧붙인다. 문장으로 된 메시지는 합니다체로 쓴다 |
| 11. 분석 결과의 `model` | 결과를 만든 실행의 모형이다. 보정 결과에서는 추정값을 넣은 사본이며, 0.1.0과 같다 |
| 12. polars 옵션과 `seed=None` | 옵션은 사용자 코드가 부른 함수의 결과에만 적용하고, 결과 객체 안의 표와 Series는 pandas로 둔다. `seed=None`은 새 난수를 뜻한다 |
| 13. 무한대와 NaN 상수 | 모형 파일에서 무한대는 XMILE처럼 `INF`로 적는다. NaN 상수는 허용하지 않는다 |
| 14. 그대로 두는 API | `dt_test`는 적응형 적분법을 받지 않는다. `TableLike`는 `moniac.core.frames`에 두고 최상위 이름으로 내보내지 않는다 |
| 15. 잠정 계산 규칙 | 명세 0.1의 잠정 규칙은 0.2에서 지금 동작대로 두고, 1.0 전에 XMILE 명세와 대조해 확정한다 |
| 16. 문법과 파서 | 명세의 문법이 기준이다. 파서가 문법과 다르게 동작하는 곳은 파서를 고친다 |
| 17. 0.2 배포 순서 | 2차 정리 작업을 마친 뒤 main에 합치고 0.2.0을 배포한다. 그때까지 작업은 GitHub의 `phase-1` 브랜치에 백업한다. 2단계는 0.2.0 배포 뒤에 시작한다 |

2차 정리 작업을 마치면서 정한 세부 사항은 18~22번이다.

| 항목 | 결정 |
|---|---|
| 18. 문법 오류를 알리는 때 | `mn.parse`와 `mn.load`가 모형의 모든 식을 분석하고, 문법 오류를 줄 번호와 함께 그 자리에서 알린다. 줄 번호는 `EquationError.line`에 담긴다 |
| 19. `INF`와 `NAN` | `INF`는 예약어다. 표 함수의 점, 자료, 설정값에는 `INF`와 `NAN`을 적을 수 없고, 무한대가 필요하면 `1e309`로 적는다 |
| 20. 문법에 없는 표기 | 파서가 거부한다(16진수, `1__0` 등). Vensim 가져오기는 `.mdl`을 전과 같이 읽는다. 그래프 편집기가 표 함수 범위의 괄호 안에 남긴 참조점은 범위와 함께 버린다 |
| 21. 초월함수의 정밀도 | 로그, `EXP`, 삼각함수의 값은 정확한 값과 마지막 자리 몇 단위 안에서 맞으면 된다. 운영체제마다 수학 라이브러리의 마지막 자릿수가 다르다 |
| 22. 인코딩 검사 | ruff의 미리보기 규칙 PLW1514 하나를 켜고, 인코딩을 지정하지 않은 채 파일을 여는 코드를 CI에서 막는다 |

2026년 12월 22일에 23번, 24번, 25번을 정했다.

| 항목 | 결정 |
|---|---|
| 23. 자료 서비스의 API 키 | 키는 사용자가 각자 무료로 발급받아 환경 변수나 `api_key=`로 주고, moniac에는 어떤 서비스의 키도 넣지 않는다. `mn.data.fred`도 ECOS, KOSIS처럼 키를 받아 FRED의 정식 API를 읽는다. FRED는 모든 요청을 키로 식별하고 사용자마다 자기 키를 쓰도록 정해 두었다. 키 없이 읽던 사이트의 내려받기 주소는 프로그램의 요청을 거절하는 날이 있었다. FRED가 요구하는 고지문과 이용 약관 링크는 README와 보정 안내서에 싣는다 |
| 24. 0.2.0 배포 보류와 2단계 시작 | 0.2.0 배포는 보류하고 2단계를 먼저 시작한다. 17번에서 정한 순서를 바꿨다. 0.2.0은 GitHub의 `phase-1` 브랜치에 두고, 이 브랜치에는 배포에 필요한 수정만 올린다. 2단계 작업은 합칠 때마다 `phase-2` 브랜치에 백업한다 |
| 25. 보안 검토와 0.2.0 배포 | 패키지 전체의 보안을 검토하고, 찾은 문제를 고쳐 0.2.0에 넣어 배포한다. 24번의 보류는 이 결정으로 끝났다. 검토한 범위는 모형 텍스트가 파이썬 코드로 바뀌는 과정, 노트북과 스튜디오에 내보내는 화면, 자료 서비스로 보내는 API 키다. 찾은 문제와 고친 내용은 `CHANGELOG.md`의 Security 항목에 적는다. 수식의 계산도 함께 점검해, 모든 값을 명세(SEM-VAL-1, SEM-VAL-3)대로 배정밀도 실수로 계산하도록 고쳤다. 2단계 브랜치는 배포 뒤에 하나씩 합쳐 0.3으로 낸다 |

2026년 12월 23일에 26번을 정했다.

| 항목 | 결정 |
|---|---|
| 26. 0.3.0 배포 | 2단계를 0.3.0으로 배포한다. T12의 후속 작업인 XMILE의 음수가 될 수 없는 저량, 모듈, 매크로도 넣는다. 배포 전에는 틀린 숫자를 내는 문제와 보안 검토에서 나온 문제를 고치고, 큰 모형의 속도 개선은 후속 작업으로 남긴다 |

## 참고

- polars, [`LazyFrame.collect`](https://docs.pola.rs/api/python/stable/reference/lazyframe/api/polars.LazyFrame.collect.html)
- pandas, [pandas 3.0 released](https://pandas.pydata.org/community/blog/pandas-3.0.html)
- Narwhals, [Ecosystem](https://narwhals-dev.github.io/narwhals/ecosystem)
- Scientific Python, [SPEC 7: Seeding pseudo-random number generation](https://scientific-python.org/specs/spec-0007/)
- SciPy, [Support for the array API standard](https://docs.scipy.org/doc/scipy/dev/api-dev/array_api.html)
- scikit-learn, [Array API support (experimental)](https://scikit-learn.org/dev/modules/array_api.html)
- PySD, [GitHub](https://github.com/SDXorg/pysd), [PyPI](https://pypi.org/project/pysd/)
- Reno, [Reno System Dynamics](https://ornl.github.io/reno/stable), [SciPy 2026 발표](https://pretalx.com/scipy-2026/talk/93ERQP/)
- OpenCLD, [2026 System Dynamics Society 초록](https://proceedings.systemdynamics.org/2026/abstracts/1246.html), [PyPI](https://pypi.org/project/opencld/)
- SDXorg, [test-models](https://github.com/SDXorg/test-models)
- JupyterLite, [jupyterlite-core](https://pypi.org/project/jupyterlite-core/), [jupyterlite-pyodide-kernel](https://pypi.org/project/jupyterlite-pyodide-kernel/)
- Schoenberg·Eberlein, [Seamlessly Integrating Loops That Matter into Model Development and Analysis](https://arxiv.org/abs/2005.14545)
- isee systems, [Loops Panel](https://iseesystems.com/resources/help/v2/Content/08-Reference/02-AnalysisWindows/LoopsPanel.htm)
