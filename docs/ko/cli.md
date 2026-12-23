# 명령줄

`moniac` 명령으로 파이썬 코드 없이 모형을 열고, 목록을 보고, 실행한다. 패키지와 함께 설치되며, 설치하지 않고 `uvx moniac ...`으로 바로 실행할 수도 있다. 모든 명령에 `--help`를 붙일 수 있고, 예제는 [파이썬 가이드](python.md)의 "명령줄" 절에 있다.

```text
moniac [--version] {studio,list,run} ...
```

moniac의 시스템 다이내믹스 모형을 열고, 목록을 보고, 실행한다.

| 인자 | 설명 |
|---|---|
| `--version` | 버전을 보여 주고 끝낸다. |

## `moniac studio` { #studio }

모형을 브라우저에서 연다. 슬라이더와 시간 재생 막대가 함께 나온다.

```text
moniac studio [--port PORT] [--no-browser] [--lang {en,ko}] model
```

| 인자 | 설명 |
|---|---|
| `model` | 모형 파일(.md, .markdown, .sd, .mdl, .json, .xmile, .stmx, .itmx)이나 라이브러리 모형의 이름. |
| `--port PORT` | 127.0.0.1에서 쓸 포트. 기본값은 8765이고, 이미 쓰고 있으면 다음 빈 포트를 쓴다. |
| `--no-browser` | 브라우저 창을 열지 않는다. |
| `--lang {en,ko}` | 페이지의 언어. 기본값은 `$MONIAC_LANG`이고, 이 값이 없으면 en이다. |

## `moniac list` { #list }

내장 라이브러리의 모형 목록을 보여 준다.

```text
moniac list [--lang {en,ko}]
```

| 인자 | 설명 |
|---|---|
| `--lang {en,ko}` | 목록의 언어. 기본값은 `$MONIAC_LANG`이고, 이 값이 없으면 en이다. |

## `moniac run` { #run }

모형을 실행하고 결과를 CSV로 출력한다.

```text
moniac run model
```

| 인자 | 설명 |
|---|---|
| `model` | 모형 파일(.md, .markdown, .sd, .mdl, .json, .xmile, .stmx, .itmx)이나 라이브러리 모형의 이름. |
