"""The conformance runner (scripts/conformance.py), offline: small files written here
stand in for the SDXorg test models."""

import importlib.util
import io
import re
import sys
import tarfile
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def conf():
    spec = importlib.util.spec_from_file_location(
        "conformance", ROOT / "scripts" / "conformance.py"
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules["conformance"] = module
    spec.loader.exec_module(module)
    return module


TEACUP = """{UTF-8}
Heat Loss to Room=
	(Teacup Temperature - Room Temperature) / Characteristic Time
	~	Degrees/Minute
	~		|

Room Temperature=
	70
	~	Degrees
	~		|

Characteristic Time=
	10
	~	Minutes
	~		|

Teacup Temperature= INTEG (
	-Heat Loss to Room,
		180)
	~	Degrees
	~		|

FINAL TIME  = 4
	~	Minute
	~		|

INITIAL TIME  = 0
	~	Minute
	~		|

SAVEPER  = 1
	~	Minute
	~		|

TIME STEP  = 0.5
	~	Minute
	~		|

\\\\\\---/// Sketch information - do not modify anything except names
"""


def teacup_rows(n=5):
    temp, rows = 180.0, []
    for k in range(9):
        loss = (temp - 70) / 10
        if k % 2 == 0:
            rows.append((k / 2, loss, temp))
        temp -= 0.5 * loss
    return rows[:n]


def write_case(folder: Path, rows, *, sep="\t", newline="\n", encoding="utf-8"):
    folder.mkdir(parents=True)
    (folder / "teacup.mdl").write_text(TEACUP, encoding="utf-8")
    header = sep.join(["Time", "Heat Loss to Room", "Teacup Temperature", "FINAL TIME"])
    lines = [header] + [sep.join([f"{t:g}", f"{h:.6g}", f"{v:.6g}", "4"]) for t, h, v in rows]
    (folder / ("output.tab" if sep == "\t" else "output.csv")).write_bytes(
        newline.join(lines).encode(encoding)
    )


def test_half_unit_and_column_keys(conf):
    assert conf.half_unit("1.9531") == pytest.approx(5e-5)
    assert conf.half_unit("2401") == 0.5
    assert conf.half_unit("1.5e-07") == pytest.approx(5e-9)
    assert conf.half_unit("") == 0 and conf.half_unit("NA") == 0
    assert conf.column_key("Output Delay1") == "output_delay1"
    assert conf.column_key('"Aux with $peC!@"') == "aux_with_pec"
    assert conf.column_key("3rd stage") == "v_3rd_stage"


@pytest.mark.parametrize("newline", ["\n", "\r", "\r\n"])
def test_a_model_that_agrees_passes(conf, tmp_path, newline):
    write_case(tmp_path / "tests" / "teacup", teacup_rows(), newline=newline)
    result = conf.run_model(tmp_path / "tests" / "teacup" / "teacup.mdl", tmp_path)
    assert result.status == conf.PASSED, result
    assert result.compared == 2  # FINAL TIME is a control column


def test_a_model_that_differs_names_the_variable(conf, tmp_path):
    rows = teacup_rows()
    rows[3] = (rows[3][0], rows[3][1], rows[3][2] + 0.01)
    write_case(tmp_path / "tests" / "teacup", rows, sep=",")
    result = conf.run_model(tmp_path / "tests" / "teacup" / "teacup.mdl", tmp_path)
    assert result.status == conf.DIFFERS
    assert result.variable == "Teacup Temperature" and result.time == 3
    assert "Teacup Temperature" in conf.describe(result)


def test_latin1_reference_and_time_across(conf, tmp_path):
    path = tmp_path / "output.tab"
    path.write_bytes("Time\t0\t1\nvariable with é\t1.5\t2.5\n".encode("latin-1"))
    ref = conf.read_reference(path)
    assert list(ref.times) == [0, 1]
    assert ref.columns["variable_with_é"][1].tolist() == [1.5, 2.5]


def test_printed_times_are_rounded(conf):
    # 10.03125 printed with six digits is 10.0312; it still matches the step at 10.03125
    ref = conf.Reference(
        np.array([10.0312]), np.array([5e-5]), {"x": ("x", np.array([1.0]), np.array([0.05]))}
    )
    df = pd.DataFrame({"x": [1.0, 1.0]}, index=[10.0, 10.03125])
    assert conf.compare(df, ref).ok


def test_missing_columns_and_tolerances(conf):
    ref = conf.Reference(
        np.array([0.0, 1.0]),
        np.array([0.5, 0.5]),
        {
            "a": ("a", np.array([100.0, 0.0]), np.array([0.5e-4, 0.5])),
            "b": ("b", np.array([1.0, 2.0]), np.array([0.5, 0.5])),
        },
    )
    df = pd.DataFrame({"a": [100.00004, 0.00009]}, index=[0.0, 1.0])
    cmp = conf.compare(df, ref)
    assert not cmp.ok and cmp.missing == ["b"]
    df["b"] = [1.0, 2.0]
    assert conf.compare(df, ref).ok  # 1e-4 near zero is within rtol times the column scale


@pytest.mark.parametrize(
    "message, label",
    [
        ("line 3: 'x' is not a subscript range or an element of one", "another use of subscripts"),
        (
            "the file has 1 part(s) that moniac cannot read (strict=True): line 7: 'output2' "
            "picks the element 'a', which two dimensions of one variable share; moniac picks",
            "an element that two dimensions of one variable share",
        ),
        (
            "the file has 1 part(s) ...: line 7: 'my var' is not defined for every element of a "
            "subscript range of the file, so the variable was left out",
            "a variable defined for a part of a subscript range",
        ),
        (
            "equation of 'a' has a syntax error: INVERT MATRIX(m[c, d], 2) (invalid syntax)",
            "the function `INVERT MATRIX`",
        ),
        (
            "the macro 'f' calls itself, directly or through other macros",
            "macros that moniac cannot hold",
        ),
        (
            "/xmile/model/variables/aux[@name='y']: the equation 'EXPRESSION MACRO(a, b)' uses "
            "'EXPRESSION', and the file has no variable of that name",
            "a call of a macro that the file does not define (the conversion from Vensim left the "
            "macro out)",
        ),
        (
            "/xmile/model/variables/aux[@name='z']: the equation 'SECOND MACRO(a, b) + 1' uses "
            "'SECOND', and the file has no variable of that name",
            "a call of a macro that the file does not define (the conversion from Vensim left the "
            "macro out)",
        ),
        (
            "the module 'm' takes its model from another file",
            "modules that moniac does not read (from another file, with settings of their own)",
        ),
        (
            "equation of 'y' uses unsupported syntax (DELAYN: order must be a positive whole number)",
            "an order of `DELAYN` that is not a constant",
        ),
        ("unknown function 'GAME' in 'x'", "the function `GAME`"),
        (
            "/xmile/model/variables/aux[@name='x']: moniac has no function 'SINH' (in: SINH(1))",
            "the function `SINH`",
        ),
        (
            "the file has 1 part(s) that moniac cannot read (strict=True): /xmile/model/variables/"
            "aux[@name='x']: 'x' is an array that moniac cannot read (a table function with",
            "an array in a form outside XMILE (several equations for one variable, a table "
            "with dimensions, an element that the dimension lacks)",
        ),
        (
            "the file has 1 part(s) ...: the stock 'S' is non-negative in the file, and its inflow "
            "'f' can be negative",
            "a non-negative stock with an inflow that can be negative, which XMILE does not limit",
        ),
        (
            "the stock 'S' is non-negative in the file, and its outflow 'f' has other dimensions",
            "a non-negative stock with an outflow of other dimensions",
        ),
        (
            "line 3: the time setting FINAL TIME is 'x + 1', not a number",
            "time settings that change during the run",
        ),
        ("something else entirely", "something else entirely"),
    ],
)
def test_constructs_are_named(conf, message, label):
    assert conf.construct(message)[0] == label


def test_regressions_and_exit_status(conf, monkeypatch, tmp_path, capsys):
    passed = conf.Result("tests/a/a.mdl", conf.PASSED)
    lost = conf.Result(
        "tests/b/b.mdl", conf.DIFFERS, variable="x", time=1.0, moniac=1, reference=2, error=0.5
    )
    baseline = {"pin": conf.PIN, "passed": ["tests/a/a.mdl", "tests/b/b.mdl", "tests/gone/c.mdl"]}
    assert conf.regressions([passed, lost], baseline) == ["tests/b/b.mdl"]

    path = tmp_path / "baseline.json"
    monkeypatch.setattr(conf, "BASELINE", path)
    monkeypatch.setattr(conf, "fetch", lambda: tmp_path)
    monkeypatch.setattr(conf, "run_all", lambda base, only=None, verbose=False: [passed, lost])
    conf.write_baseline([passed, conf.Result("tests/b/b.mdl", conf.PASSED)], path)
    monkeypatch.setattr(
        conf, "load_baseline", lambda: conf.json.loads(path.read_text(encoding="utf-8"))
    )
    assert conf.main([]) == 1
    assert "tests/b/b.mdl" in capsys.readouterr().err
    conf.write_baseline([passed], path)
    assert conf.main([]) == 0


def test_unsafe_archives_are_refused(conf):
    def archive(name, kind=tarfile.REGTYPE):
        buffer = io.BytesIO()
        with tarfile.open(fileobj=buffer, mode="w") as tar:
            info = tarfile.TarInfo(name)
            info.type = kind
            if kind == tarfile.SYMTYPE:
                info.linkname = "/etc/passwd"
            tar.addfile(info, io.BytesIO(b""))
        buffer.seek(0)
        return tarfile.open(fileobj=buffer)

    with pytest.raises(RuntimeError, match="unsafe"):
        conf.safe_members(archive("../outside.txt"))
    assert conf.safe_members(archive("top/link", tarfile.SYMTYPE)) == []
    assert [m.name for m in conf.safe_members(archive("top/file.mdl"))] == ["top/file.mdl"]


def test_an_archive_that_is_too_large_is_refused(conf, monkeypatch, tmp_path):
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w") as tar:
        for name in ("top/a", "top/b", "top/c"):
            info = tarfile.TarInfo(name)
            info.size = 10
            tar.addfile(info, io.BytesIO(b"0" * 10))

    def members():
        buffer.seek(0)
        return conf.safe_members(tarfile.open(fileobj=buffer))

    assert len(members()) == 3
    monkeypatch.setattr(conf, "MAX_UNPACKED", 25)
    with pytest.raises(RuntimeError, match="more than 25 bytes"):
        members()
    monkeypatch.setattr(conf, "MAX_UNPACKED", 100)
    monkeypatch.setattr(conf, "MAX_MEMBERS", 2)
    with pytest.raises(RuntimeError, match="2 files"):
        members()
    # the download stops at its limit too, and leaves nothing in the cache
    monkeypatch.setattr(conf, "MAX_DOWNLOAD", 1000)
    monkeypatch.setattr(
        conf.urllib.request, "urlopen", lambda url, timeout: io.BytesIO(b"0" * 5000)
    )
    with pytest.raises(RuntimeError, match="more than 1000 bytes"):
        conf.fetch(tmp_path / "cache")
    assert list((tmp_path / "cache").iterdir()) == []


def test_the_text_of_a_file_is_only_text_in_the_report(conf):
    """An error quotes the model file, and the page is Markdown that becomes HTML."""
    assert conf._cell("the function `A | B`") == "the function `A \\| B`"
    hostile = "x <script>alert(1)</script> [a](javascript:b) **c** {onclick=d} \\` <i> ` | \n\n# e"
    cell = conf._cell(hostile)
    outside = "".join(cell.split("`")[::2])
    assert not set(outside) & set("<>[]{}*") and "\n" not in cell
    assert cell.count("|") == cell.count("\\|") and cell.count("`") % 2 == 0
    result = conf.Result("tests/a/a.mdl", conf.UNSUPPORTED, en=hostile, ko=hostile)
    for lang in ("en", "ko"):
        assert "<script>" not in conf.render([result], lang)


def test_the_report_pages_agree_with_the_baseline(conf):
    """The committed pages and baseline come from the same run of the runner."""
    baseline = conf.load_baseline()
    assert baseline["pin"] == conf.PIN
    for lang, path in conf.PAGES.items():
        text = path.read_text(encoding="utf-8")
        assert conf.PIN[:7] in text
        status = conf.STATUS_LABEL[conf.PASSED][lang]
        rows = re.findall(r"^\| \[([^\]]+)\]\([^)]*\) \| ([^|]+) \|", text, flags=re.MULTILINE)
        shown = {model for model, label in rows if label.strip() == status}
        assert shown == set(baseline["passed"]), lang
    assert set(baseline["passed"]) >= {"tests/abs/test_abs.mdl", "samples/teacup/teacup.mdl"}


def test_both_report_pages_list_the_same_models(conf):
    rows = {}
    for lang, path in conf.PAGES.items():
        text = path.read_text(encoding="utf-8")
        rows[lang] = re.findall(r"^\| \[([^\]]+)\]", text, flags=re.MULTILINE)
    assert rows["en"] == rows["ko"] and len(rows["en"]) > 150


def test_render_covers_every_result(conf):
    results = [
        conf.Result("tests/a/a.mdl", conf.PASSED),
        conf.Result("tests/b/", conf.UNSUPPORTED, "macros (T11)", "매크로(T11)"),
        conf.Result(
            "tests/rounding/test_rounding.mdl",
            conf.DIFFERS,
            variable="m",
            time=9.0,
            moniac=2.9,
            reference=-0.1,
            error=30.0,
        ),
    ]
    for lang in ("en", "ko"):
        page = conf.render(results, lang)
        for r in results:
            assert f"[{r.model}](" in page
        assert conf.KINDS[conf.SEMANTIC][lang] in page
        assert all(rule[lang] in page for rule in conf.RULES.values())
