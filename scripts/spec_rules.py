"""List the rules of the specification and the tests that check them.

    python scripts/spec_rules.py           # problems only; exit status 1 if there are any
    python scripts/spec_rules.py --list    # every rule with its tests

A rule is a paragraph of docs/en/spec/*.md that starts with its id in bold and an anchor,
``**SEM-INIT-1**{ #SEM-INIT-1 }``; a provisional rule goes on with ``*Provisional.*``
(``*잠정.*`` on the Korean pages). A test names the rules it checks with
``@pytest.mark.spec("SEM-INIT-1", ...)``, on the test function, its class, in a module's
``pytestmark`` or in ``pytest.param(..., marks=...)``; the tests are read, not run.

Problems, each of which fails the check:

- a rule that no test names;
- a test that names a rule that does not exist;
- an id given to two rules, or a rule whose anchor differs from its id;
- a Korean page (docs/ko/spec/) whose rules differ from its English page.

Rules that only expected failures (``xfail``) check are listed too, without failing: the
specification says moniac does not meet them yet.
"""

from __future__ import annotations

import argparse
import ast
import re
import sys
from collections import defaultdict
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC_EN = ROOT / "docs" / "en" / "spec"
SPEC_KO = ROOT / "docs" / "ko" / "spec"
TESTS = ROOT / "tests"

RULE_ID = r"[A-Z]+(?:-[A-Z]+)*-\d+"
RULE = re.compile(rf"^\*\*(?P<id>{RULE_ID})\*\*\{{ #(?P<anchor>[^ }}]+) \}}", re.M)
PROVISIONAL = re.compile(r"^\*(?:Provisional|잠정)\.\*")  # English and Korean pages


@dataclass
class Rule:
    id: str
    page: str
    provisional: bool = False


@dataclass
class Check:
    """One test that names rules."""

    test: str  # path::name
    ids: tuple[str, ...]
    xfail: bool


@dataclass
class Report:
    rules: dict[str, Rule] = field(default_factory=dict)
    checks: list[Check] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)

    def tests_of(self, rule: str) -> list[Check]:
        return [c for c in self.checks if rule in c.ids]

    def untested(self) -> list[str]:
        return [r for r in self.rules if not self.tests_of(r)]

    def only_xfail(self) -> list[str]:
        out = []
        for r in self.rules:
            checks = self.tests_of(r)
            if checks and all(c.xfail for c in checks):
                out.append(r)
        return out

    def unmet(self) -> list[str]:
        """Rules with at least one expected failure: moniac does not meet all of them yet."""
        return [r for r in self.rules if any(c.xfail for c in self.tests_of(r))]


# --------------------------------------------------------------------------
# rules
# --------------------------------------------------------------------------


def page_rules(text: str, page: str) -> tuple[list[Rule], list[str]]:
    """The rules of one page, and problems with their ids."""
    rules, problems = [], []
    for m in RULE.finditer(text):
        if m.group("id") != m.group("anchor"):
            problems.append(f"{page}: rule {m.group('id')} has the anchor #{m.group('anchor')}")
        rest = text[m.end() :].lstrip()
        rules.append(Rule(m.group("id"), page, bool(PROVISIONAL.match(rest))))
    return rules, problems


def _shown(path: Path) -> str:
    return str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else str(path)


def read_rules(
    spec_en: Path = SPEC_EN, spec_ko: Path | None = SPEC_KO
) -> tuple[dict[str, Rule], list[str]]:
    rules: dict[str, Rule] = {}
    problems: list[str] = []
    for path in sorted(spec_en.glob("*.md")):
        found, issues = page_rules(path.read_text(encoding="utf-8"), path.name)
        problems += issues
        for rule in found:
            if rule.id in rules:
                problems.append(
                    f"{rule.id} is the id of two rules ({rules[rule.id].page}, {path.name})"
                )
            rules.setdefault(rule.id, rule)
        if spec_ko is not None:
            ko = spec_ko / path.name
            if not ko.exists():
                problems.append(f"{path.name} has no Korean page in {_shown(spec_ko)}")
                continue
            ko_rules, issues = page_rules(ko.read_text(encoding="utf-8"), f"ko/{path.name}")
            problems += issues
            en_ids = [r.id for r in found]
            ko_ids = [r.id for r in ko_rules]
            if en_ids != ko_ids:
                missing = sorted(set(en_ids) - set(ko_ids))
                extra = sorted(set(ko_ids) - set(en_ids))
                problems.append(
                    f"ko/{path.name} differs from {path.name}: missing {missing}, extra {extra}"
                    if missing or extra
                    else f"ko/{path.name} lists the rules of {path.name} in another order"
                )
            for en_rule, ko_rule in zip(found, ko_rules, strict=False):
                if en_rule.id == ko_rule.id and en_rule.provisional != ko_rule.provisional:
                    problems.append(f"ko/{path.name}: {en_rule.id} is provisional on one page only")
    return rules, problems


