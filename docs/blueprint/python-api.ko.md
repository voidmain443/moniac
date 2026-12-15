# 파이썬 API 설계

작성일: 2026년 12월 15일 · 대상: 0.1.0 배포 전 작업물

## 요약

0.1 미리보기판의 파이썬 API는 식을 문자열로 받았다. `m.flow("drain", "water / drain_time")`처럼 식이
따옴표 안에 들어가다 보니, 사용자는 파이썬을 쓴다기보다 다른 언어를 해석기에 넘긴다고 느꼈다. 식
안에서는 파이썬 변수도, NumPy 함수도, 반복문도 쓸 수 없었다.

그래서 모형을 파이썬 객체로 만들도록 API를 다시 설계했다. `m.stock`, `m.flow`, `m.aux`, `m.const`는
변수를 돌려주고, 변수에 쓴 연산자와 NumPy 함수가 식을 만든다. 식은 안에서 지금과 같은 텍스트로 바뀌어
저장된다. 따라서 컴파일러, 단위 검사, 루프 분석, 구조도, 스튜디오, SD-Markdown 저장은 고치지 않고 그대로
쓴다. 배포 전이라 깨지는 사용자는 없으며, 시험은 180건이 통과했다.

```python
import moniac as mn

m = mn.Model("bathtub", stop=60, dt=0.25, time_unit="minute")
water = m.stock("water", 50, unit="L")
drain_time = m.const("drain_time", 10, unit="minute")
m.flow("inflow", 5, target=water, unit="L/minute")
m.flow("drain", water / drain_time, source=water, unit="L/minute")
df = m.run()
df[water].iloc[-1]
```

## 1. 기준으로 삼은 패키지

사용자가 익숙한 파이썬 패키지의 관례를 그대로 따르는 것을 원칙으로 삼았다.

| 패키지 | 따른 관례 | moniac에서 |
|---|---|---|
| NumPy | 연산자 오버로딩, ufunc, 브로드캐스팅, `__array_ufunc__`·`__array_function__` 프로토콜, `np.vectorize` | `water / drain_time`, `np.exp(k)`, 변수 배열의 원소별 연산, `mn.vectorize` |
| pandas | 이름으로 열 꺼내기(`df["x"]`, `df.x`), 접근자 | `m["k"]`, `m.k`, `df.sd` |
| polars | 식 객체를 먼저 만들고 한꺼번에 실행하는 지연 평가 | 모형을 만드는 동안에는 값이 없고, `run()`이 모든 식을 한 번에 컴파일해 실행 |
| PyMC, SymPy | 모형 변수가 파이썬 객체이고 연산자가 계산 그래프를 만든다 | `Variable`과 `Expr` |

polars의 식과 마찬가지로 moniac의 식은 지연 평가다. 이 점이 NumPy와 다르다. `np.exp(x)`는 바로
값을 내지만 `np.exp(k)`는 실행할 때 매 단계 계산할 식을 기록한다.

## 2. 설계

### 2.1 변수와 식

| 객체 | 역할 | 만드는 방법 |
|---|---|---|
| `Variable` | 모형의 변수. `Expr`와 `str`을 함께 상속한다 | `m.stock(...)`, `m["k"]`, `m.k` |
| `Expr` | 파이썬 AST 노드 하나를 담은 식. `str(expr)`이 저장할 식 텍스트다 | 변수에 연산자나 함수를 쓴다 |
| `Condition` | 비교식. 참·거짓 값이 없다 | `a > b`, `(a > b) & (c < d)` |
| `Lookup` | 표 함수. 변수를 넣어 부르면 식이 된다 | `m.lookup("effect", x=[...], y=[...])` |
| `vectorize` | 식에서 부를 수 있게 감싼 파이썬 함수 | `@mn.vectorize` |

`Expr`는 파이썬 `ast` 노드를 들고 있고 연산자는 새 노드를 만든다. 문자열을 이어 붙이지 않으므로
괄호와 연산자 우선순위는 파이썬 규칙을 그대로 따른다. `-a ** 2`는 `-(a ** 2)`이고 `(-a) ** 2`는
괄호를 살려 쓴다. 텍스트로 바꿀 때는 `ast.unparse`가 필요한 괄호만 붙인다.

### 2.2 식을 텍스트로 바꿔 저장하는 이유

