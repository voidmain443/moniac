"""XMILE: reading (mn.read_xmile), writing (m.to_xmile) and the import report.

The XMILE documents here were written for these tests.
"""

import html
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

import moniac as mn
from moniac import ir
from moniac.io import xmile_expr
from moniac.io.pysd import xmile_for_pysd
from moniac.io.xmile_functions import BadArguments, UnknownFunction, read_call

ROOT = Path(__file__).resolve().parents[1]
MODELS = sorted(p.stem for p in (ROOT / "src" / "moniac" / "library" / "models").glob("*.md"))
WITH_DIMS = [n for n in MODELS if mn.load(n).dims]
LIBRARY = list(MODELS)  # solow_population, with modules, among them
NS = 'xmlns="http://docs.oasis-open.org/xmile/ns/XMILE/v1.0"'


def document(variables: str, specs: str = "", extra: str = "", header: str = "") -> str:
    specs = (
        specs
        or '<sim_specs method="Euler" time_units="Month"><start>0</start><stop>4</stop><dt>1</dt></sim_specs>'
    )
    return f"""<?xml version="1.0" encoding="utf-8"?>
<xmile version="1.0" {NS}>
  <header><vendor>tests</vendor><product version="1.0">hand written</product>{header}</header>
  {specs}
  {extra}
  <model>
    <variables>
{variables}
    </variables>
  </model>
</xmile>
"""


TEACUP = document(
    """
      <stock name="Teacup Temperature">
        <doc>The temperature of the tea.</doc>
        <eqn>180</eqn>
        <outflow>Heat_Loss_to_Room</outflow>
        <units>degrees</units>
      </stock>
      <flow name="Heat Loss to Room">
        <eqn>("Teacup Temperature" - Room_Temperature) / characteristic_time</eqn>
        <units>degrees/minute</units>
      </flow>
      <aux name="Room Temperature"><eqn>70</eqn></aux>
      <aux name="Characteristic Time"><eqn>10</eqn></aux>
    """,
    '<sim_specs method="Euler" time_units="minute"><start>0</start><stop>30</stop><dt>0.125</dt></sim_specs>',
    header="<name>Teacup</name>",
)


def run(model, **kwargs):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", mn.SimulationWarning)
        return model.run(**kwargs)


def read(variables: str, **kwargs):
    return mn.read_xmile(document(variables), **kwargs)


def entries(model, action=None):
    found = model.meta["import"]["entries"]
    return [e for e in found if action is None or e["action"] == action]


# --------------------------------------------------------------------------
# reading
# --------------------------------------------------------------------------


def test_reads_stocks_flows_units_docs_and_settings():
    m = mn.read_xmile(TEACUP)
    assert m.name == "xmile_model" and m.title == "Teacup"
    assert (m.start, m.stop, m.dt, m.method, m.time_unit) == (0, 30, 0.125, "euler", "minute")
    assert m.stocks == ["Teacup_Temperature"] and m.flows == ["Heat_Loss_to_Room"]
    assert m.constants == ["Room_Temperature", "Characteristic_Time"]
    flow = m.elements["Heat_Loss_to_Room"]
    assert flow.source == "Teacup_Temperature" and flow.target is None
    assert flow.unit == "degrees/minute"
    assert m.elements["Teacup_Temperature"].doc == "The temperature of the tea."
    df = m.run()
    expected = 70 + 110 * (1 - 0.125 / 10) ** (30 / 0.125)  # Euler's method, in closed form
    assert df["Teacup_Temperature"].iloc[-1] == pytest.approx(expected, rel=1e-12)


def test_file_gives_the_name_and_load_reads_the_suffixes(tmp_path):
    for suffix in (".xmile", ".stmx", ".itmx"):
        path = tmp_path / f"teacup{suffix}"
        path.write_text(TEACUP, encoding="utf-8")
        m = mn.load(path)
        assert m.name == "teacup" and m.path == path.resolve()
        assert m.meta["import"]["format"] == "xmile"
    assert mn.read_xmile(path, name="tea").name == "tea"
    assert mn.read_xmile(TEACUP.encode("utf-8")).stocks == ["Teacup_Temperature"]
    with pytest.raises(FileNotFoundError):
        mn.load("no_such_model.xmile")


def test_names_ignore_case_blanks_and_line_breaks():
    m = read(
        r"""
      <aux name="Births\nper Year"><eqn>3</eqn></aux>
      <aux name="a"><eqn>births_per_year + "BIRTHS PER YEAR" + Births_Per_Year</eqn></aux>
      <aux name="import"><eqn>1</eqn></aux>
      <aux name="2 fast"><eqn>import</eqn></aux>
    """
    )
    assert list(m.elements) == ["Births_per_Year", "a", "import_", "v_2_fast"]
    assert str(m.to_ir()["a"].equation) == "Births_per_Year + Births_per_Year + Births_per_Year"
    renamed = {e["name"]: e["message"]["en"] for e in entries(m, "changed")}
    assert "import_" in renamed["import"] and "Births_per_Year" in renamed["Births\\nper Year"]
    with pytest.raises(mn.ParseError, match="defined twice"):
        read('<aux name="A b"><eqn>1</eqn></aux><aux name="a_B"><eqn>2</eqn></aux>')


@pytest.mark.parametrize(
    "text, expected",
    [
        ("1 + 2 * 3 ^ 2", "1 + 2 * 3 ** 2"),
        ("-2 ^ 2", "-2 ** 2"),
        ("2 ^ -3 ^ 2", "2 ** (-3 ** 2)"),
        ("7 MOD 3 * 2", "MODULO(7, 3) * 2"),
        ("NOT a = b", "(not a) == b"),
        ("a <> b AND c >= 1 OR a < b", "a != b and c >= 1 or a < b"),
        ("a < b < c", "(a < b) < c"),
        ("a && b || !c", "a and b or not c"),
        (
            "IF a > 1 THEN b ELSE IF c THEN 1 ELSE 2",
            "IF_THEN_ELSE(a > 1, b, IF_THEN_ELSE(c, 1, 2))",
        ),
        ("1 + (IF a THEN b ELSE c) {a comment} * .5", "1 + IF_THEN_ELSE(a, b, c) * 0.5"),
        ("Time + DT + STARTTIME + STOPTIME + PI", "time + dt + initial_time + final_time + PI"),
        ("3e-05 + 1. + 007", "3e-05 + 1.0 + 7"),
        ("std.ABS(a) + moniac.SIGN(b) + moniac.FLOORDIV(a, b)", "ABS(a) + SIGN(b) + a // b"),
    ],
)
def test_equation_syntax(text, expected):
    m = read(
        f"""
      <aux name="a"><eqn>2</eqn></aux><aux name="b"><eqn>3</eqn></aux>
      <aux name="c"><eqn>4</eqn></aux>
      <aux name="y"><eqn>{text.replace("&", "&amp;").replace("<", "&lt;")}</eqn></aux>
    """
    )
    assert str(m.to_ir()["y"].equation) == expected
    m.run()


@pytest.mark.parametrize(
    "call, expected",
    [
        ("INT(x)", "x // 1"),
        ("LN(x) + LOG10(x) + ARCTAN(x)", "LN(x) + LOG10(x) + ARCTAN(x)"),
        ("MAX(x, 1, 2) + MIN(x, 1)", "MAX(x, 1, 2) + MIN(x, 1)"),
        ("SAFEDIV(x, 0) + SAFEDIV(x, 0, 5)", "ZIDZ(x, 0) + XIDZ(x, 0, 5)"),
        ("RANDOM(0, 1) + RANDOM(0, 1, 7)", "RANDOM_UNIFORM(0, 1) + RANDOM_UNIFORM(0, 1, 7)"),
        ("NORMAL(5, 2, 3)", "RANDOM_NORMAL(-INF, INF, 5, 2, 3)"),
        (
            "EXPRND(4) + EXPRND(4, 7)",
            "RANDOM_EXPONENTIAL(-INF, INF, 0, 4) + RANDOM_EXPONENTIAL(-INF, INF, 0, 4, 7)",
        ),
        (
            "POISSON(4) + POISSON(x, 7)",
            "RANDOM_POISSON(-INF, INF, 4, 0, 1) + RANDOM_POISSON(-INF, INF, x, 0, 1, 7)",
        ),
        ("DELAY(x, 2)", "DELAY_FIXED(x, 2, INITIAL(x))"),
        ("DELAY(x, 2, 0)", "DELAY_FIXED(x, 2, 0)"),
        ("DELAY1(x, 2) + DELAY1(x, 2, 0)", "DELAY1(x, 2) + DELAY1I(x, 2, 0)"),
        ("DELAY3(x, 2) + DELAY3(x, 2, 0)", "DELAY3(x, 2) + DELAY3I(x, 2, 0)"),
        ("DELAYN(x, 2, 4) + DELAYN(x, 2, 4, 9)", "DELAYN(x, 2, x, 4) + DELAYN(x, 2, 9, 4)"),
        ("SMTH1(x, 2) + SMTH1(x, 2, 0)", "SMOOTH(x, 2) + SMOOTHI(x, 2, 0)"),
        ("SMTH3(x, 2) + SMTH3(x, 2, 0)", "SMOOTH3(x, 2) + SMOOTH3I(x, 2, 0)"),
        ("SMTHN(x, 2, 4) + SMTHN(x, 2, 4, 9)", "SMOOTHN(x, 2, x, 4) + SMOOTHN(x, 2, 9, 4)"),
        ("TREND(x, 2) + TREND(x, 2, 0.1)", "TREND(x, 2, 0) + TREND(x, 2, 0.1)"),
        ("FORCST(x, 2, 3) + FORCST(x, 2, 3, 0)", "FORECAST(x, 2, 3) + FORECAST(x, 2, 3)"),
        ("INIT(x) + STEP(2, 1) + RAMP(2, 1)", "INITIAL(x) + STEP(2, 1) + RAMP(2, 1)"),
        ("PULSE(6, 2)", "6 / dt * PULSE(2, dt)"),
        ("PULSE(6)", "6 / dt * PULSE(initial_time, dt)"),
        ("PULSE(6, 1, 2)", "6 / dt * PULSE_TRAIN(1, dt, 2, INF)"),
        ("PI() + TANH(x)", "PI + TANH(x)"),
    ],
)
def test_standard_functions_map_to_moniac(call, expected):
    m = read(f'<aux name="x"><eqn>Time + 1</eqn></aux><aux name="y"><eqn>{call}</eqn></aux>')
    assert str(m.to_ir()["y"].equation) == expected
    run(m)


def test_int_rounds_down_and_mod_follows_the_divisor():
    # XMILE 1.0, section 3.3.1 and 3.5.1: INT is the next integer below, MOD the floored
    # remainder
    m = read(
        """
      <aux name="x"><eqn>Time - 2.5</eqn></aux>
      <aux name="whole"><eqn>INT(x)</eqn></aux>
      <aux name="rest"><eqn>x MOD 2</eqn></aux>
    """
    )
    df = m.run()
    assert df["whole"].tolist() == [-3, -2, -1, 0, 1]
    assert df["rest"].tolist() == [1.5, 0.5, 1.5, 0.5, 1.5]


def test_pulse_delivers_its_volume_once_or_every_interval():
    m = mn.read_xmile(
        document(
            """
      <stock name="once"><eqn>0</eqn><inflow>a</inflow></stock>
      <stock name="often"><eqn>0</eqn><inflow>b</inflow></stock>
      <flow name="a"><eqn>PULSE(6, 2)</eqn></flow>
      <flow name="b"><eqn>PULSE(6, 1, 2)</eqn></flow>
    """,
            '<sim_specs><start>0</start><stop>6</stop><dt reciprocal="true">4</dt></sim_specs>',
        )
    )
    assert m.dt == 0.25
    df = m.run()
    assert df["a"].max() == 24 and (df["a"] > 0).sum() == 1
    assert df["once"].iloc[-1] == 6
    assert df.loc[[0.75, 1.25, 3.25, 5.25, 6.0], "often"].tolist() == [0, 6, 12, 18, 18]


