# moniac 명세

버전 0.2, 2026년 12월 22일 초안. moniac 0.3과 함께 나온다.

이 페이지는 영어 명세 [moniac specification](https://voidmain443.github.io/moniac/spec/)의
번역이다. 영어 원문과 번역이 다르면 영어 원문을 따른다.

이 명세는 moniac 모형이 무엇을 뜻하는지를 실행 코드와 따로 정한다. 모형을 쓰는 언어인
SD-Markdown, 모형을 어떤 방식으로 쓰든 모두 이것으로 읽히는 모형 IR, 그리고 모형을 시뮬레이션하는
방식이 대상이다. 실행 결과를 이 규칙에 비추어 확인할 수 있고, 다른 도구는 이 명세를 보고 moniac
모형을 읽고 실행할 수 있다. 교사는 `SMOOTH3`이나 `DELAY_FIXED`가 무엇을 계산하는지 인용할 글을
하나로 정할 수 있다.

이 명세는 지금의 moniac을 그대로 기록한다. 관리자의 결정을 기다리는 동작은 규칙에 지금의 동작을
쓰고 *잠정* 규칙으로 표시했으며, 다른 선택지는 [열린 질문](open-questions.md)에 정리했다.
Vensim이나 Stella가 다르게 동작하는 곳은 [참고용 부록](differences.md)에 그 차이를 기록하되,
명세가 그 도구를 기본으로 따르지는 않는다. 모형의 뜻은 다른 도구의 동작이 아니라 moniac 명세가
정한다.

## 구성

| 페이지 | 내용 |
|---|---|
| [SD-Markdown](language.md) | 문서, 줄, 정의, 차원, 식, 설정, 머리말, 인과지도, 문법 |
| [모형 IR](ir.md) | 모형의 JSON 형식, 모든 필드, 버전 |
| [시뮬레이션](semantics.md) | 시간 격자, 초기값, 식의 계산 순서, 대수 루프, 적분 방법, 값, 실행 |
| [내장 함수](functions.md) | 모든 함수, 상태 함수의 숨은 저량, 시간 함수, 표 함수, 난수 |
| [단위](units.md) | 단위 표기, 단위 연산, 단위 검사 |
| [Vensim과 Stella](differences.md) | 참고: 확인한 차이 |
| [버전 1.0을 위한 열린 질문](open-questions.md) | 참고: 잠정 규칙과 그 선택지 |

같은 내용을 사용자 눈높이에서 예와 함께 설명한 문서는 [SD-Markdown 레퍼런스](../language.md)와
[파이썬 API](../reference.md)다. 더 정확한 글은 이 명세다.

## 규칙

규칙은 명세의 규범 부분이다. 규칙은 **SEM-INIT-1**처럼 굵은 글씨의 식별자로 시작하고, 이 명세를
따르는 구현이 하는 일 하나를 정한다. 식별자의 앞부분은 페이지(SD-Markdown은 `LANG`, `IR`,
시뮬레이션은 `SEM`, 내장 함수는 `FN`, `UNIT`)를, 둘째 부분은 주제를 가리킨다. 한 번 쓴 식별자는
다른 규칙에 다시 쓰지 않는다. 규칙 밖의 글, 예, 참고 사항, '참고'로 표시한 페이지는 규칙을
설명할 뿐 규칙을 더하지 않는다.

*잠정* 규칙은 관리자가 아직 정하지 않은 곳의 지금 동작을 기록한다. 버전 1.0에서 바뀔 수 있고,
모든 잠정 규칙은 [열린 질문](open-questions.md)에 있다.

오류와 경고는 moniac의 클래스 이름으로 부른다. 오류는 `mn.MoniacError`를 상속한 예외
(`ParseError`, `EquationError`, `ModelError`, `UndefinedNameError`, `DimensionError`, `AlgebraicLoopError`,
`SimulationError`)이고, 경고는 `SimulationWarning`이다. 다른 구현은 같은 상황을 자기 방식으로
알리면 된다.

## 적합성 시험

모든 규칙에는 moniac 테스트 가운데 그 규칙을 확인하는 테스트가 하나 이상 있다. 테스트는 확인하는
규칙을 pytest 마커로 밝힌다.

```python
import pytest

@pytest.mark.spec("SEM-INIT-1", "SEM-INIT-3")
def test_initial_values_follow_their_inputs(): ...
```

`python scripts/spec_rules.py`는 명세의 규칙과 각 규칙을 확인하는 테스트를 나열한다. 테스트가 없는
규칙이나 없는 규칙을 가리키는 테스트가 있으면 실패하며, 테스트 모음이 이 스크립트를 실행한다.
기대된 실패(`strict=True`인 `xfail`)로 표시한 테스트는 moniac이 아직 지키지 못하는 규칙을
확인한다. 스크립트는 그런 규칙도 나열하고, 해당 규칙의 페이지에도 적어 두었다.

테스트는 MIT 라이선스로 공개된 moniac 저장소에 있으므로, 다른 도구도 자기 결과에 같은 시험을 돌릴
수 있다.

## 버전

명세, SD-Markdown 언어, 모형 IR은 각각 MAJOR.MINOR 형식의 버전 번호를 가진다. 지금은 셋 다
0.2다.

- 명세: 버전 0.2는 moniac 0.3과, 버전 1.0은 moniac 1.0과 함께 나온다.
- 언어: 이 버전이 설명하는 언어가 SD-Markdown 0.2다.
- IR: JSON 형식에 `"moniac_ir": "0.2"`가 들어간다([IR-VER-1](ir.md#IR-VER-1)).

새 부 버전은 앞 버전에 내용을 더할 뿐, 앞 버전에서 올바르던 모형의 뜻을 바꾸지 않는다. 새 주
버전은 뜻을 바꿀 수 있으며, 무엇을 바꿨는지 밝힌다.

| 버전 | moniac | 바뀐 점 |
|---|---|---|
| 0.1 | 0.2 | 첫 버전 |
| 0.2 | 0.3 | 이름 있는 차원. SD-Markdown에 `dim` 줄, 첨자, 값 목록, 부분별 정의를 더했고, IR에 `dims`, `values`, `cases`와 `subscript` 노드를, 함수에 `SUM`, `PROD`, `VMIN`, `VMAX`, `ELMCOUNT`를 더했다 |

## 라이선스와 인용

명세의 글은 moniac의 다른 문서처럼
[크리에이티브 커먼즈 저작자표시 4.0 국제 라이선스](https://creativecommons.org/licenses/by/4.0/deed.ko),
곧 CC BY 4.0으로 배포한다. 라이선스 전문은
[`docs/LICENSE.md`](https://github.com/voidmain443/moniac/blob/main/docs/LICENSE.md)에 있다.
코드 예시, 문법 파일 [`sd-markdown.lark`](sd-markdown.lark), JSON 스키마
[`ir-schema.json`](ir-schema.json)은 MIT 라이선스로도 이용할 수 있다.

인용 예: moniac 기여자, *moniac 명세*, 버전 0.2, 2026, <https://voidmain443.github.io/moniac/ko/spec/>,
CC BY 4.0.
