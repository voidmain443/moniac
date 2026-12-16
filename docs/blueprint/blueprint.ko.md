# moniac 개발 청사진

작성일 2026년 12월 15일 · 개정 2026년 12월 16일(목표, 설계 원칙, 로드맵) · 작업 명세는
[`tasks/`](tasks/README.md)에 있다.

## 요약

moniac은 시스템 다이내믹스(SD)를 공부하는 사람의 표준 파이썬 라이브러리를 목표로 하고, 주력 분야는 경제학이다.
모형을 파이썬 코드로 만들어 주피터에서 실행하고, 데이터로 보정하고, 사고실험과 실험경제학 게임으로 바꾸는 과정을
한 패키지에서 처리한다. 모형은 마크다운 문서(SD-Markdown)로 저장하고 다시 읽을 수 있다. Vensim과 Stella는
예전 도구로 보고, 그 모형은 가져오기로만 받는다.

첫 개발판은 이미 동작한다. 모형은 NumPy·pandas 방식의 파이썬 API로 만들고 SD-Markdown 파일로 저장한다.
실행 엔진에 더해 단위 검사, 루프 분석, 균형점 분석, 보정, 최적화,
백캐스팅 기능을 구현했다. 의사결정 게임, 국내외 4개 기관의 데이터 연결, Vensim 가져오기, Claude 기반 모형 생성도 갖췄다.
라이브러리에는 논문 결과를 재현하는 경제·금융 모형 11개와 사고실험 21개가 있다. 테스트는 모두 통과하고,
한국어와 영어 실습 노트북 3쌍도 처음부터 끝까지 오류 없이 실행된다.

0.1.0은 2026년 12월 15일 PyPI에 배포했다. 1.0까지는 기반(모형 IR, 적합성 시험, 결과 층), 차원과 모듈, 분석과
생태계, 안정화의 4단계로 나눠 오케스트레이션 작업 단위로 진행한다. 설계와 결정 사항은
[1.0 설계](design-1.0.ko.md)에 정리했다.

## 1. 배경

### 1.1 기존 도구의 한계

Vensim과 Stella는 오랫동안 SD 교육과 연구에서 표준처럼 쓰인 도구지만 그래픽 편집기 중심의 상용 데스크톱
프로그램이다. 모형 파일에 그림 배치 정보가 섞여 있어 git으로 변경 내용을 비교하거나 코드 리뷰를 하기 어렵다. 또한 pandas나 statsmodels 같은 파이썬 분석 도구와도
바로 이어지지 않는다. Stella는 4.3판(2026년 6월)에 대화형 AI 에이전트를 넣었고 Vensim도 11판과 함께 에이전트 기능을
예고했지만, 이런 작업 방식은 그대로다. 교재 《시스템 다이내믹스 모델링과 시뮬레이션: Vensim의 활용》 제2판도
Vensim을 기준으로 설명한다. 따라서 데이터베이스와 LLM을 다루는 13장과 15장은 여러 도구를 오가며 실습해야 한다.

파이썬 쪽에도 여러 도구가 있다. 2026년 12월 기준으로 확인한 현황은 다음과 같다.

| 도구 | 역할 | moniac과의 관계 |
|---|---|---|
| PySD 3.15 | Vensim·XMILE 모형을 파이썬으로 변환해 실행 | 가져오기·내보내기 대상 |
| Reno 0.16 | SD 모형을 PyMC 모형으로 옮겨 베이즈 추론 | 베이즈 보정의 참고 대상 |
| OpenCLD 0.3 | 요소별 파이썬 클래스와 Pint 단위 검사(라이선스 CC BY-NC-ND 4.0) | 비교 대상 |
| BPTK-Py 3.6 | 파이썬 코드로 SD·행위자 기반 모형 작성 | 비교 대상 |
| EMA Workbench 3.1 | 탐색적 모델링, 시나리오 발견 | 어댑터로 연결 |
| SALib 1.6 | 민감도 분석(Sobol, Morris 등) | 어댑터로 연결 |
| Minsky 3.33 | 킨의 화폐 경제 모형 도구(Godley 표) | SFC 모형의 참고 대상 |
| pysimlin 0.8.5, SDEverywhere | 웹·컴파일 기반 SD 실행 | 참고 대상 |
| sd-ai | LLM으로 SD 모형을 만드는 자바스크립트 도구(MIT) | LLM 평가 방식의 참고 대상 |
| XMILE 1.0 (OASIS) | SD 모형 교환 표준 | 가져오기·내보내기 형식 |

이 도구들은 대부분 모형 실행이나 분석 가운데 한쪽을 맡는다. 경제학 모형을 논문 결과와 함께 묶은 라이브러리,
텍스트 모형 언어, 사고실험과 실험경제학 게임, 한국어 지원을 한데 모은 도구는 찾지 못했다. moniac은 이 부분을
직접 만들고, 실행과 분석은 기존 도구와 연결한다.

### 1.2 연구용 패키지가 멈추는 이유

연구용 패키지는 흔히 논문 하나나 수업 하나를 위해 만들어지고, 만든 사람이 자리를 옮기면 유지가 멈춘다.
유지자 한 명에 대한 의존, 수작업에 기댄 테스트와 배포, 사용자가 기여자로 넘어갈 경로의 부재가 대표적인 원인이다.
그래서 moniac은 처음부터 이 원인을 피하도록 설계한다(16절).

## 2. 비전과 사용자

moniac은 SD를 공부하는 사람의 표준 도구가 되려 한다. 학생은 설치 없이 브라우저에서 첫 모형을 돌리고, 연구자는
같은 도구로 논문 모형을 재현하고 데이터로 검증한다. 주력 분야인 경제학에서는 경제학자가 피드백 구조로 생각하고,
그 생각을 데이터로 검증하고, 사고실험으로 다른 사람과 나누도록 돕는다. 이 때문에 문서와 실습은 질문 하나로
시작한다. 독자는 '저축률을 30%로 올리면 장기 소비는 어떻게 되나' 같은
질문으로 모형을 열고, 답을 확인하면서 모형 문법을 익힌다.

| 사용자 | 주요 작업 | 필요한 기능 |
|---|---|---|
| SD를 배우는 학생 | 개념 학습, 과제, 첫 모형 | 브라우저 실습, 공개 강의, 구조 카탈로그, 용어집 |
| 경제학 연구자·대학원생 | 논문 모형 재현, 보정, 정책 실험 | 라이브러리, `calibrate`, `optimize`, `backcast` |
| 국책·민간 연구기관 연구원 | 한국 자료로 전망과 시나리오 분석 | ECOS·KOSIS 연결, 몬테카를로, 백캐스팅 |
| 교수자 | 수업, 과제, 실험실 실험 | 공개 강의, 자동 확인 연습문제, 의사결정 게임, 위젯 |
| 투자자와 일반 독자 | 경기 순환과 투자 판단의 사고실험 | 투자 트랙 모형, 한국어 설명 |
| SD 실무자 | 기존 Vensim·Stella 모형 옮겨 오기 | `.mdl`·XMILE 가져오기, 단위 검사 |

