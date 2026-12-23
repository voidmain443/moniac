import json
import re

import numpy as np
import pandas as pd
import pytest

import moniac as mn
from moniac.data.timeutil import to_decimal_year

MDL = r"""{UTF-8}
Population= INTEG (
	births-deaths,
		1000)
	~	people
	~	The stock.	|
births=
	Population*"birth rate"*effect of crowding(Population/1000)
	~	people/Year
	~		|
deaths=
	Population/average lifetime
	~	people/Year
	~		|
"birth rate"=
	0.03
	~	1/Year
	~		|
average lifetime=
	50
	~	Year
	~		|
effect of crowding(
	[(0,0)-(4,2)],(0,1),(1,1),(4,0.5))
	~	Dmnl
	~		|
INITIAL TIME  = 0
	~	Year
	~		|
FINAL TIME  = 50
	~	Year
	~		|
TIME STEP  = 0.25
	~	Year
	~		|
SAVEPER  =
        TIME STEP
	~	Year
	~		|
\\\---/// Sketch information - do not modify anything except names
V300  Do not put anything below this section - it will be ignored
"""


def test_cld_parsing_and_loops():
    c = mn.cld(
        """
        금리 -> 투자 (-)
        투자 -> 소득 (+)
        소득 -> 소비 +
        소비 -> 소득: +
        소득 -> 금리 (+, delay)
        """
    )
    loops = c.loops()
    assert set(loops["type"]) == {"reinforcing", "balancing"}
    assert bool(loops.loc["B1", "delayed"])
    mermaid = c.diagram(style="mermaid").source
    assert "flowchart" in mermaid and "‖" in mermaid


def test_vensim_import_recovers_flows_and_lookups():
    m = mn.read_vensim(MDL)
    assert m.stocks == ["Population"]
    assert m.flows == ["births", "deaths"]
    assert m.lookup_names == ["effect_of_crowding"]
    assert m["Population"].doc == "The stock."
    df = m.run()
    assert df.index[-1] == 50 and df.index[1] == 0.25
    native = mn.parse(m.to_text()).run()
    np.testing.assert_allclose(df["Population"], native["Population"])
    assert m.path is None  # read from text


def test_vensim_range_with_reference_points():
    # Vensim's graph editor may keep reference points inside the range's brackets, after
    # the range itself; they do not change the table
    m = mn.read_vensim(
        """
lookup expr = WITH LOOKUP (
    Time,
        ([(0,0)-(2,10),(-1,10),(-0.743119,5.78947)],(0,10),(1,5),(2,0) ))
    ~	~	|
table(
    [(0,0)-(2,10),(1,7)],(0,10),(2,0))
    ~	~	|
from table = table(Time)
    ~	~	|
INITIAL TIME = 0
    ~	~	|
FINAL TIME = 2
    ~	~	|
TIME STEP = 1
    ~	~	|
"""
    )
    assert m["table"].points == ((0, 10), (2, 0))
    assert "[" not in m["lookup_expr"].equation
    df = m.run()
    assert df["lookup_expr"].tolist() == [10, 5, 0]
    assert df["from_table"].tolist() == [10, 5, 0]


def test_vensim_file_keeps_its_path(tmp_path):
    from moniac.viz.sketch import layout_file

    path = tmp_path / "population.mdl"
    path.write_text(MDL, encoding="utf-8")
    m = mn.load(path)
    assert m.path == path.resolve()
    assert m.name == "population"  # after the file, as for .md files
    assert mn.read_vensim(path, name="pop").name == "pop"
    assert mn.read_vensim(MDL).name == "vensim_model"  # text has no file name
    assert layout_file(m) == path.resolve().with_name("population.layout.json")


def test_diagram_outputs(tmp_path):
    m = mn.load("bathtub")
    d = m.diagram(style="mermaid")
    assert d.source.startswith("flowchart LR")
    bundle = d._repr_mimebundle_()
    assert bundle["text/vnd.mermaid"] == d.source
    for suffix in (".md", ".mmd", ".html"):
        d.save(tmp_path / f"d{suffix}")
        assert (tmp_path / f"d{suffix}").read_text(encoding="utf-8")
    assert "mermaid" in d.html()
    # the script comes from one exact release, never from a moving one such as mermaid@11
    assert re.search(r"cdn\.jsdelivr\.net/npm/mermaid@\d+\.\d+\.\d+/dist/", d.html())
    assert m.diagram("cld", style="mermaid").source.count("-->") >= 2


def _shown(svg: str) -> list[str]:
    return re.findall(r"<text[^>]*>([^<]+)<", svg)


