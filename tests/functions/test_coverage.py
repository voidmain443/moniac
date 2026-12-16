"""Every public built-in has a test in tests/functions/."""

import importlib
from pathlib import Path

from fn_helpers import COVERED

import moniac as mn

HERE = Path(__file__).parent


def test_every_public_function_has_a_test():
    for path in sorted(HERE.glob("test_fn_*.py")):
        importlib.import_module(path.stem)  # registers the @covers marks
    missing = sorted(set(mn.functions) - set(COVERED))
    assert not missing, f"built-ins without a test in tests/functions/: {missing}"
    unknown = sorted(set(COVERED) - set(mn.functions))
    assert not unknown, f"@covers names that are not public built-ins: {unknown}"