## 3. 설계 원칙

1. 사고실험이 기본 단위다. 라이브러리 모형마다 질문, 기준 시나리오, 비교 시나리오를 담은 사고실험을 하나 이상
   두고, 문서와 실습도 질문에서 출발한다.
2. 모형은 파이썬 코드다. 변수는 객체이고, 식은 연산자와 NumPy 함수로 쓴 파이썬 식이며, 구조는 반복문과
   함수로 만든다. API는 NumPy, pandas, polars의 관례를 따른다([파이썬 API 설계](python-api.ko.md)).
3. 모형은 텍스트로도 저장된다. git으로 비교하고, 풀 리퀘스트로 검토하고, LLM이 읽고 쓸 수 있어야 한다.
4. 라이브러리 모형은 출처를 밝히고, 논문이나 해석해의 결과를 재현하는 테스트를 함께 둔다.
5. 한국어와 영어는 동등하다. 메시지, 이름표, 그래프, 문서, 실습 노트북을 두 언어로 함께 관리한다.
6. 주피터가 기본 작업 환경이다. 결과는 pandas가 기본이고 polars·xarray로도 받는다. 브라우저 안 주피터
   (JupyterLite)에서도 실습이 돌아가야 한다.
7. 모형 텍스트는 남이 쓴 자료일 수 있다. 그래서 실행할 때 파이썬 내장 함수, 속성 접근, import에 닿지 못하게
   한다(AST 허용 목록). 파이썬으로 만든 식도 같은 텍스트로 바뀌어 같은 검사를 지난다.
8. 핵심 의존성은 NumPy, pandas, SciPy, matplotlib, PyYAML로 제한하고 나머지는 선택 설치(extras)로 둔다.
9. 테스트, 문서 빌드, 노트북 실행, 배포를 자동화해 유지자 한 사람의 수작업에 기대지 않는다.
10. 계산 방식의 기준은 moniac 명세다. 명세의 규칙마다 적합성 시험을 둔다. Vensim·Stella 모형은 가져오기로
    받되, 그 도구의 기능을 따라 맞추지는 않는다.
11. 배우는 사람을 먼저 생각한다. 오류 메시지는 고칠 곳을 알려 주고, 개념마다 실행되는 예제가 있으며, 용어는
    용어집과 같다.

## 4. 현재 구현

### 4.1 모듈 구성

| 모듈 | 내용 | 상태 |
|---|---|---|
| `dsl` | SD-Markdown 파서와 작성기, 인과지도 텍스트 파서 | 구현 |
| `core` | 요소, 파이썬 식 객체(`Variable`, `Expr`, `vectorize`), 컴파일러(AST → NumPy 코드), 적분기, 결과, 단위 | 구현 |
| `analysis` | 루프와 극성, 균형점과 고유값, 민감도, 보정, 최적화, 백캐스팅, 검증 | 구현 |
| `experiment` | 사고실험, 단계별 시뮬레이터, 의사결정 게임과 위젯 | 구현 |
| `library` | 경제·금융 모형 11개와 사고실험 21개 | 구현 |
| `data` | FRED, 세계은행, 한국은행 ECOS, KOSIS | 구현 |
| `io` | Vensim `.mdl` 가져오기 | 부분 구현(첨자·매크로 제외) |
| `viz` | 그래프, 시스템 다이내믹스 표기법의 SVG 저량-유량도와 인과지도(Mermaid 출력도 유지), 슬라이더 탐색기(`m.explore()`), 로컬 스튜디오(`m.studio()`, `moniac studio`) | 구현 |
| `llm` | Claude 기반 모형 생성·수정, LLM 에이전트 | 구현 |
| `jupyter` | `%%sd`, `%%cld` 셀 매직 | 구현 |

### 4.2 검증된 결과

라이브러리 모형은 모두 경고 없이 실행되고 단위 검사를 통과한다. 주요 재현 결과는 테스트로 고정했다.

| 모형 | 테스트로 확인한 결과 |
|---|---|
| 인구 | 100년 뒤 인구가 해석해 1000·e와 상대오차 1e-8 이내로 일치 |
| 배스 확산 | 누적 채택자와 해석해의 차이가 1명 미만, 판매 정점 시점도 일치 |
| 솔로 | 수치 균형점이 해석적 균제상태와 일치, 최적화로 찾은 저축률 0.30이 황금률과 같음 |
| 굿윈 | 보존량(제1적분)의 변동이 1e-9 미만, 순환 주기가 선형화 주기와 0.1% 이내로 일치 |
| 킨-민스키 | 초기 고용률 75%는 노동소득분배율 0.836, 고용률 0.969, 부채비율 0.070의 균형으로, 70%는 부채 폭증으로 귀결 |
| 고들리-라부아 SIM | 첫 기 소득 38.46, 장기 소득 100(G/θ), 가계 보유 화폐와 통화 공급이 매기 일치 |
| 재고 관리 | 공급선을 완전히 고려하면 재고가 목표 12를 넘지 않고 총비용도 감소 |
| 원자재 순환 | 건설 중인 설비를 무시하면 가격 하락 폭과 설비 과잉이 커짐 |
| 은퇴 자산 | 같은 하락과 반등이 61세에 오면 89세에 자산 소진 |
| 시장 재귀성 | 추세 추종 강도 1.6에서 가격이 내재 가치의 2배를 넘는 거품과 붕괴가 반복 |

킨 모형은 적분 방법에 따라 결론이 뒤집혔다. 고정 간격 RK4(dt=0.05)로 풀면 논문과 정반대 결과가 나온다.
고용률 75%에서 출발한 경제는 붕괴하고, 70%에서 출발한 경제는 좋은 균형에 도달한다. 발산하는 경로가 필립스 곡선의 분모가 0에
가까워지는 고용률 1 근처를 지나면서 수치 오차가 커진 것으로 판단된다. 이 때문에 SciPy의 적응형 적분기(rk45,
lsoda 등)를 추가했고, 킨 모형은 rk45를 기본값으로 쓴다. 난수, `DELAY_FIXED`, `SAMPLE_IF_TRUE`, `TIME_STEP`을 쓰는
모형은 적응형 적분기로 풀 수 없으므로 실행 전에 오류로 알린다.

## 5. 파이썬 API와 SD-Markdown

모형은 파이썬에서 만든다. `m.stock`, `m.flow`, `m.aux`, `m.const`가 변수를 돌려주고, 변수에 쓴 연산자와
NumPy 함수가 식을 만든다. SD 함수는 NumPy에 같은 함수가 있으면 `mn.where`, `mn.minimum`처럼
NumPy 이름으로 부르고, 없으면 `mn.smooth`, `mn.delay`처럼 SD의 관례 이름을 소문자로 적는다. 결과는 pandas
DataFrame, 앙상블은 NumPy 배열로 나오고 polars로도 바꿀 수 있다. 설계와 그 이유는
[파이썬 API 설계](python-api.ko.md)에, 사용법은 [`docs/ko/python.md`](../ko/python.md)에 있다.

