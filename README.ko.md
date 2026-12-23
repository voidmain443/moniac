<p align="center">
  <img src="docs/ko/assets/logo.svg" alt="" width="104">
</p>

<h1 align="center">moniac</h1>

<p align="center">
  <strong>시스템 다이내믹스를 배우고 가르치고 연구하는 사람을 위한 파이썬 패키지</strong><br>
  저량-유량 모형을 파이썬 변수와 연산자로 만들고, NumPy 앙상블로 실행하고, pandas나 polars 표로 받는다.<br>
  내 컴퓨터에서 띄운 스튜디오에서는 모형이 움직이는 모습을 볼 수 있다.
</p>

<p align="center">
  <a href="https://pypi.org/project/moniac/"><img alt="PyPI 버전" src="https://img.shields.io/pypi/v/moniac?color=3776ab"></a>
  <a href="https://pypi.org/project/moniac/"><img alt="지원하는 파이썬 버전" src="https://img.shields.io/pypi/pyversions/moniac?logo=python&logoColor=white"></a>
  <a href="CHANGELOG.md"><img alt="상태: 알파" src="https://img.shields.io/badge/%EC%83%81%ED%83%9C-%EC%95%8C%ED%8C%8C-f47230"></a>
  <a href="https://github.com/voidmain443/moniac/actions/workflows/ci.yml"><img alt="테스트" src="https://github.com/voidmain443/moniac/actions/workflows/ci.yml/badge.svg"></a>
  <a href="LICENSE"><img alt="MIT 라이선스" src="https://img.shields.io/badge/%EB%9D%BC%EC%9D%B4%EC%84%A0%EC%8A%A4-MIT-2ea44f"></a>
  <a href="https://voidmain443.github.io/moniac/ko/"><img alt="한국어와 영어 문서" src="https://img.shields.io/badge/%EB%AC%B8%EC%84%9C-%ED%95%9C%EA%B5%AD%EC%96%B4%20%C2%B7%20English-257de0"></a>
</p>

<p align="center">
  <a href="https://voidmain443.github.io/moniac/ko/getting-started/"><b>시작하기</b></a> ·
  <a href="https://voidmain443.github.io/moniac/ko/python/">파이썬 가이드</a> ·
  <a href="https://voidmain443.github.io/moniac/ko/reference/">API 레퍼런스</a> ·
  <a href="https://voidmain443.github.io/moniac/ko/gallery/">시각화 예제</a> ·
  <a href="https://voidmain443.github.io/moniac/ko/library/">모형 라이브러리</a> ·
  <a href="examples/ko">실습 노트북</a> ·
  <a href="README.md">English</a>
</p>

<p align="center">
  <img src="docs/ko/assets/studio.gif" alt="맥주 게임의 재고 관리 모형을 재생하는 moniac 스튜디오. 저량이 차오르고 유량이 흐르며, 오른쪽 그래프가 사고실험과 기본값 실행을 비교한다" width="100%">
</p>

moniac은 저량과 유량, 그리고 그 사이의 피드백 루프로 이루어진 시스템 다이내믹스 모형을
만들고 탐색하는 패키지다. 모형은 파이썬 코드다. 변수는 파이썬 객체이고 식은 그 변수로 쓴 파이썬
식이며, 실행 결과는 pandas DataFrame으로, 앙상블은 NumPy 배열로 나온다. 그래서 모형을 만들 때도
결과를 다룰 때도 `for` 문과 NumPy, pandas, polars, matplotlib을 그대로 활용할 수 있다. 어떤 모형이든
SD-Markdown 문서로 저장할 수 있으며, 이 문서는 논문처럼 읽히고 git으로 변경 내역을 비교하기 좋다.

