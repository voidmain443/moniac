"""Rules of docs/en/spec/units.md: unit text, unit inference and the unit check."""

from __future__ import annotations

import pandas as pd
import pytest

import moniac as mn
from moniac.core.units import Unit, parse_unit


def unit(**powers) -> Unit:
    return Unit.of(powers)


def issues(text: str) -> list[tuple[str, str, str]]:
    return [(i.level, i.code, i.name) for i in mn.parse(text).check()]


@pytest.mark.spec("UNIT-1")
@pytest.mark.parametrize(
    "text,expected",
    [
        ("people/year", unit(person=1, year=-1)),
        ("USD/(person*year)", unit(USD=1, person=-1, year=-1)),
        ("units/week^2", unit(unit=1, week=-2)),
        ("units/week**2", unit(unit=1, week=-2)),
        ("1/year", unit(year=-1)),
        ("person year", unit(person=1, year=1)),
        ("person·year", unit(person=1, year=1)),
        ("person×year", unit(person=1, year=1)),
        ("hour^0.5", unit(hour=0.5)),
        ("2 widgets", unit(widget=1)),
        ("year ^ 2", unit(year=2)),
    ],
)
def test_unit_text(text, expected):
    assert parse_unit(text) == expected


@pytest.mark.spec("UNIT-1")
@pytest.mark.parametrize(
    "text,same",
    [
        ("year^-1", "1/year"),
        ("year**-1", "1/year"),
        ("year ^ -2", "1/year^2"),
        ("week^+2", "week^2"),
        ("hour^-0.5", "1/hour^0.5"),
        ("USD/(person*year^-1)", "USD*year/person"),
    ],
)
def test_a_negative_power(text, same):
    assert parse_unit(text) == parse_unit(same)


@pytest.mark.spec("UNIT-2")
@pytest.mark.parametrize(
    "words,base",
    [
        (
            (
                "1",
                "dmnl",
                "Dimensionless",
                "unitless",
                "%",
                "percent",
                "fraction",
                "ratio",
                "무차원",
                "비율",
            ),
            None,
        ),
        (("year", "yr", "y", "annum", "년", "연", "Years", "YEARS"), "year"),
        (("quarter", "qtr", "분기", "quarters"), "quarter"),
        (("month", "mo", "mon", "개월", "월", "달", "months"), "month"),
        (("week", "wk", "주", "Weeks"), "week"),
        (("day", "일", "days"), "day"),
        (("hour", "hr", "h", "시간", "hours"), "hour"),
        (("minute", "min", "분", "minutes"), "minute"),
        (("second", "sec", "초", "seconds"), "second"),
        (("period", "기", "periods"), "period"),
        (("person", "people", "capita", "명", "인", "persons"), "person"),
        (("USD", "usd", "$", "dollar", "달러", "dollars"), "USD"),
        (("KRW", "krw", "won", "원"), "KRW"),
    ],
)
def test_words(words, base):
    expected = Unit() if base is None else unit(**{base: 1})
    for word in words:
        assert parse_unit(word) == expected, word


@pytest.mark.spec("UNIT-2")
def test_plural_words():
    assert parse_unit("widgets") == parse_unit("widget")
    assert parse_unit("class") == unit(**{"class": 1})
    assert parse_unit("bus") == unit(bus=1)  # three letters
    assert parse_unit("Widget") == parse_unit("widget")
    assert parse_unit("사람") == unit(사람=1)


@pytest.mark.spec("UNIT-3")
@pytest.mark.parametrize("text", ["foo bar/", "1/(year", "year^(2)", "/year"])
def test_unreadable_unit_text(text):
    assert parse_unit(text) == unit(**{text: 1})


@pytest.mark.spec("UNIT-4")
def test_equal_units():
    assert parse_unit("people/year") == parse_unit("person/yr") == parse_unit("명/년")
    assert parse_unit("USD/(person*year)") == parse_unit("dollars/person/years")
    assert issues("@sim time_unit=년\nstock s [명] = 1\nflow f: -> s [people/year] = 1") == []


UNITS = """@sim time_unit=year
stock s [people] = 10
flow f: -> s [people/year] = s * r
const r [1/year] = 0.1
const w [USD] = 3
const k = 2
"""