| 파이썬 | 뜻 |
|---|---|
| `x = m.stock("x", 100, unit="명")` | 저량과 초기값 |
| `m.flow("f", 식, source=x, target=y)` | 저량 사이의 유량, 한쪽을 비우면 모형 밖 |
| `m.const`, `m.aux`, `m.lookup`, `m.data` | 매개변수, 보조변수, 표 함수, 외생 시계열 |
| `mn.Model("이름", stop=..., dt=..., time_unit=...)` | 시뮬레이션 설정 |
| `@mn.vectorize` | 식에서 부를 수 있는 파이썬 함수 |

SD-Markdown은 같은 모형을 담는 파일 형식이다. 모형 문서는 YAML 머리말, 사람이 읽는 본문, `sd` 코드
블록으로 이루어진다. `m.save()`가 어떤 모형이든 이 형식으로 저장하고 `mn.load()`가 다시 읽으며, 자세한
명세는 [`docs/ko/language.md`](../ko/language.md)에 있다.

| 줄 | 뜻 |
|---|---|
| `저량 이름 = 초기값 [단위]` / `stock NAME = ...` | 저량 |
| `유량 이름: 출발 -> 도착 = 식 [단위]` | 저량 사이의 유량, 한쪽을 비우면 모형 밖 |
| `상수`, `보조`, `표`, `자료` | 매개변수, 보조변수, 표 함수, 외생 시계열 |
| `이름 = INTEG(순유량, 초기값)` | 적분 함수로 적는 저량(Vensim 표기와 같다) |
| `@sim start= stop= dt= method= time_unit=` | 시뮬레이션 설정 |

머리말의 `experiments` 항목에는 사고실험을 적는다. 사고실험 하나는 질문, 기준 시나리오, 비교 시나리오, 관찰 변수로
이루어진다. `game` 항목에는 결정 변수, 관찰 변수, 점수를 적어 의사결정 게임을 만든다. 같은 문서가 GitHub에서는
읽기 좋은 설명서가 되고, moniac에서는 실행되는 모형이 된다.

기능을 넓힐 때 파이썬 API는 NumPy·pandas·xarray의 이름과 관례를 따른다. 반면 파일 형식은 SD 교재와 기존
모형에서 쓰는 대문자 함수 이름(SMOOTH, DELAY3)과 인수 순서를 따르고, 한 줄에 정의 하나라는 규칙을 지킨다.
2단계의 첨자는 파이썬에서 이름 있는 차원(`mn.Dim`)으로, 모듈은 입출력이 있는 `mn.Module`로 설계하고, 파일
형식에서도 같은 구조를 표현할 수 있게 한다. 문법 예시는 [1.0 설계](design-1.0.ko.md) 5절에 있다.

## 6. 교재 목차와 기능 대응

교재의 장 순서를 실습 경로로 삼는다. 다만 실습 가이드는 주제와 순서만 따르고, 본문과 그림은 독자적으로 쓴다.

| 장 | 주제 | moniac 기능 | 상태 |
|---|---|---|---|
| 1 | 시스템 다이내믹스 소개 | 문서 사이트, 모형 라이브러리 | 구현 |
| 2 | 미래 예측과 백캐스팅 | `backcast`, `monte_carlo` | 구현 |
| 3 | 모델링 이해(파일, 인터페이스, 변수) | 파이썬 API, SD-Markdown, `parse`, `load`, `read_vensim` | 구현 |
| 4 | 인과지도 | `mn.cld`, `%%cld`, `loops()` | 구현 |
| 5 | 저량-유량도 | `stock`, `flow`, `diagram()` | 구현 |
| 6 | 미적분, 정상 상태, 단위 | `INTEG`, `equilibrium()`, 단위 검사 | 구현 |
| 7 | 타임스텝과 시간 함수 | `dt`, `method`, `dt_test`, `STEP`, `PULSE`, `RAMP` | 구현 |
| 8 | 매크로 함수와 내장 함수 | 내장 함수 52개 | 내장 함수 구현, 매크로는 1단계 |
| 9.2~9.10 | 매개변수·지수·천이·점근·제한·파동·재고·배스·욕조 모델 | 라이브러리 모형과 실습 2 | 대부분 구현 |
| 9.11~9.12 | 경쟁·학습 모델, 네트워크 모델 | 라이브러리 확장 | 2단계 |
| 9.13~9.14 | 모델의 통합, 변수 뭉치(모듈) | 모듈 시스템 | 1단계 |
| 10.1~10.3 | 변수 연결, 곱·합 결합, 무차원 수 | 표 함수, 무차원 단위 | 구현 |
| 10.4 | 첨자변수 | 첨자(배열) | 1단계 |
| 10.5 | 계절 요인 | `SIN`, 자료 변수 | 구현, 예제는 실습 6 |
| 11 | 난수, 정책 최적화, 캘리브레이션, 정책실험 | `RANDOM_*`, `optimize`, `calibrate`, `Experiment` | 구현 |
| 12.1~12.2 | 민감도 시뮬레이션, 백캐스팅 | `monte_carlo`, `sample`, `backcast` | 구현, Sobol은 2단계 |
| 12.3 | ABM과 SD의 관계 | 행위자 결합 | 3단계 |
| 13 | 데이터베이스 활용 | `mn.data`, pandas | 구현, 기관 확대는 2단계 |
| 14 | 모델의 검증 | `fit_stats`, 타일 분해, `dt_test`, `extreme_conditions` | 구현, 행태 검증 확대는 2단계 |
| 15 | LLM을 이용한 모델링(RAG) | `llm.generate`, `LLMAgent` | 구현, 기능 확대는 3단계 |

## 7. 경제학 모형 카탈로그

### 7.1 현재 라이브러리

| 모형 | 출처 | 사고실험 |
|---|---|---|
| 인구 성장 | Sterman (2000) | 출생률=사망률, 수명 연장 |
| 욕조 | Sweeney & Sterman (2000) | 수도꼭지 열기 |
| 배스 확산 | Bass (1969) | 광고 강화, 약한 입소문 |
| 솔로 성장 | Solow (1956), Phelps (1961) | 황금률, 과잉 저축 |
| 굿윈 성장 순환 | Goodwin (1967) | 생산성 증가율 상승, 중심에서 출발 |
| 킨의 민스키 모형 | Keen (1995), Grasselli & Costa Lima (2012) | 부채 위기, 금리 인상 |
| 고들리-라부아 SIM | Godley & Lavoie (2007) | 재정 확장, 증세 |
| 재고 관리(맥주 게임) | Sterman (1989) | 공급선 완전 고려, 느린 조정 |
| 원자재 자본 순환 | Meadows (1970), Chancellor (2015) | 공급선 무시, 긴 건설 기간 |
| 은퇴 자산과 수익률 순서 | Bengen (1994) | 은퇴 직후 하락, 생활비 절감 |
| 시장의 재귀성 | Soros (1987) | 추세 추종 강화, 재귀적 거품 |

### 7.2 추가할 모형

