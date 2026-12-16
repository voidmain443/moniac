# 실습 가이드

실습 가이드는 `examples/ko`에 있는 주피터 노트북이다(영어판은 `examples/en`). 한 편을 마치는 데
한 시간쯤 걸리고, 끝에는 혼자 풀어 볼 질문이 있다. 노트북은 실행 결과까지 저장되어 있어 GitHub에서도
그래프를 볼 수 있다. 다만 슬라이더와 게임 셀은 주피터에서 실행해야 나타난다. 실습에 나오는
용어의 정의는 [용어집](glossary.md)에 영어와 한국어로 정리해 두었다.

```bash
pip install "moniac[jupyter]" jupyterlab
jupyter lab examples/ko
```

| 실습 | 주제 | 교재 장 |
|---|---|---|
| 1 · 저량, 유량, 피드백 | 욕조 모형, 정상 상태, 사고실험, 타임스텝, 자본 축적 모형, 인과지도 | 3~7 |
| 2 · 패턴, 사고실험, 의사결정 게임 | 기본 패턴 네 가지, 지연, 솔로 모형의 황금률, 슬라이더 사고실험, 굿윈 성장 순환, 킨 모형의 부채 위기, 규칙에 맡기거나 직접 하는 맥주 게임 | 8~11 |
| 3 · 데이터, 보정, 정책 분석 | 한국 인구(1960~2024년), 로지스틱 모형, 보정과 타일 통계량, 몬테카를로 전망, 검증, 은퇴 계획 백캐스팅 | 11~14 |

교재 장 번호는 곽상만·유재국, 『시스템 다이내믹스 모델링과 시뮬레이션: Vensim의 활용』
제2판(북코리아, 2026) 기준이다. 실습 가이드는 이 교재의 주제 순서를 따르지만, 본문은 교재와 별개로
작성했고 Vensim 대신 moniac을 사용한다.

## 교재의 장과 moniac 기능

| 장 | 주제 | moniac 기능 |
|---|---|---|
| 1 | 시스템 다이내믹스 소개 | 이 사이트, [모형 라이브러리](library.md) |
| 2 | 미래 예측, 불확실성, 백캐스팅 | `mn.backcast`, `monte_carlo` |
| 3 | 모형 파일, 인터페이스, 변수 | SD-Markdown 문서, `mn.parse`, `mn.load`, 주피터. `.mdl` 파일은 `mn.read_vensim` |
| 4 | 인과지도 | `mn.cld`, `%%cld` 매직, `m.loops()` |
| 5 | 저량-유량도 | `저량`·`유량`(`stock`·`flow`) 줄, `m.diagram()`, `@sim` 설정 |
| 6 | 미적분, 정상 상태, 단위 | `INTEG`, `m.equilibrium()`, `[...]` 안의 단위, `m.check()` |
| 7 | 시간, 타임스텝, 시간 함수 | `dt`, `method`, `mn.dt_test`, `STEP`, `PULSE`, `RAMP`, `time` |
| 8 | 매크로와 내장 함수 | [내장 함수](language.md). 매크로는 재사용할 수 있는 모듈로 만들 계획이다 |
| 9 | 모델링 패턴: 지수, 천이, 점근, 제한, 파동, 재고, 배스 확산, 욕조, 경쟁과 학습, 네트워크, 통합, 모듈 | 대부분의 패턴은 라이브러리 모형으로 다룬다. 경쟁·학습·네트워크·모듈 패턴은 계획 중이다 |
| 10 | 변수 연결: 곱 결합과 합 결합, 무차원 수, 첨자, 계절 요인 | 표 함수와 무차원 단위. 첨자는 계획 중이다. 계절 요인은 `SIN`이나 자료 시계열로 다룬다 |
| 11 | 난수, 정책 최적화, 보정, 정책실험 | `RANDOM_NORMAL`, `PINK_NOISE`, `mn.optimize`, `mn.calibrate`, `mn.Experiment` |
| 12 | 민감도 시뮬레이션, 백캐스팅, ABM과 SD | `monte_carlo`, `sample`, `backcast`. 행위자 기반 모형과의 결합은 계획 중이다 |
| 13 | 데이터베이스 | `mn.data`(FRED, 세계은행, ECOS, KOSIS), 파일과 SQL은 pandas |
| 14 | 검증 | `fit_stats`, `fit_table`, `dt_test`, `extreme_conditions` |
| 15 | LLM과 RAG를 이용한 모델링 | `moniac.llm.generate`(비슷한 라이브러리 모형을 찾아 예시로 보낸다), `LLMAgent` |

## 실습 4(계획): LLM으로 모형 초안 쓰기

노트북이 나오기 전까지는 아래 코드가 작업 과정의 전부다.

```python
from moniac import llm

draft = llm.generate("소규모 개방경제의 가계 부채, 주택 가격, 소비")
draft            # 모형 텍스트. 수정을 거친 뒤에도 남은 문제가 있으면 함께 보여 준다
m = draft.model
m.loops()
```

`llm.generate`는 SD-Markdown 레퍼런스와 가장 비슷한 라이브러리 모형 두 개를 Claude에게 보낸다. 그 뒤
답으로 받은 모형을 파싱·실행하고 단위를 검사해, 문제가 남아 있으면 그 내용을 다시 보내 수정하게
한다. 먼저 `ant auth login`으로 로그인하거나 `ANTHROPIC_API_KEY`를 설정해야 한다.
