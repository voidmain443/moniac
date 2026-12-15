# moniac 첫 PyPI 배포 전 코드·패키징·문서 리뷰 보고서

작성일: 2026-12-15 · 대상 브랜치: `voidmain443/system_dynamics_design` (작업 트리 기준, 초기 커밋 전) · 대상 버전: `0.1.0.dev0`

검토 기준 시점의 자동 검증 결과는 양호하다. `.venv/bin/python -m pytest -q`는 147건 통과, 7건 건너뜀(네트워크 1건, 노트북 6건)을 기록했다. `uvx ruff check src tests scripts`와 `uvx ruff format --check src tests scripts`도 오류 없이 통과했다. 병행 편집 중인 문서는 아래 판본을 기준으로 검토했다.

- `README.md`: 309줄 (수정 시각 2026-12-15 16:49:27)
- `README.ko.md`: 291줄 (수정 시각 2026-12-15 16:49:27)
- `docs/en/index.md`: 55줄 (수정 시각 2026-12-15 16:39:37)
- `docs/ko/index.md`: 53줄 (수정 시각 2026-12-15 16:39:37)

우선순위는 `P0`, `P1`, `P2` 세 단계로 나눴다. `P0`은 첫 PyPI 배포 전 필수 해결 사항이고, `P1`은 첫 배포 직후 0.1.x에서 처리할 항목이며, `P2`는 0.2 이후 중장기 개선 과제다. 전체 17건은 `P0` 5건, `P1` 10건, `P2` 2건으로 집계됐다.

---

## 가장 중요한 발견 다섯 가지

1. **[P0] 로컬 스튜디오의 경로 순회(path traversal)와 HTTP 보안·동시성 취약점**: 외부 모형 파일의 YAML 머리말 `source` 또는 `id` 값으로 임의 경로에 `.layout.json`을 저장할 수 있고, `lang` 인라인 스크립트 주입, 음수 `Content-Length` 처리 누락, CSP·`Origin` 부재, `self.positions` 락 미보호가 함께 존재한다(`src/moniac/dsl/parser.py:409,431`, `src/moniac/viz/sketch.py:1466-1472`, `src/moniac/viz/studio.py:78,255-281,358-392`).
2. **[P0] ECOS API 키의 예외 메시지 유출 및 `exec`/`eval` 내장 함수 미차단**: 한국은행 ECOS 요청에서 4xx 오류가 나면 URL 경로에 포함된 `ECOS_API_KEY` 원문이 `DataSourceError` 메시지에 그대로 남고, 컴파일러 실행 네임스페이스에 `"__builtins__": {}`가 빠져 있다(`src/moniac/data/sources.py:48-49,136-140`, `src/moniac/core/functions.py:271-277`).
3. **[P0] PyPI 배포를 막는 `pyproject.toml` 메타데이터 누락과 버전 불일치**: `[project.urls]`가 비어 있고, PEP 639 라이선스 문법을 쓰면서 `hatchling>=1.24`를 요구하며, `_version.py`·`CITATION.cff`·`README*.md` 네 곳에 `0.1.0.dev0`이 흩어져 있다(`pyproject.toml:2,11-12,62-63`, `src/moniac/_version.py:1`, `CITATION.cff:11`).
4. **[P0] PyPI에서 깨지는 `README.md` 이미지·링크와 설치 환경에 없는 첫 CLI 명령**: `README.md`의 이미지 2건과 링크 11건이 모두 상대 경로여서 PyPI 페이지에서 전부 깨진다. 스튜디오 CLI 예시도 휠에 없는 `examples/household_debt.md`를 첫 줄에 두어 `pip`/`uvx` 사용자가 복사해 실행하면 바로 실패한다(`README.md:49-50,89,111,115,287-305`).
5. **[P0] GitHub Pages 언어 전환 404, 빈 사이트맵, `.cache/` 커밋 오염 위험**: `mkdocs.yml`과 `mkdocs.ko.yml`의 `site_url`이 주석 처리돼 `site/sitemap.xml`이 비어 있고, 언어 전환 링크가 `/`, `/ko/`로 고정돼 프로젝트 Pages 경로(`/<repo>/`)에서 404가 난다. Zensical 캐시 폴더 `.cache/`도 `.gitignore`에 빠져 있다(`mkdocs.yml:8-9,55-62`, `mkdocs.ko.yml:8-9,55-62`, `site/sitemap.xml:1-3`, `.gitignore:1-22`).

---

## 1. 클린 아키텍처와 클린 코드

### 1.1 [P0] 로컬 스튜디오의 경로 순회와 HTTP 서버 보안·동시성 취약점

- **근거**:
  - `src/moniac/dsl/parser.py:409`, `src/moniac/dsl/parser.py:431`
  - `src/moniac/viz/sketch.py:1461-1472`
  - `src/moniac/viz/studio.py:78`, `src/moniac/viz/studio.py:143-146`, `src/moniac/viz/studio.py:255-281`, `src/moniac/viz/studio.py:319-327`, `src/moniac/viz/studio.py:358-392`
  - `src/moniac/viz/studio_static/index.html:46`
  - `src/moniac/viz/studio_static/studio.js:198`
  - `src/moniac/io/vensim.py:182`