def test_an_unknown_function_is_an_error_that_names_it():
    with pytest.raises(mn.ParseError, match="no function 'LOGNORMAL'") as info:
        read('<aux name="y"><eqn>1 + LOGNORMAL(3, 1)</eqn></aux>')
    assert "aux[@name='y']" in str(info.value)
    for name in ("SINH", "PREVIOUS", "moniac.NOPE", "moniac.WITH_LOOKUP"):
        with pytest.raises(UnknownFunction):
            read_call(name, (ir.Number(1),))
    with pytest.raises(BadArguments):
        read_call("STEP", (ir.Number(1),))
    with pytest.raises(mn.ParseError, match="initial trend"):
        read('<aux name="y"><eqn>FORCST(Time, 2, 3, 0.5)</eqn></aux>')


@pytest.mark.parametrize("text", ["1 +", "(1", "1 2", "a $ b", "IF 1 THEN 2", '"open', ""])
def test_bad_equations_are_errors_with_their_place(text):
    with pytest.raises(mn.ParseError, match=r"aux\[@name='y'\]"):
        read(
            f'<aux name="x"><eqn>1</eqn></aux><aux name="y"><eqn>{text}</eqn>\n</aux>', strict=True
        )


def test_graphical_functions():
    m = read(
        """
      <gf name="table"><xscale min="0" max="4"/><ypts>0,10,20</ypts></gf>
      <gf name="beyond" type="extrapolate"><xpts sep=";">0;1</xpts><ypts>0,2</ypts></gf>
      <aux name="own"><eqn>Time</eqn><gf><xpts>0,2,4</xpts><ypts>5,5,9</ypts></gf></aux>
      <aux name="called"><eqn>table(Time) + LOOKUP(table, 1)</eqn></aux>
      <aux name="through"><eqn>LOOKUP(own, 3) + own(4)</eqn></aux>
      <aux name="far"><eqn>beyond(Time)</eqn></aux>
    """
    )
    assert m["table"].points == ((0, 0), (2, 10), (4, 20))
    assert m.elements["beyond"].extrapolate and not m.elements["table"].extrapolate
    df = m.run()
    assert df["own"].tolist() == [5, 5, 5, 7, 9]
    assert df["called"].tolist() == [5, 10, 15, 20, 25]
    assert df["through"].tolist() == [16] * 5
    assert df["far"].tolist() == [0, 2, 4, 6, 8]
    for bad in (
        '<gf name="t"><xpts>0,1</xpts></gf>',
        '<gf name="t"><ypts>0,1</ypts></gf>',
        '<gf name="t"><xpts>0,1,2</xpts><ypts>0,1</ypts></gf>',
        '<gf name="t"><xpts>0,x</xpts><ypts>0,1</ypts></gf>',
        '<gf name="t"><xscale min="a" max="1"/><ypts>0,1</ypts></gf>',
    ):
        with pytest.raises(mn.ParseError, match="graphical function"):
            read(bad)
    with pytest.raises(mn.ParseError, match="LOOKUP"):
        read('<aux name="y"><eqn>LOOKUP(3, 1)</eqn></aux>')


def test_flows_one_way_and_flows_on_several_stocks():
    m = read(
        """
      <stock name="a"><eqn>10</eqn><outflow>drain</outflow></stock>
      <stock name="b"><eqn>10</eqn><outflow>drain</outflow><inflow>fill</inflow></stock>
      <flow name="drain"><eqn>2 - Time</eqn><non_negative/></flow>
      <aux name="fill"><eqn>1</eqn></aux>
    """
    )
    df = m.run()
    assert df["drain"].tolist() == [2, 1, 0, 0, 0]  # MAX(2 - time, 0)
    assert df["a"].tolist() == [10, 8, 7, 7, 7]
    assert df["b"].tolist() == [10, 9, 9, 10, 11]
    assert m.elements["a"].outflows == ["drain"] and m.elements["fill"].kind == "flow"
    what = {e["what"] for e in entries(m, "changed")}
    assert {"non_negative_flow", "aux_as_flow"} <= what and not entries(m, "skipped")


def test_behavior_sets_the_default_and_an_element_overrides_it():
    m = mn.read_xmile(
        document(
            """
      <stock name="s"><eqn>1</eqn><inflow>one_way</inflow><inflow>both_ways</inflow></stock>
      <flow name="one way"><eqn>-1</eqn></flow>
      <flow name="both ways"><eqn>-1</eqn><non_negative>false</non_negative></flow>
    """,
            extra="<behavior><flow><non_negative/></flow></behavior>",
        )
    )
    df = m.run()
    assert df["one_way"].tolist() == [0] * 5 and df["both_ways"].tolist() == [-1] * 5


def test_control_variables_of_converted_files_become_settings():
    m = read(
        """
      <aux name="TIME STEP"><eqn>1</eqn></aux>
      <aux name="FINAL TIME"><eqn>4</eqn></aux>
      <aux name="SAVEPER"><eqn>TIME_STEP</eqn></aux>
      <aux name="y"><eqn>FINAL_TIME - Time + TIME_STEP</eqn></aux>
    """,
        strict=True,
    )
    assert list(m.elements) == ["y"]
    assert m.run()["y"].tolist() == [5, 4, 3, 2, 1]
    assert [e["what"] for e in entries(m, "changed")] == ["control"] * 3
    with pytest.raises(mn.ParseError, match="differs from the file's simulation settings"):
        read('<aux name="FINAL TIME"><eqn>99</eqn></aux>', strict=True)


def test_settings_method_saveper_and_their_places():
    specs = '<sim_specs method="gear, rk4" isee:save_interval="2" xmlns:isee="x"><start>1</start><stop>5</stop></sim_specs>'
    m = mn.read_xmile(document('<aux name="y"><eqn>1</eqn></aux>', specs))
    assert (m.start, m.stop, m.dt, m.method, m.saveper, m.time_unit) == (1, 5, 1, "rk4", 2, None)
    m = mn.read_xmile(document('<aux name="y"><eqn>1</eqn></aux>', '<sim_specs method="Gear"/>'))
    assert m.method == "euler" and [e["what"] for e in entries(m, "changed")] == ["method"]
    inside = document("", " ").replace(
        "<variables>", "<sim_specs><stop>7</stop><dt>0.5</dt></sim_specs><variables>"
    )
    assert (mn.read_xmile(inside).stop, mn.read_xmile(inside).dt) == (7, 0.5)
    with pytest.raises(mn.ParseError, match="not a number"):
        mn.read_xmile(document("", "<sim_specs><stop>later</stop></sim_specs>"))


def test_undeclared_vendor_prefixes_and_vendor_elements_are_tolerated():
    text = document(
        '<aux name="y"><eqn>1</eqn><isee:delay_aux/></aux><isee:dependencies/>',
        '<sim_specs isee:simulation_delay="0"><start>0</start><stop>2</stop></sim_specs>',
        extra='<isee:prefs layer="model"/><prefs xmlns="isee"/>',
    )
    assert "xmlns:isee" not in text
    m = mn.read_xmile(text)
    assert list(m.elements) == ["y"] and m.stop == 2


def test_drafts_of_xmile_without_a_variables_element():
    text = """<xmile version="1.0" xmlns="http://www.systemdynamics.org/XMILE">
  <sim_specs><start>0</start><stop>2</stop><dt>1</dt></sim_specs>
  <model>
    <stock name="s"><eqn>1</eqn><inflow>f</inflow><display x="1" y="2"/></stock>
    <flow name="f"><eqn>s</eqn></flow>
    <display/>
  </model>
</xmile>"""
    m = mn.read_xmile(text, strict=True)
    assert m.run()["s"].tolist() == [1, 2, 4]


# --------------------------------------------------------------------------
# the import report and strict=True
# --------------------------------------------------------------------------

SKIPS = {
    "array": '<aux name="x"><dimensions><dim name="d"/></dimensions><eqn>1</eqn></aux>',
    "array ": '<aux name="x"><eqn>y[d] + 1</eqn></aux>',
    "module_missing": '<module name="x"><connect to="a" from="b"/></module>',
    "module_resource": '<module name="x" resource="other.stmx"/>',
    "module_reference": '<aux name="x"><eqn>hares.density * 2</eqn></aux>',
    "conveyor": '<stock name="x"><eqn>1</eqn><conveyor><len>3</len></conveyor></stock>',
    "non_negative_inflow": '<stock name="x"><eqn>1</eqn><inflow>f</inflow><non_negative/></stock>'
    '<flow name="f"><eqn>1 - Time</eqn></flow>',
    "no_equation": '<aux name="x"><doc>nothing</doc></aux>',
    "gf_type": '<gf name="x" type="discrete"><xpts>0,1</xpts><ypts>1,1</ypts></gf>',
    "gf_type ": '<aux name="x"><eqn>Time</eqn><gf type="extrapolate"><xpts>0,1</xpts>'
    "<ypts>1,2</ypts></gf></aux>",
    "element": '<stream name="x"/>',
    "flow_missing": '<stock name="x"><eqn>1</eqn><inflow>nowhere</inflow></stock>',
}


@pytest.mark.parametrize("what", SKIPS)
def test_what_moniac_cannot_read_is_skipped_and_reported(what):
    text = document(SKIPS[what] + '<aux name="kept"><eqn>2</eqn></aux>')
    m = mn.read_xmile(text)
    (entry,) = entries(m, "skipped")
    assert entry["what"] == what.strip() and entry["name"] == "x"
    assert entry["where"].startswith("/xmile/model/variables/") and "'x'" in entry["where"]
    assert set(entry["message"]) == {"en", "ko"} and "x" in entry["message"]["ko"]
    assert "kept" in m
    if what.strip() not in ("non_negative_inflow", "flow_missing"):
        assert "x" not in m  # the element was left out
    with pytest.raises(mn.ParseError, match=r"strict=True.*/xmile/model/variables/"):
        mn.read_xmile(text, strict=True)


def test_other_models_are_ignored_and_a_macro_is_read_and_called():
    text = document('<aux name="kept"><eqn>2</eqn></aux>').replace(
        "<model>",
        '<macro name="double"><parm>x</parm><eqn>2 * x</eqn></macro>'
        '<model name="sub"><variables/></model><model>',
    )
    m = mn.read_xmile(text)
    assert not entries(m, "skipped")
    assert ("model_unused", "sub") in [(e["what"], e["name"]) for e in entries(m, "ignored")]
    m = mn.read_xmile(text.replace("<eqn>2</eqn>", "<eqn>double(2)</eqn>"), strict=True)
    assert m.run(include_constants=True)["kept"].tolist() == [4] * 5


# --------------------------------------------------------------------------
# macros: <macro>, <parm>, <eqn> and <variables> (XMILE 3.6.1, 4.8)
# --------------------------------------------------------------------------


def with_macros(variables: str, *macros: str, extra: str = "") -> str:
    """A document with ``macros`` before its model."""
    return document(variables, "", extra).replace("<model>", "".join(macros) + "<model>")


ACC = (
    '<macro name="ACC"><parm>input</parm><eqn>level</eqn><doc>adds up its input</doc>'
    '<variables><stock name="level"><eqn>0</eqn><inflow>fill</inflow></stock>'
    '<flow name="fill"><eqn>input</eqn></flow></variables></macro>'
)


def test_each_call_of_a_macro_with_a_stock_has_a_stock_of_its_own():
    text = with_macros(
        '<aux name="a"><eqn>ACC(1)</eqn></aux><flow name="b"><eqn>acc(2) + 0</eqn></flow>',
        ACC,
    )
    m = mn.read_xmile(text, strict=True)
    df = m.run()
    assert df["a"].tolist() == [0, 1, 2, 3, 4] and df["b"].tolist() == [0, 2, 4, 6, 8]
    (macro,) = m.to_ir().macros
    assert (macro.name, macro.params, macro.doc) == ("ACC", ("input",), "adds up its input")
    assert [e.kind for e in macro.elements] == ["stock", "flow"]
    assert mn.parse(m.to_markdown()).run().equals(df)


def test_a_macro_is_called_in_arrays_in_modules_and_by_other_macros():
    text = with_macros(
        '<aux name="k"><dimensions><dim name="r"/></dimensions>'
        '<element subscript="a"><eqn>1</eqn></element><element subscript="b"><eqn>2</eqn></element></aux>'
        '<aux name="y"><dimensions><dim name="r"/></dimensions><eqn>ACC(k)</eqn></aux>'
        '<module name="m"/><aux name="z"><eqn>m.w</eqn></aux>',
        ACC,
        '<macro name="twice"><parm>x</parm><eqn>ACC(x) + ACC(x)</eqn></macro>',
        extra='<dimensions><dim name="r"><elem name="a"/><elem name="b"/></dim></dimensions>',
    ).replace(
        "</xmile>",
        '<model name="m"><variables><aux name="w"><eqn>twice(3)</eqn></aux></variables></model></xmile>',
    )
    df = mn.read_xmile(text, strict=True).run()
    assert df["y[a]"].tolist() == [0, 1, 2, 3, 4] and df["y[b]"].tolist() == [0, 2, 4, 6, 8]
    assert df["z"].tolist() == [0, 6, 12, 18, 24]


