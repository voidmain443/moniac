# 모형을 텍스트로 두는 이유

moniac에서는 모형을 파이썬으로 만든다. `m.stock`, `m.flow`와 NumPy 같은 식을 쓴다. 하지만 모형이 식마다
간직하는 것은 컴파일한 함수나 그림이 아니라 `wealth * interest_rate` 같은 텍스트다. 식을 파이썬
연산자로 썼든 문자열로 썼든, 파일에서 읽었든 언어 모형이 썼든 이 텍스트는 같은 모양이다. 그리고
컴파일러 하나가 그 텍스트를 모두 검사한다. 이 페이지는 moniac이 이렇게 만들어진 이유와, 파이썬
API와 SD-Markdown이 만나는 지점을 설명한다.

## 식 하나, 표기 둘

변수에 파이썬 연산자를 쓰면 모형을 만드는 동안에는 아무것도 계산하지 않고 식을 기록한다.

```python
import difflib

import moniac as mn

mn.set_lang("ko")

m = mn.Model("savings", stop=40, time_unit="year")
wealth = m.stock("wealth", 100, unit="dollars")
rate = m.const("interest_rate", 0.03, unit="1/year")
spending = m.const("spending", 2, unit="dollars/year")
interest = m.flow("interest", wealth * rate, target=wealth, unit="dollars/year")
m.flow("withdrawals", spending, source=wealth, unit="dollars/year")

interest.equation        # 'wealth * interest_rate'
print(m.to_text())       # 모형 전체를 SD-Markdown 정의로
```

`m.to_text()`는 모형 파일에 들어가는 그대로 정의를 출력한다.

```sd
@sim start=0 stop=40 dt=1 method=euler time_unit=year

stock wealth = 100 [dollars]

flow interest: -> wealth = wealth * interest_rate [dollars/year]
flow withdrawals: wealth -> = spending [dollars/year]

const interest_rate = 0.03 [1/year]
const spending = 2 [dollars/year]
```

함수는 시스템 다이내믹스 교재와 모형 파일의 표기를 따른다. `str(mn.smooth(x, 3, order=3))`은
`'SMOOTH3(x, 3)'`이다. 모형을 만드는 언어는 반복문, 함수, NumPy를 쓸 수 있는 파이썬이고, 모형을
간직하는 언어는 SD-Markdown이다. 둘은 같은 대상을 나타낸다.

## 검토

모형 파일은 논문에 실린 방정식처럼 읽힌다. 풀 리퀘스트를 검토하는 동료는 XML의 좌표나 이진 파일 대신
`flow interest: -> wealth = wealth * interest_rate [dollars/year]`처럼 단위까지 붙은 식을 본다.
GitHub에서는 같은 파일이 문서로 보인다. 제목과 사고실험을 담은 머리말, 모형을 설명하는 본문, 식을 담은
`sd` 블록이 차례로 나온다. 모형 라이브러리가 이렇게 쓰여 있어서, 어느 모형이든 실행하지 않고 읽을 수
있다.

## 변경 내역

정의 하나가 한 줄이므로 모형을 바꾸면 몇 줄만 바뀐다.

```python
before = m.to_text()
m.set(interest_rate=0.04)
after = m.to_text()
print("".join(difflib.unified_diff(before.splitlines(True), after.splitlines(True), n=0)))
```

```text
---
+++
@@ -8 +8 @@
-const interest_rate = 0.03 [1/year]
+const interest_rate = 0.04 [1/year]
```

구조도의 배치는 모형 파일 옆의 `<모형>.layout.json`에 따로 둔다. 그래서 스튜디오에서 상자를 옮겨도
모형이 바뀐 것으로 나타나지 않는다. Vensim의 `.mdl` 파일은 식과 그림이 한 파일에 있고, XMILE은 둘 다
XML이어서 변경 내역에 위치와 식이 섞인다.

## 시험

텍스트로 된 모형은 시험 코드에서 다른 입력처럼 읽을 수 있고, 시험은 모형의 구조와 행태를 모두 확인할
수 있다.

```python
def test_interest_beats_spending():
    model = mn.parse(after)
    assert model.check() == []                       # 단위가 맞는다
    assert model.run()["wealth"].iloc[-1] > 100      # 100의 4%는 지출 2보다 많다


test_interest_beats_spending()
```

라이브러리도 이렇게 시험한다. 시험은 모형 파일을 모두 읽고 실행하며 단위 검사를 통과해야 한다고
요구한다. 모형 대부분은 논문의 그림이나 해석해와도 비교한다. moniac의 계산 코드를 고쳐 결과가 달라지면 그
모형의 시험이 실패한다.

## 안전하게 읽기 { #safe }

모형 텍스트는 믿을 수 없는 입력이다. 동료가 보낸 파일일 수도, 논문과 함께 내려받은 모형일 수도, 언어
모형이 쓴 초안일 수도 있다. moniac은 이 텍스트를 실행하지 않는다.

