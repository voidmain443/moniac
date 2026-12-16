"""scripts/coverage_summary.py: the coverage table for the CI job summary, and the floor
that every module must reach."""

import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if not (ROOT / "scripts").is_dir():
    # the sdist ships the package and tests, not the documentation and its scripts
    pytest.skip("script tests need a repository checkout", allow_module_level=True)

_spec = importlib.util.spec_from_file_location(
    "coverage_summary", ROOT / "scripts" / "coverage_summary.py"
)
coverage_summary = sys.modules["coverage_summary"] = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(coverage_summary)


def summary(statements, missed):
    covered = statements - missed
    percent = 100.0 * covered / statements if statements else 100.0
    return {
        "covered_lines": covered,
        "num_statements": statements,
        "missing_lines": missed,
        "percent_covered": percent,
    }


def report(**files):
    """A coverage.json with files given as name=(statements, missed)."""
    data = {
        name.replace("__", "/") + ".py": {"summary": summary(*counts)}
        for name, counts in files.items()
    }
    statements = sum(s for s, _ in files.values())
    missed = sum(m for _, m in files.values())
    return {"files": data, "totals": summary(statements, missed)}


@pytest.fixture
def write(tmp_path, monkeypatch):
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)

    def write(data):
        path = tmp_path / "coverage.json"
        path.write_text(json.dumps(data), encoding="utf-8")
        return str(path)

    return write


def test_the_table_lists_every_module_least_covered_first(write, capsys):
    path = write(report(src__moniac__core=(100, 10), src__moniac__io=(40, 20), empty=(0, 0)))
    assert coverage_summary.main([path, "--module-floor", "50", "--title", "3.13"]) == 0
    out = capsys.readouterr().out
    assert out.startswith("### Coverage (3.13): 78.6%\n")
    assert "110 of 140 statements" in out and "at least 50%" in out
    assert "Below the floor" not in out
    table = [line for line in out.splitlines() if line.startswith("| `")]
    assert table == [
        "| `src/moniac/io.py` | 40 | 20 | 50% |",
        "| `src/moniac/core.py` | 100 | 10 | 90% |",
        "| `empty.py` | 0 | 0 | 100% |",
    ]


def test_a_module_without_tests_fails(write, capsys):
    path = write(report(src__moniac__core=(900, 50), src__moniac__new=(30, 30)))
    assert coverage_summary.main([path, "--module-floor", "50"]) == 1
    captured = capsys.readouterr()
    assert "Below the floor:\n\n- `src/moniac/new.py`: 0%" in captured.out
    assert "src/moniac/new.py: 0% of its statements run in the tests" in captured.err


def test_the_table_goes_to_the_job_summary_in_ci(write, tmp_path, monkeypatch, capsys):
    path = write(report(src__moniac__core=(10, 0)))
    step_summary = tmp_path / "summary.md"
    step_summary.write_text("earlier steps\n", encoding="utf-8")
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(step_summary))
    assert coverage_summary.main([path]) == 0
    assert capsys.readouterr().out == ""
    text = step_summary.read_text(encoding="utf-8")
    assert text.startswith("earlier steps\n### Coverage: 100.0%")
    assert "<details><summary>Every module</summary>" in text


def test_windows_paths_are_shown_with_slashes():
    data = {"files": {"src\\moniac\\x.py": {"summary": summary(4, 1)}}, "totals": summary(4, 1)}
    assert coverage_summary.rows(data) == [("src/moniac/x.py", 4, 1, 75.0)]
