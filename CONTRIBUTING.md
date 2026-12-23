# Contributing to moniac

Thank you for helping. Contributions of every size are welcome: a fixed typo, a
translation, a replicated paper, a new data connector. [한국어 안내는 아래에 있다.](#한국어)

## Set up

```bash
git clone https://github.com/voidmain443/moniac.git && cd moniac
uv venv && uv pip install -e ".[dev,all]"     # or: python -m venv .venv && pip install -e ".[dev,all]"
pytest                                        # unit tests, library replications, README examples
ruff check src tests && ruff format src tests
lint-imports                                  # package layers (see "Package layers" below)
pyright src/moniac/core src/moniac/dsl src/moniac/analysis   # types: no errors allowed here
MONIAC_NETWORK_TESTS=1 pytest -m network      # optional: live data connectors
```

The live tests call each data service once. FRED and KOSIS give every person a key of their
own, so their tests run only when `FRED_API_KEY` and `KOSIS_API_KEY` are set, and CI reads
the two from repository secrets of the same names. A service that is down or turns
programs away makes its test warn and skip; an answer that says the request was wrong
fails it.

On Windows, install Git and uv with winget and run the commands in PowerShell, one per
line. `uv run` creates the environment on its first call:

```powershell
winget install --id Git.Git -e
winget install --id astral-sh.uv -e
git clone https://github.com/voidmain443/moniac.git
cd moniac
uv run --extra dev --extra jupyter pytest
uv run moniac studio bathtub                  # the studio, in the browser
$env:MONIAC_NETWORK_TESTS = "1"               # an environment variable, for this session
uv run --extra dev pytest -m network
```

Charts with Korean text use Malgun Gothic, which comes with Windows. CI runs the tests on
Windows as well as Linux and macOS.

## Where things live

| Path | Contents |
|---|---|
| `src/moniac/dsl/` | The SD-Markdown parser, writer and causal-loop-diagram reader |
| `src/moniac/core/` | Elements, compiler, integrators, results, units |
| `src/moniac/ir/` | The model IR: elements as expression trees, its JSON form and schema |
| `src/moniac/analysis/` | Loops, equilibrium, sensitivity, calibration, optimisation, validation |
| `src/moniac/experiment/` | Thought experiments, the step-by-step simulator, decision games |
| `src/moniac/library/models/` | The model library, one Markdown file per model |
| `src/moniac/patterns/` | The structure catalog: one function per structure, each a module (`mn.Module`) with units and Korean labels |
| `src/moniac/data/`, `io/`, `viz/`, `llm.py` | Data connectors, Vensim and XMILE import, XMILE export, charts and diagrams, Claude helpers |
| `examples/en`, `examples/ko` | Practice notebooks in both languages, generated and run by `scripts/make_notebooks.py` |
| `lite/` | What the JupyterLite site needs besides the notebooks: its settings, the page it opens with, and the Korean font (Nanum Gothic, SIL Open Font License 1.1, in `lite/fonts/` with its licence) that `scripts/build_docs.py` puts into the site's wheel |
| `examples/household_debt.md` | A model file in both languages, used in the READMEs with `moniac studio` |
| `docs/` | Documentation source, the development blueprint and task specifications |
| `scripts/` | `make_notebooks.py` (practice notebooks), `make_gallery.py` (gallery pages and images), `make_studio_screenshot.py` (studio pictures, needs Chrome), `gen_library_docs.py` (library pages), `make_catalog.py` with `catalog_pages.py` (the pages and figures of the structure catalog) and `gen_api_docs.py` (API reference) |

## Package layers

The packages of moniac form layers. A module imports from its own layer and the layers
below it, never from a layer above:

| Layer | Packages | Contents |
|---|---|---|
| 1 (top) | `cli`, `jupyter`, `llm` | The `moniac` command, notebook magics, LLM helpers |
| 2 | `viz` | Charts, diagrams, sliders, the studio |
| 3 | `dsl`, `io`, `data`, `library`, `patterns` | Model files, Vensim and XMILE import and export, data connectors, the model library, the structure catalog |
| 4 | `analysis`, `experiment` | Analyses of a model and experiments with it; neither imports the other |
| 5 | `core` | The engine: elements, compiler, integrators, results |
| 6 | `ir`, `terms` | The model IR, which `core` builds and runs and `dsl` and `io` read and write, and the glossary of SD terms (`mn.glossary`); neither imports the other |
| 7 (bottom) | `errors`, `i18n`, `_version` | Shared by all; `i18n` uses `errors` to shorten the text that a message quotes, and none imports another otherwise |

The contract lives in `pyproject.toml` under `[tool.importlinter]`. CI runs
`lint-imports`, and `tests/test_architecture.py` runs it too and checks that it fails when
`core` imports `viz`. Imports under `if TYPE_CHECKING:` count as well. Inside the package,
import a name from the module that defines it (`from ..core.model import Model`), not
from `moniac`: the root package imports every layer, so `import moniac` in `core` would
reach upwards. A new package or top-level module goes into a layer in the contract;
modules left out are not checked.

### Facades

Some objects of an inner layer offer convenience methods that need an outer one:
`Model.diagram()` draws with `viz`, `Model.loops()` runs `analysis`, `df.sd.plot()` plots
with `viz`. Such a method lives in the package's `_facade.py` as a mixin that the class
inherits, and it does one lazy import and one call, passing its arguments through:

```python
class ModelFacade:
    def loops(self, **kwargs) -> pd.DataFrame:
        """Feedback loops with their polarity (R = reinforcing, B = balancing)."""
        from ..analysis.loops import loops

        return loops(cast("Model", self), **kwargs)
```

The work stays in the outer package; the facade only connects the two. `core`,
`analysis`, `experiment` and `dsl` have one (`core/_facade.py` holds the methods of
`Model`, `Ensemble` and the `.sd` accessor). The contract allows outward imports in
these modules only (`ignore_imports`), and `tests/test_architecture.py` checks that every
facade method keeps the shape above. To add a convenience method: write the function in
the outer package, add a method to the mixin, and run `python scripts/gen_api_docs.py`.
Types from outer layers are imported under `if TYPE_CHECKING:` with
`from __future__ import annotations`, and the mixin uses `cast("Model", self)` where it
passes itself on.

### Code rules

Reviews check these rules:

| Rule | Why |
|---|---|
| Import an outer layer only in the package's `_facade.py` | CI can check the direction of every dependency |
| Do not use a name that starts with an underscore outside its module | A change to internals breaks one module at most |
| Split modules at about 600 lines and functions at about 60 | Reviews and tests stay small |
| New error classes inherit from `MoniacError` | Users catch every moniac error with `except mn.MoniacError` |
| User-visible text lives in `i18n.py`, in English and Korean | The two languages change together |
| Never build a file path from what a model file says (its front matter, for example) | Model files are shared text; in the 1.0 review, front matter `source` and `id` could move the file the studio writes |
| Read a table the user passes in with `core.frames.to_pandas()`, and hand a table out with `return output(table)` (`core.frames`) | Users keep their dataframe library (`mn.options.dataframe`), while moniac's own code always gets pandas: `output()` converts only when the caller is outside moniac |
| A function that draws random numbers takes `rng` and turns it into an int seed with `core.seeding.resolve_rng()` | `rng` means the same everywhere (SPEC 7), and the deprecated `seed` warns in one place |

When another module needs a private helper, give it a public name and a docstring in
the module that owns it (for example `CompiledModel.compile_expr()` and
`Model.invalidate()`). `tests/test_architecture.py` fails on an import of a `_`-prefixed
name from another module; the `_facade` and `_version` modules and dunder names are the
exceptions.

### Types

The public entry points carry type annotations: `moniac.load`, `Model`, `Ensemble`, the
functions of `analysis` and `experiment`, and `viz/plot.py`. CI runs pyright in basic
mode (`[tool.pyright]` in `pyproject.toml`): `core`, `dsl` and `analysis` must have no
errors, and the other packages are reported without failing the build. A new public
function in those three packages needs annotations. Use `assert` or `typing.cast` to
narrow a type, such as the result of `Model.run()`, which is a table for one run and an
`Ensemble` for many, and `# pyright: ignore[rule]` with a reason only where a library's
stubs disagree with a version moniac supports.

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
saved: widgets only work in a live kernel. The first code cell of every notebook (tag
`install`) installs moniac in Google Colab and in JupyterLite and does nothing anywhere
else; it asks for the version in `_version.py` without the patch number or a later one,
so run `make_notebooks.py` again after raising the minor version.

Diagrams come from the package `viz/sketch/`: `text.py` (label widths and SVG text),
`parts.py` (the drawn variables, pipes and links), `geometry.py`, `graph.py` (the links and
loops of a model), `skeleton.py` (stocks, flows and pipes), `layout.py` (sizes and free
places), `routing.py` (links, signs and loop markers), `render.py` (SVG, one function per
kind of element), `store.py` (saved layouts), `sfd.py` and `cld.py` (the two kinds of
diagram) and `result.py`. Other modules import from `moniac.viz.sketch`, not from the
modules inside it. A test keeps every function of the package under 80 lines and every
module under 600. The gallery check also compares the diagram SVGs, which do not depend
on fonts, so a change to the layout means running `make_gallery.py` again.

The studio comes from `viz/studio.py` with its page in `viz/studio_static/`: plain HTML,
CSS and JavaScript modules, with no build step and no files from the network. The page
loads `main.js`, which starts the others (`format.js`, `api.js`, `page.js`, `chart.js`,
`player.js`, `panel.js`, `run.js` and `canvas.js`); a module imports only modules that
come before it in that list, and a new module goes into `SCRIPTS` in `viz/studio.py`. No
module touches the document while it loads, so Node can import each of them:
`package.json` there only tells Node that the files are modules. After changing the page,
run `node --test tests/js/studio.test.mjs` (the pure functions) and
`pytest tests/test_studio.py`, which also opens the page in headless Chrome when Chrome
is installed, and then `python scripts/make_studio_screenshot.py` to refresh the picture
and the animation in the docs (`studio.png` and `studio.gif`; add `--no-gif` for the
picture alone).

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
uv run --extra docs python scripts/build_docs.py --no-lite    # without the JupyterLite site
```

`build_docs.py` turns the practice notebooks into pages (`docs/*/guides/`, generated and
not committed), checks that `docs/en` and `docs/ko` have the same pages and that every
page is in the `nav` of `mkdocs.yml` and `mkdocs.ko.yml`, builds both sites with
`--strict`, writes one sitemap for both languages and checks that the language selector
of every page leads to the same page in the other language. A new page therefore goes
into both folders under the same file name and into both navs.

The last step writes the JupyterLite site into `site/lite/`, where the practice notebooks
run in the browser. It builds a wheel of moniac from the repository, puts the files of
`lite/fonts/` into it as `moniac/viz/fonts/` (a browser kernel has no fonts, and
`viz/style.py` registers the ones it finds there; the wheel on PyPI has none), copies the
notebooks of both languages with `examples/data/` and runs `jupyter lite build`. Pyodide
and its packages are not part of the site: the page loads them from a CDN. To try it,
serve `site/` and open `lite/`:

```bash
python -m http.server --directory site 8000      # then http://127.0.0.1:8000/lite/
uv run --extra dev --extra docs --with playwright playwright install chromium   # once
MONIAC_LITE_TESTS=1 uv run --extra dev --extra docs --with playwright pytest tests/test_lite.py
```

`tests/test_lite.py` opens every notebook in the built site with a browser, runs all of
its cells and fails on an error. It needs the network for Pyodide, so it runs only when
`MONIAC_LITE_TESTS` is set: in CI the `Lite` workflow runs it on `main` and once a week.

## Releasing

Pushing `main` deploys the documentation site, and pushing a version tag publishes to
PyPI. A version that is on PyPI can be withdrawn but never uploaded again, so check
everything before the tag.

1. Set the version in `src/moniac/_version.py` and `CITATION.cff` (a test checks that they
   match) and move the "Unreleased" entries of `CHANGELOG.md` under the new version. Both
   files carry the day of the release; the phase table in `docs/{en,ko}/roadmap.md` carries
   its month. After raising the minor version, run `python scripts/make_notebooks.py`: the
   install cell of the practice notebooks names the version, and a test fails when it is
   behind.
2. Push the commit to a branch and run CI on it by hand, because some failures appear only
   on Windows or Linux: `gh workflow run ci.yml --ref <branch>`.
3. Push the commit to `main`. The site is deployed, and CI runs again.
4. When both have passed, push the tag:

   ```bash
   git tag v0.2.0
   git push origin v0.2.0
   ```

   The Release workflow checks the tag against the version, runs the tests, installs the
   wheel outside the source tree, publishes to PyPI through trusted publishing and creates
   the GitHub release.
5. Install the published version in a fresh environment:
   `uv run --isolated --no-project --with moniac==0.2.0 moniac --version`.

Run by hand, the Release workflow publishes to TestPyPI instead. TestPyPI needs its own
trusted publisher (environment `testpypi`), which is not registered yet. Do not run
`docs.yml` by hand on a branch: it would deploy that branch's site.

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

- 개발 환경은 위의 "Set up" 명령으로 만든다. Windows에서는 PowerShell 명령을 따른다. `pytest`와
  `ruff`가 통과해야 한다.
- 라이브러리 모형에는 영어와 한국어로 쓴 제목, 설명, 변수 이름표, 사고실험 질문이 있어야 한다.
  출처에는 가능하면 DOI를 붙인다.
- 모형마다 논문이나 해석해의 결과를 확인하는 테스트를 `tests/test_library.py`에 더한다.
- 한국어 문장은 한다체로 쓰고, 저량·유량·보조변수·강화 루프·균형 루프·인과지도처럼
  국내 시스템 다이내믹스 교재에서 쓰는 용어를 따른다.
- 그래프나 예제를 바꾸면 `python scripts/make_gallery.py`와 `python scripts/make_notebooks.py`를
  다시 실행한다. 시각화 예제 페이지가 코드와 어긋나면 테스트가 실패한다.
- 구조도 배치(`viz/sketch/` 패키지)를 바꾸면 시각화 예제의 SVG도 다시 만들어야 한다. 이 패키지의
  함수는 80줄, 모듈은 600줄을 넘지 않아야 하며 테스트가 이를 확인한다. 스튜디오 화면
  (`viz/studio_static/`)은 빌드 없이 쓰는 자바스크립트 모듈 아홉 개다. 화면을 바꾸면
  `node --test tests/js/studio.test.mjs`와 `pytest tests/test_studio.py`를 실행하고,
  `python scripts/make_studio_screenshot.py`로 문서의 화면 그림을 새로 찍는다. 정지
  화면(`studio.png`)과 README의 움직이는 그림(`studio.gif`)을 함께 만들며, Chrome이 필요하다.
- 배포할 때는 `_version.py`와 `CITATION.cff`의 버전을 함께 올리고(테스트가 두 값을 비교한다)
  `CHANGELOG.md`에 새 버전 절을 만든다. 부 버전을 올렸으면 `python scripts/make_notebooks.py`로
  실습 노트북의 설치 셀도 새 버전에 맞춘다. 그 커밋을 브랜치에 올려 CI를 손으로 한 번 돌린 뒤 `main`에
  올리고, 문서 배포와 CI가 통과하면 `v0.2.0` 같은 태그를 올린다. `main`에 올리면 문서 사이트가, 태그를
  올리면 PyPI에 새 버전이 나간다. PyPI에 올린 버전은 같은 번호로 다시 올릴 수 없다.
- 공개 함수를 더하거나 docstring의 첫 문단을 바꾸면 `python scripts/gen_api_docs.py`로 API
  레퍼런스를 다시 만든다. 새 공개 함수는 docstring이 있어야 하고 스크립트의 `SECTIONS`에도
  넣어야 한다. `moniac` 명령에 옵션을 더하면 같은 스크립트의 `CLI`에 한국어 도움말도 적는다.
- 문서 사이트는 `uv run --extra docs python scripts/build_docs.py`로 만든다. 이 스크립트는 실습
  노트북을 페이지로 바꾸고, `docs/en`과 `docs/ko`의 페이지 이름이 같은지와 모든 페이지가 두
  설정 파일의 `nav`에 있는지 확인한 뒤 두 사이트를 `--strict`로 빌드한다. 새 페이지는 두 언어
  폴더에 같은 이름으로 만들고 두 `nav`에 모두 넣는다.
- 같은 스크립트가 마지막에 실습 노트북을 브라우저에서 실행하는 JupyterLite 사이트를
  `site/lite/`에 만든다. 저장소에서 moniac 휠을 빌드하고, `lite/fonts/`의 한글 글꼴(나눔고딕,
  SIL 오픈 폰트 라이선스 1.1)을 그 휠에 넣은 뒤 두 언어의 노트북과 `examples/data/`를 싣는다.
  PyPI에 올리는 휠에는 글꼴이 없다. `site/`를 `python -m http.server --directory site`로 띄워
  `lite/`를 열어 볼 수 있고, `MONIAC_LITE_TESTS=1`을 주면 `tests/test_lite.py`가 브라우저로 모든
  노트북을 끝까지 실행한다(Playwright와 네트워크가 필요하다).
- 노트북의 첫 코드 셀(`install` 태그)은 구글 Colab과 JupyterLite에서만 moniac을 설치한다.
  `_version.py`의 버전에서 패치 번호를 뺀 값 이상을 요구하므로, 부 버전을 올리면
  `make_notebooks.py`를 다시 실행한다.
- 변경 사항은 `CHANGELOG.md`의 "Unreleased" 아래에 적는다.
- 풀 리퀘스트 양식에 점검 목록이 있다. 테스트 커버리지가 전체 83%나 모듈별 50%보다 낮으면
  CI가 실패한다. `pyproject.toml`이 허용하는 가장 낮은 버전에서 테스트가 실패하거나 문서의
  상대 링크가 깨져도(`python scripts/check_links.py`) 마찬가지다. `uvx pre-commit install`을
  한 번 실행해 두면 커밋할 때마다 ruff와 링크 검사가 먼저 돈다.

### 패키지 계층과 코드 규칙

moniac의 패키지는 일곱 계층으로 나뉜다. 모듈은 같은 계층과 그 아래 계층에서만 import하고,
위 계층은 import하지 않는다.

| 계층 | 패키지 | 내용 |
|---|---|---|
| 1(맨 위) | `cli`, `jupyter`, `llm` | `moniac` 명령, 노트북 매직, LLM 도우미 |
| 2 | `viz` | 그래프, 구조도, 슬라이더, 스튜디오 |
| 3 | `dsl`, `io`, `data`, `library`, `patterns` | 모형 파일, Vensim·XMILE 가져오기와 내보내기, 데이터 연결, 모형 라이브러리, 구조 카탈로그 |
| 4 | `analysis`, `experiment` | 모형 분석과 실험. 둘은 서로 import하지 않는다 |
| 5 | `core` | 모형 계산: 요소, 컴파일러, 적분기, 결과 |
| 6 | `ir`, `terms` | 모형 IR과 SD 용어집(`mn.glossary`). `core`가 IR을 만들어 실행하고 `dsl`과 `io`가 읽고 쓴다. 둘은 서로 import하지 않는다 |
| 7(맨 아래) | `errors`, `i18n`, `_version` | 모든 패키지가 쓴다. `i18n`이 메시지에 인용하는 텍스트를 줄이려고 `errors`를 쓰는 것 말고는 서로 import하지 않는다 |

계층 규칙은 `pyproject.toml`의 `[tool.importlinter]`에 있다. CI가 `lint-imports`로 검사하고,
`tests/test_architecture.py`도 같은 검사를 돌린 뒤 `core`가 `viz`를 import하면 검사가 실패하는지
확인한다. `if TYPE_CHECKING:` 아래의 import도 검사 대상이다.

패키지 안에서는 이름을 정의한 모듈에서 가져온다(`from ..core.model import Model`).
최상위 `moniac` 패키지는 모든 계층을 import하므로, `core`에서 `import moniac`을 쓰면 위 계층에
닿는다. 계층 규칙에 없는 모듈은 검사하지 않는다. 따라서 새 패키지나 최상위 모듈을 만들면
계층 규칙에도 넣는다.

안쪽 계층의 객체가 바깥 계층을 쓰는 편의 메서드를 제공할 때가 있다. 예를 들어
`Model.diagram()`은 `viz`로 구조도를 그리고, `Model.loops()`는 `analysis`로 피드백 루프를 찾는다.
이런 메서드를 퍼사드라 하며, 그 패키지의 `_facade.py`에 믹스인으로 두고 클래스가 상속한다.
퍼사드 메서드는 메서드 안에서 한 번 import하고 한 번 호출하며, 인수는 그대로 넘긴다(위
"Facades"의 예).

계산은 바깥 패키지가 하고, 퍼사드는 둘을 연결만 한다. 퍼사드는 `core`, `analysis`,
`experiment`, `dsl`에 있고, 계층 규칙은 이 모듈에서만 바깥 import를 허용한다(`ignore_imports`).
퍼사드 메서드가 이 형태를 지키는지는 `tests/test_architecture.py`가 검사한다.

리뷰에서 확인하는 규칙은 아래와 같다.

| 규칙 | 이유 |
|---|---|
| 바깥 계층 import는 각 패키지의 `_facade.py`에서만 한다 | 의존 방향을 CI가 검사할 수 있다 |
| 밑줄로 시작하는 이름은 모듈 밖에서 쓰지 않는다 | 내부를 고칠 때 깨지는 범위가 한 모듈에 머문다 |
| 모듈은 600줄, 함수는 60줄 안팎에서 나눈다 | 리뷰와 시험 단위가 작아진다 |
| 새 오류 클래스는 `MoniacError`를 상속한다 | 사용자가 `except mn.MoniacError`로 한꺼번에 처리한다 |
| 사용자에게 보이는 문구는 `i18n.py`에 영어와 한국어로 둔다 | 두 언어가 함께 바뀐다 |
| 파일 경로를 모형 파일 내용(머리말 등)으로 정하지 않는다 | 모형 파일은 남과 나누는 글이다. 1.0 검토 때 머리말의 `source`와 `id`로 스튜디오가 쓰는 파일의 위치를 바꿀 수 있었다 |

다른 모듈이 내부 함수를 써야 하면, 그 함수를 가진 모듈에서 밑줄 없는 이름과 docstring을 붙여
공개한다(`CompiledModel.compile_expr()`, `Model.invalidate()`가 그 예다). 다른 모듈에서 밑줄로
시작하는 이름을 import하면 `tests/test_architecture.py`가 실패한다. `_facade`와 `_version`
모듈, `__all__` 같은 이름은 예외다.

공개 진입점(`moniac.load`, `Model`, `Ensemble`, `analysis`와 `experiment`의 함수, `viz/plot.py`)에는
타입 주석을 단다. CI는 pyright를 basic 모드로 실행한다. `core`, `dsl`, `analysis`에서는 오류가
없어야 하고, 다른 패키지의 오류는 보고만 한다. `Model.run()`처럼 결과의 타입이 경우에 따라
다르면(한 번 실행하면 표, 여러 번이면 `Ensemble`) `assert`나 `typing.cast`로 좁힌다.
다만 `# pyright: ignore[규칙]`은 라이브러리의 타입 정보가 moniac이 지원하는 버전과 맞지 않을
때만 붙이고, 이유를 함께 적는다.
