# moniac

시스템 다이내믹스를 배우고 가르치고 연구하는 사람을 위한 파이썬 패키지다. 주력 분야는 경제학이다.

moniac으로 저량-유량 모형을 만들고 주피터에서 실행할 수 있다. 모형은 파이썬 코드다. 변수는
객체이고, 식은 연산자와 NumPy 함수로 쓴 파이썬 식이며, 실행 결과는 pandas 표로, 앙상블은 NumPy
배열로 나온다. 따라서 모형과 그 모형으로 설명하려는 데이터 분석을 한 노트북에서 함께 다룰 수 있고,
어떤 모형이든 텍스트 문서로 저장할 수 있다.

![맥주 게임의 재고 관리 모형을 재생하는 moniac 스튜디오](assets/studio.gif)

```bash
pip install moniac        # uv 프로젝트에서는 uv add moniac
moniac studio bathtub     # 라이브러리 모형을 스튜디오로 연다
```

```python
import numpy as np
import moniac as mn

m = mn.Model("가계부채", stop=50, dt=0.25, time_unit="년")
부채 = m.stock("부채", 100, unit="만원")
대출_규모 = m.const("대출_규모", 20, unit="만원/년")
금리 = m.const("금리", 0.05, unit="1/년")
만기 = m.const("만기", 10, unit="년")

m.flow("신규_대출", 대출_규모, target=부채, unit="만원/년")
m.flow("이자", 부채 * 금리, target=부채, unit="만원/년")
m.flow("상환", 부채 / 만기, source=부채, unit="만원/년")

m.run(금리=np.array([0.03, 0.06, 0.09, 0.12])).plot(부채)
```

마지막 줄은 금리 네 가지를 벡터화된 앙상블 하나로 실행하는 사고실험이다. 금리가 만기의 역수인
10%를 넘으면 이자가 만드는 강화 루프가 상환이 만드는 균형 루프보다 강해져, 부채가 끝없이 늘어난다.

## 할 수 있는 일

| 하려는 일 | 시작할 곳 |
|---|---|
| 모형을 만들고 실행하기 | [시작하기](getting-started.md) |
| 변수, 연산자, NumPy 함수, 반복문으로 모형 만들기 | [파이썬 가이드](python.md), [API 레퍼런스](reference.md) |
| 모형 파일 읽고 쓰기 | [SD-Markdown 레퍼런스](language.md) |
| 변수에 이름 있는 차원을 주고, 모듈과 매크로로 모형 조립하기 | [파이썬 가이드](python.md#dimensions), [SD-Markdown 레퍼런스](language.md) |
| 지연이나 공급선 같은 표준 구조를 한 줄로 넣기 | [구조 카탈로그](patterns/index.md) |
| Vensim이나 Stella(XMILE) 모형 가져오기 | [가져오기 안내서](howto/import-vensim.md) |
| 논문으로 발표된 경제 모형으로 사고실험하기 | [모형 라이브러리](library.md) |
| 실습 노트북으로 익히기 | [실습 가이드](guides.md) |
| 그래프와 구조도의 종류별 예제 보기 | [시각화 예제](gallery.md) |
| 브라우저에서 슬라이더를 움직이며 모형의 움직임 보기 | [시작하기](getting-started.md)의 '스튜디오 열기' |
| FRED, 세계은행, 한국은행 자료로 모형 보정하기 | [실습 가이드](guides.md)의 실습 3 |
| 모형을 수업이나 실험에 쓸 의사결정 게임으로 바꾸기 | [실습 가이드](guides.md)의 실습 2 |
| 개발 계획 보기 | [로드맵](roadmap.md) |

## 설계 원칙

- 모형은 파이썬 코드다. NumPy가 배열을, pandas가 표를 만들듯 파이썬 객체로 모형을 만든다. 구조는
  `for` 문과 함수로 만들고, 결과는 파이썬 데이터 분석 도구로 다룬다.
- 어떤 모형이든 텍스트 파일로도 저장된다. 풀 리퀘스트에서 검토하고 변경 내역을 비교할 수 있으며,
  GitHub에서는 문서로 보인다. LLM이 모형을 생성하거나 오류를 수정할 수도 있다.
- 라이브러리의 모든 모형에 출처가 있고, 논문에 발표된 결과나 해석해를 재현하는 테스트가 있다.
- 기본 언어는 영어이고, 한국어도 모든 기능에서 지원한다. `mn.set_lang("ko")`를 실행하면 메시지,
  이름표, 그래프가 한국어로 바뀌고, 라이브러리와 이 문서에도 한국어판이 있다.
- moniac은 PySD, EMA Workbench, SALib 같은 도구를 대체하기보다 이들과 함께 쓰도록 만들었다.

moniac은 MIT 라이선스로 배포하고, 이 문서는 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.ko)을
따른다. 이름은 빌 필립스(Bill Phillips)가 1949년에 만든 수력 컴퓨터
MONIAC에서 따왔다. 물로 국민경제를 시뮬레이션한 기계다.
