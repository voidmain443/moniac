import pytest

import moniac as mn
from moniac.errors import AlgebraicLoopError, ModelError, ParseError, UndefinedNameError

POPULATION = """
stock population = 1000 [people]
flow births: -> population = population * birth_rate [people/year]   # reinforcing
flow deaths: population -> = population / lifetime [people/year]
const birth_rate = 0.03 [1/year]
const lifetime = 50 [year]
@sim start=0 stop=10 dt=0.5 time_unit=year
"""


def test_line_forms_and_settings():
    m = mn.parse(POPULATION)
    assert m.stocks == ["population"]
    assert m.flows == ["births", "deaths"]
    assert m.constants == ["birth_rate", "lifetime"]
    assert (m.start, m.stop, m.dt, m.time_unit) == (0.0, 10.0, 0.5, "year")
    assert m["births"].target == "population" and m["births"].source is None
    assert m["deaths"].source == "population" and m["deaths"].target is None
    assert m["births"].doc == "reinforcing"
    assert m.units["births"] == "people/year"


def test_vensim_style_integ_and_control_section():
    m = mn.parse(
        """
        Population = INTEG(births - deaths, 1000)
        births = Population * 0.03
        deaths = Population / 50
        INITIAL TIME = 0
        FINAL TIME = 20
        TIME STEP = 0.25
        SAVEPER = TIME STEP
        """
    )
    assert m.stocks == ["Population"]
    df = m.run()
    assert df.index[-1] == 20 and df.index[1] == 0.25
    assert df["Population"].iloc[-1] > 1000


def test_korean_keywords_front_matter_and_fences():
    text = """---
title: {ko: 인구, en: Population}
time: {start: 0, stop: 5, dt: 1, unit: 년}
---

본문은 무시된다.

```sd
저량 인구 = 100 [명]
유량 출생: -> 인구 = 인구 * 출생률 [명/년]
상수 출생률 = 0.1 [1/년]
```
"""
    m = mn.parse(text)
    assert m.stocks == ["인구"] and m.flows == ["출생"]
    assert m.title in ("Population", "인구")
    assert m.run()["인구"].iloc[-1] == pytest.approx(100 * 1.1**5)
    assert m.check() == []


def test_lookup_data_and_continuation():
    m = mn.parse(
        """
        lookup effect = (0, 0), (1, 0.5),
                        (2, 1)
        data price [USD]
        aux y = effect(price)
        stock s = 0
        flow f: -> s = y
        @sim stop=2 dt=1
        """
    )
    df = m.run(data={"price": ([0, 2], [1, 2])})
    assert df["y"].tolist() == pytest.approx([0.5, 0.75, 1.0])


def test_computed_constants_are_parameters():
    m = mn.parse("const a = 2\nconst b = a * 3\nstock s = b\nflow f: -> s = b\n@sim stop=1 dt=1")
    assert m.params == {"a": 2.0, "b": 6.0}
    assert m.run({"a": 1})["s"].iloc[0] == 3.0
    assert m.run({"b": 10})["s"].iloc[0] == 10.0


def test_round_trip_text_and_markdown():
    m = mn.parse(POPULATION)
    for text in (m.to_text(), m.to_markdown()):
        again = mn.parse(text)
        assert again.run().equals(m.run())


@pytest.mark.parametrize("unit", ["person year", 'a "b"', "year"])
def test_a_time_unit_with_blanks_reads_back(unit):
    m = mn.parse("stock s = 1\nflow f: -> s = 1")
    m.time_unit = unit
    assert mn.parse(m.to_text()).time_unit == unit


@pytest.mark.parametrize(
    "text, error",
    [
        ("stock s = 1\nflow f: -> s = Popl", UndefinedNameError),
        ("aux a = b\naux b = a", AlgebraicLoopError),
        ("stock s = 1\nstock s = 2", ParseError),
        ("aux time = 1", ParseError),
        ("aux x = foo(1)", Exception),
        ("aux x = SMOOTH(1)", Exception),
        ("stock s = 1\nflow f: s -> nowhere = 1", ModelError),
    ],
)
def test_errors(text, error):
    with pytest.raises(error):
        _ = mn.parse(text).compiled


def test_did_you_mean_hint():
    with pytest.raises(UndefinedNameError, match="population"):
        mn.parse("stock population = 1\nflow f: -> population = populaton * 0.1").compiled  # noqa: B018


def test_unsafe_code_is_rejected():
    for expr in ("__import__('os')", "(lambda: 1)()", "[x for x in range(3)]", "open('f')", "a.b"):
        with pytest.raises(mn.MoniacError):
            _ = mn.parse(f"aux x = {expr}").compiled


def test_typographic_and_vensim_operators():
    m = mn.parse(
        "aux a = IF THEN ELSE(time ≥ 1 :AND: time <> 3, 2 × 3 − 1, 0)\nstock s = 0\nflow f: -> s = a\n@sim stop=4 dt=1"
    )
    assert m.run()["a"].tolist() == [0, 5, 5, 0, 5]


def test_generated_source_is_inspectable():
    src = mn.parse(POPULATION).source()
    assert "def __eval" in src and "v_population" in src
