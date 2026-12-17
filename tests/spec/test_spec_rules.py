"""scripts/spec_rules.py: every rule of the specification has a test, and every test that
names a rule names one that exists."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
if not (ROOT / "scripts").is_dir() or not (ROOT / "docs").is_dir():
    # the sdist ships the package and tests, not the documentation and its scripts
    pytest.skip("specification tests need a repository checkout", allow_module_level=True)

_spec = importlib.util.spec_from_file_location("spec_rules", ROOT / "scripts" / "spec_rules.py")
spec_rules = sys.modules["spec_rules"] = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(spec_rules)


def test_every_rule_has_a_test(capsys):
    assert spec_rules.main([]) == 0, capsys.readouterr().err
    out = capsys.readouterr().out
    assert "rules (" in out


def test_the_listing(capsys):
    assert spec_rules.main(["--list"]) == 0
    out = capsys.readouterr().out
    assert "SEM-INIT-1  [semantics.md]" in out
    assert "FN-MATH-4 (provisional)  [functions.md]" in out
    assert "test_spec_semantics.py::test_initial_values_follow_their_inputs" in out
    # moniac meets every rule: no test of a rule is an expected failure
    assert "(expected failure)" not in out
    assert spec_rules.main([]) == 0
    assert "not met yet" not in capsys.readouterr().out


PAGE = """# Page

**AB-CD-1**{ #AB-CD-1 } A rule.

**AB-CD-2**{ #AB-CD-2 } *Provisional.* Another rule.

**AB-CD-3**{ #AB-CD-9 } A rule with the wrong anchor.

Text that mentions **AB-CD-4** is not a rule.
"""


def test_rules_of_a_page():
    rules, problems = spec_rules.page_rules(PAGE, "page.md")
    assert [(r.id, r.provisional) for r in rules] == [
        ("AB-CD-1", False),
        ("AB-CD-2", True),
        ("AB-CD-3", False),
    ]
    assert problems == ["page.md: rule AB-CD-3 has the anchor #AB-CD-9"]


TESTS = """
import pytest

pytestmark = [pytest.mark.spec("AB-CD-1")]


@pytest.mark.spec("AB-CD-2")
def test_one():
    pass


@pytest.mark.xfail(strict=True, reason="not yet")
@pytest.mark.spec("AB-CD-3", "XY-1")
def test_two():
    pass


@pytest.mark.spec("AB-CD-2")
class TestGroup:
    @pytest.mark.parametrize("x", [1, pytest.param(2, marks=pytest.mark.spec("AB-CD-3"))])
    def test_three(self, x):
        pass

    def helper(self):
        pass


def helper():
    pass
"""


def test_tests_that_name_rules():
    checks = spec_rules.file_checks(TESTS, "t.py")
    assert [(c.test, c.ids, c.xfail) for c in checks] == [
        ("t.py::test_one", ("AB-CD-1", "AB-CD-2"), False),
        ("t.py::test_two", ("AB-CD-1", "AB-CD-3", "XY-1"), True),
        ("t.py::TestGroup::test_three", ("AB-CD-1", "AB-CD-2", "AB-CD-3"), False),
    ]
    assert spec_rules.file_checks("def test_x():\n    pass\n", "u.py") == []


def test_problems(tmp_path, capsys):
    en, ko, tests = tmp_path / "en", tmp_path / "ko", tmp_path / "tests"
    for folder in (en, ko, tests):
        folder.mkdir()
    (en / "page.md").write_text(PAGE + "\n**AB-CD-5**{ #AB-CD-5 } Untested.\n", encoding="utf-8")
    (en / "other.md").write_text("**AB-CD-1**{ #AB-CD-1 } Twice.\n", encoding="utf-8")
    (ko / "page.md").write_text(PAGE.replace("*Provisional.*", ""), encoding="utf-8")
    (tests / "test_t.py").write_text(TESTS, encoding="utf-8")
    rep = spec_rules.report(en, ko, tests)
    problems = "\n".join(rep.problems)
    assert "AB-CD-1 is the id of two rules (other.md, page.md)" in problems
    assert "other.md has no Korean page" in problems
    assert "ko/page.md differs from page.md: missing ['AB-CD-5'], extra []" in problems
    assert "ko/page.md: AB-CD-2 is provisional on one page only" in problems
    assert "AB-CD-5 (page.md) has no test" in problems
    assert "names XY-1, which is not a rule" in problems
    assert rep.unmet() == ["AB-CD-1", "AB-CD-3"]
    assert rep.only_xfail() == []
    (ko / "page.md").write_text(
        PAGE.replace("**AB-CD-1**{ #AB-CD-1 } A rule.\n\n", "") + "**AB-CD-1**{ #AB-CD-1 } A.\n",
        encoding="utf-8",
    )
    rep = spec_rules.report(en, ko, tests)
    assert any("in another order" in p or "missing" in p for p in rep.problems)


def test_rules_only_expected_failures_check(tmp_path):
    en, tests = tmp_path / "en", tmp_path / "tests"
    en.mkdir()
    tests.mkdir()
    (en / "page.md").write_text("**AB-CD-1**{ #AB-CD-1 } A rule.\n", encoding="utf-8")
    (tests / "test_t.py").write_text(
        "import pytest\n\n\n@pytest.mark.xfail(strict=True)\n@pytest.mark.spec('AB-CD-1')\n"
        "def test_x():\n    pass\n",
        encoding="utf-8",
    )
    rep = spec_rules.report(en, None, tests)
    assert rep.problems == []
    assert rep.only_xfail() == ["AB-CD-1"]