2단계에서 아래 모형을 우선 추가한다. 모형마다 원 논문의 그림이나 해석해를 재현하는 테스트를 둔다.

| 분야 | 모형 | 출처 |
|---|---|---|
| 경기 순환 | 승수-가속도 모형 | Samuelson (1939) |
| 경기 순환 | 비선형 경기 순환 | Kaldor (1940) |
| 안정화 정책 | 비례·적분·미분 안정화 정책 | Phillips (1954) |
| 성장 | 해로드-도마 모형 | Harrod (1939), Domar (1946) |
| 장기 파동 | 자본재 부문의 장기 파동 | Sterman (1985) |
| 화폐·금융 | 화폐적 민스키 모형 | Keen (2013) |
| SFC | PC 모형, BMW 모형 | Godley & Lavoie (2007) |
| 기업 동학 | 수확 체증과 과속 성장 | Sterman 외 (2007) |
| 자산 시장 | 이질적 기대와 혼돈 | Brock & Hommes (1998) |
| 자산 시장 | 강세·약세 투자자 모형 | Day & Huang (1990) |
| 기후·경제 | DICE 축약판 | Nordhaus (2017) |
| 성장의 한계 | World3 축약판 | Meadows 외 (1972), Herrington (2021) |
| 한국 | 저출산과 인구 구조, 국민연금 재정 | 통계청 장래인구추계, 국민연금 재정추계 |
| 한국 | 가계 부채와 주택 가격 | 한국은행 ECOS, 한국부동산원 공개 자료 |

필립스(1954)의 안정화 정책 모형을 대표 예제로 삼는다. 패키지 이름의 유래인 MONIAC을 만든 필립스의 연구이고,
비례·적분·미분 정책을 피드백 루프로 설명하기 때문이다.

## 8. 실험경제학

현재는 한 사람이 참여하는 의사결정 게임을 지원한다. 모형 머리말의 `game` 항목이 결정 변수, 관찰 변수, 결정 주기,
점수를 정한다. `DecisionGame`은 같은 게임을 사람, 규칙 함수, LLM 에이전트에게 똑같이 맡길 수 있고, 사람은 주피터
위젯으로 참여한다. 맥주 게임의 한 단계를 옮긴 재고 관리 모형에서 공급선을 고려하는 규칙의 총비용은 216.5로,
공급선을 무시하는 규칙(434.3)의 절반 수준이었다.

3단계에서는 실험실 실험을 할 수 있는 수준으로 넓힌다.

| 기능 | 내용 | 참고 |
|---|---|---|
| 다인 게임 | 4단계 공급망 맥주 게임, 시장 실험 | Sterman (1989), Croson & Donohue (2006) |
| 세션 관리 | 처치 배정, 결정 기록(CSV·Parquet), 보상 규칙 | Smith (1962) |
| oTree 연동 | 게임을 oTree 앱으로 내보내 온라인 실험 | Chen 외 (2016) |
| 행태 추정 | 결정 기록에서 고정-조정 주문 규칙의 계수 추정 | Sterman (1989) |
| LLM 피험자 | 사람과 LLM 에이전트의 결정 비교 | Quan & Liu (2024), Long 외 (2026), Jiang 외 (2026) |

LLM 에이전트를 피험자 대신 쓸 때는 주의가 필요하다. Zhang 외(2026)는 운영관리 실험 9개를 재현한 결과, LLM이 처치
효과는 재현하지만 응답의 분포는 재현하지 못한다고 보고했다. Long 외(2026)의 맥주 게임 실험에서도 LLM 에이전트는
사람 팀보다 비용을 최대 80% 줄였지만 실행할 때마다 결과가 크게 달라졌다. 따라서 moniac에서 LLM 에이전트는 사람
실험 전의 예비 실험과 사람 결정과의 비교에 쓴다.

SD 분야의 실험 연구 흐름은 Arango Aramburo 외(2012)가 정리했다. 사람을 대상으로 하는 실험은 소속 기관의 연구윤리
심의를 거쳐야 하므로, 세션 기능은 개인 식별 정보를 저장하지 않는 것을 기본값으로 한다.

## 9. 데이터와 분석

| 영역 | 현재 | 계획 |
|---|---|---|
| 해외 자료 | FRED, 세계은행 | OECD·IMF·BIS(SDMX), Eurostat |
| 국내 자료 | 한국은행 ECOS, KOSIS | OpenDART(재무제표), 한국부동산원, 국민연금 공개 자료 |
| 자료 관리 | 호출 시 내려받기, 재시도, 오류 안내 | 로컬 캐시, 실습용 스냅숏 관리 |
| 보정 | 최소제곱, 차분 진화, 넬더-미드, 타일 분해 | 베이즈 보정, 칼만 필터 상태 추정 |
| 민감도 | 라틴 하이퍼큐브, 순위 상관 | SALib 어댑터(Sobol, Morris), EMA Workbench 어댑터 |
| 구조 분석 | 수치 극성 판별, 루프 목록 | 루프 지배 분석(Loops That Matter) |
| 검증 | 적합도, dt 검사, 극단 조건 | 행태 재현 검정, 표본 외 검정 |

루프 지배 분석은 Schoenberg 외(2020)가 제안하고 2023년에 개선한 Loops That Matter 방법을 구현한다. 시뮬레이션의
각 시점에 어느 루프가 행태를 지배하는지 계산하므로, 지배 루프가 바뀌는 현상을 설명할 수 있다. 예를 들어 실습 3의
로지스틱 인구 모형에서는 같은 루프가 인구가 적을 때는 강화 루프로, 수용 한계의 절반을 넘으면 균형 루프로 작동한다.

데이터 연결 함수는 공개 API만 사용하고, API 키는 환경 변수 `ECOS_API_KEY`, `KOSIS_API_KEY`로 받는다. 실습 자료는
출처와 라이선스를 밝힌 스냅숏으로 저장해 인터넷 없이도 같은 결과를 얻게 한다.

## 10. 투자 사고 트랙

투자 판단을 경제학의 피드백 구조로 설명하는 모형 묶음이다. 현재 모형은 시장 재귀성, 원자재 순환, 은퇴 자산이다.

시장 재귀성 모형에서는 추세 추종 강도가 임계값 1.25를 넘으면 균형점이 불안정해진다. 임계값은 1에 가치 회귀
강도와 추세 인식 기간의 곱을 더한 값이고, 이 값을 넘으면 호재 한 번에도 거품과 붕괴가 반복된다. 원자재 모형에서는
건설 중인 설비를 무시하는 투자자가 가격 순환과 설비 과잉을 키운다.

은퇴 자산 모형에서는 수익률의 순서에 따라 결과가 달라진다. 연 수익률이 40%포인트 떨어진 뒤 5년 동안
반등하는 충격이 45세에 오면 95세에 1억 5,700만 원이 남는다. 반면 같은 충격이 61세에 오면 89세에 자산이 바닥난다.

추가할 주제는 다음과 같다.