- **문제**:
  - `parse_file()`이 `model.meta.setdefault("source", str(p))`를 호출하므로, 외부에서 받은 `.md` 모형 파일의 YAML 머리말에 `source: /임의/경로/파일.md`를 넣어 두면 실제 파일 경로로 덮어쓰지 않는다. `parse()`도 `front.get("id")`나 `front.get("name")`을 경로 검증 없이 `model.name`에 넣는다(`../../evil` 가능). `layout_file(model)`은 이 값을 그대로 `Path(src).resolve()`나 `Path.cwd() / f"{model.name}.layout.json"`으로 쓰므로, 스튜디오에서 배치 저장을 누를 때 의도하지 않은 경로에 파일을 쓰거나 읽을 수 있다.
  - `io/vensim.py:182`는 `model.meta["source"] = "vensim"`을 고정 기록한다. Vensim 모형을 스튜디오에서 저장하면 작업 폴더의 `vensim.layout.json`에 모든 Vensim 모형 배치가 뒤섞인다. 또한 `sketch.py:1471`의 `p.name.split(".")[0]`은 `model.v2.md`처럼 점이 여러 개인 파일명을 `model.layout.json`으로 잘라 낸다.
  - `Studio.__init__`은 `lang`이 `"en"`·`"ko"`인지 확인하지 않고 `index.html:46`의 `<script>window.MONIAC = {token: "{{TOKEN}}", lang: "{{LANG}}"};</script>`에 문자열을 그대로 치환한다.
  - `do_POST`의 `length = min(int(self.headers.get("Content-Length") or 0), 1_000_000)`은 음수 `Content-Length`가 들어오면 `self.rfile.read(-1)`로 이어져 EOF까지 무제한 읽기를 시도하고, 1MB 초과 요청은 `413` 대신 조용히 잘라 400을 낸다.
  - 응답 헤더에 `Content-Security-Policy`가 없고 요청의 `Origin`/`Sec-Fetch-Site` 검사도 없다. `studio.js:198`이 서버 SVG 문자열을 `stage.innerHTML = svgText`로 직접 삽입하는 구조이므로 CSP 방어가 빠지면 향후 SVG 이스케이핑 실수가 곧바로 토큰 탈취로 이어진다.
  - `ThreadingHTTPServer`를 쓰면서도 `Studio.move()`(`studio.py:255-281`)와 `Studio.state()`(`studio.py:143-146`)가 `self.lock`을 잡지 않고 `self.positions`를 동시에 읽고 쓴다. `_repr_html_()`(`studio.py:324-326`)에도 `html.escape()`가 빠져 있다.
- **수정 방안**:
  - 신뢰된 디스크 경로는 YAML 머리말과 분리된 속성(예: `model._source_path`)에 저장하거나, `parse_file()`에서 `model.meta["source"] = str(p.resolve())`로 무조건 덮어쓴다. `layout_file()`은 `p.with_suffix(".layout.json")`을 쓰고, `model.name` 기반 기본 파일명은 경로 구분자와 `..`를 제거한 `Path(model.name).name`만 허용한다. `vensim.py`는 파일 경로로 읽은 경우에만 실제 경로를 기록한다.
  - `Studio.__init__`에서 `lang`을 `("en", "ko")`로 검증한다. `index.html`의 설정 전달은 인라인 `<script>` 치환 대신 `<meta name="moniac-token" content="...">` 또는 `json.dumps`로 바꾸고 `Content-Security-Policy: default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:` 헤더를 추가한다.
  - `do_POST`에서 `Content-Length`가 0 미만이거나 정수가 아니면 `400`, 1MB 초과면 `413`을 반환한다. `Origin` 헤더가 있으면 `http://127.0.0.1:<port>` 또는 `http://localhost:<port>`와 일치하는지 확인한다. `Studio.move()`·`state()`·`layout()`의 `self.positions` 접근과 파일 저장을 `with self.lock:`으로 감싼다.

### 1.2 [P0] ECOS API 키 예외 유출 및 `exec`/`eval` 전역 네임스페이스 방어 미비

- **근거**:
  - `src/moniac/data/sources.py:48-49`, `src/moniac/data/sources.py:136-140`
  - `src/moniac/core/functions.py:271-277`
  - `src/moniac/core/compiler.py:596-597`
  - `src/moniac/core/model.py:288-299`
- **문제**:
  - `_get()`은 HTTP 4xx 응답을 받으면 `DataSourceError(f"{exc.code} {exc.reason}: {url.split('?')[0]}")`를 발생시킨다. 쿼리 문자열을 떼어 내어 KOSIS 키는 가리지만, 한국은행 ECOS는 `StatisticSearch/<ECOS_API_KEY>/json/...`처럼 API 키를 URL 경로에 넣는다. 따라서 ECOS 요청이 400·403·404 오류를 내면 노트북 출력이나 로그에 사용자의 `ECOS_API_KEY` 원문이 그대로 유출된다.
  - `F.namespace()`가 반환하는 전역 딕셔너리에 `"__builtins__": {}`가 없다. 현재는 `core/expr.py`의 AST 허용 목록과 `v_` 접두사가 내장 함수 호출을 막아 주지만, 파이썬 `exec()`/`eval()`은 `__builtins__` 키가 없으면 전체 내장 모듈을 자동 주입한다. 컴파일러 확장(T10 첨자, T11 매크로) 과정에서 작은 허점이 생기면 곧바로 임의 코드 실행으로 번질 여지가 남는다.
- **수정 방안**:
  - `_get(url, ..., label=None)` 형태로 오류 메시지에 쓸 안전한 라벨(또는 호스트+통계코드)을 따로 받아 예외 메시지에 API 키가 들어가지 않게 한다.
  - `src/moniac/core/functions.py:273`의 `ns` 초기화에 `"__builtins__": {}`를 추가한다(`tests/test_dsl.py`와 `tests/test_engine.py`가 모두 통과하는지 확인).

### 1.3 [P1] 공개 API의 `__all__`·`__dir__`·`TYPE_CHECKING` 불일치와 예외 계층 분리

- **근거**:
  - `src/moniac/__init__.py:39-57`, `src/moniac/__init__.py:83-119`
  - `src/moniac/errors.py:6-39`
  - `src/moniac/data/sources.py:35` (`DataSourceError(ConnectionError)`)
  - `src/moniac/llm.py:46` (`LLMError(RuntimeError)`)
  - `src/moniac/viz/studio.py:67` (`StudioError(ValueError)`)