@pytest.mark.spec("UNIT-5")
@pytest.mark.parametrize(
    "equation,inferred",
    [
        ("s + 1", "people"),
        ("s * r", "people/year"),
        ("s / w // 2", "people/USD"),
        ("s ** 2", "people^2"),
        ("POWER(s, 2)", "people^2"),
        ("SQRT(s)", "people^0.5"),
        ("s ** k", None),
        ("ABS(s)", "people"),
        ("MAX(s, 3)", "people"),
        ("s > 3", "1"),
        ("not s", "1"),
        ("PULSE(1, 2)", "1"),
        ("STEP(s, 2)", "people"),
        ("RAMP(s, 2)", "people*year"),
        ("SMOOTH(s, 2)", "people"),
        ("DELAY_FIXED(s, 2, 0)", "people"),
        ("TREND(s, 2, 0)", "1/year"),
        ("FORECAST(s, 2, 1)", "people"),
        ("NPV(s, r, 0, 1)", "people*year"),
        ("ZIDZ(s, w)", "people/USD"),
        ("XIDZ(s, w, 0)", "people/USD"),
        ("RANDOM_UNIFORM(s, s)", "people"),
        ("SAMPLE_IF_TRUE(s > 1, s, 0)", "people"),
        ("time * s", "people*year"),
        ("PI * s", "people"),
        ("MIN(s, INF)", "people"),
        ("s - INF", "people"),
        ("k * s", None),
        ("s if k else s", "people"),
    ],
)
def test_inference(equation, inferred):
    m = mn.parse(UNITS + f"aux y = {equation}")
    from moniac.core.units import infer_units

    comp = m.compiled
    got = infer_units(comp.ir, comp.inflows, comp.outflows).inferred["y"]
    assert got == (None if inferred is None else parse_unit(inferred))


@pytest.mark.spec("UNIT-5", "LANG-LEX-7")
def test_inf_takes_the_unit_of_its_place():
    m = mn.parse(UNITS + "aux y = MIN(s, INF) - MAX(-INF, s) [people]")
    assert [i.code for i in m.check() if i.name == "y"] == []


@pytest.mark.spec("UNIT-5")
def test_python_functions_have_no_unit():
    @mn.vectorize
    def twice(x):
        return 2 * x

    m = mn.Model("py", time_unit="year")
    s = m.stock("s", 1, unit="people")
    m.aux("y", twice(s), unit="USD")
    assert [i.code for i in m.check() if i.name == "y"] == []


@pytest.mark.spec("UNIT-6")
@pytest.mark.parametrize(
    "line,code,name",
    [
        ("aux y [USD] = s", "unit_mismatch", "y"),
        ("aux y [people] = s + w", "unit_add", "y"),
        ("aux y [people] = MAX(s, w)", "unit_add", "y"),
        ("aux y = EXP(s)", "unit_dimensionless", "y"),
        ("aux y [people] = SMOOTH(s, w)", "unit_expect", "y"),
        ("aux y [people] = STEP(s, s)", "unit_expect", "y"),
        ("flow g: s -> [people] = 1", "unit_flow", "g"),
        ("stock t [USD] = INTEG(w, 0)", "unit_mismatch", "t"),
        ("aux y = s", "unit_missing", "y"),
        ("flow g [people/year] = 1", "flow_unconnected", "g"),
    ],
)
def test_the_unit_check(line, code, name):
    found = [(c, n) for _, c, n in issues(UNITS.replace("const k = 2", "const k [1] = 2") + line)]
    assert (code, name) in found
    levels = {c: lv for lv, c, _ in issues(UNITS + line)}
    assert levels.get(code) == (
        "info" if code in ("unit_missing", "flow_unconnected") else "warning"
    )


@pytest.mark.spec("UNIT-6")
def test_a_model_without_issues():
    assert issues(UNITS.replace("const k = 2", "const k [1] = 2")) == []
    no_time = UNITS.replace("@sim time_unit=year\n", "").replace("const k = 2", "const k [1] = 2")
    assert issues(no_time + "aux y [people] = STEP(s, s)") == []


@pytest.mark.spec("UNIT-7")
def test_units_change_no_value():
    with_units = mn.parse(UNITS + "aux y [USD] = s + w")
    without = mn.parse(
        "\n".join(
            line.split(" [")[0] + (" = " + line.split("= ", 1)[1] if "= " in line else "")
            for line in (UNITS + "aux y [USD] = s + w").splitlines()
        )
    )
    assert with_units.check()
    pd.testing.assert_frame_equal(with_units.run(stop=5), without.run(stop=5))
