# Vensim 모형 가져오기

교재와 논문에 실린 모형은 대부분 Vensim이나 Stella로 만들었다. moniac은 Vensim의 `.mdl` 파일을 읽으므로
이런 모형을 파이썬에서 살펴보고, 시험하고, 고쳐 쓸 수 있다. 가져오기는 한 방향이다. moniac은 `.mdl`
파일을 쓰지 않는다. 가져온 모형은 그 뒤로 SD-Markdown 파일이 되고, 모형의 뜻은 Vensim의 동작이 아니라
moniac의 명세가 정한다. Stella를 비롯한 여러 도구가 쓰는 교환 형식인 XMILE은 다른 도구와 모형을 주고받는
형식으로 가져오기와 내보내기를 모두 계획하고 있다.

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
| 저량(`INTEG`), 상수, 보조변수 | 첨자(배열) |
| 표 함수. 따로 정의한 것과 `WITH LOOKUP`, 범위가 있든 없든 | 매크로 |
| [파이썬 가이드](../python.md)의 함수 표에 있는 함수, Vensim 이름 그대로 | 자료 방정식(`:=`, `GET XLS DATA` 같은 `GET` 함수) |
| 공백이나 따옴표가 든 이름, 한글 이름 | moniac에 없는 함수. `ACTIVE INITIAL`, `ALLOCATE BY PRIORITY`, `GAME` 등 |
| 단위, 그리고 설명으로 쓰이는 주석 | 그림 정보: 위치, 화면, 색 |
| `INITIAL TIME`, `FINAL TIME`, `TIME STEP`, `SAVEPER` | Vensim 대화 상자에서 고른 적분 방법과 그 밖의 설정 |

이름은 식별자로 바뀐다. 공백은 밑줄이 되고 따옴표는 빠지므로 `"birth rate"`는 `birth_rate`가,
`effect of crowding`은 `effect_of_crowding`이 된다. 표의 점들 앞에 붙은 범위 `[(0,0)-(4,2)]`와 단위
뒤에 붙은 범위는 버린다. 모형은 Vensim의 기본값인 오일러 방법으로 실행한다.

첨자, 매크로, 자료 방정식을 만나면 가져오기가 멈추고 해당 줄을 밝힌 `ParseError`가 난다. 모르는 함수는
가져오기를 통과하지만, 첫 실행에서 함수와 변수를 밝힌 오류가 난다. 이런 기능이 필요한 모형이라면 별도
패키지인 PySD가 Vensim 언어 전체를 실행한다. 이름 붙은 차원과 모듈은 moniac에도 들어올 계획이다.

## 가져온 모형 확인하기 { #checklist }

실행된다고 해서 확인을 마친 모형은 아니다. 결과를 쓰기 전에 아래 단계를 차례로 밟는다.

**1. 시간 설정.** Vensim의 제어판과 비교한다. Vensim 모형이 다른 적분 방법을 썼다면 그 방법으로 바꾼다
(`m.method = "rk4"`나 `m.run(method="rk4")`).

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

다시 읽어서 같은 결과가 나오는지 확인한다.

```python
again = mn.load("population.md")
(again.run() - df).abs().max().max()    # 0.0
```

그다음 Vensim에 없던 것을 채운다. `title`과 `description`, 영어와 한국어 `labels`, `references`,
사고실험이다([SD-Markdown 레퍼런스](../language.md)의 '머리말' 절). Vensim의 구조도 배치는 가져오지
않는다. [스튜디오](studio.md)에서 변수를 배치하고 그 배치를 모형 파일 옆에 저장한다.