식마다 파이썬의 `ast` 모듈로 구문을 분석하고, 모든 노드를 짧은 허용 목록과 대조한다. 허용 목록에는
숫자, 이름, 사칙연산, 비교, 조건식, 이름으로 부르는 함수 호출만 있다. 속성, 문자열, 람다, 호출 결과를
다시 호출하는 식은 코드가 실행되기 전에 moniac이 막는다. 모형 파일이면 메시지에 그 줄의 번호가 나온다.

```python
try:
    mn.parse("""
stock wealth = 100 [dollars]
flow leak: wealth -> = __import__("os").getcwd() [dollars/year]
@sim stop=10
""").run()
except mn.EquationError as error:
    print(error)    # 3번째 줄: 'leak' 식에 지원하지 않는 문법이 있습니다 (call)
```

그다음 이름을 모형 자신의 변수와 moniac의 내장 함수에서 찾는다. 그래서 `open(...)`은 모르는 함수가
된다. 실제로 실행하는 파이썬 코드는 검사를 통과한 구문 트리로 moniac이 직접 만든다. 모형 안에서 파이썬
함수를 실행할 수는 있지만, 파일에 적힌 함수가 아니라 내 코드에서 `@mn.vectorize`로 넘긴 함수만
실행한다.

## 언어 모형이 쓴 초안

언어 모형은 텍스트를 잘 쓰고, 검사기가 딸린 텍스트 형식은 그 초안을 확인할 수 있는 대상으로 만든다.
`mn.llm.generate`는 Claude에게 SD-Markdown으로 모형을 써 달라고 요청한다. 받은 초안은 구문을 분석하고
실행하고 단위를 검사한 뒤, 문제가 있으면 고쳐 달라고 돌려보낸다.

```python
from moniac import llm

draft = llm.generate("가계 부채, 집값, 소비")
draft.problems           # 초안을 읽고 실행했고 단위 검사를 통과했으면 []
print(draft.model.to_text())
```

그 뒤의 초안은 다른 파일과 다르지 않다. 사람이 읽고, 사고실험을 실행하고, 이후의 수정을 변경 내역으로
검토한다. 허용 목록이 가장 중요한 곳이 여기다. 구문을 분석하기 전에 초안을 읽은 사람이 아무도 없기
때문이다.

## 파이썬과 SD-Markdown이 만나는 곳

모형에 들어오는 길은 모두 같은 컴파일러로 이어진다.

| 들어오는 길 | 만들어지는 것 |
|---|---|
| 파이썬 연산자, `m.flow("f", wealth * rate)` | 텍스트가 곧 식인 표현식 |
| 문자열, `m.aux("gap", "desired - inventory")` | 텍스트 그대로 |
| SD-Markdown 파일, `mn.load("model.md")` | 정의마다 텍스트 한 줄 |
| Vensim 파일, `mn.load("model.mdl")` | moniac의 표기로 고쳐 쓴 텍스트 |
| 언어 모형, `mn.llm.generate(...)` | SD-Markdown 문서 |

컴파일러는 텍스트의 구문을 분석하고, 허용 목록을 적용하고, 이름을 찾고, 단위를 검사한다. 그다음 식의
계산 순서를 정하고, 모형 전체를 계산하는 벡터화된 NumPy 함수 하나를 만든다. 모든 길이 이 경로를 함께 쓰므로,
파이썬으로 만든 모형을 `m.save("model.md")`로 저장했다가 다시 읽으면 같은 모형이 된다. 파일에서 읽은
모형을 파이썬으로 고쳐 쓸 수도 있다. 구조를 만드는 파이썬의 반복문과 함수는 평범한 정의로 남는다.
`for` 문으로 만든 4단계 노화 사슬은 저량 네 개로 저장된다.

건너가지 못하는 것이 하나 있다. `@mn.vectorize`를 붙인 함수는 파이썬 코드인데, 모형 파일에는 파이썬
코드를 담을 수 없다. 그래서 이런 함수를 부르는 모형은 `.py` 파일이나 노트북에 둔다. `m.save`는 다시 읽을
수 없는 파일을 쓰지 않고 이 사실을 알린다.

여러 길이 함께 쓰는 경로는 공개 자료 구조인 [모형 IR](../spec/ir.md)이다. 어느 길로 들어오든 같은 IR을
만든다. `m.save("model.json")`은 이 IR을 JSON으로 저장하고 `mn.load`가 다시 읽는다. `mn.diff(a, b)`는 두
모형에서 서로 다른 요소를 표로 보여 준다. `m.explain()`을 실행하면 식의 계산 순서, `SMOOTH` 같은 함수가
만드는 숨은 저량, 단위를 확인할 수 있다.

1.0 설계에서 SD-Markdown은 내보내기 형식에 그치지 않고 파이썬 API와 대등한 모형 언어로 남는다. 다음에
추가할 이름 있는 차원도 양쪽 모두 대괄호로 표기한다. 자세한 일정은 [로드맵](../roadmap.md)에 있다.