식이 파이썬에서 왔든 파일에서 왔든 같은 텍스트가 되어 같은 컴파일러를 지난다. 이 방식에는 세 가지
이점이 있다. 먼저 AST 허용 목록 검사, 이름 검증, 위상 정렬, NumPy 코드 생성이 한 곳에만 있으므로
안전성 검사를 두 벌로 관리하지 않는다. 또한 단위 검사, 루프 분석, 구조도, 스튜디오, LLM 검증이 모두
식 텍스트를 읽으므로 이 모듈들은 바꿀 곳이 없었다. 마지막으로 파이썬으로 만든 모형을 파일로 저장하고,
파일에서 읽은 모형을 파이썬으로 이어 만들 수 있다.

대신 식을 객체 그래프로 들고 있지 않으므로, 식을 만든 뒤 변수 이름을 바꾸는 기능은 없다. 이름은
변수를 만들 때 정한다.

### 2.3 변수가 문자열이기도 한 이유

pandas 3은 문자열 열 이름을 조회할 때 키가 `str`인지 확인한다. 그래서 변수가 `str`을 상속하지 않으면
`df[water]`가 실패한다. `Variable`을 자기 이름과 같은 문자열로 만들자 결과 표의 열 이름, 딕셔너리 키,
`in` 검사, matplotlib 이름표, f-string에서 이름처럼 동작했다. 노화 사슬 예제의
`f"aging_{young}"`이 `"aging_cohort_0"`이 되는 것도 이 덕분이다.

문자열이면서 식이기도 한 객체라서 비교와 덧셈의 규칙을 따로 정했다. `water == "water"`는 이름을
비교해 `True`를 돌려주고, 변수끼리의 `==`는 식(`Condition`)을 만든다. 변수끼리의 `==`를 `if`에 쓰면 같은
변수인지만 판정하므로 리스트의 `in`과 `index()`도 동작한다. `+`는 문자열을 잇지 않고 식을 만든다.

`Lookup`도 문자열이지만 산술 연산은 막았다. 표 함수는 `effect(x)`처럼 불러야 값이 되기 때문이다.

### 2.4 참·거짓과 파이썬 제어문

식에는 모형을 만드는 동안 값이 없다. 따라서 `if`, `and`, `or`, `not`, `min`, `max`, `float()`,
`math.exp`가 식을 받으면 오류를 낸다. NumPy와 pandas가 배열의 참·거짓에 내는 오류와 같은 관례다. 오류
메시지는 대신 쓸 것을 알려 준다. `if` 대신 `mn.where`, `and`·`or`·`not` 대신 `&`·`|`·`~`, `min`·`max` 대신
`mn.minimum`·`mn.maximum`이다.

분기가 많은 규칙을 표현하는 방법은 두 가지다. 모형 안에서 매 단계 실행할 규칙은 `mn.vectorize`로
감싼 파이썬 함수로 작성한다. 실행 도중 사람이 개입하는 정책은 시뮬레이터의 `for` 반복문 안에 둔다. 반복문 안에서는 모든
변수에 값이 있으므로 보통의 파이썬 문법이 그대로 통한다.

### 2.5 함수 이름

NumPy에 같은 함수가 있으면 NumPy의 이름을 쓰고, 없으면 Vensim 이름을 소문자로 쓴다. 변형은 함수를
늘리지 않고 키워드 인자로 고른다.

| Vensim | moniac |
|---|---|
| `IF THEN ELSE`, `MIN`, `MAX`, `EXP`, `LN`, `INTEGER` | `mn.where`, `mn.minimum`, `mn.maximum`, `mn.exp`, `mn.log`, `mn.trunc` |
| `SMOOTH`, `SMOOTH3`, `SMOOTHN`, `SMOOTHI` | `mn.smooth(x, t)`, `mn.smooth(x, t, order=3)`, `mn.smooth(x, t, order=n)`, `mn.smooth(x, t, initial=v)` |
| `DELAY1`, `DELAY3`, `DELAYN`, `DELAY3I` | `mn.delay(x, t)`, `mn.delay(x, t, order=3)`, `mn.delay(x, t, order=n)`, `mn.delay(x, t, order=3, initial=v)` |
| `STEP`, `PULSE`, `RAMP`, `WITH LOOKUP` | `mn.step`, `mn.pulse`, `mn.ramp`, `mn.interp` |

수학 함수에 숫자나 배열을 넣으면 NumPy처럼 그 자리에서 계산한다. 그래서 같은 함수를 모형 밖의 계산에도
쓸 수 있다.