- **문제**:
  - `__init__.py`의 `__all__`에는 18개 이름만 들어 있지만, `__getattr__`가 하위 모듈 8개(`library`, `analysis`, `viz`, `experiment`, `data`, `io`, `llm`, `jupyter`)와 최상위 함수·클래스 24개(`calibrate`, `optimize`, `backcast`, `DecisionGame`, `cld` 등)를 지연 제공한다. `__dir__()`이 구현돼 있지 않아 주피터나 IDE 자동완성(`mn.<Tab>`)에 핵심 함수 24개가 전혀 뜨지 않고, `if TYPE_CHECKING:` 선언이 없어 정적 타입 검사기와 IDE가 `mn.calibrate` 등을 미정의 속성으로 경고한다.
  - `viz/plot.py`의 `plot_ensemble`은 `plot`, `plot_phase`, `plot_compare`, `plot_fit`과 나란한 공개 함수인데 `__init__.py:90-95`의 `helpers`에서 빠져 있다.
  - `DataSourceError`, `LLMError`, `StudioError`는 `MoniacError`를 상속하지 않는다. 호출자가 `except mn.MoniacError:`로 패키지 오류를 일괄 처리하려 해도 세 예외가 빠져나간다.
- **수정 방안**:
  - `__init__.py`에 `__dir__()`을 추가해 `__all__`과 지연 제공 목록을 함께 돌려주고, `if TYPE_CHECKING:` 블록에 지연 심볼 임포트를 선언한다. `plot_ensemble` 포함 여부를 정리해 `__all__`을 단일 기준으로 맞춘다.
  - `DataSourceError(MoniacError, ConnectionError)`, `LLMError(MoniacError, RuntimeError)`, `StudioError(MoniacError, ValueError)`로 다중 상속해 기존 `except ValueError:` 등과의 호환성을 유지하면서 `MoniacError` 계층에 통합한다.

### 1.4 [P1] `py.typed` 미포함과 타입 어노테이션·정적 검사 부재

- **근거**:
  - `src/moniac/` 전체에 PEP 561 마커 파일 `py.typed` 없음(휠 산출물 60개 파일 점검 결과)
  - `src/moniac/` 전체 511개 함수 중 반환 타입 표기 68%(349개), 모든 인자 타입 표기 59%(302개)
  - 주요 미표기 지점: `src/moniac/__init__.py:60` (`load(name_or_path)`), `src/moniac/viz/plot.py` (인자 표기 15%), `src/moniac/analysis/validation.py` (인자 표기 0%), `src/moniac/core/functions.py` (반환 표기 15%)
  - `pyproject.toml`과 `.github/workflows/ci.yml`에 `mypy`/`pyright` 설정 없음
- **문제**:
  - `py.typed`가 없으면 `moniac`을 설치한 사용자가 VS Code(Pylance)나 `mypy`·`pyright`에서 타입 추론과 시그니처 힌트를 제대로 받지 못한다.
  - `core/model.py`, `analysis/*`, `experiment/*` 등 공개 메서드의 인자 타입(`params`, `data`, `run`, `positions`) 상당수가 비어 있어 1.0 API 안정화(T40) 전에 시그니처가 흔들리기 쉽다.
- **수정 방안**:
  - `src/moniac/py.typed` 빈 파일을 추가하고, 공개 진입점(`__init__.py`, `Model`, `Ensemble`, `analysis/*`, `experiment/*`, `viz/plot.py`)의 시그니처 타입을 우선 채운다.
  - `pyproject.toml`에 `pyright` 또는 `mypy` 기본 설정을 두고, `ci.yml`에 점진적 타입 검사 작업을 넣는다.

### 1.5 [P1] `core` 계층의 상위 역의존과 비공개 심볼 교차 참조

- **근거**:
  - `src/moniac/core/model.py:395,401,407,413,417-421,611,617,643,648,651,679,685,691,697,711,717,728,735`
  - `src/moniac/core/results.py:193,223,229,249`
  - `src/moniac/dsl/cld.py:110,121,126,131`
  - 비공개 심볼 교차 참조: `src/moniac/analysis/loops.py:18` (`_CodeGen`), `src/moniac/io/vensim.py:22,171,242` (`_MULTIWORD_RE`, `_split_top_level`, `model._compiled = None`), `src/moniac/viz/explore.py:22` (`_dimensionless`, `_display`, `_plt`, `_time_label`, `_with_unit`), `src/moniac/core/model.py:452` (`comp._hint`)
- **문제**:
  - 탑레벨 임포트 그래프에는 순환이 없지만, `core/model.py`(752줄)가 지연 임포트로 `dsl`, `analysis`, `experiment`, `viz`, `data` 다섯 상위 계층 전부를 호출하고 `Model.save()`(`model.py:417-421`)에서 직접 파일 쓰기까지 수행한다. `core/results.py`도 `viz.plot`과 `analysis.validation`을 호출한다. 편의 메서드(`m.diagram()`, `m.loops()`, `m.studio()`) 자체는 주피터 사용성에 유리하지만, `core`가 모든 상위 모듈의 내부 경로를 직접 알고 있어 구조가 얽힌다.
  - 모듈 경계 너머로 밑줄(`_`) 붙은 비공개 함수와 속성을 직접 가져다 쓰는 곳이 4곳 있다. 특히 `io/vensim.py:242`가 `model._compiled = None`을 직접 조작하고 `analysis/loops.py:18`이 `core.compiler._CodeGen`에 결합돼 있어, 컴파일러 내부 리팩터링(T10·T11) 시 상위 모듈이 함께 깨질 위험이 크다.
- **수정 방안**:
  - 교차 참조되는 비공개 헬퍼를 정식 내부 인터페이스로 승격한다. `CompiledModel`에 공개 메서드 `compile_expr(tree)`와 `suggest_name(name, pool)`를 두고, `Model`에 `invalidate()` 메서드를 추가해 `vensim.py`가 `_compiled`를 직접 건드리지 않게 한다. `viz/plot.py`와 `viz/explore.py`가 공유하는 축·단위 포맷 유틸리티는 `viz/style.py`나 `viz/_common.py`로 모은다.
  - `core/model.py`의 752줄 가운데 상위 파사드 메서드는 얇은 위임만 남기고(예: `from_file`/`save`는 `dsl.parser`/`dsl.writer`가 파일 I/O를 전담) 핵심 도메인 로직과 분리한다.