| 주제 | 내용 | 참고 |
|---|---|---|
| 신용 순환 | 민스키의 금융 불안정 가설, 부채와 자산 가격 | Keen (2013) |
| 부동산 순환 | 주택 공급 지연과 가격 기대 | 한국부동산원 공개 자료 |
| 투자 비중 | 켈리 기준과 파산 위험 | Kelly (1956) |
| 가치와 모멘텀 | 두 전략의 피드백 구조 비교 | Asness 외 (2013) |

투자 트랙의 문서와 모형에는 교육용 사고실험이며 투자 권유가 아니라는 고지를 함께 둔다.

## 11. LLM 기능

교재 15장의 RAG 기반 모델링을 패키지 기능으로 구현했다. `llm.generate`는 설명문과 가장 비슷한 라이브러리 모형
두 개를 TF-IDF로 찾아 문법 설명과 함께 Claude에 보낸다. 이어서 답으로 받은 모형을 파싱하고 실행하고 단위를
검사하며, 문제가 남으면 그 내용을 돌려보내 고치게 한다. 이 과정은 기본 3회까지 반복한다. `LLMAgent`는 의사결정
게임에서 JSON 스키마로 정한 구조화된 출력으로 결정을 내린다.

기본 모형은 `claude-opus-5-5`다. 생성은 effort `high`, 게임 에이전트는 `medium`으로 설정했다. 모형이 요청을 거절할
때를 대비해 서버 측 대체 모형(`fallbacks="default"`)을 기본으로 켜 두었다. 다만 이 기능이 없는 Bedrock, Vertex,
Foundry 환경에서는 `fallbacks=None`으로 꺼야 한다. 인증은 `ant auth login` 또는 `ANTHROPIC_API_KEY` 환경 변수로 한다.

3단계에서는 다음 기능을 추가한다.

| 기능 | 내용 | 참고 |
|---|---|---|
| 텍스트에서 인과지도 | 인터뷰나 보고서 문장에서 변수와 인과 관계를 뽑아 `cld` 블록으로 작성 | Hosseinichimeh 외 (2024), Liu & Keith (2025) |
| 모형 설명과 비평 | 루프 지배 분석 결과를 근거로 행태를 설명하고 구조의 약점을 지적 | Schoenberg 외 (2020) |
| 평가 묶음 | 설명문과 정답 모형의 쌍으로 생성 품질을 구조와 행태 양쪽에서 측정 | Schoenberg 외 (2025), Akhavan & Jalali (2024) |
| 생성형 행위자 모형 | LLM 행위자와 SD 모형의 결합 | Ghaffarzadegan 외 (2024) |

Schoenberg 외(2025)는 LLM 11개의 SD 모형 작성 능력을 비교했다. 평가 묶음은 이 연구와 sd-ai의 평가 형식을 참고해,
같은 기준으로 모형과 프롬프트의 변경 효과를 측정하도록 만든다.

## 12. 한국어와 영어

| 대상 | 관리 방식 |
|---|---|
| 오류·안내 메시지, 그래프 문구 | `i18n.py`의 한·영 쌍, `mn.set_lang()` |
| 변수 이름표와 모형 설명 | 모형 머리말의 `labels`, `title`, `description` |
| 단위 표시 | 한국어 모드에서는 흔한 영어 단위를 한국어로(year → 년), 영어 모드에서는 한국어 단위를 영어로(만원 → 10k KRW) 표시 |
| 문서 | `docs/ko`, `docs/en` 두 폴더, 같은 파일 이름 |
| 실습 노트북 | `examples/ko`, `examples/en`, 같은 파일 이름(테스트로 확인). `scripts/make_notebooks.py` 한 파일에서 두 언어를 만든다 |
| 시각화 예제 | `scripts/make_gallery.py`가 두 언어의 페이지와 그림을 함께 만든다 |
| 용어 | 저량, 유량, 보조변수, 강화 루프, 균형 루프, 인과지도, 노동소득분배율 등 표준 용어 |

한국어 문장은 한다체로 쓰고, 국내 SD 교재와 한국은행 통계 용어를 따른다. 그래프는 설치된 한글 글꼴을 자동으로
찾아 대체 글꼴로 등록하므로 한글 이름표가 깨지지 않는다.

## 13. 문서와 실습 가이드

문서 원본은 플러그인 없이 작성한 마크다운이다. 언어별로 사이트를 따로 빌드하고(`mkdocs.yml`, `mkdocs.ko.yml`)
언어 전환 링크로 잇는다. 빌드 도구는 Zensical이다. Material for MkDocs가 유지보수 모드에 들어갔고, 같은 팀이
`mkdocs.yml`을 그대로 읽는 후속 도구로 Zensical을 개발하고 있기 때문이다. 플러그인에 기대지 않았으므로 문제가
생기면 Material for MkDocs 9.x로 되돌릴 수 있다.

그래프는 결과의 종류마다 함수를 따로 둔다. 시간 경로는 `plot`으로 그리고, 단위가 다른 변수는 축 하나에 겹치지 않고
작은 그래프 여러 개로 나눈다. 위상 그림은 `plot_phase`, 시나리오 비교는 `plot_compare`, 몬테카를로 결과의 분포는
`plot_ensemble`(팬 차트), 자료와 모형의 비교는 `plot_fit`이 맡는다. 주피터에서는 `m.explore()`가 상수마다
슬라이더를 만든다. 슬라이더를 움직이면 모형을 다시 실행하고, 기본값 실행 위에 새 결과를 겹쳐 그린다. 시각화 예제
페이지(`gallery.md`)는 `scripts/make_gallery.py`가 예제 코드를 실제로 실행해 그림과 함께 만들며, 페이지가 코드와
어긋나면 테스트가 실패한다.

구조도는 SD 교과서의 표준 표기법을 따른다(Vensim, Stella와 같다). `m.diagram()`은 저량을 상자로, 유량을 밸브가 달린 파이프로 그리고
정보 연결에는 극성과 지연 표시를, 피드백 루프에는 R·B 표시를 붙인 SVG를 돌려준다. 배치는 자동으로 정하는데, 변수
상자가 겹치지 않게 하고 화살표가 다른 변수를 가로지르는 횟수를 줄이는 자리를 고른다. `run=`을 주면 변수마다 실행
결과의 작은 그래프가 들어간다.

`m.studio()`와 `moniac studio`는 같은 구조도를 127.0.0.1에서 띄운 웹 페이지로 연다.
이 화면은 Vensim의 SyntheSim처럼 동작한다. 상수의 슬라이더를 움직이면 곧바로 다시 실행하고, 시간 재생에 맞춰 저량이
차오르고 유량이 흐른다. 변수를 고르면 그래프와 방정식, 원인 변수가 나온다. 페이지는 빌드 단계와 외부 파일 없이
HTML, CSS, JavaScript만으로 만들었고, 서버는 자기 페이지에 넣은 토큰이 있는 요청에만 답한다.

실습 가이드는 세 편을 완성했다. 노트북에는 실행 결과까지 저장해 GitHub에서도 그래프가 보인다. 다만 슬라이더와
게임 셀은 실행 중인 커널이 있어야 작동하므로 결과를 저장하지 않는다.