모형의 뜻은 공개 [명세](https://voidmain443.github.io/moniac/ko/spec/)가 정하고, 명세의 규칙마다
시험이 붙어 있다. 시스템 다이내믹스를 배우고 가르치고 연구하는 사람을 위해 만들었으며, 주력 분야는
경제학이고 중심에는 사고실험이 있다. 기본 언어는 영어이고 한국어도 모든 기능에서 지원한다.

아직 알파 단계라서 1.0 전까지 API와 파일 형식이 바뀔 수 있다.

## 주요 기능

- 모형은 파이썬 코드다. `m.stock`, `m.flow`, `m.aux`, `m.const`가 변수를 돌려주고, 연산자와
  NumPy 함수, `mn.smooth`, `mn.delay`, `mn.where` 같은 함수가 변수를 식으로 엮는다. 구조도 반복문과
  함수로 만든다. 노화 사슬은 리스트 컴프리헨션 한 줄이고, 공급선은 두 번 부르는 함수 하나다.
- 결과는 파이썬 데이터 도구로 다룬다. 실행 결과는 `.sd` 접근자가 붙은 pandas DataFrame이고,
  앙상블은 시간 × 변수 × 실행 배열이다. `mn.options.dataframe = "polars"`로 설정하면 polars 표를
  돌려주고, `to_xarray()`는 단위가 붙은 xarray Dataset을 만든다. 변수는 자기 이름과 같은
  문자열이기도 해서 `df[부채]`, `m.run({금리: 0.1})`이 읽히는 그대로 동작한다.
- 사고실험은 한 줄이면 된다. 매개변수 값을 배열로 넘기면 벡터화된 NumPy 앙상블 하나로
  실행한다. 모형 파일에 질문과 실험을 함께 적어 둘 수 있고, 라이브러리 모형 13개에는
  사고실험이 딸려 있다.
- 큰 구조도 짧게 적는다. 변수에 이름 있는 차원을 주면 방정식 하나가 모든 지역이나 연령대에
  적용된다. 모형은 모듈과 매크로로 조립할 수 있고, `mn.patterns`에는 지연이나 공급선이 있는 재고
  같은 표준 구조 19개가 있어 모형에 한 줄로 넣는다.
- 모형은 마크다운 문서로도 저장된다. YAML 머리말과 `sd` 코드 블록으로 이루어진 문서라서 GitHub에서
  읽히고, git으로 변경 내역을 비교할 수 있으며, 파일 그대로 실행된다. Vensim `.mdl` 파일과 XMILE
  파일(Stella)도 가져올 수 있고, 모형을 XMILE로 내보낼 수 있다.
- 모형의 뜻은 공개 명세가 정한다. SD-Markdown 문법, JSON Schema가 딸린 모형 중간 표현(IR), 시뮬레이션
  규칙을 번호 붙은 규칙 202개로 적었고, 규칙마다 시험으로 확인한다. `m.explain()`을 실행하면 `SMOOTH`,
  `DELAY_FIXED` 같은 함수가 어떤 저량으로 펼쳐지는지 볼 수 있다.
- 구조와 동태를 함께 본다. Vensim, Stella와 같은 표기법으로 구조도를 그리고 극성, 지연, 루프를
  표시한다. 변수마다 실행 결과의 작은 그래프를 넣을 수 있고, 스튜디오에서는 슬라이더와 시간
  재생으로 모형을 움직여 본다.
- 모형을 점검한다. 단위 검사, 피드백 루프와 극성 판별, 균형점과 고유값 분석, 극단 조건 시험과
  타임스텝 시험을 제공한다.
- 자료에서 정책 분석까지 이어진다. FRED, 세계은행, 한국은행 ECOS, KOSIS 자료를 불러오고,
  적합 통계를 곁들인 보정, 몬테카를로와 라틴 하이퍼큐브 민감도 분석, 정책 최적화, 목표에서
  거꾸로 경로를 찾는 백캐스팅을 모든 모형에 적용할 수 있다.
- 수업과 실험에 활용할 수 있다. 어떤 모형이든 의사결정 게임으로 바꿔 주피터에서 사람이 직접 결정하거나
  규칙이나 LLM 에이전트에게 맡길 수 있고, 시뮬레이터를 `for` 문으로 돌리면 평범한 파이썬 코드가
  결정을 내린다.
- 기본 언어는 영어이고, `mn.set_lang("ko")`를 실행하면 이름표, 메시지, 그래프가 한국어로 바뀐다.
  문서와 라이브러리도 두 언어로 제공되며, 파이썬 코드와 모형 파일 모두 한글 변수명을 쓸 수 있다.
  `mn.glossary("저량")`으로 시스템 다이내믹스 용어 146개를 두 언어로 찾아볼 수 있다.

## 설치

```bash
pip install moniac                # uv 프로젝트에서는 uv add moniac
pip install "moniac[jupyter]"     # 슬라이더와 의사결정 게임용 ipywidgets 추가
pip install "moniac[all]"         # polars, xarray, Anthropic SDK(Claude로 모형 초안 작성) 추가
pip install "moniac[interop]"     # PySD 추가. 모형을 PySD에서도 실행한다(m.to_pysd())
uvx moniac studio bathtub         # 설치하지 않고 스튜디오 열어 보기
```

파이썬 3.11 이상이 필요하다. `uv tool install moniac`은 `moniac` 명령만 따로 설치하고,
`pip install "moniac @ git+https://github.com/voidmain443/moniac"`는 GitHub에서 개발 중인 최신 버전을
설치한다.

[실습 노트북](examples/ko)은 아무것도 설치하지 않고도 실행할 수 있다. 파이썬이 페이지 안에서
실행되는 브라우저(JupyterLite)나 구글 Colab에서 연다.

| 실습 가이드 | | |
|---|---|---|
| 1 · 저량, 유량, 피드백 | [브라우저에서 실행](https://voidmain443.github.io/moniac/lite/notebooks/index.html?path=ko/01_stocks_flows_feedback.ipynb) | [Colab에서 열기](https://colab.research.google.com/github/voidmain443/moniac/blob/main/examples/ko/01_stocks_flows_feedback.ipynb) |
| 2 · 패턴, 사고실험, 의사결정 게임 | [브라우저에서 실행](https://voidmain443.github.io/moniac/lite/notebooks/index.html?path=ko/02_patterns_experiments_games.ipynb) | [Colab에서 열기](https://colab.research.google.com/github/voidmain443/moniac/blob/main/examples/ko/02_patterns_experiments_games.ipynb) |
| 3 · 데이터, 보정, 정책 분석 | [브라우저에서 실행](https://voidmain443.github.io/moniac/lite/notebooks/index.html?path=ko/03_data_calibration_policy.ipynb) | [Colab에서 열기](https://colab.research.google.com/github/voidmain443/moniac/blob/main/examples/ko/03_data_calibration_policy.ipynb) |

## 빠르게 시작하기

가계 부채는 신규 대출과 이자로 늘고 상환으로 준다. 파이썬 변수 이름도 한글로 쓸 수 있다.

```python
import numpy as np
import moniac as mn

mn.set_lang("ko")   # 이름표, 메시지, 그래프 글자를 한국어로

m = mn.Model("가계부채", stop=50, dt=0.25, time_unit="년")
부채 = m.stock("부채", 100, unit="만원")
대출_규모 = m.const("대출_규모", 20, unit="만원/년")
금리 = m.const("금리", 0.05, unit="1/년")
만기 = m.const("만기", 10, unit="년")

m.flow("신규_대출", 대출_규모, target=부채, unit="만원/년")
m.flow("이자", 부채 * 금리, target=부채, unit="만원/년")
m.flow("상환", 부채 / 만기, source=부채, unit="만원/년")

df = m.run()        # 시간을 인덱스로 하는 pandas DataFrame
df.sd.plot()        # 이름표와 단위가 붙은 matplotlib 그래프
m.check()           # 단위 검사: 빈 목록이면 모든 식의 단위가 맞는다
m.loops()           # R1 부채 → 이자 → 부채, B1 부채 → 상환 → 부채
m.equilibrium()     # 부채는 400 = 대출_규모 / (1/만기 − 금리)에서 멈춘다
```

`부채 * 금리`를 쓰는 순간에는 아무것도 계산하지 않고 식만 기록한다. 모형을 실행하면 moniac이
식을 검사하고 계산 순서를 정한 뒤, 모형 전체를 벡터화된 NumPy 함수 하나로 만든다.

사고실험은 한 줄을 더 쓰면 된다. 값을 배열로 주면 벡터화된 앙상블 하나로 실행되고, 구조도
안에 실행 결과를 함께 그릴 수도 있다.

```python
runs = m.run(금리=np.array([0.03, 0.06, 0.09, 0.12]))
runs.plot(부채)
m.diagram(run=m.run(금리=0.08), baseline=df)
```

<table>
  <tr>
    <td width="50%"><img src="docs/ko/assets/gallery/02_debt_rates.png" alt="금리별 가계 부채 경로"></td>
    <td width="50%"><img src="docs/ko/assets/gallery/05_debt_diagram_run.svg" alt="저량과 유량마다 실행 결과의 작은 그래프가 들어간 가계 부채 저량-유량도"></td>
  </tr>
</table>

금리가 3%와 6%일 때 부채는 일정한 수준에서 멈춘다. 반면 금리가 12%면 상환 비율 10%(1/만기)보다
높아진다. 이자가 만드는 강화 루프 R1이 상환이 만드는 균형 루프 B1보다 강해져 부채가 끝없이
늘어난다.

## 모형 바깥은 평범한 파이썬

모형이 파이썬 코드이므로 평소에 쓰던 도구를 모형에도, 결과에도 그대로 쓴다.

```python
import matplotlib.pyplot as plt

for r in [0.03, 0.06, 0.09]:                   # 민감도 분석은 for 문 하나
    plt.plot(m.run(금리=r)[부채], label=f"{r:.0%}")
plt.legend()

runs.final(부채)                               # 실행별 최종값과 매개변수
np.asarray(runs).shape                         # (시점 수, 변수 수, 실행 수)
df.sd.to_polars()                              # 결과를 polars DataFrame으로

sim = m.simulator()                            # 실행을 한 단계씩 진행하며 바꾸기
for t in sim:
    if sim[부채] > 250 and sim[금리] > 0.03:   # 반복문 안에서는 모든 변수에 값이 있다
        sim[금리] = 0.03                       # 평범한 파이썬으로 쓴 정책 규칙
```

구조도 반복문으로 만든다. 아래는 연령층 네 개로 된 노화 사슬이다.

```python
사슬 = mn.Model("노화_사슬", stop=100)
연령층 = [사슬.stock(f"연령층_{i}", 250) for i in range(4)]
사슬.flow("출생", 50, target=연령층[0])
for 아래층, 위층 in zip(연령층, 연령층[1:]):
    사슬.flow(f"노화_{아래층}", 아래층 / 20, source=아래층, target=위층)
사슬.flow("사망", 연령층[-1] / 20, source=연령층[-1])
사슬.run()[연령층].plot()
```

`mn.vectorize`를 쓰면 `if`로 쓴 세율표 같은 파이썬 함수를 식 안에서 부를 수 있다. API 전체는
[파이썬 가이드](docs/ko/python.md)에 있다.

## 스튜디오

```bash
moniac studio stock_management    # 내장 라이브러리 모형
moniac studio 가계부채.md          # 모형 파일(예: examples/household_debt.md)
```

`moniac studio`나 파이썬의 `m.studio()`는 127.0.0.1에서 띄운 서버로 모형을 브라우저에 연다.
자료는 컴퓨터 밖으로 나가지 않는다. 모형은 구조도에서 바로 조작한다.

- 상수마다 슬라이더가 붙는다. 슬라이더를 움직이면 몇 밀리초 안에 모형을 다시 실행하고, 모든
  그래프를 회색 기본값 실행과 겹쳐 다시 그린다.
- 재생 버튼을 누르면 시간이 흐르면서 저량이 차오르고 유량이 흐른다.
- 변수를 누르면 그 변수의 그래프와 방정식, 유입과 유출, 그 변수가 속한 피드백 루프가 나온다.
- 모형 파일에 적힌 사고실험을 한 번에 적용하고, 비교할 실행을 고정해 둘 수 있다.
- 변수를 끌어 자리를 옮기고, 그 배치를 모형 파일 옆에 저장할 수 있다.

```python
st = mn.load("stock_management").studio()   # http://127.0.0.1:8765 가 열린다
st.stop()
```

주피터에서는 `m.explore()`가 같은 슬라이더를 노트북의 그래프 아래에 붙인다.

## 모형 파일

`m.save("가계부채.md")`는 모형을 SD-Markdown 문서로 저장한다. YAML 머리말에는 메타데이터와
사고실험을, 본문에는 설명을, `sd` 블록에는 모형을 담는다. 이 파일은 GitHub에서 읽히고, git으로
변경 내역을 비교할 수 있으며, 파일 그대로 실행된다. `mn.load`가 파일을 다시 읽고, `mn.parse`는
같은 텍스트를 문자열에서 읽는다. 질문과 사고실험까지 갖춘 완성된 예는
[`examples/household_debt.md`](examples/household_debt.md)에 있다.

````markdown
---
title: {ko: 가계 부채, en: Household debt}
time: {start: 0, stop: 50, dt: 0.25, unit: 년}
experiments:
  - id: rate_hike
    question: {ko: "금리가 두 배가 되면 부채는 어떻게 되나?", en: "What happens if the interest rate doubles?"}
    params: {금리: 0.10}
    watch: [부채]
---

부채는 신규 대출과 이자로 늘고 상환으로 준다.

```sd
저량 부채 = 100 [만원]
유량 신규_대출: -> 부채 = 대출_규모 [만원/년]
유량 이자: -> 부채 = 부채 * 금리 [만원/년]
유량 상환: 부채 -> = 부채 / 만기 [만원/년]
상수 대출_규모 = 20 [만원/년]
상수 금리 = 0.05 [1/년]
상수 만기 = 10 [년]
```
````

```python
m = mn.load("가계부채.md")
m.experiment("rate_hike").plot("부채")   # 기준 시나리오와 비교 시나리오를 질문과 함께 보여 준다
```

| 줄 | 뜻 |
|---|---|
| `저량 이름 = 100 [단위]` | 저량과 초기값. 유량이 여기에 연결된다. |
| `이름 = INTEG(유입 - 유출, 100)` | 같은 저량을 Vensim 방식으로 쓴 것. |
| `유량 이름: 출발 -> 도착 = 식 [단위/시간]` | 저량 사이의 유량. 한쪽을 비우면 모형 밖(구름)과 이어진다. |
| `상수 이름 = 0.05 [1/년]` | 매개변수. 실행할 때마다 바꿀 수 있다. |
| `보조 이름 = 식` | 보조변수. |
| `표 이름 = (0, 1), (1, 0.8), (2, 0.5)` | 표 함수(lookup). `이름(x)`로 부른다. |
| `자료 이름 [단위]` | 실행할 때 넘기는 시계열 자료. |
| `@sim start=0 stop=100 dt=0.25 method=rk4 time_unit=년` | 시뮬레이션 설정. |
| `# 설명` | 주석. 정의 뒤에 쓰면 그 변수의 설명이 된다. |

모형 파일의 식에는 파이썬과 같은 사칙연산과 Vensim 내장 함수(`SMOOTH`, `DELAY3`, `DELAY_FIXED`,
`STEP`, `PULSE`, `RAMP`, `TREND`, `IF_THEN_ELSE`, `XIDZ`, `RANDOM_NORMAL` 등)를 쓴다. 전체 목록은
`mn.functions`에 있다. 파이썬에서는 같은 함수를 `mn.smooth`, `mn.delay`, `mn.delay_fixed`,
`mn.step`, `mn.where` 같은 이름으로 부르며, 대응표는 [파이썬 가이드](docs/ko/python.md)에 있다. 영어 키워드(`stock`, `flow`, `aux`, `const`, `lookup`, `data`)와 한국어
키워드는 한 모형 안에서 섞어 써도 된다. 모든 줄 형식은 [SD-Markdown 레퍼런스](docs/ko/language.md)에 있다.

## 라이브러리의 사고실험

```python
mn.library.catalog()               # 내장 모형 목록(DataFrame)
m = mn.load("keen_minsky")
res = m.experiment("debt_crisis")  # 기준 시나리오와 비교 시나리오
res.question                       # '출발 시점의 고용률을 75%에서 70%로 낮추면 ...'
res.table()
res.plot("debt_ratio")
```

| 모형 | 내용 | 출처 |
|---|---|---|
| `population` | 강화 루프와 균형 루프가 만드는 지수 성장 | Sterman (2000) |
| `bathtub` | 유량이 저량에 쌓이는 원리와 1차 목표 추구 | Sweeney & Sterman (2000) |
| `bass_diffusion` | 광고와 입소문이 만드는 S자 확산 | Bass (1969) |
| `solow_growth` | 정상 상태로의 수렴과 황금률 저축률 | Solow (1956) |
| `goodwin_cycle` | 노동소득분배율과 고용률의 감쇠 없는 순환 | Goodwin (1967) |
| `keen_minsky` | 기업 부채에 따라 갈리는 균형 수렴과 부채 폭증 | Keen (1995); Grasselli & Costa Lima (2012) |
| `godley_lavoie_sim` | 가장 단순한 저량-유량 일관(SFC) 모형 | Godley & Lavoie (2007) |
| `stock_management` | 맥주 게임의 한 단계와 공급선을 무시한 주문 | Sterman (1989) |
| `commodity_cycle` | 높은 가격이 부른 설비 투자와 자본 순환 | Meadows (1970) |
| `retirement_wealth` | 은퇴 전후 수익률의 순서가 자산 수명에 주는 영향 | Bengen (1994) |
| `market_reflexivity` | 추세 추종 투자자와 가치 투자자(교육용 단순 모형) | Soros (1987) |

재현 결과는 테스트로 확인한다. 배스 모형의 판매 정점은 해석해와 일치하고, 솔로 모형의 수치
균형점은 해석적으로 구한 정상 상태와 같다. 굿윈 모형의 제1적분은 약 1e-12 범위 안에서
보존된다. 킨 모형은 Grasselli & Costa Lima(2012)와 같이 고용률 75%에서 출발하면 수렴하고
70%에서 출발하면 폭발한다.

## 데이터, 보정, 정책 분석

```python
kor = mn.data.worldbank("NY.GDP.MKTP.KD", "KOR", 1990, 2024)   # 한국 실질 GDP, 키 불필요
gdp = mn.data.fred("GDPC1")                                    # 미국 실질 GDP, FRED_API_KEY 필요
rate = mn.data.ecos("722Y001", "M", "202001", "202412", "0101000")  # 한국은행 기준금리, ECOS_API_KEY 필요
```

FRED, ECOS, KOSIS의 API 키는 각자 무료로 발급받는다. moniac에는 키가 들어 있지 않으며, 각자의 키를
환경 변수 `FRED_API_KEY`, `ECOS_API_KEY`, `KOSIS_API_KEY`에서 읽는다. 키를 발급받는 곳과 설정하는
방법은 [자료 서비스의 API 키 발급받기](https://voidmain443.github.io/moniac/ko/howto/data-keys/)에
있다. 이 제품은 FRED® API를
사용하지만, 세인트루이스 연방준비은행은 이 제품을 보증하거나 인증하지 않았다(원문: "This product uses the FRED® API but is not endorsed or certified by the Federal Reserve Bank of St. Louis.").
`mn.data.fred`를 호출하면 [FRED® API 이용 약관](https://fred.stlouisfed.org/docs/api/terms_of_use.html)을 따라야 한다.

```python
pop = mn.load("population")
observed = pop.run({"birth_rate": 0.035})[["population"]].iloc[::20]   # 실제 자료 대신 쓰는 예시
fit = mn.calibrate(pop, observed, {"birth_rate": (0.01, 0.06)})
fit.params      # {'birth_rate': 0.035...}
fit.stats       # RMSE, MAPE, R², 타일 U와 그 편향·분산·공분산 비중
fit.plot()

ens = pop.monte_carlo({"birth_rate": ("uniform", 0.02, 0.04), "lifetime": ("normal", 50, 5)}, n=500)
ens.plot("population")            # 중앙값과 중심 구간을 그린 팬 차트
ens.sensitivity("population")     # 매개변수와 결과의 순위 상관계수

solow = mn.load("solow_growth")
best = mn.optimize(solow, "final:consumption", {"saving_rate": (0.05, 0.9)},
                   maximize=True, run_kwargs={"stop": 400})
best.params     # saving_rate ≈ 0.30(황금률)
mn.backcast(pop, {"population": (100, 2000)}, {"birth_rate": (0, 0.1)})   # 100년 뒤 2,000명이 되는 출생률
```

## 의사결정 게임

의사결정 변수가 있는 모형은 한 기씩 결정하며 진행할 수 있다. 주피터에서는 `game.widget()`이
조작판을 띄운다. 규칙이나 에이전트에게 같은 게임을 맡길 수도 있다.

```python
game = mn.DecisionGame.from_model(mn.load("stock_management"))
game.play(lambda obs, t: max(0, obs["customer_demand"] + (12 - obs["net_inventory"]) / 2))
game.score      # 이 주문 규칙의 재고 유지 비용과 미납 비용 합계
game.history    # 시뮬레이션 경로 전체(DataFrame)
```

`moniac.llm.LLMAgent`를 쓰면 Claude 모형이 같은 게임의 피험자가 된다. LLM 에이전트로 맥주
게임을 진행한 최근 연구와 같은 방식의 실험을 설계할 수 있다.

## Vensim 모형, Claude, 주피터

```python
m = mn.load("model.mdl")      # Vensim 가져오기: 방정식, INTEG, 표 함수, 제어 설정
m = mn.load("model.stmx")     # Stella와 XMILE 가져오기. 뺀 것은 m.meta["import"]에 적힌다
m.to_xmile("model.xmile")     # XMILE 내보내기. Stella 등 다른 도구에서 읽는다
print(m.to_markdown())        # 같은 모형을 SD-Markdown 문서로 출력
```

```python
from moniac import llm

draft = llm.generate("가격이 오르면 투기 수요가 몰리는 주택 시장")
draft            # 파싱, 실행, 단위 검사를 통과할 때까지 고친 모형
```

`llm.generate`는 기본으로 `claude-opus-5-5`를 쓰고, SD-Markdown 레퍼런스와 함께 라이브러리에서 가장
비슷한 모형을 예시로 보낸다. Anthropic CLI로
로그인(`ant auth login`)하거나 `ANTHROPIC_API_KEY`를 설정하면 된다. 주피터에서 `%load_ext moniac`을 실행하면 `%%sd`와 `%%cld` 셀 매직을 쓸 수 있다.

## 더 알아보기

| 문서 | 내용 |
|---|---|
| [시작하기](docs/ko/getting-started.md) | 모형 만들기와 실행, 매개변수 바꾸기, 스튜디오 열기 |
| [파이썬 가이드](docs/ko/python.md) | 변수, 연산자, NumPy 함수, 반복문으로 모형 만들기와 실행, 앙상블, 분석, 게임 |
| [SD-Markdown](docs/ko/language.md) | 모형 파일 형식의 모든 줄 형식, 함수, 설정 |
| [API 레퍼런스](docs/ko/reference.md) | 모든 함수·클래스·메서드와 인자 |
| [실습 노트북](examples/ko) | 저량과 피드백, 패턴·사고실험·게임, 자료·보정·정책 분석. [브라우저에서](https://voidmain443.github.io/moniac/lite/lab/index.html)도 실행된다 |
| [시각화 예제](docs/ko/gallery.md) | 그래프와 구조도의 종류별 예제와 코드 |
| [모형 라이브러리](docs/ko/library.md) | 내장 모형 13개와 사고실험 |
| [로드맵](docs/ko/roadmap.md), [개발 청사진](docs/blueprint/blueprint.ko.md) | 앞으로의 개발 계획 |
| [위키](https://github.com/voidmain443/moniac/wiki/%ED%99%88) | 프로젝트의 방향, 구조, 결정 기록, 개발과 배포 방법 |

## 관련 도구

[PySD](https://github.com/SDXorg/pysd)는 Vensim과 XMILE 모형을 파이썬에서 실행하고,
[BPTK-Py](https://github.com/transentis/bptk_py)는 파이썬으로 SD 모형과 행위자 기반 모형을
만든다. [EMA Workbench](https://github.com/quaquel/EMAworkbench)와
[SALib](https://github.com/SALib/SALib)는 탐색적 모델링과 민감도 분석을 맡는다. 반면 moniac은
파이썬 코드와 텍스트로 작성하는 모형, 경제학, 사고실험, 교육에 집중하며, 이 도구들과 함께 활용되는
것을 목표로 한다.

## 기여, 인용, 라이선스

기여 방법과 실행할 점검은 [CONTRIBUTING.md](CONTRIBUTING.md)에 있고, 바로 맡을 수 있는 작업
명세는 [`docs/blueprint/tasks`](docs/blueprint/tasks/README.md)에 모아 두었다. 연구에 썼다면
[CITATION.cff](CITATION.cff)의 정보로 인용해 주기 바란다. moniac은 [MIT 라이선스](LICENSE)로
배포한다. `docs/`의 문서는 [CC BY 4.0](docs/LICENSE.md)을 따르며, 문서에 실린 코드 예시는 MIT로도
이용할 수 있다.

이름은 1949년 런던정경대의 빌 필립스(Bill Phillips)가 만든 수력 컴퓨터 MONIAC에서
따왔다. 탱크 사이를 흐르는 물로 국민경제를 시뮬레이션한 기계다.