### 1.6 [P1] 테스트 공백(`jupyter`, `cli`, `data/sources`, `studio.js`, `game.widget`)과 CLI 오류 처리 미흡

- **근거**:
  - `src/moniac/jupyter.py:1-81`: `tests/` 전체에서 호출 0건
  - `src/moniac/cli.py:22-39,92-97` 및 `tests/test_studio.py:132-140` (`_studio`, `--version`, 오류 경로 미검증)
  - `src/moniac/data/sources.py:58-206` 및 `tests/test_cld_viz_io.py:116-130` (ECOS·KOSIS·FRED·World Bank 응답 파싱의 오프라인 단위 테스트 부재, KOSIS는 테스트 0건)
  - `src/moniac/viz/studio_static/studio.js:1-1240` 및 `tests/test_studio.py:123-129` (`node --check` 구문 검사만 수행)
  - `src/moniac/experiment/game.py:126-172` (`DecisionGame.widget()` 테스트 없음)
- **문제**:
  - `%load_ext moniac`, `%%sd`, `%%cld`는 README와 문서에서 직접 안내하는 기능이지만 자동 테스트가 전혀 없다. `jupyter.py:28-34`의 `_parse`나 매직 실행에 회귀가 생겨도 CI가 잡지 못한다.
  - `moniac run 없는모형`이나 `moniac studio 없는파일.md`를 실행하면 `cli.py:96`이 예외를 잡지 않아 일반 CLI 사용자에게 파이썬 전체 트레이스백을 출력한다.
  - 데이터 커넥터 4개 가운데 오프라인 목업 테스트가 하나도 없어, `_period_index`, `ecos()` 키 마스킹, `kosis()` DataFrame 변환 로직이 주간 네트워크 테스트 없이는 검증되지 않는다.
- **수정 방안**:
  - `cli.py:main()`에서 `(MoniacError, KeyError, OSError)`를 잡아 `stderr`에 간결한 오류 메시지를 출력하고 종료 코드 1을 반환한다.
  - 가짜 IPython 셸 객체를 이용한 `tests/test_jupyter.py` 추가, `sources._get` 몽키패치를 이용한 4개 기관 오프라인 파싱·오류(키 마스킹 포함) 테스트 추가, `cli.py`의 `--version`·오류 종료 코드·`studio --no-browser` 기동/종료 테스트를 추가한다.

### 1.7 [P2] 대형 시각화·엔진 모듈의 낮은 응집도와 100줄 이상 긴 함수

- **근거**:
  - `src/moniac/viz/sketch.py` (1,584줄): `Layout` 클래스 848줄(`L256-1103`, `_chain` 106줄, `_draw_links` 126줄), `render()` 211줄(`L1143-1353`)을 포함해 텍스트 측정·기하 계산·배치·SVG 렌더링·모형 그래프 추출·파일 입출력·CLD 어댑터가 한 파일에 공존한다.
  - `src/moniac/viz/studio.py` (415줄): 상태 직렬화(`state` 110줄), 레이아웃 파일 저장, HTTP 서버 핸들러(`_handler` 76줄)가 혼재한다.
  - `src/moniac/viz/studio_static/studio.js` (1,240줄 단일 IIFE): API 호출, 캔버스 팬/줌/드래그, 자체 SVG 차트(`chart` 80줄), 사이드 패널 템플릿(`drawPanel` 84줄), 시간 재생 루프가 한 파일에 결합돼 있다.
  - 기타 100줄 초과 함수: `src/moniac/analysis/calibration.py:71` (`calibrate` 157줄), `src/moniac/io/vensim.py:65` (`read_vensim` 119줄), `src/moniac/core/compiler.py:267` (`_stateful` 118줄), `src/moniac/analysis/optimize.py:216` (`backcast` 104줄).
- **수정 방안**:
  - `viz/sketch.py`를 `viz/sketch/` 패키지(`geometry.py`, `layout.py`, `render.py`, `storage.py`, `cld.py`)로 분할하고 기존 공개 심볼은 `viz/sketch/__init__.py`에서 다시 공개한다.
  - `studio.js`는 번들러 없이 브라우저 표준 ES 모듈(`<script type="module">`)로 `api.js`, `chart.js`, `panel.js`, `canvas.js`로 나눈다.
  - `compiler.py:_stateful()`은 내장 함수별 작은 확장기 테이블로, `calibration.py:calibrate()`는 목적함수 구성과 솔버 실행으로 분리한다.

### 1.8 [P2] 생성 스크립트의 본문·코드 결합과 `studio.js` 브라우저 회귀 테스트 부재

- **근거**:
  - `scripts/make_notebooks.py` (784줄), `scripts/make_gallery.py` (557줄)
  - `tests/test_studio.py:123-129` (`node --check` 구문 확인만 수행)
- **문제**:
  - `make_notebooks.py`와 `make_gallery.py`는 한·영 설명 본문을 파이썬 코드 안의 대형 문자열 리터럴로 직접 들고 있어, 오탈자 교정·번역 리뷰·문서 변경 비교(diff)가 번거롭다.
  - `studio.js`가 1,240줄 규모로 커졌지만 슬라이더 스냅, 시계열 스케일링, 루프 하이라이트, 드래그 저장 같은 핵심 UI 흐름을 검증하는 브라우저 자동 테스트가 없다.
- **수정 방안**:
  - 실습 노트북과 갤러리의 한·영 산문 텍스트를 YAML 또는 마크다운 원고 파일로 분리하고, 스크립트는 실행과 이미지·노트북 조립만 맡도록 정리한다.
  - 0.2 이후 `studio.js`의 순수 함수(`fmt`, `pct`, `niceTicks`, `snap`, `pathOf`)는 `node --test` 단위 테스트로, 주요 인터랙션은 경량 헤드리스 브라우저 테스트로 회귀를 막는다.

---

## 2. PyPI 배포 준비 상태 (`pip` 및 `uv` / `uvx`)

### 2.1 [P0] `pyproject.toml` 메타데이터 누락, 빌드 백엔드 하한 및 버전 분산