| 실습 | 내용 | 교재 장 |
|---|---|---|
| 1 · 저량, 유량, 피드백 | 욕조, 정상 상태, 타임스텝, 자본 축적 모형, 인과지도 | 3~7 |
| 2 · 패턴, 사고실험, 의사결정 게임 | 기본 패턴, 지연, 솔로·굿윈·킨, 맥주 게임 | 8~11 |
| 3 · 데이터, 보정, 정책 분석 | 한국 인구 보정, 몬테카를로 전망, 검증, 은퇴 계획 백캐스팅 | 11~14 |

이어서 만들 실습은 아래와 같다. 노트북은 CI에서 매번 처음부터 끝까지 실행해 코드와 설명이 어긋나지 않게 한다.

| 실습 | 내용 | 교재 장 |
|---|---|---|
| 4 | LLM으로 모형 초안 만들기 | 15 |
| 5 | 모듈과 모형 통합 | 9.13~9.14 |
| 6 | 첨자와 계절 요인 | 10 |
| 7 | 민감도 분석과 백캐스팅 심화 | 12 |
| 8 | 데이터베이스와 모형 검증 | 13~14 |

커널이나 서버 없이도 결과를 탐색할 수 있게 하는 일은 T27로 나눴다. 그래프 위에 마우스를 올리면 값이 보이는 대화형
그래프, 미리 계산한 실행을 담아 파일 하나로 여는 스튜디오, 문서에 넣을 저량-유량도 애니메이션이 대상이다. 어느
루프가 행태를 지배하는지 보여 주는 그래프는 루프 지배 분석(T25)과 함께 만들고, 스튜디오에도 표시한다.

## 14. 로드맵

일정은 계획이며 기여자 수에 따라 조정한다. 단계를 이렇게 나눈 근거는 [1.0 설계](design-1.0.ko.md) 9절에 있다.

| 단계 | 버전·시기 | 내용 | 완료 조건 |
|---|---|---|---|
| 0 | 0.1.0, 2026년 12월 15일 배포 | 공개 저장소, CI, PyPI 신뢰 게시, 문서 사이트 | 완료 |
| 1 기반 | 0.2, 2027년 1분기 | 패키지 경계와 타입 검사, 내장 함수 적합성 시험, 모형 IR과 `explain`, 결과 층(polars·xarray 연결, `rng`), 상태 함수의 메서드 형태, 명세 초안, 용어집, 문서 사이트 완성 | 함수별 시험과 적합성 보고서, `core`·`dsl`·`analysis` 타입 검사 오류 0, 파이썬 → IR → SD-Markdown → IR 왕복 후 같은 모형 |
| 2 차원과 모듈 | 0.3, 2027년 2분기 | 이름 있는 차원(첨자), 모듈과 매크로, 구조 카탈로그 1차, 내장 함수 보강, XMILE 가져오기·내보내기, 브라우저 실습 | 교재 8~10장 기능, 맥주 게임 4단계를 모듈 4개로 구성, 브라우저에서 실습 1 실행 |
| 3 분석과 생태계 | 0.4, 2027년 3분기 | 루프 지배 분석, 검증 보고서와 행태 유형, 확장점, JAX 실행기(실험), 공개 강의, 교육 모형, 경제 모형 10여 개, 데이터 연결 확대 | 외부 패키지가 진입점으로 모형 등록, 강의 4단원, 7.2절 모형의 재현 테스트 통과 |
| 4 안정화 | 1.0, 2027년 4분기 | API 안정화, 명세 1.0, conda-forge, pyOpenSci 검토, JOSS 논문 | 하위 호환 정책과 명세 1.0 공표 |

다인 게임과 oTree 연동, 행태 추정, LLM 기능 확대, 실습 4~8은 2단계가 끝난 뒤 별도 흐름으로 진행한다.

## 15. 오케스트레이션 작업 계획

각 작업은 Orca 작업자 하나가 독립된 worktree와 브랜치에서 수행한다. 작업 명세는 [`tasks/`](tasks/README.md)에
영어로 적었고, 명세마다 목표, 범위, 손댈 파일, 완료 조건, 검증 명령이 들어 있다. 작업자는 테스트와 ruff를
통과시켜야 하고, 사용자에게 보이는 문구와 문서는 한국어와 영어를 함께 고친다.

| 작업 | 내용 | 선행 작업 | 단계 |
|---|---|---|---|
| T03 | 0.1.0 배포(프로젝트 주소, PyPI 페이지, 신뢰 게시) | 저장소 결정 | 0(완료) |
| T01 | 문서 사이트 완성(노트북 페이지, API 참조, 목적별 구성, 같은 쪽 언어 전환) | 없음 | 1 |
| T02 | CI 강화(커버리지 기준, 최소 버전 검사, 링크 검사, 템플릿, 오프라인 시험) | 없음 | 1 |
| T04 | 패키지 경계 정리(패키지별 파사드, 내부 인터페이스, 타입 검사) | 없음 | 1 |
| T06 | 따라 하기·이해하기 문서 | T01 | 1 |
| T13 | 내장 함수 단위 시험과 적합성 시험 | 없음 | 1 |
| T14 | 모형 IR 공개, JSON 저장, `m.explain()` | T04 | 1 |
| T15 | 결과 층(polars·pyarrow 입력, `to_xarray()`, `mn.options`, `rng` 인자) | T04 | 1 |
| T16 | 상태 함수의 메서드 형태, `m.with_params()` | T04 | 1 |
| T51 | SD-Markdown·IR·계산 방식 명세 | T14 | 1 |
| T52 | 한국어·영어 SD 용어집과 용어 시험 | 없음 | 1 |
| T05 | 구조도 모듈과 스튜디오 스크립트 분리(출력 불변) | T04 | 2 |
| T10 | 이름 있는 차원(첨자) | T14, T15 | 2 |
| T11 | 모듈과 매크로 | T10 | 2 |
| T12 | XMILE 가져오기·내보내기, Vensim 가져오기 보강, PySD 연결 | T14 | 2 |
| T17 | 구조 카탈로그 1차 | T11 | 2 |
| T18 | 내장 함수 보강 | T13, T10 | 2 |
| T50 | 브라우저 실습(JupyterLite)과 Colab 단추 | T01 | 2 |
| T19 | 검증 보고서, 행태 유형, 시스템 원형 | T17 | 3 |
| T20 | 경기 순환·성장 모형 | 없음 | 3 |
| T21 | SFC 모형, 거래 흐름표 검사, 연립방정식 풀이 | 없음 | 3 |
| T22 | 금융·투자 모형 | 없음 | 3 |
| T23 | 한국 인구·연금·가계 부채 모형 | T24, T10 | 3 |
| T24 | 데이터 연결 확대와 캐시 | 없음 | 3 |
| T25 | 루프 지배 분석 | 없음 | 3 |
| T26 | SALib·EMA Workbench 어댑터 | 없음 | 3 |
| T27 | 대화형 그래프, 서버 없이 여는 스튜디오 파일, 문서용 저량-유량도 애니메이션 | 없음 | 3 |
| T28 | 진입점과 `mn.testing` | T14, T11 | 3 |
| T29 | JAX 실행기(실험) | T14 | 3 |
| T53 | 공개 강의와 자동 확인 연습문제 | T17, T50, T52 | 3 |
| T54 | 경제학 밖의 고전 교육 모형 | 없음 | 3 |
| T30 | 다인 게임과 세션 기록 | 없음 | 별도 |
| T31 | oTree 내보내기와 행태 추정 | T30 | 별도 |
| T32 | LLM 기능 확대와 평가 묶음 | T25 | 별도 |
| T33 | 실습 가이드 4~8 | T01, T11, T32 | 별도 |
| T40 | API 안정화와 1.0 준비 | 1~3단계 | 4 |

