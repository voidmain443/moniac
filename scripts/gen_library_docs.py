"""Write docs/en/library.md and docs/ko/library.md from the library models.

    python scripts/gen_library_docs.py          # rewrite both pages
    python scripts/gen_library_docs.py --check  # exit 1 if a page is out of date

Each model's title, pattern, description, thought experiments and references
come from its front matter in src/moniac/library/models/. Models listed in
ORDER come first, in teaching order; any other model follows alphabetically.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import moniac as mn  # noqa: E402
from moniac.i18n import pick  # noqa: E402

ORDER = [
    "population",
    "bathtub",
    "bass_diffusion",
    "solow_growth",
    "goodwin_cycle",
    "keen_minsky",
    "godley_lavoie_sim",
    "stock_management",
    "commodity_cycle",
    "retirement_wealth",
    "market_reflexivity",
]

HEADER = {
    "en": """# Model library

Every model in the library is a Markdown file in `src/moniac/library/models/`. Each has its
source, labels in English and Korean, and thought experiments declared in its front
matter. A test reproduces a published or analytic result for each model.

```python
import moniac as mn

mn.library.catalog()                    # this list as a DataFrame
m = mn.load("solow_growth")
m.experiments                           # the thought experiments, as written in the file
m.experiment("golden_rule").plot("consumption")
print(mn.library.read("solow_growth"))  # the model document itself
```
""",
    "ko": """# 모형 라이브러리

라이브러리의 모형은 `src/moniac/library/models/`에 있는 마크다운 파일이다. 모형마다 출처와
한국어·영어 이름표가 있고, 머리말에 사고실험이 정의돼 있다. 모형마다 논문이나 해석해의
결과를 재현하는 테스트가 있다.

```python
import moniac as mn

mn.library.catalog()                    # 이 목록을 DataFrame으로
m = mn.load("solow_growth")
m.experiments                           # 파일에 정의된 사고실험
m.experiment("golden_rule").plot("consumption")
print(mn.library.read("solow_growth"))  # 모형 문서 원문
```
""",
}

WORDS = {
    "en": {"pattern": "Behaviour", "experiments": "Thought experiments:", "sources": "Sources:"},
    "ko": {"pattern": "행태", "experiments": "사고실험:", "sources": "출처:"},
}


def model_order() -> list[str]:
    names = mn.library.names()
    return [n for n in ORDER if n in names] + sorted(n for n in names if n not in ORDER)


def entry(name: str, lang: str) -> str:
    m = mn.load(name)
    meta, words = m.meta, WORDS[lang]
    lines = [f"## {pick(meta.get('title'), lang) or name}", ""]
    pattern = pick(meta.get("pattern"), lang)
    lines += [f"`{name}`" + (f" · {words['pattern']}: {pattern}" if pattern else ""), ""]
    description = pick(meta.get("description"), lang)
    if description:
        lines += [description.strip(), ""]
    if m.experiments:
        lines += [words["experiments"], ""]
        for spec in m.experiments:
            lines.append(f"- `{spec['id']}`: {pick(spec.get('question'), lang) or ''}".rstrip())
        lines.append("")
    refs = meta.get("references") or meta.get("reference") or []
    if isinstance(refs, str):
        refs = [refs]
    if refs:
        lines += [words["sources"], ""] + [f"- {r}" for r in refs] + [""]
    return "\n".join(lines)


def page(lang: str) -> str:
    return HEADER[lang] + "\n\n" + "\n".join(entry(n, lang) for n in model_order())


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="fail if a page is out of date")
    args = parser.parse_args()
    stale = []
    for lang in ("en", "ko"):
        target = ROOT / "docs" / lang / "library.md"
        text = page(lang)
        current = target.read_text(encoding="utf-8") if target.exists() else ""
        if text != current:
            stale.append(str(target.relative_to(ROOT)))
            if not args.check:
                target.write_text(text, encoding="utf-8")
    if args.check and stale:
        print("out of date (run scripts/gen_library_docs.py):", ", ".join(stale))
        return 1
    if stale and not args.check:
        print("rewrote", ", ".join(stale))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