- **근거**:
  - `pyproject.toml:2` (`requires = ["hatchling>=1.24"]`), `pyproject.toml:11-12` (`license = "MIT"`, `license-files = ["LICENSE"]`)
  - `pyproject.toml:13` (`authors = [{ name = "moniac contributors" }]`)
  - `pyproject.toml:62-63` (`[project.urls]` 미작성)
  - `src/moniac/_version.py:1` (`0.1.0.dev0`), `CITATION.cff:11` (`0.1.0.dev0`), `README.md:8` (`0.1.0.dev0`), `README.ko.md:8` (`0.1.0.dev0`)
- **문제**:
  - `[project.urls]`가 비어 있으면 PyPI 프로젝트 좌측 사이드바에 Homepage, Documentation, Source, Issues, Changelog 링크가 하나도 나타나지 않는다. 오픈소스 패키지의 신뢰도와 문제 제보 경로에 직접적인 타격을 준다.
  - `pyproject.toml:11-12`는 PEP 639의 SPDX 문자열(`license = "MIT"`)과 `license-files` 목록을 쓰는데, 이 문법의 안정 지원은 `hatchling>=1.27`부터다. `hatchling>=1.24`로 두면 구버전 hatchling이 캐시된 빌드 환경에서 메타데이터 오류가 날 수 있다.
  - 버전 문자열 `0.1.0.dev0`이 `_version.py`, `CITATION.cff`, `README.md`, `README.ko.md` 네 군데에 흩어져 있다. `release.yml:23-27`은 `_version.py`와 git 태그만 대조하므로, 첫 `v0.1.0` 배포 시 `CITATION.cff`와 README에 `0.1.0.dev0`이 남기 쉽다.
- **수정 방안**:
  - 공개 GitHub 저장소 확정 즉시 `[project.urls]`에 `Homepage`, `Documentation`, `Repository`, `Issues`, `Changelog`를 채우고, `authors`나 `maintainers`에 대표 유지자 정보(또는 공식 프로젝트 연락처)를 적는다.
  - `pyproject.toml:2`를 `requires = ["hatchling>=1.27"]`로 올린다.
  - `v0.1.0` 태그 전에 `_version.py`, `CITATION.cff`, `CHANGELOG.md`를 `0.1.0`으로 맞추고, `README.md`·`README.ko.md`에서는 수동 버전 표기를 제거해 PyPI 배지로 대체한다.

### 2.2 [P0] PyPI에서 깨지는 `README.md` 이미지·링크와 휠에 없는 첫 CLI 예시

- **근거**:
  - `README.md:89` (`docs/en/assets/gallery/02_debt_rates.png`), `README.md:115` (`docs/en/assets/studio.png`)
  - `README.md:8,92,287-291,304-305` (상대 경로 링크 11건: `README.ko.md`, `docs/en/gallery.md`, `examples/en`, `examples/ko`, `docs/en`, `docs/ko`, `docs/blueprint/blueprint.ko.md`, `docs/blueprint/tasks/README.md`, `CONTRIBUTING.md`, `CITATION.cff`)
  - `README.md:49-50` (`moniac is not on PyPI yet. Until the first release, install from a clone with pip install -e ".[all]".`)
  - `README.md:111-112` (`moniac studio examples/household_debt.md`가 `moniac studio solow_growth`보다 먼저 제시됨)
  - 휠(60개 파일)·sdist(76개 파일) 점검 결과: `moniac/library/models/*.md`(11개)와 `moniac/viz/studio_static/*`(3개)는 휠에 정상 포함되지만 `examples/`는 휠과 sdist 모두에 미포함
- **문제**:
  - `pyproject.toml:9`는 `readme = "README.md"`로 PyPI 상세 설명을 생성한다. PyPI는 상대 경로 이미지와 상대 파일 링크를 해석하지 못하므로, 현재 상태 그대로 올리면 그림 2장이 전부 깨지고 본문 링크 11개가 모두 404를 낸다.
  - PyPI 페이지에 `"moniac is not on PyPI yet"` 문구가 남아 있으면 사용자가 혼란을 겪는다.
  - `pip install moniac` 또는 `uvx moniac studio ...`로 설치한 사용자가 README의 첫 터미널 명령(`moniac studio examples/household_debt.md`)을 복사해 실행하면 로컬에 `examples/household_debt.md`가 없어 즉시 실패한다.
- **수정 방안**:
  - `README.md`의 이미지는 `https://raw.githubusercontent.com/<org>/<repo>/main/docs/en/assets/...` 절대 URL로, 상대 링크 11건은 GitHub 저장소 또는 GitHub Pages 절대 URL로 교체한다(`README.ko.md`도 일관되게 정리).
  - `"not on PyPI yet"` 문구를 삭제하고, `uv add moniac`과 `uvx moniac studio solow_growth` 명령을 함께 안내한다.
  - 스튜디오 CLI 예시는 설치 직후 어떤 폴더에서나 동작하는 `moniac studio solow_growth`를 첫 줄에 두고, 로컬 파일 열기(`moniac studio my_model.md`)를 둘째 줄로 내린다.

### 2.3 [P1] 의존성 최소 버전 미검증, 릴리스 워크플로 보강, sdist·리소스 로딩 개선

- **근거**:
  - `pyproject.toml:44-50` (`numpy>=1.24`, `pandas>=2.0`, `scipy>=1.10`, `matplotlib>=3.7`, `pyyaml>=6.0`)
  - `pyproject.toml:72` (`sdist` 포함 목록에 `/CITATION.cff` 누락)
  - `.github/workflows/release.yml:23,28-31,45` (`sed` 버전 추출, `upload-artifact@v7` vs `download-artifact@v8` 버전 불일치, 휠 설치 스모크 테스트·TestPyPI 경로·GitHub Release 생성 부재)
  - `src/moniac/library/__init__.py:18,22,26` (`Path(__file__).parent / "models"` 직접 접근, 반면 `viz/studio.py:334`는 `importlib.resources.files` 사용)