### 2.6 NumPy 연동

NumPy의 ufunc에 변수를 넣으면 `__array_ufunc__`가 같은 뜻의 Vensim 함수로 바꾼다. `np.exp(k)`는
`EXP(k)`, `np.maximum(a, b)`는 `MAX(a, b)`가 된다. `np.where`, `np.clip`, `np.round`, `np.interp`는
`__array_function__`이 맡는다. 배열과 변수를 연산하면 원소마다 식을 담은 object 배열이 나오므로,
`np.array(cohorts, dtype=object) / 20`처럼 변수 배열을 한꺼번에 다룰 수 있다. 대응하는 Vensim 함수가 없는
ufunc는 오류를 내고 이유를 알려 준다.

### 2.7 실행 결과

실행 결과 쪽은 이미 pandas DataFrame이었으므로 형식을 바꾸지 않고 연결부만 넓혔다.

| 기능 | 쓰는 법 |
|---|---|
| 매개변수 덮어쓰기 | `m.run(saving_rate=0.3)`, `m.run({s: 0.3})` |
| 앙상블을 배열로 | `np.asarray(runs)`, `runs.shape`는 시간 × 변수 × 실행 |
| 실행별 순회 | `for params, df in runs.runs():` |
| polars | `df.sd.to_polars()`, `runs.to_polars()`(추가 패키지 `polars`) |
| 긴 표 | `df.sd.to_long()`, `runs.to_long()` |
| 한 단계씩 실행 | `for t in m.simulator():`, `sim[x]`, `sim[x] = 값`, `sim.steps(every=1)` |

## 3. 호환성과 제약

문자열 식은 계속 받는다. 아래에서 정의할 변수를 식에 미리 쓰거나, 파일 형식을 그대로 옮겨 적을 때
쓸 수 있다.

반면 빌더가 모형 대신 변수를 돌려주므로 `.stock(...).flow(...)` 같은 메서드 체인은 더 이상 쓸 수 없다.
`m["x"]`도 `Element` 대신 `Variable`을 돌려준다. `Element`가 필요한 코드는 `m.elements["x"]`나
`var.element`를 쓴다. 저장소 안에서 이 방식에 기대던 곳(구조도, 스튜디오, Vensim 변환, 최적화, 탐색기)은
모두 고쳤다.

`mn.vectorize`를 쓴 모형은 파일로 저장할 수 없다. 모형 파일에는 파이썬 코드를 담지 않기 때문이다. 이런
모형을 저장하려 하면 `ModelError`가 나고, 메시지가 `.py` 파일이나 노트북에 두라고 알려 준다. 또한
파이썬 함수는 매 단계 파이썬에서 실행되므로 내장 함수보다 느리다.

## 4. 시험

`tests/test_python_api.py`의 14건이 새 API를 고정한다. 파이썬으로 만든 욕조 모형이 같은 텍스트 모형과
식, 결과, 저장 파일까지 같은지 확인한다. 식 쪽에서는 연산자 우선순위, 참·거짓 오류, NumPy 함수의
대응을 시험한다. 구조 쪽에서는 반복문으로 만든 노화 사슬, `vectorize`, 파일에서 읽은 모형의 확장을
시험한다. 결과 쪽 시험은 변수를 이름으로 받는 분석 함수, 앙상블의 NumPy·polars 변환, 시뮬레이터
반복문을 다룬다. 가이드, README, 시작하기 페이지의 코드
블록도 모두 실행된다.

## 5. 다음 단계

| 항목 | 내용 | 연결된 과제 |
|---|---|---|
| 첨자 | `m.stock("pop", np.zeros(4), dims=("age",))`처럼 NumPy 배열 차원으로 첨자를 표현한다 | T10 |
| 모듈 | 변수를 더하는 파이썬 함수를 모듈 단위로 묶어 재사용한다 | T11 |
| 타입 표기 | `Variable`, `Expr`의 연산자에 타입을 달아 편집기 자동 완성과 pyright 검사를 지원한다 | T04, T40 |
| 실험 정의 | 머리말 없이 파이썬에서 사고실험을 정의하는 `m.add_experiment(...)` | 0.2 |

`with mn.Model() as m:` 같은 문맥 관리자 방식(PyMC)도 검토했지만 채택하지 않았다. 모형을 여러 개 다루는
노트북에서 어느 모형에 변수가 들어가는지 코드만 보고 알기 어렵기 때문이다.