def test_the_names_of_a_macro_are_its_own_and_never_those_of_moniac():
    """M01, M02: a macro, a parameter or a variable of a macro with the name of a
    function, of a time setting, of a variable of the model, of a dimension or of a
    macro, and a name with two underscores in a row."""
    text = with_macros(
        '<aux name="growth"><eqn>10</eqn></aux>'
        '<aux name="y"><eqn>SMTH1(2) + growth(0.5) + growth + a__b(1)</eqn></aux>',
        '<macro name="SMTH1"><parm>min</parm><eqn>MIN(min, 1) + delay</eqn>'
        '<variables><aux name="delay"><eqn>TIME * 0</eqn></aux></variables></macro>',
        '<macro name="growth"><parm>time</parm><eqn>time * 2</eqn></macro>',
        '<macro name="a__b"><parm>x</parm><eqn>d</eqn>'
        '<variables><aux name="d"><eqn>x * 100</eqn></aux></variables></macro>',
        extra='<dimensions><dim name="d"><elem name="e"/></dim></dimensions>',
    )
    m = mn.read_xmile(text, strict=True)
    names = {x.name: x for x in m.to_ir().macros}
    assert set(names) == {"SMTH1_", "growth_2", "a_b"}
    assert names["SMTH1_"].params == ("min_",) and names["growth_2"].params == ("time_",)
    assert [e.name for e in names["SMTH1_"].elements] == ["delay_"]
    assert [e.name for e in names["a_b"].elements] == ["d_2"]
    assert m.run(include_constants=True)["y"].tolist() == [112] * 5
    renamed = {(e["where"].rsplit("/", 1)[-1], e["name"]) for e in entries(m, "changed")}
    assert ("parm[1]", "min") in renamed and ("macro[@name='a__b']", "a__b") in renamed


@pytest.mark.parametrize(
    ("macros", "match"),
    [
        ('<macro name="f"><parm>X</parm><parm>x</parm><eqn>1</eqn></macro>', r"parm\[2\].*'x'"),
        (
            '<macro name="f"><parm>x</parm><eqn>1</eqn>'
            '<variables><aux name="X"><eqn>1</eqn></aux></variables></macro>',
            r"aux\[@name='X'\].*twice",
        ),
        ('<macro name="f"><parm>x</parm><eqn>y</eqn></macro>', r"macro\[@name='f'\].*'y'"),
        ('<macro name="f"><parm>x</parm><eqn>k + x</eqn></macro>', r"'k'"),
        ('<macro name="f"><parm>x</parm><eqn>m.v + x</eqn></macro>', r"'m.v'"),
    ],
)
def test_a_macro_reads_nothing_but_its_own_names(macros, match):
    """A name in a macro is one of its parameters or variables (XMILE 3.6.1), never a
    variable of a model."""
    text = with_macros(
        '<aux name="k"><eqn>1</eqn></aux><aux name="y"><eqn>f(k)</eqn></aux>', macros
    )
    with pytest.raises(mn.ParseError, match=match):
        mn.read_xmile(text)


def test_a_call_with_too_few_or_too_many_arguments_is_an_error_or_left_out():
    """M04: a default value of a parameter, which moniac's macros do not have, leaves out
    a call that needs it, and only such a call."""
    macro = '<macro name="f"><parm>x</parm><parm default="2">y</parm><eqn>x * y</eqn></macro>'
    for call in ("f()", "f(1, 2, 3)"):
        text = with_macros(f'<aux name="y"><eqn>{call}</eqn></aux>', macro)
        with pytest.raises(mn.ParseError, match=r"aux\[@name='y'\].*takes 2 parameters"):
            mn.read_xmile(text)
    text = with_macros(
        '<aux name="y"><eqn>f(1)</eqn></aux><aux name="z"><eqn>f(3, 4)</eqn></aux>', macro
    )
    m = mn.read_xmile(text)
    assert [(e["what"], e["name"]) for e in entries(m, "skipped")] == [("macro_default", "y")]
    assert ("macro_default_value", "f") in {(e["what"], e["name"]) for e in entries(m, "ignored")}
    assert m.run(include_constants=True)["z"].tolist() == [12] * 5


def test_macros_that_call_themselves_are_left_out_with_their_callers():
    """M05: XMILE lets a macro call itself, moniac does not."""
    text = with_macros(
        '<aux name="a"><eqn>f(1)</eqn></aux><aux name="b"><eqn>h(1)</eqn></aux>'
        '<aux name="c"><eqn>self(1)</eqn></aux><aux name="d"><eqn>ok(1)</eqn></aux>',
        '<macro name="f"><parm>x</parm><eqn>g(x)</eqn></macro>',
        '<macro name="g"><parm>x</parm><eqn>IF x > 0 THEN f(x - 1) ELSE 0</eqn></macro>',
        '<macro name="h"><parm>x</parm><eqn>f(x)</eqn></macro>',
        '<macro name="self"><parm>x</parm><eqn>self(x)</eqn></macro>',
        '<macro name="ok"><parm>x</parm><eqn>x</eqn></macro>',
    )
    m = mn.read_xmile(text)
    left = {(e["what"], e["name"]) for e in entries(m, "skipped")}
    assert {("macro_recursive", "f"), ("macro_recursive", "self")} <= left
    assert {("macro_call", "g"), ("macro_call", "h")} <= left
    assert {n for w, n in left if w == "macro_call"} >= {"a", "b", "c"}
    assert [x.name for x in m.to_ir().macros] == ["ok"] and list(m.elements) == ["d"]


def test_macros_nest_at_most_as_deep_as_the_macros_of_moniac():
    def chain(depth: int) -> str:
        macros = [
            f'<macro name="m{i}"><parm>x</parm><eqn>m{i + 1}(x)</eqn></macro>'
            for i in range(1, depth)
        ]
        macros.append(f'<macro name="m{depth}"><parm>x</parm><eqn>x</eqn></macro>')
        return with_macros('<aux name="y"><eqn>m1(1)</eqn></aux>', *macros)

    assert mn.read_xmile(chain(20), strict=True).run(include_constants=True)["y"].iloc[0] == 1
    with pytest.raises(mn.ParseError, match=r"more than 20 levels"):
        mn.read_xmile(chain(21))


@pytest.mark.parametrize(
    ("macro", "what"),
    [
        ('<macro name="f" filter="stock"><parm>x</parm><eqn>x</eqn></macro>', "macro_filter"),
        ('<macro name="f" namespace="isee"><parm>x</parm><eqn>x</eqn></macro>', "macro_namespace"),
        (
            '<macro name="f"><parm>x</parm><eqn>x</eqn><sim_specs><dt>0.5</dt></sim_specs>'
            "<variables/></macro>",
            "macro_sim_specs",
        ),
        (
            '<macro name="f"><parm>x</parm><eqn>x</eqn></macro>'
            '<macro name="F"><parm>x</parm><parm>y</parm><eqn>x</eqn></macro>',
            "macro_overload",
        ),
        (
            '<macro name="f"><parm>x</parm><eqn>t(x)</eqn><variables>'
            '<gf name="t"><xpts>0,1</xpts><ypts>0,1</ypts></gf></variables></macro>',
            "element",
        ),
        (
            '<macro name="f"><parm>x</parm><eqn>v</eqn><variables><aux name="v"><eqn>x</eqn>'
            "<gf><xpts>0,1</xpts><ypts>0,1</ypts></gf></aux></variables></macro>",
            "macro_graphical",
        ),
        (
            '<macro name="f"><parm>x</parm><eqn>v[a]</eqn><variables><aux name="v">'
            '<dimensions><dim name="r"/></dimensions><eqn>x</eqn></aux></variables></macro>',
            "macro_subscript",
        ),
        (
            '<macro name="f"><parm>x</parm><eqn>1</eqn><variables><module name="m"/></variables></macro>',
            "element",
        ),
        ('<macro name="f"><parm>x</parm><eqn>"x"(1)</eqn></macro>', "macro_graphical"),
        ('<macro name="f"><parm>x</parm><eqn>SUM(r[*])</eqn></macro>', "macro_subscript"),
        ('<macro name="f"><parm>x</parm></macro>', "no_equation"),
    ],
)
def test_a_macro_that_moniac_cannot_hold_is_left_out_with_its_callers(macro, what):
    text = with_macros(
        '<aux name="y"><eqn>f(1)</eqn></aux><aux name="kept"><eqn>2</eqn></aux>',
        macro,
        extra='<dimensions><dim name="r"><elem name="a"/></dim></dimensions>',
    )
    m = mn.read_xmile(text)
    skipped = [(e["what"], e["name"]) for e in entries(m, "skipped")]
    assert skipped[0][0] == what and ("macro_call", "y") in skipped
    assert list(m.elements) == ["kept"] and not m.to_ir().macros
    with pytest.raises(mn.ParseError, match="strict=True"):
        mn.read_xmile(text, strict=True)


def test_a_macro_in_a_namespace_is_left_out_also_where_its_name_is_qualified():
    text = with_macros(
        '<aux name="y"><eqn>isee.f(1)</eqn></aux>',
        '<macro name="f" namespace="isee"><parm>x</parm><eqn>x</eqn></macro>',
    )
    assert ("macro_call", "y") in {(e["what"], e["name"]) for e in entries(mn.read_xmile(text))}


def test_a_macro_in_an_initial_value_or_in_a_constant():
    """LANG-MACRO-2: moniac calls a macro in no initial value of a stock; a constant
    that calls one becomes an auxiliary, which computes the same."""
    text = with_macros(
        '<stock name="s"><eqn>f(1)</eqn></stock>'
        '<aux name="c" moniac:kind="const"><eqn>f(2)</eqn></aux>',
        '<macro name="f"><parm>x</parm><eqn>x * 10</eqn></macro>',
    ).replace("<xmile ", '<xmile xmlns:moniac="https://voidmain443.github.io/moniac/xmile" ')
    m = mn.read_xmile(text)
    assert [(e["what"], e["name"]) for e in entries(m, "skipped")] == [("macro_initial", "s")]
    assert m.elements["c"].kind == "aux"
    assert m.run(include_constants=True)["c"].tolist() == [20] * 5


def test_a_call_of_a_macro_never_means_a_table_and_a_name_of_moniac_never_a_macro():
    """M03: a table and a macro of one name could each be meant, and the name that
    moniac gives a macro is no name of the file."""
    gf = '<gf name="f"><xpts>0,1</xpts><ypts>0,1</ypts></gf>'
    macro = '<macro name="f"><parm>x</parm><eqn>x</eqn></macro>'
    with pytest.raises(mn.ParseError, match=r"aux\[@name='y'\].*'f' is defined twice"):
        mn.read_xmile(with_macros(gf + '<aux name="y"><eqn>f(1)</eqn></aux>', macro))
    text = with_macros(
        '<aux name="f"><eqn>1</eqn></aux><aux name="y"><eqn>f_2(1)</eqn></aux>', macro
    )
    with pytest.raises(mn.ParseError, match="no function 'f_2'"):
        mn.read_xmile(text)


def test_a_non_negative_stock_of_a_macro_limits_its_outflows():
    text = with_macros(
        '<aux name="y"><eqn>DRAIN(5)</eqn></aux>',
        '<macro name="DRAIN"><parm>start</parm><eqn>level</eqn><variables>'
        '<stock name="level"><eqn>start</eqn><outflow>out</outflow><non_negative/></stock>'
        '<flow name="out"><eqn>2</eqn></flow></variables></macro>',
    )
    m = mn.read_xmile(text, strict=True)
    assert m.run()["y"].tolist() == [5, 3, 1, 0, 0]
    assert ("non_negative_outflow", "out") in {
        (e["what"], e["name"]) for e in entries(m, "changed")
    }


