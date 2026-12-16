"""Write the coverage table to the CI job summary and check that every module is tested.

    pytest --cov=moniac --cov-report=json --cov-fail-under=83   # writes coverage.json
    python scripts/coverage_summary.py coverage.json --module-floor 50 --title "3.13"

The table (total first, then one row per module, the least covered first) goes to the
file named by ``GITHUB_STEP_SUMMARY`` when it is set, so it shows on the page of the CI
run, and to standard output otherwise. ``--cov-fail-under`` guards the total; a new
module without tests barely moves the total, so this script also fails (exit status 1)
when any module with statements is covered less than ``--module-floor`` per cent.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path


def rows(report: dict) -> list[tuple[str, int, int, float]]:
    """(module, statements, missed, per cent) for every file, the least covered first."""
    result = []
    for name, data in report["files"].items():
        s = data["summary"]
        name = name.replace("\\", "/")
        result.append((name, s["num_statements"], s["missing_lines"], s["percent_covered"]))
    return sorted(result, key=lambda r: (r[3], r[0]))


def below_floor(report: dict, floor: float) -> list[tuple[str, int, int, float]]:
    return [r for r in rows(report) if r[1] > 0 and r[3] < floor]


def table(report: dict, floor: float, title: str = "") -> str:
    totals = report["totals"]
    covered = totals["covered_lines"]
    statements = totals["num_statements"]
    heading = f"### Coverage{f' ({title})' if title else ''}: {totals['percent_covered']:.1f}%"
    lines = [
        heading,
        "",
        f"{covered} of {statements} statements run in the tests. Every module needs at "
        f"least {floor:g}%.",
        "",
    ]
    low = below_floor(report, floor)
    if low:
        lines += ["Below the floor:", ""]
        lines += [f"- `{name}`: {percent:.0f}%" for name, _, _, percent in low]
        lines.append("")
    lines += [
        "<details><summary>Every module</summary>",
        "",
        "| Module | Statements | Missed | Coverage |",
        "|---|---:|---:|---:|",
    ]
    lines += [f"| `{n}` | {s} | {m} | {p:.0f}% |" for n, s, m, p in rows(report)]
    lines += ["", "</details>", ""]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("report", type=Path, help="coverage.json from --cov-report=json")
    parser.add_argument("--module-floor", type=float, default=50.0, metavar="PERCENT")
    parser.add_argument("--title", default="", help="which job this is, for the heading")
    args = parser.parse_args(argv)

    report = json.loads(args.report.read_text(encoding="utf-8"))
    text = table(report, args.module_floor, args.title)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as f:
            f.write(text + "\n")
    else:
        print(text)
    low = below_floor(report, args.module_floor)
    for name, _, _, percent in low:
        print(
            f"{name}: {percent:.0f}% of its statements run in the tests, below "
            f"{args.module_floor:g}%: add tests for it",
            file=sys.stderr,
        )
    return 1 if low else 0


if __name__ == "__main__":
    sys.exit(main())
