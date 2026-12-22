"""The Vensim reader: the import report, strict=True and what the reader accepts.

The models here were written for these tests.
"""

import pytest

import moniac as mn

END = """
INITIAL TIME = 0
    ~ Month ~ |
FINAL TIME = 4
    ~ Month ~ |
TIME STEP = 1
    ~ Month [0,?] ~ |
SAVEPER = TIME STEP
    ~ Month ~ |
"""


def read(equations: str, **kwargs):
    return mn.read_vensim(equations + END, **kwargs)


def entries(model, action=None):
    found = model.meta["import"]["entries"]
    return [e for e in found if action is None or e["action"] == action]


def test_the_report_names_lines_and_strict_accepts_what_loses_nothing():
    text = (
        """{UTF-8}
Stock Level = INTEG(inflow rate, 5)
    ~ widgets [0,100]
    ~ A stock. |

inflow rate = GAME(2)
    ~ widgets/Month ~ ~ :SUPPLEMENTARY |

********************************************************
    .Control
********************************************************~
        Simulation Control Parameters
    |
"""
        + END
        + "\n\\\\\\---/// Sketch information - do not modify anything except names\nV300\n"
    )
    m = mn.read_vensim(text, strict=True)  # nothing was left out
    assert m.meta["import"]["format"] == "vensim"
    found = {e["what"]: e for e in entries(m)}
    assert {"layout", "unit_range", "game", "group", "flag", "name"} <= set(found)
    assert found["game"]["action"] == "changed" and found["game"]["where"] == "line 6"
    ranges = {e["name"]: e["where"] for e in entries(m, "ignored") if e["what"] == "unit_range"}
    assert ranges == {"Stock Level": "line 2", "TIME STEP": "line 19"}
    assert found["layout"]["where"].startswith("line ")
    assert set(found["game"]["message"]) == {"en", "ko"}
    assert m.elements["Stock_Level"].unit == "widgets"
    assert m.run()["Stock_Level"].tolist() == [5, 7, 9, 11, 13]
    assert m.saveper is None and m.time_unit == "Month"


def test_renamed_variables_are_reported():
    m = read('"Rate (per year)" = 2 ~~|\nclass = "Rate (per year)" * 2 ~~|\n')
    assert list(m.elements) == ["Rate_per_year", "class_"]
    names = {e["name"] for e in entries(m, "changed") if e["what"] == "name"}
    assert names == {"Rate (per year)", "class"}
    assert m.run()["class_"].iloc[0] == 4


def test_delay_n_smooth_n_and_the_invariant_sign():
    m = read(
        """
x = STEP(1, 1) ~~|
a = DELAY N(x, 2, 0, 3) ~~|
b = SMOOTH N(x, 2, 0, 3) ~~|
c == 3 ~~|
"""
    )
    assert "DELAYN(x, 2, 0, 3)" in m["a"].equation and "SMOOTHN(x, 2, 0, 3)" in m["b"].equation
    assert m["c"].value == 3
    native = mn.parse(
        "aux x = STEP(1, 1)\naux a = DELAYN(x, 2, 0, 3)\naux b = SMOOTHN(x, 2, 0, 3)\n@sim stop=4"
    ).run()
    df = m.run()
    assert df["a"].tolist() == native["a"].tolist() and df["b"].tolist() == native["b"].tolist()


def test_quotes_and_bars_inside_names_and_comments():
    m = read(
        """
"a|b ~ c" = 2
    ~ widgets
    ~ It's 5" long, the "thing. |
d = "a|b ~ c" + 1
    ~ ~ |
"""
    )
    assert m.run()["d"].iloc[0] == 3
    assert m.elements["a_b_c"].doc == 'It\'s 5" long, the "thing.'
    two = mn.read_vensim("x = 1 ~~|" + END + "\\\\---/// Sketch information\n*View 1\n")
    assert list(two.elements) == ["x"]


def test_time_settings_are_numbers_or_constants():
    text = "horizon = 6 ~~|\nx = Time ~~|\n" + END.replace("FINAL TIME = 4", "FINAL TIME = horizon")
    m = mn.read_vensim(text)
    assert m.stop == 6
    with pytest.raises(mn.ParseError, match=r"line \d+.*FINAL TIME"):
        mn.read_vensim("x = Time ~~|\n" + END.replace("FINAL TIME = 4", "FINAL TIME = 2 + x"))
    before = "SAVEPER = TIME STEP ~~|\n" + END.replace("SAVEPER = TIME STEP\n    ~ Month ~ |", "")
    assert mn.read_vensim("x = 1 ~~|\n" + before).saveper is None


@pytest.mark.parametrize(
    "text, message",
    [
        (":MACRO: DOUBLE(x)\nDOUBLE = 2 * x ~~|\ny = 1 ~~|", "macro"),  # it never ends
        ("x[region] = 1 ~~|", "subscript"),
        ("region: north, south ~~|\nx[region, age] = 1 ~~|", "subscript"),
        ("x := GET XLS DATA('a.xls', 's', 'A', 'B2') ~~|", "data"),
        ("x ~~|", "equation"),
        ("x = 1 ~~|\nX = 2 ~~|", "twice"),
        ("s = INTEG(1) ~~|", "INTEG"),
        ("t((0,0),(1,) ~~|", "lookup"),
    ],
)
def test_what_the_reader_cannot_read_is_an_error_with_its_line(text, message):
    with pytest.raises(mn.ParseError, match=message) as info:
        read(text + "\n")
    assert "line " in str(info.value)
    mn.set_lang("ko")
    with pytest.raises(mn.ParseError, match="번째 줄"):
        read(text + "\n")


def test_model_text_is_never_evaluated():
    with pytest.raises(mn.MoniacError):
        read("x = __import__('os').system('true') ~~|\n").run()
    with pytest.raises(mn.ParseError):
        read("t(__import__('os').getcwd()) ~~|\n")