1단계에서는 T04를 먼저 끝낸다. T14, T15, T16이 T04가 정리한 경계 위에서 각각 IR, 결과 객체, 식 객체를 고치기
때문이다. T13, T52, T01, T02는 T04와 동시에 진행할 수 있고, T06은 T01 뒤에, T51은 T14 뒤에 잇는다. 2단계의
T10과 T11은 둘 다 컴파일러를 고치므로 차례로 진행하고, T17은 T11의 모듈 위에 만든다. 3단계의 라이브러리 모형
작업(T20~T23, T54)은 모형 파일과 테스트만 더하므로 병렬로 진행해도 충돌이 적다. 구조 점검의 근거는
[`architecture.ko.md`](architecture.ko.md)에 정리했다.

## 16. 지속 가능성

유지자 한 사람에게 기대지 않도록 다음 장치를 처음부터 갖춘다.

| 영역 | 방법 |
|---|---|
| 자동화 | 모든 풀 리퀘스트에서 테스트, ruff, 문서 예제, 노트북 실행. 매주 네트워크 테스트 실행. 태그를 붙이면 PyPI 신뢰 게시(trusted publishing)로 자동 배포 |
| 기여 경로 | 논문 모형 하나를 재현하는 일을 좋은 첫 기여로 안내. 모형 템플릿과 재현 테스트 예시 제공. 번역과 실습 문제도 기여 단위로 운영 |
| 거버넌스 | 개인 계정이 아닌 GitHub 조직에서 운영, 유지자 2명 이상, 큰 결정은 결정 기록(ADR)으로 남김, 1.0 이후 유의적 버전과 폐기 예고 정책 |

학계와의 연결도 유지 동력이 된다. 한국시스템다이내믹스학회와 System Dynamics Society 학술대회에서 사용 사례를
발표한다. 그리고 1.0에 맞춰 JOSS(*Journal of Open Source Software*)에 소프트웨어 논문을 내고, 인용 정보는
`CITATION.cff`로 관리한다. 수업에서 쓰는 교수자가 늘면 실습 문제와 번역도 함께 쌓인다.

## 17. 위험과 결정 사항

### 17.1 결정 사항

패키지 이름부터 배포 방식까지는 0.1.0 배포 전에 정했고, 문서 라이선스와 Narwhals는 2026년 12월 16일에 정했다.
1.0 설계의 결정 사항은 [설계 문서](design-1.0.ko.md) 10절에 정리했다.

| 항목 | 결정 |
|---|---|
| 패키지 이름 | `moniac`. 짧고, 경제학 시뮬레이션의 역사와 이어진다 |
| 라이선스 | 코드와 모형, `examples/`의 노트북은 MIT |
| 저장소 | GitHub `voidmain443/moniac`. 유지자가 2명 이상이 되면 조직 계정으로 옮기는 방안을 검토한다 |
| 문서 주소 | GitHub Pages(`voidmain443.github.io/moniac`) |
| 배포 | `v*` 태그를 붙이면 PyPI 신뢰 게시(trusted publishing)로 배포 |
| 문서 라이선스 | `docs/` 아래의 글은 명세와 강의 페이지를 포함해 CC BY 4.0이다. 수업 자료로 재사용하기 쉽게 하려는 선택이다. 문서에 실린 코드 예시는 MIT로도 이용할 수 있다([`docs/LICENSE.md`](../LICENSE.md)) |
| Narwhals | 필수 의존성에 넣지 않는다. polars·pyarrow 입력은 Narwhals 없이도 동작해야 하고, Narwhals를 쓰더라도 선택 설치로 둔다 |

### 17.2 위험

| 위험 | 영향 | 대응 |
|---|---|---|
| 수치 오류 | 논문과 다른 결론 | 재현 테스트, 적응형 적분기, `dt_test` |
| 범위 확장 | 유지 부담 증가 | 핵심과 선택 기능 분리, 라이브러리 모형은 독립 파일 |
| 교재 저작권 | 분쟁 | 목차 대응과 독자적 서술만 사용, 본문·그림 인용 금지 |
| 외부 API 변경 | 데이터 연결 중단 | 네트워크 테스트 주간 실행, 실습은 스냅숏 사용 |
| LLM API 변경과 비용 | 기능 중단, 사용자 부담 | 선택 설치, 모형 이름과 옵션을 인수로 받음, 오프라인 테스트는 가짜 클라이언트 사용 |
| 유지자 이탈 | 프로젝트 정지 | 16절의 자동화, 기여 경로, 거버넌스 |
| 교육 현장 채택 부진 | 학습 표준 목표 미달 | 설치 없는 실습, 공개 강의와 교수자 자료, 교재 장 대응표, 학회 시범 수업 |

## 참고 문헌