def test_a_cld_of_a_model_shows_labels_in_the_language_of_the_diagram():
    m = mn.load("bass_diffusion")
    ko, en = m.diagram("cld", lang="ko"), m.diagram("cld", lang="en")
    assert "채택자" in _shown(ko.svg) and "Adopters" not in _shown(ko.svg)
    assert "Adopters" in _shown(en.svg) and "채택자" not in _shown(en.svg)
    # the same words as the stock-and-flow diagram of that language
    assert "채택자" in _shown(m.diagram(lang="ko").svg)
    # the Mermaid form too
    assert '("채택자")' in m.diagram("cld", style="mermaid", lang="ko").source
    assert '("Adopters")' in m.diagram("cld", style="mermaid", lang="en").source
    # without lang= it is the current language
    mn.set_lang("ko")
    try:
        assert "채택자" in _shown(m.diagram("cld").svg)
        assert '("채택자")' in m.diagram("cld", style="mermaid").source
        assert "채택자" in mn.CLD.from_model(m)._repr_html_()
    finally:
        mn.set_lang("en")
    assert "Adopters" in _shown(m.diagram("cld").svg)


def test_the_names_of_a_cld_of_a_model_stay_names():
    m = mn.load("bass_diffusion")
    c = mn.CLD.from_model(m)
    assert c.label("adopters", "ko") == "채택자"
    assert c.label("adopters", "en") == "Adopters"
    assert "adopters" in c.variables and "채택자" not in c.variables
    assert set(c.table()["source"]) <= set(m.elements)
    assert all(set(v) <= set(m.elements) for v in c.loops()["variables"])
    # positions are given and returned by name, in either language
    sketch = c.diagram(lang="ko", positions={"adopters": (0.0, 0.0)})
    assert set(sketch.positions) == set(c.variables)
    assert 'data-src="adopters"' in sketch.svg
    # a variable without a label is shown by its name, with spaces, as before
    plain = mn.Model("plain")
    stock = plain.stock("water_level", 1)
    plain.flow("net_flow", -stock / 4, target=stock)
    assert "water level" in _shown(plain.diagram("cld", lang="ko").svg)


def test_a_cld_written_as_text_is_shown_as_written():
    c = mn.cld("adopters -> adoption (+)\nadoption -> adopters (+)")
    assert c.label("adopters", "ko") == "adopters"
    mn.set_lang("ko")
    try:
        assert '("adopters")' in c.diagram(style="mermaid").source
        assert "adopters" in _shown(c.diagram().svg)
    finally:
        mn.set_lang("en")
    assert c.diagram(lang="ko").svg == c.diagram(lang="en").svg


def test_a_label_in_a_cld_of_a_model_is_escaped():
    m = mn.Model("labels")
    bad = '</text><script>alert(1)</script>"]\n%%{init}%%'
    stock = m.stock("level", 1, label={"en": bad, "ko": bad})
    m.flow("change", -stock / 4, target=stock)
    svg = m.diagram("cld").svg
    assert "<script" not in svg and "&lt;script&gt;" in svg
    source = m.diagram("cld", style="mermaid").source
    assert "<script" not in source and "%%{" not in source
    assert len(source.splitlines()) == len(
        mn.cld("a -> b\nb -> a").diagram(style="mermaid").source.splitlines()
    )


def test_plots_run_headless():
    m = mn.load("goodwin_cycle")
    df = m.run()
    assert mn.plot(df) is not None
    assert mn.plot(df, ["wage_share", "employment_rate"], reference={"centre": 0.84}) is not None
    assert mn.plot_phase(df, "wage_share", "employment_rate") is not None
    ens = m.run({"phillips_slope": np.linspace(0.45, 0.55, 5)})
    assert ens.plot("employment_rate") is not None
    mn.set_lang("ko")
    assert df.sd.plot(["wage_share"]) is not None


def test_decimal_years():
    idx = pd.to_datetime(["2020-01-01", "2020-07-02", "2021-01-01"])
    years = to_decimal_year(idx)
    assert years[0] == 2020 and years[2] == 2021 and 2020.49 < years[1] < 2020.51
    q = pd.period_range("2020Q1", periods=2, freq="Q")
    assert to_decimal_year(q)[1] == pytest.approx(2020.25, abs=0.01)


def test_api_keys_are_required():
    import os

    if os.environ.get("ECOS_API_KEY"):
        pytest.skip("ECOS key present")
    with pytest.raises(ValueError, match="ECOS_API_KEY"):
        mn.data.ecos("722Y001", "M", "202001", "202012", "0101000")


def test_llm_offline_helpers():
    from moniac import llm

    prompt = llm.system_prompt("ko", examples=["population"])
    assert "SMOOTH" in prompt and "```sd" in prompt and "한국어" in prompt
    assert llm.retrieve("Minsky debt crisis and private debt ratio", k=1) == ["keen_minsky"]
    assert llm.retrieve("재고 주문 맥주 게임 공급선", k=1) == ["stock_management"]
    reply = "Here you go.\n---\ntitle: X\n---\n\ntext\n\n```sd\nstock s = 1\nflow f: -> s = 0.1 * s\n```\n"
    doc = llm.extract(reply)
    assert doc.startswith("---\ntitle: X") and mn.parse(doc).stocks == ["s"]
    assert llm.validate(doc) == []
    assert llm.validate("stock s = 1\nflow f: -> s = q") != []