def test_a_non_negative_stock_that_nothing_lowers_loses_nothing():
    m = read(
        """
      <stock name="s"><eqn>1</eqn><inflow>f</inflow><non_negative/></stock>
      <flow name="f"><eqn>1</eqn><non_negative/></flow>
    """,
        strict=True,
    )
    assert "non_negative_stock_free" in {e["what"] for e in entries(m, "changed")}
    with pytest.raises(mn.ParseError, match="non-negative"):
        read(
            '<stock name="s"><eqn>1</eqn><inflow>f</inflow><non_negative/></stock>'
            '<flow name="f"><eqn>-1</eqn></flow>',
            strict=True,
        )


# a stock of 5 with two outflows of 2 a step: "a" in both directions, "b" one way only
DRAINED = """
      <stock name="s"><eqn>5</eqn><outflow>{first}</outflow><outflow>{second}</outflow>
        <non_negative/></stock>
      <flow name="a"><eqn>2</eqn></flow>
      <flow name="b"><eqn>2</eqn><non_negative/></flow>
"""


def test_a_non_negative_stock_limits_its_outflows_in_the_order_it_lists_them():
    """XMILE 4.2 and 4.8.4: each outflow takes at most what the stock holds for one time
    step, less what the outflows listed before it took."""
    m = read(DRAINED.format(first="a", second="b"), strict=True)
    df = m.run()
    assert df["s"].tolist() == [5, 1, 0, 0, 0]
    assert df["a"].tolist() == [2, 1, 0, 0, 0] and df["b"].tolist() == [2, 0, 0, 0, 0]
    assert str(m.elements["a"].equation) == "MIN(2, s / dt)"
    assert str(m.elements["b"].equation) == "MAX(MIN(2, s / dt - a), 0)"
    changed = [(e["what"], e["name"]) for e in entries(m, "changed")]
    assert changed == [
        ("non_negative_flow", "b"),
        ("non_negative_outflow", "a"),
        ("non_negative_outflow", "b"),
    ]
    entry = entries(m, "changed")[-1]
    assert "'s'" in entry["message"]["en"] and "'s'" in entry["message"]["ko"]
    assert "MIN(" in entry["message"]["en"] and "타임스텝" in entry["message"]["ko"]
    # the other order gives the other flow the first share
    df = read(DRAINED.format(first="b", second="a")).run()
    assert df["b"].tolist() == [2, 1, 0, 0, 0] and df["a"].tolist() == [2, 0, 0, 0, 0]


def test_an_inflow_that_can_be_negative_is_not_limited_and_the_report_says_so():
    """The limit is on the outflows only (4.8.4). Below zero, an outflow in both
    directions flows back in, and one that goes one way only stays at zero."""
    both = read(
        '<stock name="s"><eqn>1</eqn><inflow>g</inflow><outflow>a</outflow><non_negative/></stock>'
        '<flow name="g"><eqn>-3</eqn></flow><flow name="a"><eqn>1</eqn></flow>'
    )
    assert both.run()["s"].tolist() == [1, -3, -3, -3, -3]
    assert both.run()["a"].tolist() == [1, -3, -3, -3, -3]
    (entry,) = entries(both, "skipped")
    assert (entry["what"], entry["name"]) == ("non_negative_inflow", "s")
    assert "'g'" in entry["message"]["en"] and "'g'" in entry["message"]["ko"]
    one_way = read(
        '<stock name="s"><eqn>1</eqn><inflow>g</inflow><outflow>a</outflow><non_negative/></stock>'
        '<flow name="g"><eqn>-3</eqn></flow><flow name="a"><eqn>1</eqn><non_negative/></flow>'
    )
    assert one_way.run()["a"].tolist() == [1, 0, 0, 0, 0]
    assert one_way.run()["s"].tolist() == [1, -3, -6, -9, -12]
    with pytest.raises(mn.ParseError, match="non-negative in the file"):
        read(
            '<stock name="s"><eqn>1</eqn><inflow>g</inflow><non_negative/></stock>'
            '<flow name="g"><eqn>-3</eqn></flow>',
            strict=True,
        )
    # an inflow that is a number that is not negative, or that goes one way only, is safe
    for inflow in (
        '<aux name="g"><eqn>3</eqn></aux>',
        '<flow name="g"><eqn>-3</eqn><non_negative/></flow>',
    ):
        read(
            '<stock name="s"><eqn>1</eqn><inflow>g</inflow><non_negative/></stock>' + inflow,
            strict=True,
        )


@pytest.mark.parametrize(
    ("file", "model", "own", "limited"),
    [
        ("<stock><non_negative/></stock>", "", "", True),
        (
            "<stock><non_negative/></stock>",
            "<stock><non_negative>false</non_negative></stock>",
            "",
            False,
        ),
        ("", "<stock><non_negative/></stock>", "", True),
        ("<stock><non_negative/></stock>", "<flow><non_negative/></flow>", "", True),
        ("<stock><non_negative/></stock>", "", "<non_negative>false</non_negative>", False),
        ("<non_negative/>", "", "", True),
        ("<non_negative/><stock><non_negative>false</non_negative></stock>", "", "", False),
        ("", "", "<non_negative/>", True),
        ("<non_negative>false</non_negative>", "", "<non_negative/>", True),
    ],
)
def test_behavior_makes_stocks_non_negative_and_a_stock_can_say_otherwise(
    file, model, own, limited
):
    """XMILE 2.6: the stock's own setting, then the model's <behavior>, then the file's;
    in a <behavior>, the section for stocks before the setting for every element."""
    text = document(
        f'<stock name="s"><eqn>1</eqn><outflow>f</outflow>{own}</stock>'
        '<flow name="f"><eqn>2</eqn></flow>',
        extra=f"<behavior>{file}</behavior>" if file else "",
    )
    if model:
        text = text.replace("<model>", f"<model><behavior>{model}</behavior>")
    df = mn.read_xmile(text, strict=True).run()
    assert df["s"].tolist() == ([1, 0, 0, 0, 0] if limited else [1, -1, -3, -5, -7])


def test_a_flow_between_non_negative_stocks_and_a_flow_out_of_two_of_them():
    m = read(
        """
      <stock name="a"><eqn>5</eqn><outflow>f</outflow><non_negative/></stock>
      <stock name="b"><eqn>0</eqn><inflow>f</inflow><non_negative/></stock>
      <flow name="f"><eqn>2</eqn></flow>
      <stock name="p"><eqn>3</eqn><outflow>d</outflow><non_negative/></stock>
      <stock name="q"><eqn>10</eqn><outflow>d</outflow><non_negative/></stock>
      <flow name="d"><eqn>2</eqn></flow>
    """,
        strict=True,
    )
    df = m.run()
    assert df["a"].tolist() == [5, 3, 1, 0, 0] and df["b"].tolist() == [0, 2, 4, 5, 5]
    assert df["f"].tolist() == [2, 2, 1, 0, 0]
    # one value for the flow, which each stock loses: the smaller of the two limits
    assert df["d"].tolist() == [2, 1, 0, 0, 0] and df["q"].tolist() == [10, 8, 7, 7, 7]
    assert str(m.elements["d"].equation) == "MIN(MIN(2, p / dt), q / dt)"
    entry = next(e for e in entries(m, "changed") if e["name"] == "d")
    assert "'p', 'q'" in entry["message"]["en"]


def test_non_negative_stocks_with_dimensions_limit_each_element():
    m = mn.read_xmile(
        document(
            """
      <stock name="s"><dimensions><dim name="r"/></dimensions>
        <element subscript="a"><eqn>3</eqn></element><element subscript="b"><eqn>1</eqn></element>
        <outflow>f</outflow><outflow>g</outflow><non_negative/></stock>
      <flow name="f"><dimensions><dim name="r"/></dimensions><eqn>2</eqn></flow>
      <flow name="g"><dimensions><dim name="r"/></dimensions>
        <element subscript="a"><eqn>1</eqn></element><element subscript="b"><eqn>1</eqn></element>
      </flow>
    """,
            extra='<dimensions><dim name="r"><elem name="a"/><elem name="b"/></dim></dimensions>',
        ),
        strict=True,
    )
    df = m.run()
    assert df["s[a]"].tolist() == [3, 0, 0, 0, 0] and df["s[b]"].tolist() == [1, 0, 0, 0, 0]
    assert df["f[a]"].tolist() == [2, 0, 0, 0, 0] and df["f[b]"].tolist() == [1, 0, 0, 0, 0]
    assert df["g[a]"].tolist() == [1, 0, 0, 0, 0] and df["g[b]"].tolist() == [0, 0, 0, 0, 0]
    # an outflow with other dimensions than the stock gets no limit, and the report says so
    other = mn.read_xmile(
        document(
            '<stock name="s"><dimensions><dim name="r"/></dimensions><eqn>1</eqn>'
            "<outflow>h</outflow><non_negative/></stock>"
            '<flow name="h"><eqn>2</eqn></flow>',
            extra='<dimensions><dim name="r"><elem name="a"/><elem name="b"/></dim></dimensions>',
        )
    )
    (entry,) = entries(other, "skipped")
    assert (entry["what"], entry["name"]) == ("non_negative_dims", "s")
    assert str(other.elements["h"].equation) == "2"


def test_an_outflow_that_the_file_lacks_takes_no_share():
    m = read(
        '<stock name="s"><eqn>3</eqn><outflow>nowhere</outflow><outflow>f</outflow>'
        '<non_negative/></stock><flow name="f"><eqn>2</eqn></flow>'
    )
    assert [e["what"] for e in entries(m, "skipped")] == ["flow_missing"]
    assert str(m.elements["f"].equation) == "MIN(2, s / dt)"
    assert m.run()["s"].tolist() == [3, 1, 0, 0, 0]


def test_the_limit_is_the_same_under_runge_kutta():
    """XMILE gives no rule for other methods than Euler: the limit is written the same,
    with DT, and every stage of the method computes it."""
    text = document(
        DRAINED.format(first="a", second="b").replace("<outflow>b</outflow>", ""),
        '<sim_specs method="RK4"><start>0</start><stop>4</stop><dt>1</dt></sim_specs>',
    )
    df = mn.read_xmile(text, strict=True).run()
    # from t=1 on a stage is limited: the last stage of that step takes 1, the others 2
    np.testing.assert_allclose(df["s"].to_numpy(), [5, 3, 3 - 11 / 6, 0.4375, 0.1640625])


def test_a_model_read_with_the_limit_is_written_with_it_and_not_as_non_negative():
    m = read(DRAINED.format(first="a", second="b"), strict=True)
    text = m.to_xmile()
    assert "non_negative" not in text and "<eqn>MAX(MIN(2, s / DT - a), 0)</eqn>" in text
    back = mn.read_xmile(text, strict=True)
    assert not [e for e in entries(back) if "non_negative" in e["what"]]
    assert back.run().equals(m.run())


def test_the_limits_of_a_stock_with_many_outflows_are_counted_before_they_are_written():
    def stock(count: int) -> str:
        outflows = "".join(f"<outflow>f{i}</outflow>" for i in range(count))
        flows = "".join(f'<flow name="f{i}"><eqn>1</eqn></flow>' for i in range(count))
        return f'<stock name="s"><eqn>1000</eqn>{outflows}<non_negative/></stock>{flows}'

    m = read(stock(200))
    last = next(e.equation for e in m.to_ir() if e.name == "f199")
    assert {n.id for n in mn.ir.walk(last) if isinstance(n, mn.ir.Name)} == {
        "s", "dt", *(f"f{i}" for i in range(199))
    }  # fmt: skip
    with pytest.raises(mn.ParseError, match="50000"):
        read(stock(300))  # 300 * 299 names of earlier outflows


def test_a_stock_that_a_stock_below_zero_fills_through_the_limit_is_in_the_report():
    """A non-negative stock that starts below zero: the limit makes its outflow in both
    directions negative, as XMILE writes it (4.8.4), and that flow takes from the
    non-negative stock that it fills, which can then go below zero."""
    below = (
        '<stock name="A"><eqn>{start}</eqn><outflow>f</outflow><non_negative/></stock>'
        '<stock name="B"><eqn>1</eqn><inflow>f</inflow><non_negative/></stock>'
        '<aux name="k"><eqn>-4</eqn></aux><flow name="f"><eqn>2</eqn></flow>'
    )
    for start in ("-4", "k"):
        m = read(below.format(start=start))
        df = m.run()
        assert df["A"].tolist() == [-4, 0, 0, 0, 0] and df["B"].tolist() == [1, -3, -3, -3, -3]
        (entry,) = entries(m, "skipped")
        assert (entry["what"], entry["name"]) == ("non_negative_inflow", "B")
        assert "'f'" in entry["message"]["en"] and "'f'" in entry["message"]["ko"]
        assert "non_negative_stock_free" not in {e["what"] for e in entries(m)}
        with pytest.raises(mn.ParseError, match="'B' is non-negative in the file"):
            read(below.format(start=start), strict=True)
    m = read(below.format(start="3"), strict=True)  # a start that is not below zero
    assert m.run()["B"].tolist() == [1, 3, 4, 4, 4]
    # a flow that goes one way only stays at zero, and the stock below zero stays there
    one_way = below.format(start="-4").replace(
        "<eqn>2</eqn></flow>", "<eqn>2</eqn><non_negative/></flow>"
    )
    df = read(one_way, strict=True).run()
    assert df["A"].tolist() == [-4] * 5 and df["B"].tolist() == [1] * 5