- Akhavan, A., & Jalali, M. S. (2024). Generative AI and simulation modeling: How should you (not) use large language models like ChatGPT. *System Dynamics Review*, 40(3), e1773. doi:10.1002/sdr.1773
- Arango Aramburo, S., Castañeda Acevedo, J. A., & Olaya Morales, Y. (2012). Laboratory experiments in the system dynamics field. *System Dynamics Review*, 28(1), 94–106. doi:10.1002/sdr.472
- Asness, C. S., Moskowitz, T. J., & Pedersen, L. H. (2013). Value and momentum everywhere. *The Journal of Finance*, 68(3), 929–985. doi:10.1111/jofi.12021
- Bass, F. M. (1969). A new product growth for model consumer durables. *Management Science*, 15(5), 215–227. doi:10.1287/mnsc.15.5.215
- Bengen, W. P. (1994). Determining withdrawal rates using historical data. *Journal of Financial Planning*, 7(4), 171–180.
- Brock, W. A., & Hommes, C. H. (1998). Heterogeneous beliefs and routes to chaos in a simple asset pricing model. *Journal of Economic Dynamics and Control*, 22(8–9), 1235–1274. doi:10.1016/S0165-1889(98)00011-6
- Chancellor, E. (Ed.). (2015). *Capital Returns: Investing Through the Capital Cycle*. Palgrave Macmillan.
- Chen, D. L., Schonger, M., & Wickens, C. (2016). oTree: An open-source platform for laboratory, online, and field experiments. *Journal of Behavioral and Experimental Finance*, 9, 88–97. doi:10.1016/j.jbef.2015.12.001
- Croson, R., & Donohue, K. (2006). Behavioral causes of the bullwhip effect and the observed value of inventory information. *Management Science*, 52(3), 323–336. doi:10.1287/mnsc.1050.0436
- Day, R. H., & Huang, W. (1990). Bulls, bears and market sheep. *Journal of Economic Behavior & Organization*, 14(3), 299–329. doi:10.1016/0167-2681(90)90061-H
- Domar, E. D. (1946). Capital expansion, rate of growth, and employment. *Econometrica*, 14(2), 137–147. doi:10.2307/1905364
- Ghaffarzadegan, N., Majumdar, A., Williams, R., & Hosseinichimeh, N. (2024). Generative agent-based modeling: An introduction and tutorial. *System Dynamics Review*, 40(1), e1761. doi:10.1002/sdr.1761
- Godley, W., & Lavoie, M. (2007). *Monetary Economics: An Integrated Approach to Credit, Money, Income, Production and Wealth*. Palgrave Macmillan.
- Goodwin, R. M. (1967). A growth cycle. In C. H. Feinstein (Ed.), *Socialism, Capitalism and Economic Growth*. Cambridge University Press.
- Grasselli, M. R., & Costa Lima, B. (2012). An analysis of the Keen model for credit expansion, asset price bubbles and financial fragility. *Mathematics and Financial Economics*, 6(3), 191–210. doi:10.1007/s11579-012-0071-8
- Harrod, R. F. (1939). An essay in dynamic theory. *The Economic Journal*, 49(193), 14–33. doi:10.2307/2225181
- Herrington, G. (2021). Update to limits to growth: Comparing the World3 model with empirical data. *Journal of Industrial Ecology*, 25(3), 614–626. doi:10.1111/jiec.13084
- Hosseinichimeh, N., Majumdar, A., Williams, R., & Ghaffarzadegan, N. (2024). From text to map: A system dynamics bot for constructing causal loop diagrams. *System Dynamics Review*, 40(3), e1782. doi:10.1002/sdr.1782
- Jiang, J., Hong, Y., Yang, B., Yang, J., Jiang, G., Guo, X., & Xiao, G. (2026). Dynamics of cognitive heterogeneity: Investigating behavioral biases in multi-stage supply chains with LLM-based simulation. arXiv:2604.17220
- Kaldor, N. (1940). A model of the trade cycle. *The Economic Journal*, 50(197), 78–92. doi:10.2307/2225740
- Keen, S. (1995). Finance and economic breakdown: Modeling Minsky's "financial instability hypothesis". *Journal of Post Keynesian Economics*, 17(4), 607–635. doi:10.1080/01603477.1995.11490053
- Keen, S. (2013). A monetary Minsky model of the Great Moderation and the Great Recession. *Journal of Economic Behavior & Organization*, 86, 221–235. doi:10.1016/j.jebo.2011.01.010
- Kelly, J. L. (1956). A new interpretation of information rate. *Bell System Technical Journal*, 35(4), 917–926. doi:10.1002/j.1538-7305.1956.tb03809.x
- Liu, N.-Y. G., & Keith, D. R. (2025). Leveraging large language models for automated causal loop diagram generation: Enhancing system dynamics modeling through curated prompting techniques. arXiv:2503.21798
- Long, C. X., Simchi-Levi, D., Zhu, F., Su, H., Calmon, A. P., & Calmon, F. P. (2026). Reliability and effectiveness of autonomous AI agents in supply chain management. arXiv:2605.17036
- Meadows, D. H., Meadows, D. L., Randers, J., & Behrens, W. W. (1972). *The Limits to Growth*. Universe Books.
- Meadows, D. L. (1970). *Dynamics of Commodity Production Cycles*. Wright-Allen Press.
- Nordhaus, W. D. (2017). Revisiting the social cost of carbon. *Proceedings of the National Academy of Sciences*, 114(7), 1518–1523. doi:10.1073/pnas.1609244114
- Phelps, E. S. (1961). The golden rule of accumulation: A fable for growthmen. *The American Economic Review*, 51(4), 638–643.
- Phillips, A. W. (1954). Stabilisation policy in a closed economy. *The Economic Journal*, 64(254), 290–323. doi:10.2307/2226835
- Quan, Y., & Liu, Z. (2024). InvAgent: A large language model based multi-agent system for inventory management in supply chains. arXiv:2407.11384
- Samuelson, P. A. (1939). Interactions between the multiplier analysis and the principle of acceleration. *The Review of Economics and Statistics*, 21(2), 75–78. doi:10.2307/1927758
- Schoenberg, W., Davidsen, P., & Eberlein, R. (2020). Understanding model behavior using the Loops that Matter method. *System Dynamics Review*, 36(2), 158–190. doi:10.1002/sdr.1658
- Schoenberg, W., Hayward, J., & Eberlein, R. (2023). Improving Loops that Matter. *System Dynamics Review*, 39(2), 140–151. doi:10.1002/sdr.1728
- Schoenberg, W., 외 (2025). How well can AI build SD models? arXiv:2503.15580
- Smith, V. L. (1962). An experimental study of competitive market behavior. *Journal of Political Economy*, 70(2), 111–137. doi:10.1086/258609
- Solow, R. M. (1956). A contribution to the theory of economic growth. *The Quarterly Journal of Economics*, 70(1), 65–94. doi:10.2307/1884513
- Soros, G. (1987). *The Alchemy of Finance*. Simon & Schuster.
- Sterman, J. D. (1985). A behavioral model of the economic long wave. *Journal of Economic Behavior & Organization*, 6(1), 17–53. doi:10.1016/0167-2681(85)90023-X
- Sterman, J. D. (1989). Modeling managerial behavior: Misperceptions of feedback in a dynamic decision making experiment. *Management Science*, 35(3), 321–339. doi:10.1287/mnsc.35.3.321
- Sterman, J. D. (2000). *Business Dynamics: Systems Thinking and Modeling for a Complex World*. Irwin/McGraw-Hill.
- Sterman, J. D., Henderson, R., Beinhocker, E. D., & Newman, L. I. (2007). Getting big too fast: Strategic dynamics with increasing returns and bounded rationality. *Management Science*, 53(4), 683–696. doi:10.1287/mnsc.1060.0673
- Sweeney, L. B., & Sterman, J. D. (2000). Bathtub dynamics: Initial results of a systems thinking inventory. *System Dynamics Review*, 16(4), 249–286. doi:10.1002/sdr.198
- Zhang, R., Zhang, X., & Zhao, M. (2026). Predicting effects, missing distributions: Evaluating large language models as human-behavior simulators in operations management. *INFORMS Journal on Data Science*. doi:10.1287/ijds.2025.0124
- 곽상만·유재국 (2026). 《시스템 다이내믹스 모델링과 시뮬레이션: Vensim의 활용》 제2판. 북코리아.