- **문제**:
  - `pyproject.toml`에 선언한 의존성 하한이 실제로 테스트를 통과하는지 CI에서 검증하지 않는다(`T02` 항목). 특히 `numpy 1.24`는 Python 3.12 이상을 지원하지 않고, 실제 코드가 pandas 2.0이나 scipy 1.10 API에서 깨지지 않는지 확인이 필요하다.
  - `release.yml`은 `upload-artifact@v7`과 `download-artifact@v8`의 메이저 버전이 어긋나 있고, 빌드한 휠을 소스 트리 밖에서 설치해 `moniac list`나 `studio_static` 로딩이 깨지지 않는지 검증하는 단계가 없다.
  - sdist에 `CITATION.cff`가 빠졌고, `library/__init__.py`가 `importlib.resources` 대신 `__file__` 경로에 의존해 패키지 내부 리소스 접근 방식이 통일되지 않았다.
- **수정 방안**:
  - `ci.yml`에 `uv run --python 3.11 --resolution lowest-direct --extra dev pytest` 작업을 추가해 실제 동작하는 최소 버전을 확정한다.
  - `release.yml`에서 `upload-artifact`와 `download-artifact` 버전을 통일하고, `uv build` 직후 임시 폴더에서 `uvx --from dist/*.whl moniac list`와 `python -c "import moniac; assert moniac.load('solow_growth').check() == []"` 스모크 테스트를 넣는다. `workflow_dispatch` 기반 TestPyPI 사전 배포 분기와 태그 릴리스 시 GitHub Release 자동 생성도 추가한다.
  - `pyproject.toml:72`의 sdist `include`에 `"/CITATION.cff"`를 더하고, `library/__init__.py`를 `importlib.resources.files("moniac.library").joinpath("models")`로 통일한다.

---

## 3. GitHub Pages 문서 사이트

### 3.1 [P0] `site_url` 미설정, 루트 언어 전환 링크 404 및 `.cache/` `.gitignore` 누락

- **근거**:
  - `mkdocs.yml:8-9,55-62` 및 `mkdocs.ko.yml:8-9,55-62`
  - `site/sitemap.xml:1-3` (빈 `<urlset></urlset>`)
  - `site/index.html`, `site/getting-started/index.html`, `site/ko/getting-started/index.html` (모든 페이지의 언어 전환 링크가 `href="/"` 및 `href="/ko/"`로 고정)
  - `.gitignore:1-22` (루트의 Zensical `.cache/` 디렉터리 17개 파일 미제외)
- **문제**:
  - 두 Zensical 사이트를 하나의 GitHub Pages에 올리는 구조(`site/`에 영문, `site/ko/`에 한국어) 자체는 빌드 순서(`mkdocs.yml` → `mkdocs.ko.yml`) 덕분에 동작한다. 그러나 `site_url`이 주석 처리돼 있어 `sitemap.xml`이 비어 있고 `<link rel="canonical">`도 생성되지 않는다.
  - 더 심각한 점은 `extra.alternate`의 `link: /`와 `link: /ko/`다. 커스텀 도메인이 아닌 일반 GitHub Pages 주소(`https://<org>.github.io/<repo>/`)에 배포하면 언어 전환 버튼을 누를 때 `https://<org>.github.io/ko/`로 이동해 즉시 404가 난다. 또한 어느 하위 페이지(`/getting-started/`)에서 언어를 바꿔도 같은 페이지(`/ko/getting-started/`)가 아니라 홈으로 튕긴다.
  - Zensical 실행 시 루트에 `.cache/`(17개 파일)가 생기는데 `.gitignore`에 없어 초기 커밋에 그대로 포함될 위험이 있다.
- **수정 방안**:
  - 저장소 이름 확정 후 `mkdocs.yml`에 `site_url: https://<org>.github.io/<repo>/`, `mkdocs.ko.yml`에 `site_url: https://<org>.github.io/<repo>/ko/`를 설정하고, `extra.alternate` 링크에 저장소 경로(`/<repo>/`, `/<repo>/ko/`)를 붙인다.
  - 두 언어의 파일 이름이 동일하므로(`docs/en/*.md`와 `docs/ko/*.md` 1:1 대응), 작은 정적 스크립트나 테마 오버라이드로 현재 경로를 유지하며 `/ko/` 접두사만 토글하도록 하면 `T01` 완료 조건(같은 페이지 간 언어 이동)을 충족한다.
  - `.gitignore`에 `.cache/`를 추가한다.

### 3.2 [P1] `docs.yml`의 `zensical` 버전 미고정과 통합 사이트맵·404 처리

- **근거**:
  - `.github/workflows/docs.yml:22-25` (`uvx zensical build --strict -f mkdocs.yml` 및 `-f mkdocs.ko.yml`)
  - `pyproject.toml:60` (`docs = ["zensical>=0.1", "nbconvert>=7.16"]`)
  - `site/sitemap.xml` vs `site/ko/sitemap.xml`, `site/404.html` vs `site/ko/404.html`
- **문제**:
  - `docs.yml`이 `pyproject.toml`의 `docs` extra 대신 `uvx zensical`을 버전 지정 없이 호출한다. Zensical은 0.1.x 초기 버전이므로 업스트림 변경이 들어오면 문서 배포가 예고 없이 깨질 수 있다.
  - 영문과 한국어를 따로 빌드하므로 루트 `site/sitemap.xml`에는 영문 URL만 들어가고 한국어 URL은 `site/ko/sitemap.xml`에 분리된다. 검색엔진 수집기는 기본적으로 루트 `sitemap.xml`만 읽는다.
- **수정 방안**:
  - `pyproject.toml:60`의 `zensical` 버전을 `zensical>=0.1,<0.2`처럼 상한 고정하고, `docs.yml`은 `uv run --extra docs python scripts/build_docs.py`(`T01`)를 호출하도록 일원화한다.
  - `build_docs.py` 마지막 단계에서 `site/sitemap.xml`과 `site/ko/sitemap.xml`을 하나의 sitemap으로 병합(또는 sitemap index 생성)해 두 언어 페이지가 모두 색인되게 한다.