class _Block:
    def __init__(self, text):
        self.type, self.text = "text", text


class _Response:
    def __init__(self, text):
        self.content = [_Block(text)]
        self.stop_reason = "end_turn"


class _FakeClient:
    """Stands in for anthropic.Anthropic(); records requests, replays canned replies."""

    def __init__(self, replies):
        self.replies = list(replies)
        self.requests = []
        outer = self

        class _Messages:
            def create(self, **kwargs):
                outer.requests.append(kwargs)
                return _Response(outer.replies.pop(0))

        class _Beta:
            messages = _Messages()

        self.beta = _Beta()
        self.messages = _Messages()


def test_llm_generate_repairs_until_clean():
    from moniac import llm

    bad = "```sd\nstock s = 1 [people]\nflow f: -> s = q [people/year]\n@sim time_unit=year\n```"
    good = "```sd\nstock s = 1 [people]\nflow f: -> s = r * s [people/year]\nconst r = 0.1 [1/year]\n@sim time_unit=year\n```"
    client = _FakeClient([bad, good])
    res = llm.generate("a growing population", client=client)
    assert res.ok and res.rounds == 2
    first = client.requests[0]
    assert first["model"] == llm.DEFAULT_MODEL and first["fallbacks"] == "default"
    assert first["betas"] == [llm.FALLBACK_BETA]
    feedback = client.requests[1]["messages"][2]
    assert feedback["role"] == "user" and "'q'" in feedback["content"]


def test_llm_agent_plays_a_game():
    from moniac import llm

    replies = [json.dumps({"decision": 8, "reasoning": "match demand"})] * 40
    agent = llm.LLMAgent(
        "Keep inventory near 12.", decision="manual_orders", client=_FakeClient(replies)
    )
    game = mn.DecisionGame.from_model(mn.load("stock_management"))
    game.play(agent, rounds=3)
    assert len(agent.log) == 3 and set(agent.log["manual_orders"]) == {8.0}


@pytest.mark.parametrize(
    "reply",
    [
        '{"decision": 1' + "0" * 400 + "}",
        "[" * 100_000,
        '{"decision": NaN}',
        '{"decision": Infinity}',
        '{"decision": "-inf"}',
        '{"decision": null}',
        "[8]",
        "8",
        "none",
    ],
)
def test_a_reply_without_a_decision_is_an_llm_error(reply):
    """C10: a decision of 401 digits, or many brackets, ended the game with an error of
    Python, and NaN became the decision."""
    from moniac import llm

    agent = llm.LLMAgent("Play.", client=_FakeClient([reply]))
    with pytest.raises(llm.LLMError, match="could not read a decision"):
        agent({"stock": 1.0}, 0.0)
    assert agent.history == []


def test_unit_words_follow_the_language():
    from moniac.i18n import unit_text

    try:
        mn.set_lang("ko")
        assert unit_text("USD/year") == "달러/년"
        assert unit_text("만원") == "만원"
        mn.set_lang("en")
        assert unit_text("만원/year") == "10k KRW/year"
        assert unit_text("명/년") == "people/year"
        assert unit_text("units/week") == "units/week"
    finally:
        mn.set_lang("en")


def test_korean_sentences_of_the_messages_end_in_hamnida():
    """A Korean message that is a sentence ends in 합니다체, an imperative in -십시오;
    a noun phrase (a label, a table heading) stays as it is."""
    import re

    from moniac.i18n import MESSAGES

    wrong = []
    for key, text in MESSAGES.items():
        for sentence in re.split(r"(?<=[.?!])\s+", text["ko"]):
            # the part before a colon, without a closing remark in parentheses
            core = re.sub(r"\s*\([^()]*\)$", "", sentence.split(":")[0].rstrip(". "))
            if re.search(r"(?<!니)다$|요$|세요", core):
                wrong.append(f"{key}: {sentence}")
    assert wrong == []


def test_english_is_the_default_whatever_the_locale(monkeypatch):
    from moniac import i18n

    monkeypatch.delenv("MONIAC_LANG", raising=False)
    monkeypatch.setenv("LANG", "ko_KR.UTF-8")
    monkeypatch.setenv("LC_ALL", "ko_KR.UTF-8")
    assert i18n._detect() == "en"
    monkeypatch.setenv("MONIAC_LANG", "ko")
    assert i18n._detect() == "ko"
    monkeypatch.setenv("MONIAC_LANG", "fr")
    assert i18n._detect() == "en"