def test_a_file_whose_method_cannot_run_the_limit_says_so_and_how_to_run_it():
    """The limit holds DT; a method that takes steps of its own refuses such a model."""
    stock = DRAINED.format(first="a", second="b")
    for method, told in (("RK45", True), ("rk23", True), ("RK4", False), ("Euler", False)):
        specs = f'<sim_specs method="{method}"><start>0</start><stop>4</stop><dt>1</dt></sim_specs>'
        m = mn.read_xmile(document(stock, specs), strict=True)
        found = [e for e in entries(m, "changed") if e["what"] == "non_negative_method"]
        assert bool(found) is told, method
        if told:
            (entry,) = found
            assert entry["where"] == "/xmile/sim_specs"
            assert "rk4" in entry["message"]["en"] and "rk4" in entry["message"]["ko"]
            with pytest.raises(mn.SimulationError, match="use euler, rk2 or rk4"):
                m.run()
            assert m.run(method="rk4")["s"].iloc[-1] >= 0
    # no limit, no entry
    plain = mn.read_xmile(
        document('<aux name="x"><eqn>TIME</eqn></aux>', specs.replace("Euler", "RK45"))
    )
    assert not entries(plain)


@pytest.mark.parametrize(
    ("text", "told"),
    [("no", True), ("0", True), ("maybe", True)]
    + [(t, False) for t in ("true", "", " TRUE ", "false")],
)
def test_a_text_of_non_negative_that_is_neither_true_nor_false_is_in_the_report(text, told):
    """XMILE writes the mark as ``<non_negative/>`` and turns it off with ``false``. Any
    other text counts as the mark, which the file may not mean."""
    m = read(
        f'<stock name="s"><eqn>5</eqn><outflow>a</outflow><non_negative>{text}</non_negative>'
        '</stock><flow name="a"><eqn>2</eqn></flow>'
    )
    found = [e for e in entries(m, "skipped") if e["what"] == "non_negative_text"]
    assert len(found) == told
    limited = text.strip().lower() != "false"
    assert m.run()["s"].tolist() == ([5, 3, 1, 0, 0] if limited else [5, 3, 1, -1, -3])
    if told:
        assert found[0]["where"].endswith("stock[@name='s']/non_negative")
        assert f"'{text}'" in found[0]["message"]["en"] and f"'{text}'" in found[0]["message"]["ko"]
    # in a <behavior>, once however many stocks it makes non-negative
    stocks = "".join(f'<stock name="s{i}"><eqn>1</eqn></stock>' for i in range(3))
    m = mn.read_xmile(
        document(stocks, extra=f"<behavior><non_negative>{text}</non_negative></behavior>")
    )
    assert len([e for e in entries(m) if e["what"] == "non_negative_text"]) == told


# --------------------------------------------------------------------------
# modules: <module>, <connect> and the <model> that a module names (XMILE 3.7.4, 4.7)
# --------------------------------------------------------------------------


def with_models(root: str, *models: tuple[str, str], extra: str = "", specs: str = "") -> str:
    """A document with the root model ``root`` and a named model for each pair."""
    text = document(root, specs, extra)
    named = "".join(f'<model name="{n}"><variables>{v}</variables></model>' for n, v in models)
    return text.replace("</xmile>", named + "</xmile>")


SUPPLY = (
    "Sub Model",
    """
      <aux name="supply" access="input"><eqn>1</eqn></aux>
      <stock name="level"><eqn>0</eqn><inflow>fill</inflow></stock>
      <flow name="fill"><eqn>supply</eqn></flow>
      <aux name="output" access="output"><eqn>level * 10</eqn></aux>
    """,
)


def test_a_module_and_its_model_become_a_module_of_moniac():
    """The example of XMILE 4.7.1: a connection into the module and one out of it."""
    text = with_models(
        """
      <module name="Sub Model">
        <connect to="supply" from=".rate"/>
        <connect to=".back" from="Sub_Model.output"/>
      </module>
      <aux name="rate" access="output"><eqn>2</eqn></aux>
      <aux name="back" access="input"><eqn>{nothing yet}</eqn></aux>
      <aux name="total"><eqn>back + Sub_Model.level</eqn></aux>
    """,
        SUPPLY,
    )
    m = mn.read_xmile(text, strict=True)
    assert m.to_ir().modules == (ir.Module("Sub_Model", ("supply",), ("output",)),)
    df = m.run()
    assert df["Sub_Model.level"].tolist() == [0, 2, 4, 6, 8]  # its supply is the rate
    assert df["total"].tolist() == [0, 22, 44, 66, 88]  # back is the output of the module
    elements = {e.name: e for e in m.to_ir()}
    assert elements["Sub_Model.supply"].equation == ir.Name("rate")
    assert elements["back"].equation == ir.Name("Sub_Model.output")
    renamed = [(e["what"], e["name"]) for e in entries(m, "changed")]
    assert ("name", "Sub Model") in renamed
    # the model reads and runs the same as text
    assert mn.parse(m.to_markdown()).run().equals(df)


def test_a_module_inside_a_module_and_a_connection_at_their_common_ancestor():
    text = with_models(
        '<module name="outer"><connect to="inner.x" from=".base"/></module>'
        '<aux name="base"><eqn>3</eqn></aux>',
        ("outer", '<module name="inner"/><aux name="y"><eqn>inner.z * 2</eqn></aux>'),
        (
            "inner",
            '<aux name="x" access="input"><eqn>0</eqn></aux>'
            '<aux name="z" access="output"><eqn>x + 1</eqn></aux>',
        ),
    )
    m = mn.read_xmile(text, strict=True)
    assert [mod.name for mod in m.to_ir().modules] == ["outer", "outer.inner"]
    assert m.run(include_constants=True)["outer.y"].tolist() == [8] * 5


def test_inputs_that_nothing_connects_and_a_stock_that_stands_for_an_input():
    text = with_models(
        '<module name="m"><connect to="other" from=".source"/></module>'
        '<stock name="source"><eqn>5</eqn></stock>',
        (
            "m",
            '<aux name="own" access="input"><eqn>4</eqn></aux>'
            '<aux name="empty" access="input"><eqn>{Enter equation for use when not hooked up}</eqn></aux>'
            '<stock name="other" access="input"><eqn>{nothing}</eqn><non_negative/></stock>'
            '<aux name="y"><eqn>own + other</eqn></aux>',
        ),
    )
    m = mn.read_xmile(text)
    assert m.run(include_constants=True)["m.y"].tolist() == [9] * 5
    assert [(e["what"], e["name"]) for e in entries(m, "skipped")] == [("no_equation", "empty")]
    changed = {(e["what"], e["name"]) for e in entries(m, "changed")}
    assert ("input_stock", "other") in changed
    assert not any(e["what"].startswith("non_negative") for e in entries(m))
    assert m.to_ir().modules[0].inputs == ("own", "other")  # inputs are auxiliaries
    assert m.elements["m.own"].kind == "aux"


def test_inputs_without_access_are_inputs_where_a_connection_gives_them_a_value():
    """Drafts of XMILE write no access="input"; the hares and lynxes of Stella 10."""
    text = with_models(
        '<module name="m"><connect to="x" from=".a"/></module><aux name="a"><eqn>7</eqn></aux>',
        ("m", '<aux name="x"><eqn>1</eqn></aux><aux name="y"><eqn>x * 2</eqn></aux>'),
    )
    m = mn.read_xmile(text, strict=True)
    assert m.to_ir().modules == (ir.Module("m", ("x",), ()),)
    assert m.run(include_constants=True)["m.y"].tolist() == [14] * 5


@pytest.mark.parametrize(
    ("root", "models", "match"),
    [
        (
            '<module name="a"/>',
            [("a", '<module name="a"/>')],
            r"model\[@name='a'\].*inside its own",
        ),
        (
            '<module name="a"/><module name="b"/>',
            [("a", ""), ("b", '<module name="a"/>')],
            r"model\[@name='b'\]/variables/module\[@name='a'\].*second module",
        ),
        (
            '<module name="a"><connect to="x" from=".k"/><connect to="x" from=".k"/></module>'
            '<aux name="k"><eqn>1</eqn></aux>',
            [("a", '<aux name="x"><eqn>0</eqn></aux>')],
            r"connect\[@to='x'\].*connected a second time",
        ),
        ('<module name="a"/>', [("a", ""), ("A", "")], r"/xmile/model\[3\].*defined twice"),
    ],
)
def test_modules_that_no_file_can_mean_are_errors_that_name_the_place(root, models, match):
    with pytest.raises(mn.ParseError, match=match):
        mn.read_xmile(with_models(root, *models))


def test_modules_nest_at_most_as_deep_as_the_modules_of_moniac():
    def chain(depth: int) -> str:
        models = [(f"m{i}", f'<module name="m{i + 1}"/>') for i in range(1, depth)]
        models.append((f"m{depth}", '<aux name="x"><eqn>1</eqn></aux>'))
        return with_models('<module name="m1"/>', *models)

    m = mn.read_xmile(chain(20), strict=True)
    assert "m1." + ".".join(f"m{i}" for i in range(2, 21)) + ".x" in m.elements
    with pytest.raises(mn.ParseError, match=r"module\[@name='m21'\].*20"):
        mn.read_xmile(chain(21))


def test_a_module_of_another_file_is_never_opened_and_the_report_says_what_to_do(tmp_path):
    other = tmp_path / "other.stmx"
    other.write_text(document('<aux name="x"><eqn>1</eqn></aux>'), encoding="utf-8")
    text = with_models(
        f'<module name="m" resource="{other}"/><aux name="y"><eqn>m.x + 1</eqn></aux>'
        '<module name="nowhere"/><aux name="kept"><eqn>2</eqn></aux>'
    )
    m = mn.read_xmile(text)
    skipped = [(e["what"], e["name"]) for e in entries(m, "skipped")]
    assert skipped == [
        ("module_resource", "m"),
        ("module_missing", "nowhere"),
        ("module_reference", "y"),
    ]
    entry = entries(m, "skipped")[0]
    assert "<model>" in entry["message"]["en"] and "<model>" in entry["message"]["ko"]
    assert "other.stmx" in entry["message"]["en"] and not m.to_ir().modules
    assert list(m.elements) == ["kept"]


def test_a_connection_that_names_nothing_or_cannot_be_held_is_left_out():
    text = with_models(
        '<module name="m"><connect to="x" from=".missing"/><connect to="t" from=".k"/>'
        '<connect to="s" from=".k"/></module><aux name="k"><eqn>3</eqn></aux>',
        (
            "m",
            '<aux name="x"><eqn>1</eqn></aux><gf name="t"><xpts>0,1</xpts><ypts>0,1</ypts></gf>'
            '<stock name="s"><eqn>2</eqn><inflow>f</inflow></stock><flow name="f"><eqn>1</eqn></flow>',
        ),
    )
    m = mn.read_xmile(text)
    assert [e["what"] for e in entries(m, "skipped")] == [
        "connect_missing",
        "connect_kind",
        "connect_kind",
    ]
    assert m.run()["m.s"].tolist() == [2, 3, 4, 5, 6]  # the stock keeps its flows
    with pytest.raises(mn.ParseError, match="strict=True"):
        mn.read_xmile(text, strict=True)