### 3.3 [P1] API 레퍼런스 부재, Diátaxis 정보 구조 공백 및 오래된 CLD 설명

- **근거**:
  - `mkdocs.yml:32-39`, `mkdocs.ko.yml:32-39` (전체 7개 페이지: Home, Getting started, The language, Model library, Practice guides, Gallery, Roadmap)
  - `docs/en/language.md:183`, `docs/ko/language.md:184` (인과지도 `diagram()`이 여전히 Mermaid로 그린다고 서술했으나 실제 기본값은 SVG `sketch`이며 `docs/en/gallery.md:97-111`도 SVG를 출력한다)
  - `docs/blueprint/blueprint.ko.md:112-116` (킨 모형에서 고정 간격 RK4가 결론을 뒤집어 적응형 적분기를 도입한 핵심 수치 해석 교훈이 문서 사이트에 없음)
- **문제**:
  - Diátaxis 4분면(Tutorials, How-to guides, Reference, Explanation)으로 보면 입문(`getting-started.md`)과 문법·모형 목록(`language.md`, `library.md`)은 잘 갖췄지만, **Python API 레퍼런스**와 **CLI 레퍼런스**가 아예 없다. `Model.run()`, `Ensemble`, `calibrate()`, `optimize()`, `backcast()`, `DecisionGame`, `mn.data.*`, `mn.llm.*`의 인자와 반환형을 문서 사이트에서 찾을 수 없다.
  - 실무 학습자가 바로 찾는 **How-to 가이드**(ECOS/KOSIS API 키 설정과 한국 자료 보정, Vensim `.mdl` 이식 체크리스트, 수업용 의사결정 게임 운영, 자주 겪는 오류 해결)와 **Explanation**(왜 텍스트 SD인가, 오일러 vs RK4 vs 적응형 적분기 선택 기준과 수치 안정성, 루프 극성의 수치 판별 원리)이 빠져 있다.
  - `docs/{en,ko}/language.md`의 인과지도 절이 과거 Mermaid 기본값 시점 문장을 유지해 `gallery.md`와 충돌한다.
- **수정 방안**:
  - `T01` 범위대로 공개 모듈별 Python API 레퍼런스(Zensical의 `mkdocstrings` 지원 여부 확인 후 미지원 시 `inspect` 기반 마크다운 자동 생성)와 `moniac` CLI 레퍼런스를 추가한다.
  - 네비게이션을 `Learn(시작하기·실습 가이드)`, `How-to(데이터와 보정·적분기 선택·Vensim 이식·의사결정 게임)`, `Reference(모형 언어·Python API·CLI·모형 라이브러리)`, `Gallery` 축으로 재편한다.
  - `docs/en/language.md:183`과 `docs/ko/language.md:184`를 SVG 기본 출력 및 `style="mermaid"` 선택으로 바로잡는다.

### 3.4 [P1] 실습 노트북의 웹 열람 불가 및 라이브러리 페이지 미리보기 부족

- **근거**:
  - `docs/en/guides.md:1-58`, `docs/ko/guides.md` (실습 1~3의 요약 표와 `jupyter lab examples/en` 실행 명령만 안내; 웹에서 노트북 내용·그래프 열람 불가)
  - `docs/en/library.md:1-185`, `scripts/gen_library_docs.py:83-102` (각 모형의 제목·설명·사고실험·출처만 출력; 실제 SD-Markdown 방정식이나 저량-유량도 SVG 미리보기 없음)
- **문제**:
  - `gallery.md`는 12개 그래프·구조도와 스튜디오 화면을 웹에서 바로 보여 주지만, 핵심 학습 자산인 실습 노트북 3쌍(`examples/{en,ko}/*.ipynb`)은 로컬에 저장소를 내려받아 JupyterLab을 띄워야만 읽을 수 있다. 첫 방문 학습자는 설치 전에 실습 수준과 내용을 확인할 방법이 없다.
  - `library.md`도 11개 경제 모형의 문장 설명만 나열해, 경제학자가 가장 궁금해하는 "방정식이 몇 줄이고 어떤 피드백 구조인가"를 페이지 안에서 바로 확인할 수 없다.
- **수정 방안**:
  - `T01` 계획대로 `nbconvert`를 써서 `examples/{en,ko}/*.ipynb`를 마크다운과 이미지로 변환해 `docs/{en,ko}/guides/` 하위 페이지로 게시하고, 각 페이지 상단에 `.ipynb` 다운로드·GitHub 열기 링크와 `widget` 셀(실행 커널 필요) 안내를 붙인다.
  - `scripts/gen_library_docs.py`가 각 모형의 저량-유량도 SVG 썸네일(또는 `??? note "SD-Markdown 원문"` 접이식 코드 블록)과 `moniac studio <id>` 한 줄 실행 명령을 함께 출력하도록 확장한다.

---

## 4. 오픈소스 첫 화면으로서의 README

*(검토 기준: 2026-12-15 16:49:27 판본 `README.md` 309줄, `README.ko.md` 291줄)*

### 4.1 [P1] 첫 화면(Above the fold) 시각적 훅·배지·`uv`/`uvx` 빠른 시작 부재

- **근거**:
  - `README.md:1-50` (상단 50줄이 소개 1단락 + 11개 불릿 목록 29줄 + 설치 블록으로 채워짐; 첫 그래프는 89줄, 스튜디오 화면은 115줄에 등장)
  - `README.md:40-48` (`pip install`만 안내하고 `uv add moniac`, `uvx moniac studio solow_growth` 누락)
  - `README.md:1-10` (PyPI 버전, 지원 Python 버전, CI 상태, 문서 사이트, 라이선스 배지 없음)
- **문제**:
  - `ruff`, `polars`, `marimo`, `altair`, `pydantic` 같은 대표 파이썬 오픈소스 패키지는 첫 화면(스크롤 없이 보이는 상단 25~35줄)에서 "무엇을 하는 도구인가 + 핵심 신뢰 배지 + 눈길을 끄는 대표 그림/GIF 1장 + 복사해 바로 실행하는 3줄 설치·실행 명령"을 보여 준다.
  - 현재 `README.md`는 11개 불릿이 길게 펼쳐져 핵심 차별점(텍스트 SD 모형 + Vensim 표기법 SVG + 로컬 브라우저 스튜디오)이 시각적으로 전달되기 전에 방문자가 이탈하기 쉽다. 특히 소유자가 목표로 삼은 `uv add moniac`과 설치 없이 10초 만에 써 보는 `uvx moniac studio solow_growth`가 빠져 있다.
