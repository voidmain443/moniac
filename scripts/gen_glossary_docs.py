"""Write docs/en/glossary.md and docs/ko/glossary.md from src/moniac/glossary.yaml.

    python scripts/gen_glossary_docs.py          # rewrite both pages
    python scripts/gen_glossary_docs.py --check  # exit 1 if a page is out of date

Each term becomes a heading whose anchor is its id, so other pages link to a term
as glossary.md#stock. A test runs --check, so an edited glossary fails until the
pages are written again.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from moniac.i18n import msg  # noqa: E402
from moniac.terms import lookup, sections  # noqa: E402

HEADER = {
    "en": """# Glossary

moniac fixes one English and one Korean term for every concept it teaches and defines each
in both languages. Messages, charts, these pages and the practice notebooks use the terms
below. In a notebook, `mn.glossary("stock")` shows one term in both languages and
`mn.glossary()` lists them all as a table.

The sections follow the chapters of Kwak and Yoo's textbook, as the
[practice guides](guides.md) do. Each term names the guide where it first appears and the
synonyms that moniac avoids. The page is generated from `src/moniac/glossary.yaml` by
`scripts/gen_glossary_docs.py`.
""",
    "ko": """# 용어집

moniac이 다루는 개념마다 영어 용어와 한국어 용어를 하나씩 정하고 두 언어로 정의했다.
메시지, 그래프, 문서, 실습 노트북은 모두 아래 용어를 쓴다. 노트북에서
`mn.glossary("저량")`을 실행하면 용어 하나를 두 언어로 볼 수 있고, `mn.glossary()`는 전체
목록을 표로 돌려준다.

절의 순서는 [실습 가이드](guides.md)와 마찬가지로 곽상만·유재국 교재의 장 순서를 따른다.
용어마다 처음 나오는 실습과 같은 뜻으로 쓰지 않는 말을 함께 적었다. 이 페이지는
`scripts/gen_glossary_docs.py`가 `src/moniac/glossary.yaml`에서 만든다.
""",
}


def chapters(numbers: tuple[int, ...], lang: str) -> str:
    if not numbers:
        return ""
    if len(numbers) == 1:
        span = str(numbers[0])
    else:
        span = f"{numbers[0]}{'~' if lang == 'ko' else '–'}{numbers[-1]}"
    if lang == "ko":
        return f"교재 {span}장."
    return f"Textbook chapter{'s' if len(numbers) > 1 else ''} {span}."


def entry(term_id: str, lang: str) -> str:
    t = lookup(term_id)
    other = t.ko if lang == "en" else t.en
    meta = f"{msg('glossary_other', language=lang)}: **{other}**"
    if t.guide:
        guide = msg("glossary_guide_n", language=lang, n=t.guide)
        meta += f" · {msg('glossary_guide', language=lang)}: [{guide}](guides.md)"
    lines = [f"### {t.name(lang)[:1].upper()}{t.name(lang)[1:]} {{ #{t.id} }}", "", meta, ""]
    lines += [t.definition(lang), ""]
    notes = []
    if t.avoid[lang]:
        notes.append(f"{msg('glossary_avoid', language=lang)}: {', '.join(t.avoid[lang])}")
    if t.related:
        links = ", ".join(f"[{lookup(r).name(lang)}](#{r})" for r in t.related)
        notes.append(f"{msg('glossary_related', language=lang)}: {links}")
    if notes:
        lines += [" · ".join(notes), ""]
    return "\n".join(lines)


def page(lang: str) -> str:
    parts = [HEADER[lang]]
    for sec in sections():
        lines = [f"## {sec.title[lang]} {{ #{sec.id} }}", ""]
        intro = chapters(sec.chapters, lang)
        if intro:
            lines += [intro, ""]
        parts.append("\n".join(lines) + "\n" + "\n".join(entry(t, lang) for t in sec.terms))
    return "\n".join(parts)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="fail if a page is out of date")
    args = parser.parse_args()
    stale = []
    for lang in ("en", "ko"):
        target = ROOT / "docs" / lang / "glossary.md"
        text = page(lang)
        current = target.read_text(encoding="utf-8") if target.exists() else ""
        if text != current:
            stale.append(str(target.relative_to(ROOT)))
            if not args.check:
                target.write_text(text, encoding="utf-8")
    if args.check and stale:
        print("out of date (run scripts/gen_glossary_docs.py):", ", ".join(stale))
        return 1
    if stale and not args.check:
        print("rewrote", ", ".join(stale))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