def test_a_flow_that_goes_one_way_only_stays_so_when_a_connection_gives_its_value():
    """The connection gives the value of the flow, and the mark is the flow's: an option
    of XMILE takes the value that the flow computes (4.8.4)."""
    tank = (
        '<stock name="water"><eqn>4</eqn><inflow>fill</inflow><outflow>drain</outflow>'
        "<non_negative/></stock>"
        '<flow name="fill"><eqn>0</eqn><non_negative/></flow>'
        '<flow name="drain"><eqn>0</eqn><non_negative/></flow>'
    )
    root = (
        '<aux name="push"><eqn>-3</eqn></aux><aux name="pull"><eqn>{pull}</eqn></aux>'
        '<module name="tank"><connect to="fill" from=".push"/>'
        '<connect to="drain" from=".pull"/></module>'
    )
    m = mn.read_xmile(with_models(root.format(pull=0), ("tank", tank)), strict=True)
    df = m.run()
    assert df["tank.fill"].tolist() == [0] * 5 and df["tank.water"].tolist() == [4] * 5
    assert str(m.elements["tank.fill"].equation) == "MAX(push, 0)"
    changed = [(e["what"], e["name"]) for e in entries(m, "changed")]
    assert ("non_negative_flow", "fill") in changed and ("non_negative_flow", "drain") in changed
    # an outflow that a connection fills is limited by the stock as well
    df = mn.read_xmile(with_models(root.format(pull=3), ("tank", tank)), strict=True).run()
    assert df["tank.drain"].tolist() == [3, 1, 0, 0, 0] and df["tank.water"].tolist() == [
        4,
        1,
        0,
        0,
        0,
    ]
    # without the mark, the connected flow takes the value as it is
    both = tank.replace('"fill"><eqn>0</eqn><non_negative/>', '"fill"><eqn>0</eqn>')
    m = mn.read_xmile(with_models(root.format(pull=0), ("tank", both)))
    assert m.run()["tank.fill"].tolist() == [-3] * 5
    assert [e["what"] for e in entries(m, "skipped")] == ["non_negative_inflow"]


def test_a_second_model_without_a_name_is_left_out_and_the_report_says_so():
    """A file has one root model: of two without a name the first is read."""
    text = document('<aux name="x"><eqn>TIME</eqn></aux>').replace(
        "</xmile>", '<model><variables><aux name="y"><eqn>2</eqn></aux></variables></model></xmile>'
    )
    m = mn.read_xmile(text)
    assert m.run()["x"].tolist() == [0, 1, 2, 3, 4] and "y" not in m.elements
    (entry,) = entries(m, "skipped")
    assert (entry["what"], entry["where"]) == ("model_unnamed", "/xmile/model[2]")
    assert entry["message"]["en"] and entry["message"]["ko"]
    with pytest.raises(mn.ParseError, match="another model without a name"):
        mn.read_xmile(text, strict=True)


def test_a_model_with_settings_of_its_own_is_run_with_those_of_the_whole_model():
    same = '<sim_specs method="Euler"><start>0</start><stop>4</stop><dt>1</dt></sim_specs>'
    other = "<sim_specs><dt>0.5</dt></sim_specs>"
    for specs, skipped in ((same, []), (other, ["module_sim_specs"])):
        text = with_models('<module name="m"/>', ("m", '<aux name="x"><eqn>1</eqn></aux>'))
        text = text.replace('<model name="m">', f'<model name="m">{specs}')
        assert [e["what"] for e in entries(mn.read_xmile(text), "skipped")] == skipped


def test_names_of_a_file_with_modules_never_read_as_the_path_of_a_module():
    """In moniac ``a__b`` and the element ``b`` of the module ``a`` are one name
    (LANG-MOD-5), so no name of a file with modules gets two underscores in a row."""
    text = with_models(
        '<module name="a"/><aux name="a__b"><eqn>1</eqn></aux><aux name="A"><eqn>2</eqn></aux>'
        '<aux name="y"><eqn>a__b + a.b + "A"</eqn></aux>',
        ("a", '<aux name="b"><eqn>10</eqn></aux><aux name="c__d"><eqn>b</eqn></aux>'),
    )
    m = mn.read_xmile(text, strict=True)
    assert all("__" not in name for name in m.elements)
    assert m.run(include_constants=True)["y"].tolist() == [13] * 5
    assert [mod.name for mod in m.to_ir().modules] == ["a"]  # the variable "A" is a_2
    renamed = {e["name"]: e["message"]["en"] for e in entries(m, "changed") if e["what"] == "name"}
    assert "a_b" in renamed["a__b"] and "A_2" in renamed["A"] and "c_d" in renamed["c__d"]


def test_each_model_has_its_own_behavior():
    model = (
        '<stock name="s"><eqn>1</eqn><outflow>f</outflow></stock><flow name="f"><eqn>2</eqn></flow>'
    )
    text = with_models('<module name="m"/>' + model, ("m", model))
    text = text.replace(
        '<model name="m">', '<model name="m"><behavior><stock><non_negative/></stock></behavior>'
    )
    df = mn.read_xmile(text, strict=True).run()
    assert df["m.s"].tolist() == [1, 0, 0, 0, 0] and df["s"].tolist() == [1, -1, -3, -5, -7]


def test_arrays_and_graphical_functions_of_a_module_are_read_from_outside():
    text = with_models(
        '<module name="m"><connect to="base" from=".start"/></module>'
        '<aux name="start"><dimensions><dim name="r"/></dimensions><eqn>2</eqn></aux>'
        '<aux name="total"><eqn>SUM(m.s[*]) + m.s[a] + m.tab(TIME)</eqn></aux>',
        (
            "m",
            '<aux name="base" access="input"><dimensions><dim name="r"/></dimensions><eqn>0</eqn></aux>'
            '<stock name="s"><dimensions><dim name="r"/></dimensions><eqn>base</eqn></stock>'
            '<gf name="tab"><xpts>0,4</xpts><ypts>0,40</ypts></gf>',
        ),
        extra='<dimensions><dim name="r"><elem name="a"/><elem name="b"/></dim></dimensions>',
    )
    m = mn.read_xmile(text, strict=True)
    assert m.run()["total"].tolist() == [6, 16, 26, 36, 46]


def test_the_diagram_is_ignored_and_the_report_is_plain_data():
    text = TEACUP.replace("</variables>", "</variables><views><view/></views>")
    m = mn.read_xmile(text, strict=True)
    (layout,) = entries(m, "ignored")
    assert layout["what"] == "layout" and layout["where"] == "/xmile/model/views"
    again = mn.from_ir(ir.Model.from_json(m.to_ir().to_json()))
    assert again.meta["import"] == m.meta["import"]
    mn.set_lang("ko")
    assert "구조도" in mn.io.report.msg_text(layout)


def test_documents_that_are_not_xmile_or_not_safe_are_refused():
    with pytest.raises(mn.ParseError, match="not well-formed"):
        mn.read_xmile("<xmile><model>")
    with pytest.raises(mn.ParseError, match="not well-formed"):
        mn.read_xmile('<xmile><a:b c="1"></xmile>')
    with pytest.raises(mn.ParseError, match="root element is <html>"):
        mn.read_xmile("<html/>")
    with pytest.raises(mn.ParseError, match="no <model>"):
        mn.read_xmile(f"<xmile {NS}/>")
    bomb = '<!DOCTYPE x [<!ENTITY a "aaaa"><!ENTITY b "&a;&a;&a;">]>\n' + TEACUP
    with pytest.raises(mn.ParseError, match="document type"):
        mn.read_xmile(bomb)


def test_model_text_is_never_evaluated():
    # an equation is parsed by the XMILE parser; Python syntax in it is a syntax error
    for text in ("__import__('os').system('true')", "x.__class__", "[1 for a in b]", "lambda: 1"):
        with pytest.raises(mn.ParseError):
            read(
                f'<aux name="x"><eqn>1</eqn></aux><aux name="y"><eqn>{text}</eqn></aux>',
                strict=True,
            )


# --------------------------------------------------------------------------
# writing
# --------------------------------------------------------------------------


def test_a_model_with_dimensions_is_written_with_dimensions_and_arrayed_variables():
    assert "regional_migration" in WITH_DIMS
    m = mn.load("regional_migration")
    text = m.to_xmile()
    assert '<dim name="region">' in text and '<elem name="capital"/>' in text
    assert '<element subscript="capital">' in text  # a value for each element
    assert "<eqn>population[region] * birth_rate</eqn>" in text  # subscripts are written
    assert "<eqn>SUM(out_migration[*])</eqn>" in text  # a marked subscript is *
    back = mn.read_xmile(text, strict=True)
    assert back.meta["import"]["entries"] == []
    ours, theirs = m.to_ir(), back.to_ir()
    assert (theirs.dims, theirs.elements, theirs.settings) == (
        ours.dims,
        ours.elements,
        ours.settings,
    )
    pd.testing.assert_frame_equal(back.run(), m.run())
    # PySD gets the same document with the form of a mark that it reads
    assert "<eqn>SUM(out_migration[region!])</eqn>" in xmile_for_pysd(m)


def test_a_model_with_modules_is_written_as_models_and_pysd_gets_none():
    m = mn.load("solow_population")
    text = m.to_xmile()
    assert '<module name="economy">' in text and '<model name="labour">' in text
    assert '<connect to="population_growth" from="labour.growth_rate"/>' in text
    assert "<eqn>economy.y * labour.population</eqn>" in text
    back = mn.read_xmile(text, strict=True)
    assert back.to_ir().elements == m.to_ir().elements
    assert back.to_ir().modules == m.to_ir().modules
    with pytest.raises(mn.ModelError, match=r"PySD gets no model with modules.*labour.*to_xmile"):
        xmile_for_pysd(m)
    macro = mn.parse("macro F(x):\n return x * 2\nend\naux y = F(time)")
    with pytest.raises(mn.ModelError, match="F"):
        xmile_for_pysd(macro)
    mn.set_lang("ko")
    try:
        with pytest.raises(mn.ModelError, match=r"PySD.*labour.*SD-Markdown"):
            xmile_for_pysd(m)
    finally:
        mn.set_lang("en")


NESTED = """@sim stop=4 dt=1
const area = 2
module outer:
  input rate = area * 2
  module inner:
    input scale = 3
    stock level = 1
    flow grow: -> level = level * scale / 10
    output level
  end
  aux seen = inner.level + area + rate
  output seen
end
module other:
  input x = outer.seen
  module inner:
    aux z = area * 10
  end
end
aux total = outer.seen + other.inner.z + other.x
"""


def test_nested_modules_and_modules_of_one_name_are_written_and_read_back():
    m = mn.parse(NESTED)
    text = m.to_xmile()
    # a name of a model is unique in a document; moniac:name keeps the module's
    assert '<module name="inner_2" moniac:name="inner">' in text
    assert "<eqn>outer.seen + inner_2.z + other.x</eqn>" in text
    assert '<connect to="x" from="outer.seen"/>' in text  # an input of one name
    assert "<eqn>.area * 2</eqn>" in text  # any other input keeps its equation
    assert '<stock name="level" access="output">' in text
    assert '<aux name="scale" access="input">' in text
    back = mn.read_xmile(text, strict=True)
    assert back.to_ir().elements == m.to_ir().elements
    assert back.to_ir().modules == m.to_ir().modules
    assert back.run().equals(m.run())
    # a moniac:name that the model has already, or that is no name of moniac, is not taken
    for given in ("rate", "a__b", "x.y", "class"):
        other = text.replace(
            '<module name="inner">', f'<module name="inner" moniac:name="{given}">'
        )
        assert "outer.inner.level" in mn.read_xmile(other, strict=True).elements


def test_a_table_of_a_module_is_defined_by_its_bare_name():
    """A graphical function carries its local name, unquoted, also when XMILE has the name
    itself (an equation quotes it); a table inside an equation of a module gets a name in
    that module."""
    m = mn.parse(
        "@sim stop=2\nmodule a:\n  lookup ABS = (0, 10), (1, 20), (2, 30)\n  aux z = ABS(1)\n"
        "  aux y = WITH_LOOKUP(time, ((0, 1), (2, 3))) * 2\nend\naux w = a.z + a.y\n"
    )
    text = m.to_xmile()
    assert '<gf name="ABS">' in text and '<eqn>"ABS"(1)</eqn>' in text
    assert '<gf name="y_table">' in text and "<eqn>y_table(TIME) * 2</eqn>" in text
    back = mn.read_xmile(text, strict=True)
    assert back.run().equals(m.run())
    entries = back.meta["import"]["entries"]
    assert [(e["action"], e["name"]) for e in entries] == [("changed", "ABS")]