- **수정 방안**:
  - README 상단 순서를 다음처럼 재구성한다.
    1. 제목, 한 문장 가치 제안, 핵심 배지 5종(PyPI, Python 3.11+, CI, Docs, MIT License) + `[한국어 README]`·`[Documentation]` 링크.
    2. 대표 시각자료 1장: `studio.png`(또는 10줄 가계 부채 코드 + 결과 그래프/구조도 2단 이미지)를 상단 바로 아래에 배치.
    3. 30초 빠른 시작: `uvx moniac studio solow_growth`(설치 없이 바로 체험)와 `pip install moniac` / `uv add moniac`.
    4. 10줄 첫 모형 코드와 결과 그래프(현재 52~90줄의 가계 부채 예제는 설득력이 매우 높으므로 유지).

### 4.2 [P1] 본문 길이 과다(309줄), 문서 사이트와의 중복 및 생소한 내부 도구 안내

- **근거**:
  - `README.md:117-283` (전체 309줄의 절반 이상이 문법 전체 표, 11개 라이브러리 전체 카탈로그, 의사결정 게임·데이터·보정·몬테카를로·최적화·백캐스팅·Vensim·Claude·한국어·Jupyter 코드 블록을 한 페이지에 모두 수록)
  - `README.md:290-291` (개발 청사진 `docs/blueprint/blueprint.ko.md`와 내부 에이전트 작업 명세 `docs/blueprint/tasks/README.md` 링크를 사용자용 문서 목록에 배치)
  - `README.md:258-260`, `README.ko.md:258-260` (`Sign in with ant auth login or set ANTHROPIC_API_KEY`)
- **문제**:
  - README가 언어 레퍼런스와 모형 카탈로그, API 튜토리얼 역할까지 떠안아 309줄에 달한다. 처음 방문한 경제학자나 개발자는 어디부터 따라 해야 할지 부담을 느끼고, 향후 기능이나 모형이 늘 때마다 README와 문서 사이트를 이중 관리해야 한다.
  - `docs/blueprint/tasks/README.md` 같은 내부 오케스트레이션 작업 명세는 일반 사용자보다 기여자용 문서(`CONTRIBUTING.md`)에 어울린다.
  - `ant auth login`은 일반 파이썬·Anthropic SDK 사용자에게 익숙하지 않은 명령이므로 설명 없이 적으면 무엇을 설치해야 하는지 혼란을 준다.
- **수정 방안**:
  - README를 150줄 안팎의 관문 문서로 줄인다. 핵심 기능은 4~5개 축(텍스트 모형·구조 분석·경제 모형 라이브러리·데이터 보정과 정책 분석·스튜디오와 의사결정 게임)으로 요약하고, 상세 문법 표·11개 모형 표·보정/최적화/LLM 전체 예제는 문서 사이트의 해당 페이지 링크로 연결한다.
  - `blueprint.ko.md`와 `tasks/README.md` 링크는 `CONTRIBUTING.md`로 옮긴다.
  - `README.md:259`·`README.ko.md:259`의 인증 안내는 표준 환경 변수 `ANTHROPIC_API_KEY` 중심으로 적는다.

---

## 유지할 강점

이미 완성도가 높아 앞으로도 지켜야 할 설계와 구현은 다음과 같다.

1. **탑레벨 순환 임포트 0건과 선택 의존성 격리**: `IPython`, `ipywidgets`, `anthropic`, `matplotlib`, `scipy`가 모두 함수 내부에서 지연 임포트된다. 핵심 시뮬레이션과 `moniac studio`가 추가 패키지나 GUI 백엔드 없이 가볍게 구동된다.
2. **AST 허용 목록 컴파일러와 코드 가시성**: `src/moniac/core/expr.py`와 `src/moniac/core/compiler.py`가 수식을 `ast.parse(..., mode="eval")`로 검증해 벡터화 NumPy 코드로 컴파일하고, `m.source()`로 생성 코드를 학습자에게 그대로 보여 준다.
3. **논문 재현 테스트와 문서 예제 동기화 장치**: `tests/test_library.py`가 솔로 황금률, 굿윈 제1적분 보존, 킨-민스키 분기 등 11개 경제 모형의 논문·해석해 결과를 수치로 고정하고, `tests/test_docs_examples.py`가 README·문서 코드 블록과 `library.md`·`gallery.md`의 최신 상태를 자동 검증한다.
4. **한·영 동등 지원 체계**: `src/moniac/i18n.py`의 메시지·단위 변환(`unit_text`), 한글 글꼴 자동 대체(`viz/style.py`), 단일 소스에서 한·영 노트북과 갤러리를 함께 생성하는 구조(`scripts/make_notebooks.py`, `scripts/make_gallery.py`)가 일관되다.
5. **무빌드·오프라인 로컬 스튜디오와 프런트엔드 이스케이핑**: `src/moniac/viz/studio.py`와 `studio_static/`이 외부 CDN이나 JS 빌드 도구 없이 Vensim SyntheSim 수준의 실시간 탐색을 제공하며, `studio.js:46`의 `esc()`로 동적 HTML 삽입을 일관되게 처리했다.
6. **플러그인 없는 문서 구성과 신뢰 게시 기반 릴리스 뼈대**: `mkdocs.yml`·`mkdocs.ko.yml`이 외부 플러그인에 묶이지 않아 Zensical과 Material for MkDocs 사이에서 이식성이 높고, `.github/workflows/ci.yml`의 3개 OS·Python 3.11–3.14 매트릭스와 `.github/workflows/release.yml`의 PyPI 신뢰 게시(OIDC) 구성이 탄탄하다.
