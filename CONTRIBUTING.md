# Contributing to moniac

Thank you for helping. Contributions of every size are welcome: a fixed typo, a
translation, a replicated paper, a new data connector. [한국어 안내는 아래에 있다.](#한국어)

## Set up

```bash
git clone <repository-url> && cd moniac
uv venv && uv pip install -e ".[dev,all]"     # or: python -m venv .venv && pip install -e ".[dev,all]"
pytest                                        # unit tests, library replications, README examples
ruff check src tests && ruff format src tests
MONIAC_NETWORK_TESTS=1 pytest -m network      # optional: live data connectors
```

## Where things live

| Path | Contents |
|---|---|
| `src/moniac/dsl/` | The SD-Markdown parser, writer and causal-loop-diagram reader |
| `src/moniac/core/` | Elements, compiler, integrators, results, units |
| `src/moniac/analysis/` | Loops, equilibrium, sensitivity, calibration, optimisation, validation |
| `src/moniac/experiment/` | Thought experiments, the step-by-step simulator, decision games |
| `src/moniac/library/models/` | The model library, one Markdown file per model |
| `src/moniac/data/`, `io/`, `viz/`, `llm.py` | Data connectors, Vensim import, charts and diagrams, Claude helpers |
| `examples/en`, `examples/ko` | Practice notebooks in both languages, generated and run by `scripts/make_notebooks.py` |
| `examples/household_debt.md` | A model file in both languages, used in the READMEs with `moniac studio` |
| `docs/` | Documentation source, the development blueprint and task specifications |
| `scripts/` | `make_notebooks.py` (practice notebooks), `make_gallery.py` (gallery pages and images), `make_studio_screenshot.py` (studio pictures, needs Chrome), `gen_library_docs.py` (library pages) and `gen_api_docs.py` (API reference) |

## Adding a model to the library

A library model is a teaching and research artefact, so it carries more than equations:

1. Front matter with `title` and `description` in both `en` and `ko`, `labels` for every
   stock and the main variables in both languages, `references` with DOIs where they
   exist, and at least one thought experiment whose `question` is written in both
   languages.
2. Short prose in both languages that states what the model shows, with the numbers the
   reader will see.
3. A test in `tests/test_library.py` that checks a published or analytic result: a
   closed form, a steady state, a conserved quantity, or a figure from the source.
4. `mn.load(name).check()` returns no warnings and the model runs without warnings.

## Changing the language or the engine

Every change to the parser or the compiler needs a test. Generated code must stay inside
the AST whitelist in `core/expr.py`: models are text that people share, so evaluating
them must never reach Python builtins, attributes or imports.

## Charts, the gallery and the notebooks

Charts follow the rules in `viz/plot.py` and `viz/style.py`: one y-axis per panel (series
in different units get small multiples), palette colours in a fixed order, a legend for two
or more series and end labels for up to four. After changing a chart or an example, run
`python scripts/make_gallery.py` and `python scripts/make_notebooks.py`, which rewrite the
gallery pages and run the notebooks; the tests fail when the gallery pages are stale.
Notebook cells that show sliders or games get the `widget` tag, so their outputs are not
saved: widgets only work in a live kernel.

Diagrams come from `viz/sketch.py` (layout and SVG) and the studio from `viz/studio.py`
with its page in `viz/studio_static/` (plain HTML, CSS and JavaScript, no build step and no
files from the network). The gallery check also compares the diagram SVGs, which do not
depend on fonts, so a change to the layout means running `make_gallery.py` again. After
changing the studio page, run `node --check src/moniac/viz/studio_static/studio.js` and
`python scripts/make_studio_screenshot.py` to refresh the picture and the animation in
the docs (`studio.png` and `studio.gif`; add `--no-gif` for the picture alone).

## Docstrings and the API reference

The API reference is generated from the docstrings. `scripts/gen_api_docs.py` writes the
index by task (`docs/en/reference.md`, `docs/ko/reference.md`), one page of entries per
part of the API (`docs/*/reference/`) and the command-line page (`docs/*/cli.md`); the
entry pages hold mkdocstrings directives, so the build renders the current signatures and
docstrings. A new public function needs a docstring and an entry in `SECTIONS` in
`scripts/gen_api_docs.py`, and a new option of the `moniac` command needs its Korean help
text in `CLI` there; after adding one, or changing the first paragraph of a docstring, run
`python scripts/gen_api_docs.py`. Docstrings use the numpy style (`Parameters`,
`Returns`, `Attributes` with `name:` entries) and ``double backticks`` for code; roles
such as ``:class:`~moniac.Model``` become links (`scripts/griffe_moniac.py`). The tests
fail when the pages are stale.

## Building the documentation

```bash
uv run --extra docs python scripts/build_docs.py              # both sites, into site/
uv run --extra docs python scripts/build_docs.py --notebooks  # only the notebook pages,
uv run --extra docs zensical serve -f mkdocs.yml              # then a live preview
```

`build_docs.py` turns the practice notebooks into pages (`docs/*/guides/`, generated and
not committed), checks that `docs/en` and `docs/ko` have the same pages and that every
page is in the `nav` of `mkdocs.yml` and `mkdocs.ko.yml`, builds both sites with
`--strict`, writes one sitemap for both languages and checks that the language selector
of every page leads to the same page in the other language. A new page therefore goes
into both folders under the same file name and into both navs.

## Releasing

1. Set the version in `src/moniac/_version.py` and `CITATION.cff` (a test checks that they
   match) and move the "Unreleased" entries of `CHANGELOG.md` under the new version.
2. Run the Release workflow by hand to publish to TestPyPI, then try
   `uv pip install --index-url https://test.pypi.org/simple/ --extra-index-url https://pypi.org/simple/ moniac`.
3. Push the tag, for example `git tag v0.1.0 && git push origin v0.1.0`. The workflow checks
   the tag against the version, runs the tests, installs the wheel outside the source tree,
   publishes to PyPI through trusted publishing and creates the GitHub release.

## Translations and writing

User-visible strings live in `src/moniac/i18n.py` with an English and a Korean entry.
Korean text uses the plain written style (한다체) and the standard Korean system dynamics
terms: 저량 (stock), 유량 (flow), 보조변수 (auxiliary), 피드백 루프, 강화 루프, 균형 루프,
인과지도 (causal loop diagram). The English and Korean notebooks in `examples/` should
teach the same steps.

## Pull requests

Keep pull requests focused, add an entry under "Unreleased" in `CHANGELOG.md`, and make
sure `pytest` and `ruff` pass. Please follow the
[Contributor Covenant](https://www.contributor-covenant.org/version/2/1/code_of_conduct/)
in all project spaces.

The pull-request template lists the checks. CI also fails when the tests cover less than
83% of the code or less than 50% of any module, when the tests fail with the lowest
versions that `pyproject.toml` allows, and when a relative link or image in the
documentation does not resolve (`python scripts/check_links.py`). `uvx pre-commit install`
runs ruff and the link check before every commit.

## 한국어

기여는 크기와 상관없이 환영한다. 오탈자 수정, 번역, 논문 재현, 새 데이터 연결 모두 좋다.

- 개발 환경은 위의 "Set up" 명령으로 만든다. `pytest`와 `ruff`가 통과해야 한다.
- 라이브러리 모형에는 영어와 한국어로 쓴 제목, 설명, 변수 이름표, 사고실험 질문이 있어야 한다.
  출처에는 가능하면 DOI를 붙인다.
- 모형마다 논문이나 해석해의 결과를 확인하는 테스트를 `tests/test_library.py`에 더한다.
- 한국어 문장은 한다체로 쓰고, 저량·유량·보조변수·강화 루프·균형 루프·인과지도처럼
  국내 시스템 다이내믹스 교재에서 쓰는 용어를 따른다.
- 그래프나 예제를 바꾸면 `python scripts/make_gallery.py`와 `python scripts/make_notebooks.py`를
  다시 실행한다. 시각화 예제 페이지가 코드와 어긋나면 테스트가 실패한다.
- 구조도 배치(`viz/sketch.py`)를 바꾸면 시각화 예제의 SVG도 다시 만들어야 한다. 스튜디오 화면
  (`viz/studio_static/`)을 바꾸면 `python scripts/make_studio_screenshot.py`로 문서의 화면 그림을
  새로 찍는다. 정지 화면(`studio.png`)과 README의 움직이는 그림(`studio.gif`)을 함께 만들며,
  Chrome이 필요하다.
- 배포할 때는 `_version.py`와 `CITATION.cff`의 버전을 함께 올리고(테스트가 두 값을 비교한다),
  Release 워크플로를 손으로 실행해 TestPyPI에서 먼저 설치해 본 뒤 `v0.1.0` 같은 태그를 올린다.
- 공개 함수를 더하거나 docstring의 첫 문단을 바꾸면 `python scripts/gen_api_docs.py`로 API
  레퍼런스를 다시 만든다. 새 공개 함수는 docstring이 있어야 하고 스크립트의 `SECTIONS`에도
  넣어야 한다. `moniac` 명령에 옵션을 더하면 같은 스크립트의 `CLI`에 한국어 도움말도 적는다.
- 문서 사이트는 `uv run --extra docs python scripts/build_docs.py`로 만든다. 이 스크립트는 실습
  노트북을 페이지로 바꾸고, `docs/en`과 `docs/ko`의 페이지 이름이 같은지와 모든 페이지가 두
  설정 파일의 `nav`에 있는지 확인한 뒤 두 사이트를 `--strict`로 빌드한다. 새 페이지는 두 언어
  폴더에 같은 이름으로 만들고 두 `nav`에 모두 넣는다.
- 변경 사항은 `CHANGELOG.md`의 "Unreleased" 아래에 적는다.
- 풀 리퀘스트 양식에 점검 목록이 있다. 테스트 커버리지가 전체 83%나 모듈별 50%보다 낮으면
  CI가 실패한다. `pyproject.toml`이 허용하는 가장 낮은 버전에서 테스트가 실패하거나 문서의
  상대 링크가 깨져도(`python scripts/check_links.py`) 마찬가지다. `uvx pre-commit install`을
  한 번 실행해 두면 커밋할 때마다 ruff와 링크 검사가 먼저 돈다.