def test_macros_are_written_with_their_stocks_and_read_back():
    m = mn.parse(
        "@sim stop=4 dt=1\nmacro ACC(input):\n  stock level = 0\n"
        "  flow fill: -> level = input\n  return level\nend\n"
        "macro TWICE(x):\n  return ACC(x) + ACC(x)\nend\naux a = ACC(1)\naux b = TWICE(time)\n"
    )
    text = m.to_xmile()
    assert '<macro name="TWICE">' in text and "<parm>input</parm>" in text
    assert "<eqn>ACC(x) + ACC(x)</eqn>" in text
    back = mn.read_xmile(text, strict=True)
    assert back.to_ir().macros == m.to_ir().macros
    assert back.to_ir().elements == m.to_ir().elements
    assert back.run().equals(m.run())


@pytest.mark.spec("LANG-LIMIT-1")
@pytest.mark.parametrize(
    ("text", "match"),
    [
        ("module m:\n  stock s = 5\nend\nflow drain: m.s -> = 1\n", "joins the stock 'm.s'"),
        (
            "macro G(x):\n  aux t = WITH_LOOKUP(x, ((0, 0), (1, 10)))\n  return t\nend\n"
            "aux y = G(0.5)\n",
            "'t' looks a value up",
        ),
        (
            "macro G(x):\n  aux t = WITH_LOOKUP(x, ((0, 0), (1, 10))) + 1\n  return t\nend\n"
            "aux y = G(0.5)\n",
            "'t' looks a value up",
        ),
        (
            "macro H(f, x):\n  return f(x)\nend\nlookup tab = (0, 0), (1, 10)\naux y = H(tab, 0.5)\n",
            "'H' looks a value up",
        ),
        ("module labour:\n  aux x = 1\nend\naux Labour = 2\n", "Labour"),
    ],
)
def test_what_xmile_has_no_place_for_is_refused_with_how_to_save_it(text, match):
    m = mn.parse(text)
    assert m.run() is not None
    with pytest.raises(mn.ModelError, match=match) as caught:
        m.to_xmile()
    assert "save" in str(caught.value) or "differ" in str(caught.value)


@pytest.mark.parametrize(
    ("text", "match"),
    [
        (
            "module m:\n  const pi = 3\n  aux real = PI * 2\n  output real\nend\naux y = m.real\n",
            r"variable 'm\.pi' has a name that XMILE uses itself \(PI\)",
        ),
        (
            "module m:\n  const starttime = 100\n  aux real = initial_time + 1\n  output real\n"
            "end\naux y = m.real\n",
            r"'m\.starttime'.*\(STARTTIME\)",
        ),
        (
            "module m:\n  const final__time = 3\n  aux y = final__time * 2\n  output y\nend\n"
            "aux z = m.y\n",
            r"'m\.final__time'.*\(FINAL TIME\)",
        ),
        (
            "macro CIRCLE(pi):\n  return PI * pi\nend\naux y = CIRCLE(2)\n",
            r"variable 'pi' of the macro 'CIRCLE'.*\(PI\)",
        ),
        (
            "macro G(x):\n  aux stoptime = x * 2\n  return stoptime + final_time\nend\naux y = G(4)\n",
            r"'stoptime' of the macro 'G'.*\(STOPTIME\)",
        ),
    ],
)
def test_a_name_that_xmile_has_itself_is_refused_in_every_model_and_macro(text, match):
    """A reader looks among the variables of a model, or of a macro, before the names of
    XMILE: ``pi`` in the model of a module would be what the module's ``PI`` reads."""
    m = mn.parse(text + "@sim start=5 stop=7\n")
    assert m.run() is not None
    with pytest.raises(mn.ModelError, match=match):
        m.to_xmile()
    mn.set_lang("ko")
    try:
        with pytest.raises(mn.ModelError, match="XMILE도 스스로 씁니다"):
            m.to_xmile()
    finally:
        mn.set_lang("en")
    # the same name where no equation there uses the name of XMILE reads back as it was
    fine = mn.parse(
        "module m:\n  const pi = 3\n  aux real = pi * 2\n  output real\nend\naux y = PI * m.real\n"
    )
    back = mn.read_xmile(fine.to_xmile(), strict=True)
    assert back.run()["y"].iloc[-1] == fine.run()["y"].iloc[-1] == 6 * np.pi


@pytest.mark.parametrize(
    ("macro", "word"),
    [
        ("MIN_", "MIN"),
        ("ABS_", "ABS"),
        ("Delay_Fixed_", "DELAY_FIXED"),
        ("THEN", "THEN"),
        ("Mod", "MOD"),
    ],
)
def test_a_macro_with_the_name_of_a_function_or_a_word_of_xmile_is_refused(macro, word):
    """A reader calls the macro of a document before a function of its name, and ``MIN_``
    and ``MIN`` are one name in XMILE; ``THEN`` and ``MOD`` are words of an equation."""
    m = mn.parse(
        f"macro {macro}(a):\n  aux r = a * 10\n  return r\nend\n"
        f"aux z = ABS(-3) + MIN(4, 9)\naux w = {macro}(4)\n@sim stop=2\n"
    )
    assert m.run()["z"].iloc[-1] == 7 and m.run()["w"].iloc[-1] == 40
    with pytest.raises(
        mn.ModelError, match=rf"the macro '{macro}' has, for XMILE, the name {word}"
    ):
        m.to_xmile()
    mn.set_lang("ko")
    try:
        with pytest.raises(mn.ModelError, match=rf"매크로 '{macro}'.*{word}"):
            m.to_xmile()
    finally:
        mn.set_lang("en")


def test_a_file_read_with_names_that_xmile_has_is_refused_when_written_again():
    """The reader renames an auxiliary ``dt`` of a module and a macro ``MIN``, and writes
    the limit of a non-negative stock with DT and MIN: written again, the document would
    read them as the variable and the macro."""
    stock = (
        '<stock name="s"><eqn>5</eqn><outflow>a</outflow><non_negative/></stock>'
        '<flow name="a"><eqn>8</eqn></flow>'
    )
    in_module = with_models(
        '<module name="m"/>', ("m", stock + '<aux name="dt"><eqn>100</eqn></aux>')
    )
    macro = '<macro name="MIN"><parm>a</parm><parm>b</parm><eqn>a + b</eqn></macro>'
    with_macro = document(stock + '<aux name="y"><eqn>MIN(1, 2)</eqn></aux>', extra=macro)
    for text, column, match in (
        (in_module, "m.s", r"'m\.dt_'.*\(DT\)"),
        (with_macro, "s", r"the macro 'MIN_' has, for XMILE, the name MIN"),
    ):
        m = mn.read_xmile(text, strict=True)
        assert m.run()[column].tolist() == [5, 0, 0, 0, 0]
        with pytest.raises(mn.ModelError, match=match):
            m.to_xmile()


def test_an_input_that_is_the_time_or_pi_is_written_without_a_connection():
    m = mn.parse(
        "dim r: a, b\nmodule m:\n  input clock = time\n  input step = dt\n  input c = PI\n"
        "  input w[r] = time\n  aux y = clock * step + c\n  output y\nend\naux z = m.y\n"
        "@sim stop=2 dt=0.5\n"
    )
    text = m.to_xmile()
    assert "<connect" not in text
    back = mn.read_xmile(text, strict=True)
    assert back.to_ir().modules == m.to_ir().modules
    ours, theirs = m.run(), back.run()
    assert list(theirs.columns) == list(ours.columns)
    np.testing.assert_array_equal(theirs.to_numpy(), ours.to_numpy())


@pytest.mark.parametrize("name", LIBRARY)
def test_library_models_round_trip_with_identical_results(name, tmp_path):
    m = mn.load(name)
    path = tmp_path / f"{name}.xmile"
    text = m.to_xmile(path)
    assert path.read_text(encoding="utf-8") == text == m.to_xmile()  # deterministic
    back = mn.read_xmile(path, strict=True)
    assert back.name == m.name and back.title == mn.i18n.pick(m.meta.get("title"), "en")
    assert list(back.elements) == list(m.elements)
    assert back.to_ir().settings == m.to_ir().settings
    assert {n: e.unit for n, e in back.elements.items()} == {
        n: e.unit for n, e in m.elements.items()
    }
    ours, theirs = run(m, include_constants=True), run(back, include_constants=True)
    assert list(ours.columns) == list(theirs.columns)
    assert ours.index.equals(theirs.index)
    np.testing.assert_allclose(theirs.to_numpy(), ours.to_numpy(), rtol=1e-9, atol=0)
    again = mn.read_xmile(back.to_xmile(), name=back.name)
    assert again.to_ir() == back.to_ir()  # stable from here on


EVERYTHING = """
@sim start=0 stop=4 dt=0.5 saveper=1 method=rk4 time_unit=year
aux x = time - 2.2
aux a = INTEGER(x) + x // 1 + x // 0.3 + x % 0.7 + MODULO(x, 0.7) + POWER(2, x) + 2 ** -x
aux b = XIDZ(x, INTEGER(time) - 2, 7) + ZIDZ(1, x) + LOG(time + 1, 2) + QUANTUM(x, 0.4)
aux c = IF_THEN_ELSE(x > 0 and not x > 1 or x == -2.2, 1, 2) + (3 if 0 <= x < 1 else 4)
aux d = PULSE(1, 1) + PULSE_TRAIN(0, 0.5, 2, 10) + RAMP(2, 1, 3) + RAMP(1, 1) + STEP(3, 2)
aux e = SMOOTHN(x, 2, 1, 3) + DELAYN(x, 2, 1, 2) + SMOOTHI(x, 2, 5) + DELAY3I(x, 2, 0)
aux f = WITH_LOOKUP(time, ((0, 1), (4, 9))) * 2 + tab(time) - -x ** 2 + (-x) ** 2 - (x - (x - 1))
aux g = FORECAST(time + 1, 2, 3) + INITIAL(x + 3) + NPV(1, 0.1, 0, 1) + TREND(time + 1, 2, 0)
aux h = SIGN(x) + ROUND(x) + TANH(x) + AND(x > 0, x < 1) + OR(x > 1, NOT(x > 0)) + SQRT(time)
aux step = SAMPLE_IF_TRUE(time > 2, x, 0) + saveper + time_step + initial_time + final_time + PI
aux k = step + MIN(x, 1, 2) + MAX(-x, 0) + DELAY_FIXED(x, 1, 0) + SMOOTH(x, 2) + DELAY1(x, 2)
aux noise = RANDOM_UNIFORM(0, 1, 3) + RANDOM_NORMAL(-INF, INF, 0, 1) + RANDOM_NORMAL(-1, 1, 0, 1)
aux whole = WITH_LOOKUP(x * 2, ((-5, 0), (5, 10)))
aux pink = PINK_NOISE(0, 1, 2) + XIDZ(1, RANDOM_UNIFORM(0, 1), 0) + INTEGER(RANDOM_UNIFORM(0, 9))
aux draws = RANDOM_EXPONENTIAL(-INF, INF, 0, 4, 2) + RANDOM_EXPONENTIAL(0, 3, 0, 4) + RANDOM_GAMMA(0, 9, 2, 0, 1)
aux counts = RANDOM_POISSON(-INF, INF, time, 0, 1) + RANDOM_POISSON(-INF, INF, 3, 1, 1) + RANDOM_BINOMIAL(0, 9, 0.5, 4, 0, 1)
aux shapes = RANDOM_BETA(0, 1, 2, 2, 0, 1) + RANDOM_WEIBULL(0, 9, 2, 0, 1) + RANDOM_TRIANGULAR(0, 9, 1, 2, 3)
aux areas = LOOKUP_AREA(tab, 0, x) + LOOKUP_INVERT(tab, 5.5) + LOOKUP_FORWARD(tab, x) + LOOKUP_BACKWARD(tab, x)
aux lines = DELAY_CONVEYOR(time, 2, 0, 5) + QUEUE_FIFO(time, 2) + ACTIVE_INITIAL(x, 3)
lookup tab = (0, 0), (1, 5), (4, 6)
stock s = 1 [widgets]  # A stock & its <doc>
stock r = INTEG(x - s, 2)
stock q = 0
flow fl: s -> q = s / 3 [widgets/year]
const big = INF
const small = -0.5
const computed = small * 2
data dd = 3
"""