# --------------------------------------------------------------------------
# tests
# --------------------------------------------------------------------------


def _dotted(node: ast.AST) -> str:
    if isinstance(node, ast.Attribute):
        return f"{_dotted(node.value)}.{node.attr}"
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Call):
        return _dotted(node.func)
    return ""


def _spec_ids(node: ast.AST) -> Iterator[str]:
    """The ids of every ``pytest.mark.spec(...)`` call inside ``node``."""
    for sub in ast.walk(node):
        if isinstance(sub, ast.Call) and _dotted(sub.func).endswith("mark.spec"):
            for arg in sub.args:
                if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                    yield arg.value


def _is_xfail(node: ast.AST) -> bool:
    return any(_dotted(sub).endswith("mark.xfail") for sub in ast.walk(node))


def file_checks(source: str, where: str) -> list[Check]:
    """The tests of one file that name rules."""
    tree = ast.parse(source)
    module_ids: list[str] = []
    module_xfail = False
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == "pytestmark" for t in node.targets
        ):
            module_ids += list(_spec_ids(node.value))
            module_xfail = module_xfail or _is_xfail(node.value)
    checks = []

    def visit(body: Iterable[ast.stmt], prefix: str, ids: list[str], xfail: bool) -> None:
        for node in body:
            if isinstance(node, ast.ClassDef):
                marks = node.decorator_list
                visit(
                    node.body,
                    f"{prefix}{node.name}::",
                    ids + [i for d in marks for i in _spec_ids(d)],
                    xfail or any(_is_xfail(d) for d in marks),
                )
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith(
                "test"
            ):
                marks = node.decorator_list
                own = [i for d in marks for i in _spec_ids(d)]
                failing = xfail or any(_is_xfail(d) for d in marks)
                if ids or own:
                    checks.append(Check(f"{where}::{prefix}{node.name}", tuple(ids + own), failing))

    visit(tree.body, "", module_ids, module_xfail)
    return checks


def read_checks(tests: Path = TESTS) -> list[Check]:
    checks = []
    for path in sorted(tests.rglob("test_*.py")):
        checks += file_checks(path.read_text(encoding="utf-8"), _shown(path))
    return checks


# --------------------------------------------------------------------------
# the report
# --------------------------------------------------------------------------


def report(spec_en: Path = SPEC_EN, spec_ko: Path | None = SPEC_KO, tests: Path = TESTS) -> Report:
    rules, problems = read_rules(spec_en, spec_ko)
    out = Report(rules, read_checks(tests), problems)
    for rule in out.untested():
        out.problems.append(f"{rule} ({rules[rule].page}) has no test")
    unknown: dict[str, list[str]] = defaultdict(list)
    for check in out.checks:
        for rule in check.ids:
            if rule not in rules:
                unknown[rule].append(check.test)
    for rule, where in sorted(unknown.items()):
        out.problems.append(f"{', '.join(where)} names {rule}, which is not a rule")
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--list", action="store_true", help="list every rule with its tests")
    args = parser.parse_args(argv)
    rep = report()
    if args.list:
        for rule in rep.rules.values():
            mark = " (provisional)" if rule.provisional else ""
            print(f"{rule.id}{mark}  [{rule.page}]")
            for check in rep.tests_of(rule.id):
                print(f"    {check.test}{'  (expected failure)' if check.xfail else ''}")
    provisional = [r.id for r in rep.rules.values() if r.provisional]
    print(
        f"{len(rep.rules)} rules ({len(provisional)} provisional), "
        f"{len(rep.checks)} tests that name them"
    )
    unmet = rep.unmet()
    if unmet:
        print(f"Rules with an expected failure (not met yet): {', '.join(unmet)}")
    only = rep.only_xfail()
    if only:
        print(f"Rules that only expected failures check: {', '.join(only)}")
    for problem in rep.problems:
        print(f"error: {problem}", file=sys.stderr)
    return 1 if rep.problems else 0


if __name__ == "__main__":
    sys.exit(main())