def test_every_construct_round_trips(tmp_path):
    m = mn.parse(EVERYTHING, name="everything")
    m.data("series", ([0, 2, 4], [1.0, 3.0, 2.0]))
    text = m.to_xmile()
    assert 'method="RK4" time_units="year" moniac:saveper="1.0"' in text
    assert (
        "<doc>A stock &amp; its &lt;doc&gt;</doc>" in text and "<units>widgets/year</units>" in text
    )
    assert '<aux name="step">' in text and '"step" + MIN' in text  # a reserved word, quoted
    back = mn.read_xmile(text, name="everything", strict=True)
    assert back.to_ir().settings == m.to_ir().settings
    with warnings.catch_warnings():
        warnings.simplefilter("error")  # the rewritten equations warn no more than the model
        ours, theirs = m.run(include_constants=True), back.run(include_constants=True)
    assert ours.index.equals(theirs.index)
    # XMILE has no data variable, no INTEG and no table inside an equation
    assert sorted(set(theirs.columns) - set(ours.columns)) == ["r_net_flow"]
    assert back.elements["dd"].kind == "const" and back.elements["series"].kind == "aux"
    assert back.lookup_names == ["tab", "f_table"]
    for column in ours.columns:
        np.testing.assert_array_equal(theirs[column].to_numpy(), ours[column].to_numpy(), column)
    flow = back.elements["fl"]
    assert (flow.source, flow.target, flow.unit) == ("s", "q", "widgets/year")
    assert back.elements["s"].doc == "A stock & its <doc>"


def test_functions_xmile_lacks_go_into_the_moniac_namespace():
    m = mn.parse(EVERYTHING)
    text = m.to_xmile()
    assert '<options namespace="std, moniac"/>' in text
    for call in (
        "moniac.TANH(x)",
        "moniac.SIGN(x)",
        "moniac.ROUND(x)",
        "moniac.QUANTUM(x, 0.4)",
        "moniac.PULSE_TRAIN(0, 0.5, 2, 10)",
        "moniac.RAMP(2, 1, 3)",
        "moniac.NPV(1, 0.1, 0, 1)",
        "moniac.RANDOM_NORMAL(-1, 1, 0, 1)",
        "moniac.RANDOM_EXPONENTIAL(0, 3, 0, 4)",
        "moniac.RANDOM_POISSON(-INF, INF, 3, 1, 1)",
        "moniac.LOOKUP_AREA(tab, 0, x)",
        "moniac.DELAY_CONVEYOR(TIME, 2, 0, 5)",
        "moniac.QUEUE_FIFO(TIME, 2)",
        "moniac.ACTIVE_INITIAL(x, 3)",
        "moniac.FLOORDIV(x, 0.3)",
        "moniac.XIDZ(1, RANDOM(0, 1), 0)",  # a draw must not be written twice
        "moniac.INTEGER(RANDOM(0, 9))",
        "moniac.saveper",
    ):
        assert call in text, call
    # and what XMILE can say is said in XMILE
    for standard in (
        "NORMAL(0, 1)",
        "EXPRND(4, 2)",
        "POISSON(TIME)",
        "RANDOM(0, 1, 3)",
        "SMTHN(x, 2, 3, 1)",
        "DELAYN(x, 2, 2, 1)",
        "DELAY(x, 1, 0)",
        "FORCST(TIME + 1, 2, 3)",
        "INIT(x + 3)",
        "(LN(TIME + 1) / LN(2))",
        "INT(x)",
        "x MOD 0.7",
        "(IF x = 0 THEN 0 ELSE 1 / x)",
        "STARTTIME + STOPTIME + PI",
    ):
        assert standard in text, standard
    assert "moniac.PULSE(" not in text  # written as the comparison of times that defines it


def test_pulse_is_written_out_only_for_fixed_steps():
    m = mn.parse("aux p = PULSE(1, 0.5)\n@sim stop=3 dt=0.25")
    written = "IF TIME + DT / 2 > 1 AND TIME + DT / 2 < 1 + MAX(0.5, DT) THEN 1 ELSE 0"
    assert written in html.unescape(m.to_xmile())
    m.method = "rk45"
    assert "moniac.PULSE(1, 0.5)" in m.to_xmile() and 'method="RK45"' in m.to_xmile()
    assert mn.read_xmile(m.to_xmile()).method == "rk45"


def test_expression_writer_brackets():
    scope = mn.parse(
        "aux a = 1\naux b = 2\naux c = 3\n@sim stop=1"
    )  # names for the equations below
    for text in (
        "(a + b) * c",
        "a - (b - c)",
        "a / (b * c)",
        "a ** b ** c",
        "(a ** b) ** c",
        "(-a) ** b",
        "-a ** b",
        "a ** -b",
        "-(a + b)",
        "not (a and b)",
        "(a or b) and c",
        "(a < b) == (b < c)",
        "a < b < c",
        "a if b else c",
        "a - -b",
    ):
        scope.aux("y", text)
        back = mn.read_xmile(scope.to_xmile())
        assert run(back)["y"].tolist() == run(scope)["y"].tolist(), text
    writer = xmile_expr.Writer(str, lambda call, write: "f()")
    assert writer.text(ir.Binary("**", ir.Number(-2), ir.Number(2))) == "(-2) ^ 2"
    assert writer.text(ir.Number(float("-inf"))) == "-INF"
    with pytest.raises(TypeError):
        writer.text(ir.Points(((0.0, 1.0),)))


def test_what_xmile_cannot_hold_is_an_error():
    m = mn.Model("m")
    m.const("Rate", 1)
    m.const("rate", 2)
    with pytest.raises(mn.ModelError, match="differ only in case"):
        m.to_xmile()
    m = mn.Model("m")
    m.data("later")
    with pytest.raises(mn.ModelError, match="at run time"):
        m.to_xmile()
    m = mn.Model("m")
    m.aux("y", mn.vectorize(lambda t: t, name="python_function")(mn.time))
    with pytest.raises(mn.ModelError, match="Python function"):
        m.to_xmile()
    m = mn.Model("m")
    m.aux("y", mn.get_data_at_time(m.data("d", ([0, 2], [1.0, 3.0])), mn.time - 1))
    with pytest.raises(mn.ModelError, match="GET_DATA_AT_TIME reads a data variable"):
        m.to_xmile()


def test_stock_side_flow_lists_and_korean_names_are_written():
    m = mn.Model("한글", stop=3)
    m.stock("재고", 10, outflows=["출고"], unit="개")
    m.stock("창고", 0, inflows=["출고"])
    m.flow("출고", "재고 / 2")
    back = mn.read_xmile(m.to_xmile(), strict=True)
    assert back.elements["출고"].kind == "flow"
    assert run(back)["창고"].tolist() == run(m)["창고"].tolist() == [0, 5, 7.5, 8.75]
    assert not [e for e in entries(back, "changed") if e["what"] == "name"]


@pytest.mark.spec("LANG-EXPR-3")
def test_a_comparison_of_a_comparison_is_grouped_as_xmile_says():
    """Operators of one level join to the left in XMILE (section 3.3.1), and ``=`` and
    ``<>`` are a level below the others: ``3 > 2 > 1`` is ``(3 > 2) > 1``, which is 0,
    where the same text in moniac is a chain, which is 1."""
    cases = {
        "3 &gt; 2 &gt; 1": ("(3 > 2) > 1", 0, True),
        "(3 &gt; 2) &gt; 1": ("(3 > 2) > 1", 0, False),
        "3 &gt; (2 &gt; 1)": ("3 > (2 > 1)", 1, False),
        "1 = 2 &lt; 3": ("1 == (2 < 3)", 1, True),
        "2 &lt; 3 = 1": ("(2 < 3) == 1", 1, True),
        "0 &lt; 5 &lt; 3": ("(0 < 5) < 3", 1, True),
        "1 + (3 &gt; 2) &gt; 1": ("1 + (3 > 2) > 1", 1, False),
        "IF 3 &gt; 2 &gt; 1 THEN 1 ELSE 0": ("IF_THEN_ELSE((3 > 2) > 1, 1, 0)", 0, True),
    }
    for text, (equation, value, reported) in cases.items():
        m = read(f'<aux name="y"><eqn>{text}</eqn></aux>')
        assert m.elements["y"].equation == equation, text
        assert run(m)["y"].iloc[-1] == value, text
        found = [e for e in entries(m, "changed") if e["what"] == "comparison_row"]
        assert len(found) == (1 if reported else 0), text
        if reported:
            assert "(a > b) > c" in found[0]["message"]["en"] and found[0]["name"] == "y"
        for again in (mn.parse(m.to_markdown()), mn.read_xmile(m.to_xmile())):
            assert run(again)["y"].iloc[-1] == value, text
    # moniac's own chain is written as the pairs it means, and reads back as they are
    chain = mn.parse("aux y = 3 > 2 > 1\n@sim stop=1")
    assert run(chain)["y"].iloc[-1] == 1
    assert run(mn.read_xmile(chain.to_xmile()))["y"].iloc[-1] == 1


def test_a_table_of_a_variable_that_an_equation_calls_is_one_lookup():
    m = read(
        '<aux name="effect"><eqn>TIME</eqn><gf><xscale min="0" max="4"/>'
        "<ypts>0,10,20,30,40</ypts></gf></aux>"
        '<aux name="y"><eqn>effect(1.5) + effect(3)</eqn></aux>'
    )
    assert m.elements["y"].equation == "effect_table(1.5) + effect_table(3)"
    assert m.elements["effect_table"].points == ((0, 0), (1, 10), (2, 20), (3, 30), (4, 40))
    assert run(m)["y"].tolist() == [45] * 5 and run(m)["effect"].tolist() == [0, 10, 20, 30, 40]
    (entry,) = [e for e in entries(m, "changed") if e["what"] == "gf_called"]
    assert entry["name"] == "effect" and "'effect_table'" in entry["message"]["en"]
    back = mn.read_xmile(m.to_xmile(), strict=True)
    assert run(back)["y"].tolist() == [45] * 5


def test_delays_without_an_initial_value_start_at_their_input():
    m = read(
        '<aux name="x"><eqn>10 + TIME</eqn></aux>'
        '<aux name="fixed"><eqn>DELAY(x, 2)</eqn></aux>'
        '<aux name="third"><eqn>DELAYN(x, 2, 3)</eqn></aux>'
        '<aux name="smooth"><eqn>SMTHN(x, 2, 3)</eqn></aux>'
    )
    assert m.elements["fixed"].equation == "DELAY_FIXED(x, 2, INITIAL(x))"
    assert m.elements["third"].equation == "DELAYN(x, 2, x, 3)"
    assert m.elements["smooth"].equation == "SMOOTHN(x, 2, x, 3)"
    out = run(m)
    assert out["fixed"].tolist() == [10, 10, 10, 11, 12]
    assert out["third"].iloc[0] == out["smooth"].iloc[0] == 10


@pytest.mark.spec("LANG-LIMIT-1")
def test_flows_that_the_stocks_of_a_file_name_are_written_as_ends_in_markdown():
    m = read(
        '<stock name="a"><eqn>25</eqn><outflow>move</outflow></stock>'
        '<stock name="b"><eqn>10</eqn><inflow>move</inflow><inflow>fill</inflow></stock>'
        '<flow name="move"><eqn>a / 5</eqn></flow><flow name="fill"><eqn>1</eqn></flow>'
    )
    text = m.to_markdown()
    assert "flow move: a -> b = a / 5" in text and "flow fill: -> b = 1" in text
    assert run(mn.parse(text)).equals(run(m))
    both = read(
        '<stock name="a"><eqn>25</eqn><outflow>out</outflow></stock>'
        '<stock name="b"><eqn>10</eqn><outflow>out</outflow></stock>'
        '<flow name="out"><eqn>1</eqn></flow>'
    )
    assert run(both).iloc[-1].to_dict() == {"a": 21, "b": 6, "out": 1}
    with pytest.raises(mn.ModelError, match="'a' and 'b' both name the flow 'out'"):
        both.to_markdown()
    assert run(mn.read_xmile(both.to_xmile())).equals(run(both))
    extended = read(
        '<aux name="y"><eqn>g(TIME)</eqn></aux>'
        '<gf name="g" type="extrapolate"><xscale min="0" max="1"/><ypts>0,1</ypts></gf>'
    )
    assert run(extended)["y"].iloc[-1] == 4
    with pytest.raises(mn.ModelError, match="lookup 'g' extends"):
        extended.to_markdown()
