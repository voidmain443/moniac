"""Safety and release checks: where files go, what error messages show, the error
classes, the public names and the version number in every place that carries it."""

import json
import re
import urllib.error
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

import moniac as mn
from moniac import i18n
from moniac.viz.sketch import layout_file

ROOT = Path(__file__).resolve().parents[1]

MODEL = """---
id: ../../escape
source: {source}
---
```sd
stock s = 1 [things]
flow f: -> s = 1 [things/year]
```
"""


def test_front_matter_cannot_choose_where_files_go(tmp_path, monkeypatch):
    elsewhere = tmp_path / "elsewhere" / "x.md"
    text = MODEL.format(source=elsewhere)
    path = tmp_path / "model.v2.md"
    path.write_text(text, encoding="utf-8")

    m = mn.load(path)
    assert m.path == path.resolve()
    assert layout_file(m) == (tmp_path / "model.v2.layout.json").resolve()
    # `source:` belongs to the author (a citation, say): it is kept and written back
    assert m.meta["source"] == str(elsewhere)
    assert f"source: {elsewhere}" in m.to_markdown()
    assert m.copy().path == m.path

    monkeypatch.chdir(tmp_path)
    unsaved = mn.parse(text)  # no file: the name becomes a plain file name in the folder
    assert unsaved.path is None
    assert layout_file(unsaved) == Path.cwd() / "escape.layout.json"


def test_load_reports_a_missing_file(tmp_path):
    with pytest.raises(FileNotFoundError):
        mn.load(tmp_path / "missing.md")
    with pytest.raises(FileNotFoundError):
        mn.load("folder/model")
    with pytest.raises(KeyError):
        mn.load("no_such_library_model")


def test_api_keys_never_reach_error_messages(monkeypatch):
    from moniac.data import sources

    def refuse(req, timeout=None):
        raise urllib.error.HTTPError(req.full_url, 404, "Not Found", {}, None)

    monkeypatch.setattr(sources, "_open", refuse)  # the one place that opens a connection
    key = "SECRET/KEY+123"
    with pytest.raises(sources.DataSourceError) as info:
        sources.ecos("722Y001", "M", "202001", "202012", "0101000", api_key=key)
    shown = str(info.value)
    assert "SECRET" not in shown and "***" in shown and "ecos.bok.or.kr" in shown
    assert info.value.status == 404 and info.value.__cause__ is None
    with pytest.raises(sources.DataSourceError) as info:
        sources.kosis("101", "DT_1B040A3", api_key=key)
    assert "SECRET" not in str(info.value)
    # a key that cannot be one is refused before anything is sent, and is not shown either
    with pytest.raises(ValueError) as refused:
        sources.fred("GDPC1", api_key="SECRET KEY")
    assert "SECRET" not in str(refused.value)


def test_vensim_text_never_names_a_file_to_read(tmp_path, monkeypatch):
    """Whether a string is a path or text does not depend on the files that exist."""
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".env").write_text("TOKEN = 12345\n", encoding="utf-8")
    with pytest.raises(mn.MoniacError) as info:  # one line of text that names a file
        mn.read_vensim(text=".env")
    assert "12345" not in str(info.value) and "TOKEN" not in str(info.value)
    one_line = "x = 5 ~ things ~ a constant |"
    assert mn.read_vensim(text=one_line)["x"].value == 5
    assert mn.read_vensim(text=one_line).path is None
    # in the place of the path, one line is a path whatever exists: here no such file
    with pytest.raises(FileNotFoundError, match="pass the text of a model as text="):
        mn.read_vensim(one_line)
    with pytest.raises(FileNotFoundError, match="text="):  # not "File name too long"
        mn.read_vensim("x = " + " + ".join(["1"] * 2000) + " ~~|")
    with pytest.raises(FileNotFoundError):
        mn.read_vensim("x = 1 ~~| \0")
    monkeypatch.setattr(i18n, "_lang", "ko")
    with pytest.raises(FileNotFoundError, match="text=로 넘기십시오"):
        mn.read_vensim("missing.mdl")
    # several lines are text, with any kind of line break
    for text in ("x = 5\n~ things ~ |", "x = 5\r~ things ~ |"):
        assert mn.read_vensim(text)["x"].value == 5
    with pytest.raises(TypeError):
        mn.read_vensim()
    with pytest.raises(TypeError):
        mn.read_vensim("model.mdl", text=one_line)
    # other trouble with a path stays what it is: a folder (PermissionError on Windows)
    with pytest.raises((IsADirectoryError, PermissionError)):
        mn.read_vensim(tmp_path)


XMILE = (
    '<?xml version="1.0" encoding="{encoding}"?>\n{doctype}'
    '<xmile version="1.0" xmlns="http://docs.oasis-open.org/xmile/ns/XMILE/v1.0">'
    "<header><name>{name}</name></header>"
    "<sim_specs><start>0</start><stop>2</stop><dt>1</dt></sim_specs>"
    '<model><variables><aux name="x"><eqn>5</eqn></aux></variables></model></xmile>'
)


def test_xmile_text_never_names_a_file_to_read(tmp_path, monkeypatch):
    """A string with a tag is a document and any other string is a path, whatever exists."""
    monkeypatch.chdir(tmp_path)
    document = XMILE.format(encoding="utf-8", doctype="", name="one")
    (tmp_path / "secret.xmile").write_text(document, encoding="utf-8")
    assert mn.read_xmile("secret.xmile").path == (tmp_path / "secret.xmile").resolve()
    # as text, the name of a file that exists is a document that is not XML
    with pytest.raises(mn.ParseError, match="not well-formed"):
        mn.read_xmile(text="secret.xmile")
    assert mn.read_xmile(text=document).path is None
    assert mn.read_xmile(document).path is None  # a tag: text, on one line as well
    assert mn.read_xmile(document.replace("\n", "")).name == "xmile_model"
    assert mn.read_xmile(document.encode("utf-8")).path is None  # bytes are contents
    # without a tag a string is a path: here no such file, and the message says what to do
    with pytest.raises(FileNotFoundError, match="pass the text of a model as text="):
        mn.read_xmile("missing.xmile")
    with pytest.raises(FileNotFoundError, match="text="):
        mn.read_xmile("x" * 5000)
    monkeypatch.setattr(i18n, "_lang", "ko")
    with pytest.raises(FileNotFoundError, match="text=로 넘기십시오"):
        mn.read_xmile("missing.xmile")
    with pytest.raises(TypeError):
        mn.read_xmile()
    with pytest.raises(TypeError):
        mn.read_xmile("secret.xmile", text=document)
    with pytest.raises((IsADirectoryError, PermissionError)):
        mn.read_xmile(tmp_path)


@pytest.mark.parametrize("encoding", ["utf-8", "utf-8-sig", "utf-16", "utf-16-le", "utf-16-be"])
def test_xmile_refuses_a_document_type_in_every_encoding(encoding, tmp_path):
    """The XML parser reads UTF-16 too, where a search of the bytes finds no ``<!DOCTYPE``."""
    declared = "utf-8" if encoding == "utf-8-sig" else encoding
    hostile = XMILE.format(
        encoding=declared, doctype='<!DOCTYPE xmile [<!ENTITY a "expanded">]>\n', name="&a;"
    )
    with pytest.raises(mn.ParseError, match="document type"):
        mn.read_xmile(hostile.encode(encoding))
    path = tmp_path / "hostile.xmile"
    path.write_bytes(hostile.encode(encoding))
    with pytest.raises(mn.ParseError, match="document type"):
        mn.load(path)
    # the same document without the document type is a model, in each encoding
    plain = XMILE.format(encoding=declared, doctype="", name="plain")
    path.write_bytes(plain.encode(encoding))
    model = mn.load(path)
    assert model["x"].value == 5 and model.meta.get("title") == "plain"


def test_xmile_bytes_that_are_no_text_are_a_parse_error():
    with pytest.raises(mn.ParseError):
        mn.read_xmile(b"\xff\xfe\x00")  # the mark of UTF-16 and half a character
    with pytest.raises(mn.ParseError):
        mn.read_xmile(b"\x00\x00\xfe\xff<xmile/>")


HOSTILE = "<img src=x onerror='window.PWNED=1'>"


def outside_code(markdown: str) -> str:
    """The part of a Markdown text that a reader's program shows as Markdown: everything
    outside fenced code blocks, by the rule of CommonMark (a block ends at a line of at
    least as many backticks as opened it)."""
    out, fence = [], ""
    for line in markdown.splitlines():
        ticks = re.match(r" {0,3}(`{3,})", line)
        if not fence:
            if ticks:
                fence = ticks.group(1)
            else:
                out.append(line)
        elif ticks and len(ticks.group(1)) >= len(fence) and not line.strip(" `"):
            fence = ""
    assert not fence, "a code block is left open"
    return "\n".join(out)


def test_a_label_cannot_leave_the_diagram():
    """A label is model text. In the Mermaid form of a diagram it stays a label: it cannot
    close the code block around the diagram and put HTML into a notebook."""
    label = "Savings\\n```\\n" + HOSTILE + "\\n\\n```text"
    m = mn.parse(
        f'---\nlabels:\n  en:\n    savings: "{label}"\n---\n'
        "```sd\nstock savings = 100 [won]\nflow interest: -> savings = savings * 0.05\n```\n"
    )
    assert "\n" in m.label("savings") and HOSTILE in m.label("savings")
    d = m.diagram(style="mermaid")
    assert "`" not in d.source and "<" not in d.source and HOSTILE not in d.source
    assert 'n0["Savings #96;#96;#96; #lt;img src=x' in d.source
    for shown in (d.to_markdown(), d._repr_markdown_(), d._repr_mimebundle_()["text/markdown"]):
        assert shown.startswith("```mermaid\n") and outside_code(shown) == ""
    assert HOSTILE not in d.html()
    # the characters with a meaning in Mermaid are written as codes, the rest is kept
    plain = mn.parse(
        '---\nlabels: {en: {s: "50% of \\"A\\" #1 R&D 가계"}}\n---\nstock s = 1\nflow f: -> s = 1'
    )
    assert '["50#37; of #quot;A#quot; #35;1 R#38;D 가계"]' in plain.diagram(style="mermaid").source


def test_a_code_block_holds_any_text():
    from moniac.viz.diagram import fenced

    assert fenced("a\n") == "```\na\n```" == fenced("a")
    text = "```\n" + HOSTILE + "\n````\nmore"
    block = fenced(text, "text")
    assert block.startswith("`````text\n") and block.endswith("\n`````")
    assert outside_code(block) == "" and text in block


def test_names_in_a_table_of_loops_stay_text():
    """The table of loops under a causal loop diagram shows variable names: model text."""
    c = mn.cld(f"```cld\n{HOSTILE} -> income (+)\nincome -> {HOSTILE} (+)\n```\n")
    shown = c._repr_markdown_()
    table = outside_code(shown)
    assert "R1" in table and "&lt;img src=x" in table
    assert "<" not in table and HOSTILE not in c._repr_html_()

    import pandas as pd

    from moniac.viz.diagram import markdown_table

    frame = pd.DataFrame(
        {"a|b": ["x | y", "line\nbreak"], "link": ["[t](javascript:1)", "back\\slash & <b>"]},
        index=pd.Index(["r1", "![i](http://h/p.png)"], name="<i>"),
    )
    rows = markdown_table(frame).splitlines()
    assert len(rows) == 4 and "<" not in "".join(rows) and ">" not in "".join(rows)
    assert rows[0] == r"| &lt;i&gt; | a\|b | link |"
    assert rows[2] == r"| r1 | x \| y | \[t](javascript:1) |"
    assert rows[3] == r"| !\[i](http://h/p.png) | line break | back\\slash &amp; &lt;b&gt; |"


def test_the_reply_of_a_language_model_is_shown_as_text():
    """A notebook shows a generation result as Markdown. The reply and the problems found
    in it come from a language model, so they are shown as code and never as HTML."""
    from moniac.llm import GenerationResult

    reply = (
        f"---\ntitle: {HOSTILE}\n---\n\n{HOSTILE}\n\n```sd\nstock s = 1\n```\n\n````\n{HOSTILE}\n"
    )
    result = GenerationResult(None, reply, [f"line 3: cannot read '{HOSTILE}'"], 2)
    shown = result._repr_markdown_()
    assert reply in shown and HOSTILE not in outside_code(shown)
    assert outside_code(shown).strip() == "**GenerationResult: 1 problem(s) left after 2 round(s)**"
    clean = GenerationResult(mn.parse("stock s = 1\nflow f: -> s = 1"), "stock s = 1\n", [], 1)
    assert clean._repr_markdown_() == (
        "**GenerationResult: clean after 1 round(s)**\n\n```markdown\nstock s = 1\n```"
    )


def test_a_written_model_reads_back_without_new_definitions(tmp_path):
    """Units, notes and titles can come from anywhere (a JSON file, a program). A line
    break in one must not become a line of the model when the model is written."""
    m = mn.Model("t")
    m.stock("s", 1, unit="won")
    m.aux("x", "(s +\n 2) # a comment\n", unit="won", doc="kept")
    m.aux(
        "y",
        "s * 2",
        unit="won]\nflow steal: s -> = 99 [won/year",
        doc="a note\nstock evil = 5\u2028stock evil2 = 6\rstock evil3 = 7",
    )
    m.flow("f", "s / 10", source="s")
    m.meta["title"] = "A title\n\n```sd\nstock evil4 = 8\n```"
    m.meta["description"] = (
        "Prose.\n\n```sd\nstock evil5 = 9\n```\n ~~~sd\nstock evil6 = 1\n~~~\u2028```sd\u2028stock evil7 = 2"
    )
    names = ["s", "x", "y", "f"]
    for text in (m.to_markdown(), m.to_text()):
        back = mn.parse(text)
        assert list(back.elements) == names, text
        assert back["x"].unit == "won" and back["x"].doc == "kept"
        assert "evil" in back["y"].doc and back["f"].source == "s"
        assert back["y"].unit == "won flow steal: s -> = 99 won/year"
    m.save(tmp_path / "out.md")
    assert list(mn.load(tmp_path / "out.md").elements) == names
    # an ordinary model is written as before
    plain = mn.load("bathtub")
    assert mn.parse(plain.to_markdown()).to_ir() == plain.to_ir()


def test_a_written_model_with_dimensions_reads_back_without_new_definitions(tmp_path):
    m = mn.Model("t", stop=2)
    m.dim("region", ["seoul", "busan"])
    m.dim("age", ["0-14", "65+", "a b"])
    m.stock(
        "pop",
        [1, 2],
        dims="region",
        unit="won]\nflow steal: pop -> = 99 [won/year",
        doc="a note\nstock evil = 5\u2028stock evil2 = 6",
    )
    m.const("rate", {"seoul": 0.1, "busan": 0.2}, dims="region", doc="x\rstock evil3 = 7")
    m.aux(
        "parts",
        {"seoul": "(pop[seoul] +\n 2) # a comment\n", "busan": "rate[busan] * 2"},
        dims="region",
        unit="won",
        doc="kept",
    )
    m.const("w", np.arange(6.0).reshape(2, 3), dims=["region", "age"], doc="w\x0bstock evil4 = 1")
    m.aux("old", 'SUM(w[region!, "65+"]) + w[seoul, "a b"]', doc="o\x85stock evil5 = 1")
    m.flow("f", "pop * rate", target="pop", doc="d\x1cstock evil6 = 1")
    m.meta["title"] = "A title\n\n```sd\nstock evil7 = 8\n```"
    names, want = list(m.elements), m.run()
    for text in (m.to_markdown(), m.to_text()):
        back = mn.parse(text)
        assert list(back.elements) == names and back.dims == m.dims, text
        assert back["pop"].unit == "won flow steal: pop -> = 99 won/year"
        assert back["parts"].unit == "won" and back["parts"].doc == "kept"
        assert back.run().equals(want)
    m.save(tmp_path / "out.md")
    assert mn.load(tmp_path / "out.md").run().equals(want)
    assert mn.ir.Model.from_json(m.to_ir().to_json()) == m.to_ir()
    # the library's model with dimensions is written as before
    plain = mn.load("regional_migration")
    assert mn.parse(plain.to_markdown()).to_ir() == plain.to_ir()


# What cannot name an element of a dimension (LANG-DIM-1): text that would not stay on its
# line or between its quotes, and text that does not show what it holds
NOT_ELEMENTS = [
    *("a\nb", "a\rb", "a\x0bb", "a\x0cb", "a\x1cb", "a\x85b", "a\u2028b", "a\u2029b"),  # lines
    *("a\tb", "a\x00b", "a\x1bb", "a\x7fb", "a\x9bb"),  # other control characters
    *("a\\b", "a  b", "a,b", "a[b", "a]b", "a!b", 'a"b', "a'b", "a#b", "a;b", "a:b", "a=b"),
    *("", " ", "\t"),
    *("a\u200bb", "a\u200db", "a\u202eb", "\ufeffa", "a\u00adb", "a\u2060b"),  # these do not show
    *("a\ue000b", "a\U000e0041b", "a\ud800b"),  # private use, a tag, half of a pair
    *("a\uff0cb", "a\uff02b", "a\uff3cb", "a\uff1db"),  # NFKC makes a comma, a quote, \ and =
]
DIMS = "dim d: a, zz\nstock s[d] = 1\nflow f[d]: -> s = 0\n"


@pytest.mark.spec("LANG-DIM-1", "IR-DIM-1")
@pytest.mark.parametrize("label", NOT_ELEMENTS, ids=[ascii(x) for x in NOT_ELEMENTS])
def test_what_cannot_name_an_element_is_refused_wherever_it_comes_from(label):
    with pytest.raises(mn.DimensionError, match="cannot be an element"):
        mn.Dim("d", [label, "zz"])
    with pytest.raises(mn.DimensionError):
        mn.Model("m").dim("d", ["zz", label])
    model = mn.parse(DIMS + "aux y = s[a]\naux p[a] = 1\naux p[zz] = 2")
    with pytest.raises(mn.MoniacError):
        model.aux("q", {label: 1, "zz": 2}, dims="d")
    with pytest.raises(mn.MoniacError):
        model.run(params={f"s[{label}]": 3})
    # in a document of the IR: an element, a subscript of an equation, a part of a variable
    doc = json.loads(model.to_ir().to_json())
    by_name = {e["name"]: e for e in doc["elements"]}
    assert by_name["y"]["equation"]["subs"] == ["a"] and by_name["p"]["cases"][0]["subs"] == ["a"]
    for change in ("dims", "subscript", "case"):
        bad = json.loads(json.dumps(doc))
        if change == "dims":
            bad["dims"][0]["elements"][0] = label
        elif change == "subscript":
            next(e for e in bad["elements"] if e["name"] == "y")["equation"]["subs"] = [label]
        else:
            next(e for e in bad["elements"] if e["name"] == "p")["cases"][0]["subs"] = [label]
        with pytest.raises(mn.ModelError, match="not a moniac model IR"):
            mn.ir.Model.from_json(json.dumps(bad))
    # in SD-Markdown, between quotes: a dim line, a subscript, the subscript of a definition
    for text in (
        f'dim d: "{label}", zz\nstock s[d] = 1\nflow f[d]: -> s = 0',
        f'{DIMS}aux y = s["{label}"]',
        f"{DIMS}aux y = s['{label}']",
        f'{DIMS}aux p["{label}"] = 1\naux p[zz] = 2',
    ):
        with pytest.raises(mn.MoniacError):
            mn.parse(text)


@pytest.mark.spec("LANG-DIM-1", "LANG-LEX-5")
def test_element_names_that_read_the_same_are_one_element():
    import unicodedata

    nfd = unicodedata.normalize("NFD", "서울")
    assert nfd != "서울" and len(nfd) == 5
    assert mn.Dim("region", [nfd, "busan"]).elements == ("서울", "busan")
    assert mn.Dim("d", ["\uff41", " b ", "a\u00a0c"]).elements == ("a", "b", "a c")
    for same in (["서울", nfd], ["a", "\uff41"], ["a b", "a\u3000b"], ["x", " x"]):
        with pytest.raises(mn.DimensionError, match="twice"):
            mn.Dim("d", same)
    text = (
        f'dim region: "{nfd}", busan\nstock pop[region] = 1, 2\nflow f[region]: -> pop = k\n'
        f'const k[region] = 0, 0\naux y = pop["{nfd}"] + pop[{nfd}] + pop[서울]\n@sim stop=1'
    )
    m = mn.parse(text)
    assert m.dims["region"].elements == ("서울", "busan")
    assert list(m.run().columns)[:2] == ["pop[서울]", "pop[busan]"] and m.run()["y"].iloc[0] == 3
    assert m.run(params={f"k[{nfd}]": 5})["pop[서울]"].iloc[-1] == 6
    doc = json.loads(m.to_ir().to_json())
    doc["dims"][0]["elements"][0] = nfd
    assert mn.ir.Model.from_json(json.dumps(doc)) == m.to_ir()
    assert mn.parse(m.to_markdown()).to_ir() == m.to_ir()


@pytest.mark.spec("LANG-DIM-1", "LANG-LEX-5", "IR-DIM-1")
def test_the_name_of_a_dimension_is_what_it_is_after_nfkc():
    """The same text names the same dimension wherever a model takes it: a ``dim`` line,
    a subscript, ``dims=``, a method of an expression, a pandas index and a document."""
    import unicodedata

    name, element = unicodedata.normalize("NFD", "지역"), unicodedata.normalize("NFD", "서울")
    assert name != "지역" and element != "서울"
    text = (
        f"dim {name}: 서울, busan\nstock pop[지역] = 1, 2\nflow f[{name}]: -> pop = 0\n"
        f'aux w[{element}] = 1\naux w["busan"] = pop["{element}"]\n'
        f"aux t = SUM(pop[{name}!]) + ELMCOUNT({name})\n@sim stop=1"
    )
    m = mn.parse(text)
    tree = m.to_ir()
    assert [d.name for d in tree.dims] == ["지역"] and list(m.run().iloc[0])[-3:] == [1, 1, 5]
    assert {e.dims for e in tree.elements if e.dims} == {("지역",)}
    assert [c.subs for e in tree.elements for c in e.cases] == [("서울",), ("busan",)]
    assert mn.ir.Model.from_json(tree.to_json()) == tree
    assert mn.parse(m.to_markdown()).to_ir() == tree
    # the Python API
    api = mn.Model("model", stop=1)
    api.dim(name, [element, "busan"])
    api.dim("age", ["young", "old"])
    pop = api.stock("pop", {element: 1.0, "busan": 2.0}, dims=name)
    api.flow("f", pop * 0, target="pop")
    api.aux("y", pop.sel({name: element}) + pop.sum(name) + pop.isel({name: 1}) + pop.mean(name))
    assert api.run()["y"].iloc[0] == 1 + 3 + 2 + 1.5
    levels = pd.MultiIndex.from_product([["young", "old"], [element, "busan"]], names=["age", name])
    api.const("c", pd.Series([1.0, 2.0, 3.0, 4.0], index=levels), dims=["지역", "age"])
    table = pd.DataFrame(
        [[1.0, 2.0], [3.0, 4.0]],
        index=pd.Index(["young", "old"], name="age"),
        columns=pd.Index([element, "busan"], name=name),
    )
    api.const("k", table, dims=["지역", "age"])
    want = {"[서울,young]": 1.0, "[서울,old]": 3.0, "[busan,young]": 2.0, "[busan,old]": 4.0}
    assert {key[1:]: v for key, v in api.params.items() if key[0] == "c"} == want
    assert {key[1:]: v for key, v in api.params.items() if key[0] == "k"} == want
    # a document of the IR: the names are read as the model holds them, each dimension once
    doc = json.loads(tree.to_json())
    doc["dims"][0]["name"] = name
    for e in doc["elements"]:
        if "dims" in e:
            e["dims"] = [name]
    assert mn.ir.Model.from_json(json.dumps(doc)) == tree
    assert mn.from_ir(mn.ir.Model.from_json(json.dumps(doc))).run().equals(m.run())
    for second in (dict(doc["dims"][0]), {"name": "지역", "elements": ["x", "y"]}):
        twice = json.loads(json.dumps(doc))
        twice["dims"].append(second)
        with pytest.raises(mn.ModelError, match="dimension '지역' twice"):
            mn.ir.Model.from_json(json.dumps(twice))
    with pytest.raises(mn.ModelError, match="dimension '지역' twice"):
        mn.from_ir(replace(tree, dims=tree.dims + tree.dims))


def test_a_model_built_by_a_program_writes_no_text_outside_its_brackets():
    """A program can put any text where a dimension or an element is named. The writer
    refuses what the language could not read back between the brackets of a subscript."""
    from moniac.core.elements import Element

    base = "dim region: seoul, busan\nstock pop[region] = 1, 2\nflow f[region]: -> pop = 0\n"
    tree = mn.parse(base + "aux w[seoul] = 1\naux w[busan] = 2").to_ir()
    part = 'seoul"] = 1\nstock evil = 5 #'
    dims = "region] = 1\nstock evil = 5 #"
    built = []
    m = mn.parse(base)
    m.add(Element("w", "aux", dims=("region",), cases={(part,): "1", ("busan",): "2"}))
    built.append(m)
    m = mn.parse(base)
    m.add(Element("w", "aux", dims=(dims,), equation="1"))
    built.append(m)
    in_part = tuple(
        replace(e, cases=tuple(replace(c, subs=(part,)) for c in e.cases)) for e in tree.elements
    )
    built.append(mn.from_ir(replace(tree, elements=in_part)))
    in_dims = tuple(replace(e, dims=(dims,)) if e.dims else e for e in tree.elements)
    built.append(mn.from_ir(replace(tree, elements=in_dims)))
    for model in built:
        for write in (model.to_markdown, model.to_text):
            with pytest.raises(mn.DimensionError) as caught:
                write()
            assert "\n" not in str(caught.value)
        with pytest.raises(mn.MoniacError):
            model.run()


@pytest.mark.spec("LANG-DIM-6")
def test_a_subscript_in_quotes_is_read_as_it_is_written():
    """Python reads ``"\\x73eoul"`` as ``seoul``: no element is written with an escape, a
    prefix or in pieces, so the text of an equation shows the element it names."""
    base = "dim region: seoul, busan\nstock pop[region] = 1, 2\nflow f[region]: -> pop = 0\n"
    assert mn.parse(base + "aux y = pop[\"seoul\"] + pop['busan']").run(stop=1)["y"].iloc[0] == 3
    for sub in (
        '"\\x73eoul"',
        '"se\\u006ful"',
        '"\\N{LATIN SMALL LETTER S}eoul"',
        '"seoul\\n"',
        "'se\\'oul'",
        '"seoul" "busan"',
        '"se" "oul"',
        'f"seoul"',
        'b"seoul"',
        'r"seoul"',
        'u"seoul"',
        '"""seoul"""',
        '"seoul"[0]',
        '"seoul".upper()',
        "0",
        "0:1",
        "-1",
        "...",
        "None",
        "seoul if 1 else busan",
        "(seoul)",
        "[seoul]",
        "seoul + busan",
        "*seoul, busan",
        "lambda: seoul",
        "(x := seoul)",
        "__import__('os')",
        "pop.__class__",
    ):
        with pytest.raises(mn.EquationError):
            mn.parse(f"{base}aux y = pop[{sub}]")


#: Names of elements that look like something else to Python, to the model language, to
#: Markdown or to a web page: each is an element, written between quotes where it must be
ODD_ELEMENTS = [
    *("if", "else", "None", "True", "not", "in", "lambda", "class"),
    *("time", "TIME", "dt", "PI", "INF", "SUM", "ELMCOUNT", "_", "__class__", "__import__"),
    *("1", "1e5", "0x10", "-1", "1_000", "0-14", "65+", "a b c", "a.b", "a/b", "a(b)", "a{b}"),
    *("..", "-", "+", "*", "**", "%", "@sim", "->", "→", "```", "~~~", "---", "|", "a|b"),
    *("<b>", "<script>alert(1)</script>", "$x$", "a`b", "a&b", "a%sb", "{0}", "100%"),
    *("서울", "서울 강남", "é", "ß", "😀"),
]


@pytest.mark.spec("LANG-DIM-1", "LANG-DIM-7")
@pytest.mark.parametrize("label", ODD_ELEMENTS)
def test_any_element_name_round_trips(label):
    m = mn.Model("model", stop=1)  # the name of a model read from plain text
    m.dim("d", [label, "zz"])
    pop = m.stock("pop", {label: 1.0, "zz": 2.0}, dims="d")
    m.flow("f", pop * 0.5, target="pop")
    m.aux("y", pop.sel(d=label) * 2)
    m.aux("q", {label: "pop[zz]", "zz": 3}, dims="d")
    want = m.run()
    assert list(want.columns)[:2] == [f"pop[{label}]", "pop[zz]"] and want["y"].iloc[0] == 2
    for back in (
        mn.parse(m.to_markdown()),
        mn.parse(m.to_text()),
        mn.from_ir(mn.ir.Model.from_json(m.to_ir().to_json())),
    ):
        assert back.to_ir() == m.to_ir()
        assert back.run().equals(want)


def test_a_library_name_is_never_a_path():
    # in a checkout the first name is the README of the repository, read as a "model"
    for name in (
        "../../../../README",
        "bathtub/../bathtub",
        "./bathtub",
        "bathtub.md",
        "",
        "/etc/hosts",
    ):
        for function in (mn.library.read, mn.library.path, mn.library.load):
            with pytest.raises(KeyError, match="no library model"):
                function(name)
    assert mn.library.read("bathtub").startswith("---")
    assert mn.library.path("bathtub").name == "bathtub.md"
    with pytest.raises(KeyError, match="Did you mean bathtub"):
        mn.library.load("bathtab")


@pytest.mark.parametrize(
    "front",
    ["title: 2024", "title: {en: 2024}", "description: 5", "labels: 5", "labels: {en: 5}"]
    + ["labels: {en: {s: 5}}", "labels: [s]", "layout: 5", "title: [a, b]"],
)
def test_odd_values_in_the_front_matter_do_not_stop_a_model_from_showing(front, tmp_path):
    """The front matter is YAML that someone wrote: a title can be a number, and a table
    of labels can be anything. The model still draws, writes and runs."""
    m = mn.parse(f"---\n{front}\n---\nstock s = 1\nflow f: -> s = 1\n@sim stop=2")
    assert isinstance(m.title, str) and isinstance(m.label("s"), str)
    assert "<svg" in m.diagram()._repr_svg_()
    assert "flowchart" in m.diagram(style="mermaid").source
    assert list(mn.parse(m.to_markdown()).elements) == ["s", "f"]
    assert m.run()["s"].iloc[-1] == 3
    if front == "title: 2024":
        assert m.title == "2024" and "# 2024" in m.to_markdown()
    if front == "labels: {en: {s: 5}}":
        assert m.label("s", "en") == "5" and m.label("f", "en") == "f"


def test_every_error_is_a_moniac_error():
    from moniac.data.sources import DataSourceError
    from moniac.llm import LLMError
    from moniac.viz.studio import StudioError

    for cls, old in (
        (DataSourceError, ConnectionError),
        (LLMError, RuntimeError),
        (StudioError, ValueError),
    ):
        assert issubclass(cls, mn.MoniacError) and issubclass(cls, old)


def test_text_that_python_cannot_encode_is_an_equation_error():
    for text in (
        "stock s = 1\nflow f: -> s = s * 2 \ud800",
        'dim d: a, b\nstock s[d] = 1\nflow f[d]: -> s = 0\naux y = s["a\udfffb"]',
    ):
        with pytest.raises(mn.EquationError, match="syntax") as caught:
            mn.parse(text)
        str(caught.value).encode("utf-8")  # and its message can be printed anywhere
    m = mn.Model("m")
    m.stock("s", 1)
    m.flow("f", "s * \udc00", target="s")
    with pytest.raises(mn.EquationError):
        m.run()


def test_generated_code_has_no_builtins():
    from moniac.core import functions as F

    assert F.namespace()["__builtins__"] == {}
    m = mn.parse("stock s = 1\nflow f: -> s = MIN(s, 2) + ABS(-1)\n@sim stop=2")
    assert m.run()["s"].iloc[-1] > 1


def test_lazy_names_are_listed_and_load():
    names = dir(mn)
    for name in mn._HELPERS:
        assert name in names
        assert callable(getattr(mn, name))
    for name in ("analysis", "data", "experiment", "io", "library", "viz"):
        assert name in names and getattr(mn, name).__name__ == f"moniac.{name}"
    with pytest.raises(AttributeError):
        mn.no_such_name  # noqa: B018


def test_package_is_typed():
    assert (Path(mn.__file__).parent / "py.typed").exists()


def test_command_reports_errors_without_a_traceback(capsys, tmp_path):
    from moniac.cli import main

    assert main(["run", "no_such_model"]) == 1
    err = capsys.readouterr().err
    assert err.startswith("moniac: error: no library model") and "Traceback" not in err
    broken = tmp_path / "broken.md"
    broken.write_text("stock x = 1\nflow f: -> x = y\n", encoding="utf-8")
    assert main(["run", str(broken)]) == 1
    assert "'y' is not defined" in capsys.readouterr().err
    with pytest.raises(SystemExit) as info:
        main(["--version"])
    assert info.value.code == 0 and mn.__version__ in capsys.readouterr().out


def test_help_lists_every_method_and_every_model_file(capsys, tmp_path):
    from moniac.cli import main
    from moniac.core.integrator import METHODS

    doc = mn.Model.run.__doc__ or ""
    assert all(f'``"{method}"``' in doc for method in METHODS)
    assert "only sets how often the results are saved" in doc
    for command in ("studio", "run"):
        with pytest.raises(SystemExit):
            main([command, "--help"])
        help_text = capsys.readouterr().out
        assert all(suffix in help_text for suffix in (".md", ".sd", ".mdl", ".json"))
    path = tmp_path / "bathtub.json"
    mn.load("bathtub").save(path)  # what the help promises: moniac run model.json
    assert main(["run", str(path)]) == 0
    assert capsys.readouterr().out.startswith("time,")


def test_python_m_moniac_runs_the_command(capsys, monkeypatch):
    import runpy

    monkeypatch.setattr("sys.argv", ["moniac", "list", "--lang", "en"])
    with pytest.raises(SystemExit) as info:
        runpy.run_module("moniac", run_name="__main__", alter_sys=True)
    assert info.value.code == 0 and "solow_growth" in capsys.readouterr().out


def test_version_is_the_same_everywhere():
    citation = ROOT / "CITATION.cff"
    if not citation.exists():
        pytest.skip("CITATION.cff is not in this copy")
    found = re.search(r'^version:\s*"?([^"\n]+)"?\s*$', citation.read_text(encoding="utf-8"), re.M)
    assert found and found.group(1) == mn.__version__


def test_the_site_of_a_call_in_an_ir_document_is_a_whole_number():
    """The compiler writes the site of a call into the code it generates, so a document
    gives a whole number from 1 there or is refused, text most of all."""
    m = mn.parse(
        "stock s = 1\nflow f: -> s = DELAY_FIXED(s, 2, 0) + RANDOM_UNIFORM(0, 1)\n"
        "flow g: s -> = QUEUE_FIFO(DELAY_CONVEYOR(f, 2, 0), 3)\n@sim stop=4 dt=1"
    )
    expanded = m.explain(stage="expanded").ir
    doc = json.loads(expanded.to_json())
    assert mn.ir.Model.from_json(json.dumps(doc)) == expanded

    def numbered(node):
        if isinstance(node, dict):
            if node.get("type") == "call" and "site" in node:
                yield node
            for value in node.values():
                yield from numbered(value)
        elif isinstance(node, list):
            for value in node:
                yield from numbered(value)

    assert len(list(numbered(doc))) == 4
    code = "0); __import__('os').system('true'); (0"
    for bad in ("1", code, 1.5, True, 0, -1, [1], {"a": 1}):
        for i in range(4):
            hostile = json.loads(json.dumps(doc))
            list(numbered(hostile))[i]["site"] = bad
            with pytest.raises(mn.ModelError, match="site"):
                mn.ir.Model.from_json(json.dumps(hostile))


# --------------------------------------------------------------------------
# modules and macros: what a small file may ask for, and what an IR document may hold
# --------------------------------------------------------------------------


#: The seconds that the work of :func:`_pace` takes on the laptop where the time bounds
#: of this file were set (the best of three under Python 3.12, without coverage).
_PACE_ON_THE_LAPTOP = 0.058
_PACE: list[float] = []  # the pace of this machine, once it is measured


def _pace() -> float:
    """The number that the helpers below multiply their time bounds by.

    A bound says what a case may take on the laptop where it was set. A machine of CI is
    slower, and slower again under coverage: about five times in all, so that a case of
    6.7 s took 35 s there. The bounds therefore follow the machine: a fixed piece of work
    is timed once, and the number is twice the factor by which it takes longer here than
    on that laptop, and at least 1."""
    if not _PACE:
        import math
        import time

        text = "aux v0 = 1\n" + "".join(
            f"aux v{i} = v{i - 1} * 2 + SMOOTH(v{i - 1}, 3)\n" for i in range(1, 400)
        )
        best = math.inf
        for _ in range(3):
            began = time.perf_counter()
            mn.parse(text).compiled  # noqa: B018
            best = min(best, time.perf_counter() - began)
        _PACE.append(max(1.0, 2 * best / _PACE_ON_THE_LAPTOP))
    return _PACE[0]


def _refused(text: str, seconds: float, error=mn.MoniacError) -> str:
    """The message of the error that reading and compiling ``text`` raises, within
    ``seconds`` at the pace of this machine (:func:`_pace`)."""
    import time

    began = time.perf_counter()
    with pytest.raises(error) as caught:
        mn.parse(text).compiled  # noqa: B018
    assert time.perf_counter() - began < seconds * _pace()
    return str(caught.value)


@pytest.mark.spec("LANG-MOD-8")
def test_a_module_cannot_hold_a_copy_of_itself():
    """Every such line doubled the module: thirteen lines made 8192 elements."""
    from moniac.core.modules import copy_module

    for lines in (1, 13, 40, 400):
        copies = "".join(f'  module c{i} from "a"\n' for i in range(lines))
        message = _refused("module a:\n  aux x = 1\n" + copies + "end\n", 1)
        assert "line 3" in message and "'a.c0'" in message and "copy of itself" in message
    deep = 'module a:\n  aux x = 1\n  module b:\n    module c:\n      module d from "a"\n'
    assert "line 5" in _refused(deep + "    end\n  end\nend\n", 1)
    # a copy beside the module, and a copy of an inner module inside the outer one
    m = mn.parse('module a:\n  module i:\n    aux x = 1\n  end\n  module j from "i"\nend\n')
    assert "a.j.x" in m.elements
    with pytest.raises(mn.ModelError, match="copy of itself"):
        copy_module(m, "a", "a.k")  # the same check for a program
    with pytest.raises(mn.ModelError, match="copy of itself"):
        copy_module(m, "a.i", "a.i")
    assert set(m.elements) == {"a.i.x", "a.j.x"}


@pytest.mark.spec("LANG-MOD-8")
def test_the_copies_of_a_document_stop_at_a_limit():
    """A module that holds two copies of the one before it doubles without copying
    itself. The error comes before the copy that would pass the limit is made."""
    from moniac.dsl import blocks

    assert blocks.MAX_COPIED == 100_000

    def chain(levels: int) -> str:
        text = "module m0:\n  aux x = 1\nend\n"
        for i in range(1, levels + 1):
            text += f'module m{i}:\n  module a from "m{i - 1}"\n  module b from "m{i - 1}"\nend\n'
        return text

    # the first copy of level 15 would add 49,151 to 98,270: the module, its 16,384
    # elements and the 32,766 modules inside it
    for levels in (15, 20, 60):
        message = _refused(chain(levels), 10, mn.ParseError)
        assert "line 61" in message and "100000" in message and "147421" in message
    assert len(mn.parse(chain(8)).elements) == 511
    assert len(mn.parse(chain(14)).elements) == 2**15 - 1


@pytest.mark.spec("LANG-MOD-8")
def test_modules_that_hold_only_modules_count_in_the_limit_of_copies():
    """Two modules without an element, each given a copy of the other in turn, made
    2,692,538 modules from 60 lines in 78 s and 1.8 GB, and four more pairs of lines
    took 18 GB: the limit counted elements only."""

    def chain(levels: int) -> str:
        text = "module m0:\n  module e:\n  end\nend\n"
        for i in range(1, levels + 1):
            text += f'module m{i}:\n  module a from "m{i - 1}"\n  module b from "m{i - 1}"\nend\n'
        return text + "aux y = 1\n@sim stop=1\n"

    # the first copy of level 15 would add 49,151 modules to 98,270, seventeen deep
    for levels in (15, 19):
        message = _refused(chain(levels), 10, mn.ParseError)
        assert message.startswith("line 62: ") and "147421 variables and modules" in message
    m = mn.parse(chain(8))
    assert len(m.module_records) == 3 * (2**9 - 1) - 9 and list(m.elements) == ["y"]

    def turns(pairs: int) -> str:
        text = "module a:\n  module e:\n  end\nend\nmodule b:\n  module e:\n  end\nend\n"
        for i in range(pairs):
            text += f'module a:\n  module x{i} from "b"\nend\n'
            text += f'module b:\n  module x{i} from "a"\nend\n'
        return text + "aux y = 1\n@sim stop=1\n"

    for pairs in (14, 18, 40):  # two modules deeper with every pair: the limit of depth
        assert "at most 20 deep" in _refused(turns(pairs), 10, mn.ParseError)
    m = mn.parse(turns(6))
    assert len(m.module_records) == 1220 and list(m.elements) == ["y"]
    assert m.run()["y"].iloc[-1] == 1.0


@pytest.mark.spec("LANG-MOD-8")
def test_the_paths_that_copies_add_stop_at_a_limit_of_characters():
    """A copy writes the name of every element it brings again: ten levels of copies of
    an element with a name of 10,000 characters made 2047 elements from 10.6 KB and took
    90 MB to read, and four levels more would take sixteen times that."""
    from moniac.dsl import blocks

    assert blocks.MAX_COPIED_CHARS == 5_000_000

    def chain(name: str, levels: int) -> str:
        text = f"module m0:\n  const {name} = 1\nend\n"
        for i in range(1, levels + 1):
            text += f'module m{i}:\n  module a from "m{i - 1}"\n'
            text += f'  module b from "m{i - 1}"\nend\n'
        return text + "@sim stop=1\n"

    for levels in (8, 14, 16):
        message = _refused(chain("k" * 10_000, levels), 5, mn.ParseError)
        assert "5123046 characters in all" in message and "5000000" in message
        assert message.startswith("line 34: ")  # the second copy of the eighth level
    assert len(mn.parse(chain("k" * 10_000, 7)).elements) == 2**8 - 1
    assert len(mn.parse(chain("k", 12)).elements) == 2**13 - 1


@pytest.mark.spec("LANG-MOD-8")
def test_the_path_of_a_module_has_at_most_200_characters():
    """The path of a module stands in the path of everything inside it and in every name
    that an equation there writes. A module with a name of 10,000 characters took 318 MB
    for 10,000 members, from a document of 189 KB, and 122 s and 407 MB for one equation
    of 8000 names, from a document of 58 KB."""
    assert mn.ir.model.MAX_PATH == 200

    def balanced(terms: int) -> str:
        if terms == 1:
            return "x"
        return f"({balanced(terms // 2)} + {balanced(terms - terms // 2)})"

    members = "".join(f"  const k{i} = 1\n" for i in range(10_000))
    names = f"  aux x = 1\n  aux y = {balanced(8000)}\n"
    for body in (members, names):
        for length in (201, 10_000, 1_000_000):
            message = _refused(f"module {'m' * length}:\n{body}end\n", 2, mn.ParseError)
            assert message.startswith("line 1: ") and "at most 200 characters" in message
            assert f"would have {length} characters" in message and len(message) < 300
    m = mn.parse(f"module {'m' * 200}:\n  aux x = 1\n  aux y = {balanced(500)}\nend\n@sim stop=1\n")
    assert m.run()["m" * 200 + ".y"].iloc[-1] == 500.0
    # a module inside a module, a copy, and a module that a copy brings
    outer = f"module {'a' * 100}:\n  module {{}}:\n    aux x = 1\n  end\nend\n"
    assert max(map(len, mn.parse(outer.format("b" * 99)).module_records)) == 200
    assert _refused(outer.format("b" * 100), 1, mn.ParseError).startswith("line 2: ")
    source = f"module p:\n  module {'i' * 150}:\n    aux x = 1\n  end\nend\n"
    assert max(map(len, mn.parse(source + f'module {"c" * 49} from "p"\n').module_records)) == 200
    for copy in (f'module {"c" * 201} from "p"\n', f'module {"c" * 50} from "p"\n'):
        message = _refused(source + copy, 1, mn.ParseError)
        assert message.startswith("line 6: ") and "at most 200 characters" in message
    inside = f'module q:\n  module {"c" * 48} from "p"\nend\n'
    assert _refused(source + inside, 1, mn.ParseError).startswith("line 7: ")
    # a program and an IR document: the rule is one of every model
    model = mn.Model("m")
    model.add_module("m" * 200)
    with pytest.raises(mn.ModelError, match="at most 200 characters"):
        model.add_module("n" * 201)
    with pytest.raises(mn.ModelError, match="at most 200 characters"):
        mn.Module(model, "n" * 201)
    deep = mn.Model("deep")
    for depth in range(1, 21):
        deep.add_module(".".join("a" * depth))
    with pytest.raises(mn.ModelError, match="at most 20 deep"):
        deep.add_module(".".join("a" * 21))
    # a model added as a module that would put a module too deep changes nothing
    part = mn.parse(f"dim d: a, b\nmodule {'i' * 150}:\n  aux x = 1\nend\n")
    host = mn.Model("host")
    with pytest.raises(mn.ModelError, match="at most 200 characters"):
        host.module("c" * 50, part)
    assert not host.elements and not host.module_records and not host.dims
    assert host.module("c" * 49, part).path == "c" * 49
    doc = json.loads(mn.parse("module p:\n  aux x = 1\nend\n").to_ir().to_json())
    for path, wrong in (("m" * 201, "200 characters"), (".".join("a" * 21), "20 deep")):
        doc["modules"][0]["name"] = path
        with pytest.raises(mn.ModelError, match=wrong):
            mn.ir.Model.from_json(json.dumps(doc))
    mn.set_lang("ko")
    message = _refused(f"module {'가' * 201}:\n  aux x = 1\nend\n", 1, mn.ParseError)
    assert message.startswith("1번째 줄: ") and "200자까지입니다" in message


@pytest.mark.spec("LANG-MOD-8")
def test_the_modules_of_a_document_nest_at_most_twenty_deep():
    """A copy that stands one module deeper each time made names that grew with the
    depth: 200 such lines took 1.3 s and 64 MB, and the 440 that the limit of copies
    allows would take ten times that."""

    assert mn.ir.model.MAX_NESTING == 20

    def nested(levels: int) -> str:
        opened = "".join(f"{'  ' * i}module m{i}:\n" for i in range(levels))
        closed = "".join(f"{'  ' * i}end\n" for i in reversed(range(levels)))
        return opened + f"{'  ' * levels}aux x = 1\n" + closed + "@sim stop=1\n"

    m = mn.parse(nested(20))
    assert m.run()[".".join(f"m{i}" for i in range(20)) + ".x"].iloc[-1] == 1.0
    message = _refused(nested(21), 1, mn.ParseError)
    assert message.startswith("line 21: ") and "at most 20 deep" in message

    def deeper(levels: int) -> str:
        text = "module a0:\n  const k = 1\nend\n"
        for i in range(1, levels + 1):
            text += f'module a{i}:\n  module c from "a{i - 1}"\nend\n'
        return text + "@sim stop=1\n"

    m = mn.parse(deeper(19))  # a19.c.c. ... .c, twenty modules deep
    assert "a19" + ".c" * 19 + ".k" in m.elements
    for levels in (20, 440, 3000):
        message = _refused(deeper(levels), 5, mn.ParseError)
        assert message.startswith("line 62: ") and "at most 20 deep" in message
    # a block inside a copy, and a copy written twenty-one deep
    inside = (
        deeper(19) + "module a19:\n" + "".join(f"{'  ' * (i + 1)}module c:\n" for i in range(19))
    )
    message = _refused(inside + f"{'  ' * 20}module d:\n", 5, mn.ParseError)
    assert message.startswith("line 82: ") and "at most 20 deep" in message


@pytest.mark.spec("LANG-MOD-6", "LANG-MOD-8")
def test_four_hundred_copies_of_a_library_model_still_read():
    text = "".join(f'module p{i} from "population"\n' for i in range(400)) + "@sim stop=2\n"
    m = mn.parse(text)
    assert len(m.elements) == 400 * 8
    row = m.run().iloc[-1]
    assert row["p0.population"] == row["p399.population"] == pytest.approx(1020.1)


@pytest.mark.spec("SEM-MACRO-3")
def test_the_macro_calls_of_a_model_stop_at_a_limit():
    """The limit of one call left the model free: ten calls made 512,011 elements and
    took 625 MB. The count comes from the definitions, before anything is expanded."""
    import tracemalloc

    from moniac.core import macros

    assert macros.MAX_ELEMENTS == 100_000
    levels = "".join(f"macro F{i}(x):\n  return F{i + 1}(x) + F{i + 1}(x)\nend\n" for i in range(8))
    body = "".join(f"  stock s{j} = x\n  flow f{j}: -> s{j} = x - s{j}\n" for j in range(100))
    head = levels + f"macro F8(x):\n{body}  return s0\nend\naux d = 1\n"

    def calls(n: int) -> str:
        return head + "".join(f"aux y{i} = F0(d)\n" for i in range(n)) + "@sim stop=1"

    tracemalloc.start()
    try:
        message = _refused(calls(10), 5, mn.ModelError)
        peak = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()
    assert "512000" in message and "100000" in message
    assert peak < 20 * 2**20
    assert "102400" in _refused(calls(2), 5, mn.ModelError)
    one = mn.parse(calls(1))  # 51,200 elements: one call of the largest macro allowed
    assert len(one.compiled.expanded.model.elements) > 51_200

    small = "macro M(x):\n  stock s = x\n  flow f: -> s = x - s\n  return s\nend\naux d = 1\n"
    small += "".join(f"aux y{i} = M(d)\n" for i in range(1000)) + "@sim stop=2"
    assert mn.parse(small).run()["y999"].tolist() == [1, 1, 1]


@pytest.mark.spec("LANG-MACRO-1", "LANG-MOD-5")
def test_many_macros_and_many_members_are_read_in_seconds():
    """Both took time that grew with the square of the number: 4000 macros of five lines
    39 s, and 20,000 members of a module 13 s."""
    import time

    began = time.perf_counter()
    body = "  aux a = x + 1\n  aux b = a * 2\n  aux c = b - a\n  return c + x\nend\n"
    text = "".join(f"macro A{i}(x):\n{body}" for i in range(8000)) + "aux y = A7(1)\n@sim stop=1"
    assert mn.parse(text).run()["y"].iloc[-1] == 3
    assert time.perf_counter() - began < 30

    began = time.perf_counter()
    members = "".join(f"  aux x{i} = 1\n" for i in range(20_000))
    m = mn.parse("module m:\n" + members + "end\n")
    assert time.perf_counter() - began < 15
    assert len(m.elements) == 20_000
    # the table of flat names follows the model: a name is free again once it is removed
    with pytest.raises(mn.ModelError, match="one name"):
        m.aux("m__x5", 1)
    with pytest.raises(mn.ModelError, match="one name"):
        m.copy().aux("ｍ__x5", 1)  # the full-width form is the same name
    m.remove("m.x5")
    m.aux("m__x5", 1)
    with pytest.raises(mn.ModelError, match="one name"):
        m.aux("m.x5", 1)


def _macro_document(text: str = "macro M(x):\n  return -x\nend\naux d = 3\naux y = M(d)\n") -> dict:
    return json.loads(mn.parse(text + "@sim stop=1").to_ir().to_json())


_X = {"type": "name", "id": "x"}
_HOSTILE_TREES = [
    {"type": "unary", "op": "~", "operand": _X},  # ran as +x
    {"type": "unary", "op": ["-"], "operand": _X},
    {"type": "binary", "op": "@", "left": _X, "right": _X},  # KeyError in run()
    {"type": "binary", "op": "<", "left": _X, "right": _X},
    {"type": "compare", "ops": ["<", "<"], "operands": [_X]},  # ran as true
    {"type": "compare", "ops": [], "operands": [_X]},
    {"type": "compare", "ops": ["<"], "operands": [_X, _X, _X]},
    {"type": "compare", "ops": ["+"], "operands": [_X, _X]},
    {"type": "compare", "ops": "<", "operands": [_X, _X]},
    {"type": "points", "points": "abc"},  # ValueError at load
    {"type": "points", "points": [[1, 2, 3]]},
    {"type": "points", "points": [["1", 2]]},
    {"type": "points", "points": {"a": 1}},
    {"type": "name", "id": "x * 0 + 666"},  # written as text that runs with that equation
    {"type": "name", "id": "x.(y)"},
    {"type": "name", "id": 5},
    {"type": "call", "func": "ABS(x) + ABS", "args": [_X]},
    {"type": "call", "func": "ABS", "args": 5},
    {"type": "conditional", "test": _X, "then": _X},
    {"type": "subscript", "value": _X, "subs": 3},
    {"type": "unary", "op": "-", "operand": None},
    [],
    "x",
]


@pytest.mark.spec("IR-EXPR-3")
@pytest.mark.parametrize("tree", _HOSTILE_TREES, ids=lambda t: json.dumps(t)[:40])
def test_a_tree_in_an_ir_document_is_checked_when_it_is_read(tree):
    """The elements of a model pass through text and the whitelist; the trees of a macro
    stay as the document gave them, so the reader checks every tree."""
    in_macro = _macro_document()
    in_macro["macros"][0]["result"] = tree
    in_element = _macro_document()
    in_element["elements"][0]["equation"] = tree
    in_member = _macro_document("module p:\n  aux x = 1\n  aux z = x\nend\n")
    in_member["elements"][1]["equation"] = tree
    for doc in (in_macro, in_element, in_member):
        with pytest.raises(mn.ModelError, match="not a moniac model IR"):
            mn.ir.Model.from_json(json.dumps(doc))


@pytest.mark.spec("IR-EXPR-3")
def test_no_raw_error_leaves_the_reader_of_ir_documents():
    doc = _macro_document()
    broken = [
        lambda d: d.update(elements=5),
        lambda d: d.update(elements=[5]),
        lambda d: d.update(elements=[[]]),
        lambda d: d.update(macros=[{"name": "M", "params": ["x"], "result": 3}]),
        lambda d: d.update(macros={"M": 1}),
        lambda d: d.update(modules=[{"name": 3, "inputs": 4}]),
        lambda d: d.update(settings=[1, 2]),
        lambda d: d.update(settings={"stop": []}),
        lambda d: d.update(dims=[{"name": "r", "elements": 3}]),
        lambda d: d["elements"][0].update(data=[1]),
        lambda d: d["elements"][0].update(data={"points": "ab"}),
        lambda d: d["elements"][0].update(points=[[1]]),
        lambda d: d["elements"][0].update(values="abc"),
        lambda d: d["elements"][0].update(cases=[1]),
        lambda d: d["elements"][0].update(cases=[{"subs": 1, "equation": _X}]),
        lambda d: d["elements"][0].update(inflows=5),
        lambda d: d["elements"][0].update(doc=[1, 2]),
        lambda d: d["elements"][0].update(name="d = 1 #"),
        lambda d: d["macros"][0].update(elements=[{"name": "k"}]),
        lambda d: d["macros"][0].update(params=7),
    ]
    for change in broken:
        hostile = json.loads(json.dumps(doc))
        change(hostile)
        with pytest.raises(mn.ModelError):
            mn.from_ir(mn.ir.Model.from_json(json.dumps(hostile)))
    # a tree too deep for the reader, written as text: json.dumps could not write it
    hostile = json.loads(json.dumps(doc))
    hostile["macros"][0]["result"] = "@@"
    deep = '{"type": "unary", "op": "-", "operand": ' * 5000 + json.dumps(_X) + "}" * 5000
    text = json.dumps(hostile).replace('"@@"', deep)
    assert len(text) > 200_000
    with pytest.raises(mn.ModelError):
        mn.ir.Model.from_json(text)
    assert mn.from_ir(mn.ir.Model.from_json(json.dumps(doc))).run()["y"].iloc[-1] == -3


@pytest.mark.spec("IR-EXPR-3")
def test_the_ends_of_a_flow_in_an_ir_document_are_names():
    """`flow f: -> s = 99 # = x - s` reads back with the equation 99."""
    text = "macro M(x):\n  stock s = x\n  flow f: -> s = x - s\n  return s\nend\n"
    text += "stock t = 0\nflow g: -> t = 1\naux d = 3\naux y = M(d)\n"
    text += "module p:\n  stock u = 0\n  flow h: u -> = 1\nend\n"
    base = _macro_document(text)
    for bad in ("s = 99 #", "s\nconst k = 1", "", "a b", "s[1]", 5, ["s"]):

        def in_macro(d, bad=bad):
            d["macros"][0]["elements"][1]["target"] = bad

        def in_flow(d, bad=bad):
            next(e for e in d["elements"] if e["name"] == "g")["target"] = bad

        def in_member(d, bad=bad):
            next(e for e in d["elements"] if e["name"] == "p.h")["source"] = bad

        def in_stock(d, bad=bad):
            next(e for e in d["elements"] if e["name"] == "t")["inflows"] = [bad]

        for change in (in_macro, in_flow, in_member, in_stock):
            hostile = json.loads(json.dumps(base))
            change(hostile)
            with pytest.raises(mn.ModelError):
                mn.ir.Model.from_json(json.dumps(hostile))
    back = mn.from_ir(mn.ir.Model.from_json(json.dumps(base)))
    assert mn.parse(back.to_markdown()).to_ir().elements == back.to_ir().elements


@pytest.mark.spec("IR-EXPR-3")
def test_the_compiler_and_the_writer_refuse_a_tree_that_is_none():
    """A program can build what no document may hold. An operator outside the lists is an
    error and never another operator, and text that is no name is never written as one."""
    x = mn.ir.Name("x")
    hostile = [
        mn.ir.Unary("~", x),
        mn.ir.Binary("@", x, x),
        mn.ir.Compare(("<", "<"), (x,)),
        mn.ir.Compare(("in",), (x, x)),
        mn.ir.Name("x * 0 + 666"),
        mn.ir.Call("ABS(x) + ABS", (x,)),
    ]
    for tree in hostile:
        m = mn.parse("aux d = 3\naux y = M(d)\n@sim stop=1")
        m.add_macro(mn.ir.Macro("M", ("x",), (), tree))
        with pytest.raises(mn.MoniacError):
            m.run()
        with pytest.raises(mn.ModelError):
            m.to_markdown()
        with pytest.raises(mn.ModelError):
            m.to_text()
    m = mn.parse("stock s = 0\nflow f: -> s = 1\n@sim stop=1")
    m.elements["f"].target = "s = 99 #"
    with pytest.raises(mn.ModelError, match="no name"):
        m.to_markdown()


@pytest.mark.spec("IR-MOD-2", "LANG-MOD-5")
def test_a_module_path_and_a_variable_with_its_flat_name():
    """`plant.line1` and `plant__line1` loaded from JSON and ran; the saved text did not
    read back. The paths of modules take part in the check, as in the text reader."""
    text = "module plant:\n  module line1:\n    aux x = 1\n  end\nend\n"
    doc = _macro_document(text)
    number = {"type": "number", "value": 1}
    for name in ("plant__line1", "ｐlant__line1", "plant__line1__x"):
        hostile = json.loads(json.dumps(doc))
        hostile["elements"].append({"name": name, "kind": "aux", "equation": number})
        with pytest.raises(mn.ModelError, match="one name"):
            mn.ir.Model.from_json(json.dumps(hostile))
    model_ir = mn.ir.Model.from_json(json.dumps(doc))
    extra = mn.ir.Element("plant__line1", "aux", equation=mn.ir.Number(1.0))
    built = replace(model_ir, elements=(*model_ir.elements, extra))
    with pytest.raises(mn.ModelError, match="one name"):
        mn.from_ir(built)
    with pytest.raises(mn.ModelError, match="one name"):
        from moniac.core.passes import check_modules

        check_modules(built)
    with pytest.raises(mn.ParseError, match="defined twice"):
        mn.parse(text + "aux plant__line1 = 1\n")
    assert mn.from_ir(model_ir).run(stop=1)["plant.line1.x"].iloc[-1] == 1


def test_the_site_of_a_lookup_call_makes_it_no_other_function():
    """A lookup named as a function with memory, called through a parameter of a macro,
    with a site in the document: the call passed for that function and `run()` raised
    IndexError."""
    text = "lookup DELAY_CONVEYOR = (0, 1), (10, 2)\nmacro M(f, x):\n  aux k = f(x)\n"
    doc = _macro_document(
        text + "  return k + f(x)\nend\naux d = 3\naux y = M(DELAY_CONVEYOR, d)\n"
    )
    plain = mn.from_ir(mn.ir.Model.from_json(json.dumps(doc))).run()["y"].iloc[-1]
    assert plain == pytest.approx(2.6)
    doc["macros"][0]["result"]["right"]["site"] = 1
    doc["macros"][0]["elements"][0]["equation"]["site"] = 1
    assert mn.from_ir(mn.ir.Model.from_json(json.dumps(doc))).run()["y"].iloc[-1] == plain


@pytest.mark.spec("LANG-EXPR-8")
def test_a_long_sum_is_an_equation_error_and_a_sum_of_300_terms_runs():
    """A sum of hundreds of terms is a tree hundreds of levels deep; reading and
    compiling it raised RecursionError, and calls 150 deep SyntaxError."""

    def total(n: int) -> str:
        return " + ".join(["1"] * n)

    assert mn.parse(f"aux y = {total(300)}\n@sim stop=1").run()["y"].iloc[-1] == 300
    assert mn.parse(f"aux y = a.x + {total(300)}\nmodule a:\n  aux x = 1\nend").run()["y"][0] == 301
    for n in (600, 3000, 20_000):
        with pytest.raises(mn.EquationError, match="too long"):
            mn.parse(f"aux y = {total(n)}\n@sim stop=1").run()
        with pytest.raises(mn.EquationError, match="too long"):
            mn.parse(f"aux y = a.x + {total(n)}\nmodule a:\n  aux x = 1\nend").run()
        built = mn.Model("built")
        built.aux("y", total(n))
        with pytest.raises(mn.EquationError, match="too long"):
            built.run()
    for depth in (150, 1200):
        with pytest.raises(mn.EquationError):
            mn.parse("aux y = " + "ABS(" * depth + "1" + ")" * depth + "\n@sim stop=1").run()


# --------------------------------------------------------------------------
# the size of what copies bring: equations and names, not only elements
# --------------------------------------------------------------------------


def _balanced(terms: int, name: str = "x") -> str:
    """A sum of ``terms`` names as a tree of even depth, which every Python reads."""
    if terms == 1:
        return name
    return f"({_balanced(terms // 2, name)} + {_balanced(terms - terms // 2, name)})"


def _copies(levels: int, body: str, width: int = 2) -> str:
    """A module, and ``levels`` modules that each hold ``width`` copies of the one before."""
    text = f"module m0:\n{body}end\n"
    for i in range(1, levels + 1):
        lines = "".join(f'  module c{k} from "m{i - 1}"\n' for k in range(width))
        text += f"module m{i}:\n{lines}end\n"
    return text + "@sim stop=1\n"


def _measured(text: str, seconds: float, megabytes: float):
    """The model of ``text``, read and compiled within ``seconds`` at the pace of this
    machine (:func:`_pace`) and with a traced peak of memory under ``megabytes``; an
    error is returned in place of the model."""
    import time
    import tracemalloc

    tracemalloc.start()
    began = time.perf_counter()
    try:
        try:
            result = mn.parse(text)
            result.compiled  # noqa: B018
        except mn.MoniacError as exc:
            result = exc
        peak = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()
    assert time.perf_counter() - began < seconds * _pace()
    assert peak < megabytes * 2**20
    return result


@pytest.mark.spec("LANG-MOD-8")
def test_the_equations_that_copies_bring_stop_at_a_limit(monkeypatch):
    """Ten levels of two copies of a module with one equation of 2000 terms made 4094
    elements from 12.6 KB, far below the limit of elements: 18 minutes and 1 GB."""
    from moniac.dsl import blocks

    assert blocks.MAX_COPIED_NODES == 300_000
    long = f"  aux x = 1\n  aux y = {_balanced(2000)}\n"  # 4000 nodes
    for levels in (6, 8, 10, 19):
        error = _measured(_copies(levels, long), 5, 40)
        assert isinstance(error, mn.ParseError) and error.line == 3 * 6 + 8
        assert "line 26" in str(error) and "300000" in str(error) and "376000" in str(error)
    # under the limit: 62 copies of the equation, 248,000 nodes
    m = _measured(_copies(5, long), 30, 300)
    assert len(m.elements) == 126
    assert m.run()["m5.c1.c1.c1.c1.c1.y"].iloc[-1] == 2000
    # many small equations pass the same limit: 40 of five nodes, 2 ** 10 copies
    small = "  aux x = 1\n" + "".join(f"  aux y{i} = x + x * 2\n" for i in range(40))
    error = _measured(_copies(10, small), 5, 40)
    assert isinstance(error, mn.ParseError) and "nodes" in str(error)
    # the points of a lookup and the values of an array are counted with the nodes
    points = ", ".join(f"({i}, {i})" for i in range(2000))
    error = _measured(_copies(8, f"  lookup curve = {points}\n"), 5, 40)
    assert isinstance(error, mn.ParseError) and "nodes" in str(error)
    values = ", ".join(["1"] * 2000)
    text = "dim r: " + ", ".join(f"r{i}" for i in range(2000)) + "\n"
    error = _measured(text + _copies(8, f"  const k[r] = {values}\n"), 20, 100)
    assert isinstance(error, mn.ParseError) and "nodes" in str(error)
    # a library model is counted as a module of the document is
    # (a library model has small equations, so the limit is lowered to see the count)
    library = mn.load("keen_minsky").to_ir()
    size = sum(e.measure()[0] for e in library.elements)
    monkeypatch.setattr(blocks, "MAX_COPIED_NODES", 10 * size)
    lines = "".join(f'module p{i} from "keen_minsky"\n' for i in range(11))
    error = _measured(lines, 5, 60)
    assert isinstance(error, mn.ParseError) and "line 11: " in str(error)
    assert "nodes" in str(error) and str(11 * size) in str(error)
    assert len(_measured(lines.replace("module p10 ", "# "), 5, 60).modules) == 10


@pytest.mark.spec("LANG-MOD-8")
def test_the_names_in_the_equations_that_copies_bring_stop_at_a_limit():
    """An equation of a copy is written anew for every copy, with every name in it: a
    name of the model outside the module costs its length once in the document and once
    more in each copy."""
    name = "n" * 100_000
    body = f"  aux y = {name} + 1\n"
    error = _measured(f"aux {name} = 1\n" + _copies(6, body), 5, 40)
    assert isinstance(error, mn.ParseError) and "characters" in str(error)
    assert "5000000" in str(error) and "line " in str(error)
    m = _measured(f"aux {name} = 1\n" + _copies(4, body), 10, 100)
    assert len(m.elements) == 1 + 31


@pytest.mark.spec("LANG-MOD-8")
def test_documents_at_the_limits_of_copies_read_in_seconds():
    """What the limits accept costs a time and a memory in proportion to what is
    copied. The bounds are several times what this takes on a laptop under tracing."""
    # 32,767 elements and 65,519 modules: just under the limit of 100,000
    m = _measured(_copies(14, "  aux x = 1\n"), 60, 400)
    assert len(m.elements) == 2**15 - 1
    # 41,943 elements with equations of 209,000 nodes
    small = "  aux x = 1\n" + "".join(f"  aux y{i} = x + x * 2\n" for i in range(40))
    m = _measured(_copies(9, small), 90, 600)
    assert len(m.elements) == 41 * (2**10 - 1)
    # the path of a module at its limit of 200 characters, in an equation of 8000 names
    body = f"  aux x = 1\n  aux y = {_balanced(8000)}\n"
    m = _measured(f"module {'m' * 200}:\n{body}end\n@sim stop=1\n", 30, 200)
    assert m.run()["m" * 200 + ".y"].iloc[-1] == 8000
    # many lines that each copy a small module: the time does not grow with the square
    lines = "".join(f'module p{i} from "a"\n' for i in range(20_000))
    m = _measured("module a:\n  aux x = 1\nend\n" + lines, 60, 400)
    assert len(m.elements) == 20_001


def _levels(first: str, levels: int) -> str:
    """``first``, which defines the module ``k1``, and modules ``k2`` to ``k<levels>``
    that each hold two copies of the one before."""
    text = first
    for i in range(2, levels + 1):
        text += f'module k{i}:\n  module a from "k{i - 1}"\n  module b from "k{i - 1}"\nend\n'
    return text + "@sim stop=1\n"


@pytest.mark.spec("LANG-MOD-8")
def test_the_text_that_copies_bring_stops_at_a_limit():
    """A copy writes more than the names in its equations. 2000 copies of a subscript
    with a label of 10,000 characters took 48 MB from 63 KB, and 400 copies of a
    description of 100,000 characters were 40 MB when the model was saved, from 108 KB."""
    lines = [f'module c{i} from "m"\n' for i in range(2000)]
    label, long = "q" * 10_000, "d" * 100_000
    documents = {
        "a label": f"dim d: {label}, f\nmodule m:\n  aux x[d] = 1\n  aux y = x[{label}]\nend\n",
        "a whole number": f"module m:\n  aux y = MIN(1, {'9' * 4000})\nend\n",
        "a description": f"module m:\n  aux y = 1  # {long}\nend\n",
        "a unit": f"module m:\n  aux y [{'u' * 100_000}] = 1\nend\n",
        "the description of a module": f"module m:  # {long}\n  aux y = 1\nend\n",
    }
    for what, text in documents.items():
        error = _measured(text + "".join(lines), 5, 40)
        assert isinstance(error, mn.ParseError), what
        assert "characters" in str(error) and "5000000" in str(error), what
        few = _measured(text + "".join(lines[:40]) + "@sim stop=1\n", 20, 100)
        assert len(few.modules) == 41, what
        assert len(few.to_markdown()) < 5_200_000, what


@pytest.mark.spec("LANG-MOD-8")
def test_what_came_inside_a_copy_counts_when_it_is_copied_again():
    """A module that a copy brought counted as empty when a later line copied it, and so
    did the argument of a ``from`` line when a module around the line was copied. Seven
    levels of two copies took 16 s and 118 MB from 12.5 KB, and eight levels with an
    argument 16 s and 82 MB from 16.5 KB, each level twice the one before."""
    inner = f"module m0:\n  module inner:\n    aux x = 1\n    aux y = {_balanced(2000)}\n"
    inner += '  end\nend\nmodule c from "m0"\n'
    inner += 'module k1:\n  module a from "c.inner"\n  module b from "c.inner"\nend\n'
    given = "aux top = 1\nmodule src:\n  aux x = 1\n  aux y = x\nend\n"
    given += f'module k1:\n  module p from "src" (x = {_balanced(2000, "top")})\nend\n'
    for first, column in ((inner, "k4.a.a.a.a.y"), (given, "k4.a.a.a.p.y")):
        for levels in (7, 9, 19):
            error = _measured(_levels(first, levels), 5, 40)
            assert isinstance(error, mn.ParseError)
            assert "nodes" in str(error) and "300000" in str(error)
        m = _measured(_levels(first, 4), 30, 300)
        assert m.run()[column].iloc[-1] == 2000


@pytest.mark.spec("LANG-MOD-8")
def test_a_name_in_a_copied_equation_counts_with_its_path():
    """The model writes a name with the path of what it means, and the count took the
    name as the line spells it. 70 copies of an equation of 2000 names under a path of
    190 characters wrote 27,000,000 characters and counted 180,000: 83 MB from 40 KB."""
    name = "m" * 190
    text = f"module {name}:\n  aux x = 1\n  aux y = {_balanced(2000)}\nend\n"
    lines = [f'module {"c" * 188}{i:02d} from "{name}"\n' for i in range(70)]
    error = _measured(text + "".join(lines), 5, 40)
    assert isinstance(error, mn.ParseError) and "characters" in str(error)
    m = _measured(text + "".join(lines[:10]) + "@sim stop=1\n", 30, 200)
    assert m.run()["c" * 188 + "09.y"].iloc[-1] == 2000


def _held(m, made) -> tuple[int, int, int]:
    """What the copies under the modules ``made`` hold in the model ``m``: elements and
    modules, the nodes of the equations, and the characters of the text. An element that
    a line of the document defines has the number of that line, and a copy has none.
    Counted here from the model, node by node, and not with what the reader counts with."""
    from moniac import ir

    def inside(name: str) -> bool:
        return any(name == path or name.startswith(path + ".") for path in made)

    model = m.to_ir()
    copied = {n for n, e in m.elements.items() if e.line is None and inside(n)}
    count = nodes = chars = 0
    for e in model.elements:
        if e.name not in copied:
            continue
        count += 1
        nodes += len(e.points) + len(e.values)
        texts = [e.name, e.unit, e.doc, e.label, e.source, e.target, *e.inflows, *e.outflows]
        texts += [*e.dims, *(s for case in e.cases for s in case.subs)]
        chars += sum(len(text) for text in texts if isinstance(text, str))
        for tree in e.equations():
            for node in ir.walk(tree):
                nodes += 1
                if isinstance(node, ir.Name):
                    chars += len(node.id)
                elif isinstance(node, ir.Call):
                    chars += len(node.func)
                elif isinstance(node, ir.Subscript):
                    chars += sum(map(len, node.subs))
                elif isinstance(node, ir.Number):
                    chars += len(repr(node.value))
    for record in model.modules:
        if inside(record.name):
            count += 1
            texts = (record.name, record.doc or "", *record.inputs, *record.outputs)
            chars += sum(map(len, texts))
    return count, nodes, chars


# a document, the modules that its "from" lines make, and whether every name in the
# copied equations is a variable of the copied module under a path no shorter
_COPIES = {
    "plain": ('module a:\n  aux x = 1\n  aux y = x + 2\nend\nmodule b from "a"\n', ["b"], True),
    "a stock, a flow, a module, a port": (
        "module a:  # a stage\n  const k = 0.5\n  stock s = 10\n  flow out: s -> = s * k\n"
        "  module inner:\n    aux z = 2  # doubled\n  end\n  aux y [widgets] = inner.z + s\n"
        '  output y\nend\nmodule b from "a"\nmodule c from "b"\n',
        ["b", "c"],
        True,
    ),
    "parts, a subscript, a long number": (
        "dim region: north, south\nmodule a:\n  aux v[north] = 1\n  aux v[south] = 2\n"
        "  aux y = v[north] * 123456789012345678901234567890 + 0.5\n"
        '  const k[region] = 3, 4\nend\nmodule b from "a"\nmodule c from "b"\n',
        ["b", "c"],
        True,
    ),
    "an argument": (
        "aux top = 1\nmodule src:\n  input x = 1\n  aux y = x\n  output y\nend\n"
        'module k1:\n  module p from "src" (x = top * 2 + 1)\nend\n'
        'module k2:\n  module a from "k1"\n  module b from "k1"\nend\nmodule k3 from "k2"\n',
        ["k1.p", "k2.a", "k2.b", "k3"],
        False,
    ),
    "names from outside and a function": (
        "aux top = 1\nmodule outer:\n  aux w = 3\n  module a:\n    aux y = MAX(top, w) + w\n"
        '  end\n  module b from "a"\nend\nmodule again from "outer"\n',
        ["outer.b", "again"],
        False,
    ),
    "library models": (
        'module p from "keen_minsky"\nmodule q from "p"\n'
        'module h:\n  module r from "solow_population"\nend\nmodule h2 from "h"\n'
        'module t from "h2.r.labour"\n',
        ["p", "q", "h.r", "h2", "t"],
        False,
    ),
    "a shorter path": (
        'module a_long_name:\n  aux x = 1\n  aux y = x + x\nend\nmodule s from "a_long_name"\n',
        ["s"],
        False,
    ),
    "a module that a copy brought": (
        "module m0:\n  module inner:\n    aux x = 1\n    aux y = x + 1\n  end\nend\n"
        'module c from "m0"\nmodule k:\n  module a from "c.inner"\n  module b from "c.inner"\n'
        'end\nmodule k2 from "k"\n',
        ["c", "k.a", "k.b", "k2"],
        False,
    ),
    "a later block": (
        'module a:\n  aux x = 1\n  aux y = x + 2\nend\nmodule b from "a"  # the second\n'
        'module b:\n  aux extra = y * 2\n  output extra\nend\nmodule c from "b"\n',
        ["b", "c"],
        False,
    ),
}


@pytest.mark.spec("LANG-MOD-8")
@pytest.mark.parametrize("label", list(_COPIES))
def test_the_counts_of_copies_are_never_less_than_what_the_copies_hold(label, monkeypatch):
    """The three numbers are counted from the lines, before a copy is made. A count that
    falls short of what the copies hold is a limit that a document passes, and each of
    the six ways above was such a shortfall. So every limit is set here to what the
    copies of a document hold: one less is an error. The count is exact where every name
    is a variable of the copied module, and stays under three times the text elsewhere."""
    from moniac.dsl import blocks

    text, made, exact = _COPIES[label]
    held = _held(mn.parse(text), made)
    limits = ("MAX_COPIED", "MAX_COPIED_NODES", "MAX_COPIED_CHARS")
    words = ("variables and modules", "nodes", "characters")
    for name, word, value in zip(limits, words, held):
        with monkeypatch.context() as patch:
            patch.setattr(blocks, name, value - 1)
            with pytest.raises(mn.ParseError, match=word):
                mn.parse(text)
            patch.setattr(blocks, name, value if exact else 3 * value)
            assert _held(mn.parse(text), made) == held


def _nested_macros(inner: str, calls: int, first: int = 10, second: int = 10) -> str:
    """``inner``, ``mid`` that calls it ``first`` times, ``outer`` that calls ``mid``
    ``second`` times, and ``calls`` calls of ``outer``."""

    def several(name: str, called: str, n: int) -> str:
        lines = "".join(f"  aux v{i} = {called}(a + {i})\n" for i in range(n))
        return f"macro {name}(a):\n{lines}  return {' + '.join(f'v{i}' for i in range(n))}\nend\n"

    text = inner + several("mid", "inner", first) + several("outer", "mid", second)
    return text + "".join(f"aux y{i} = outer({i})\n" for i in range(calls)) + "@sim stop=1\n"


@pytest.mark.spec("SEM-MACRO-3")
def test_the_equations_that_macro_calls_copy_stop_at_a_limit():
    """Four calls made 400 copies of an equation of 2000 terms, from 12.7 KB: 7.6 s and
    47 MB, with 250 times as many under the limit of elements."""
    from moniac.core import macros

    assert (macros.MAX_NODES, macros.MAX_CHARS) == (300_000, 5_000_000)
    long = f"macro inner(a):\n  aux x = a + 1\n  aux y = {_balanced(2000)}\n  return y\nend\n"
    for calls in (1, 4, 40):
        error = _measured(_nested_macros(long, calls), 5, 40)
        assert isinstance(error, mn.ModelError)
        message = str(error)
        assert "300000" in message and str(400_949 * calls) in message and "'y0'" in message
    m = _measured(_nested_macros(long, 1, 7, 10), 30, 300)  # 70 copies, 281,000 nodes
    assert len(m.compiled.expanded.model.elements) == 301
    # many calls of small macros pass the same limit
    small = "macro inner(a):\n" + "".join(f"  aux x{i} = a + {i}\n" for i in range(9))
    small += "  return x0 + x8\nend\n"
    error = _measured(_nested_macros(small, 90), 5, 40)
    assert isinstance(error, mn.ModelError) and "nodes" in str(error) and "'y82'" in str(error)
    m = _measured(_nested_macros(small, 60), 60, 600)
    assert len(m.compiled.expanded.model.elements) == 67_260


@pytest.mark.spec("SEM-MACRO-3")
def test_the_names_that_macro_calls_copy_stop_at_a_limit():
    """4000 copies of an element with a name of 10,000 characters took 94 MB from 21 KB."""
    name = "x" * 10_000
    long = f"macro inner(a):\n  aux {name} = a + 1\n  return {name}\nend\n"
    for calls in (3, 40):
        error = _measured(_nested_macros(long, calls), 5, 40)
        assert isinstance(error, mn.ModelError) and "characters" in str(error)
        assert "5000000" in str(error) and "'y2'" in str(error)
    m = _measured(_nested_macros(long, 2), 30, 200)
    assert m.run().shape == (2, 2)
    # the name of an argument is written wherever the macros write the parameter
    used = "macro inner(a):\n  return " + " + ".join(["a"] * 100) + "\nend\n"
    used += "macro mid(a):\n  return " + " + ".join(["inner(a)"] * 10) + "\nend\n"
    text = f"aux {'n' * 10_000} = 1\n" + used
    text += "".join(f"aux y{i} = mid({'n' * 10_000})\n" for i in range(6)) + "@sim stop=1\n"
    error = _measured(text, 5, 40)
    assert isinstance(error, mn.ModelError) and "characters" in str(error)
    one = _measured(used + "aux y = mid(1)\n@sim stop=1\n", 5, 40)
    assert one.run()["y"].iloc[-1] == 1000


@pytest.mark.spec("SEM-MACRO-3")
def test_a_number_in_a_copied_equation_of_a_macro_counts_with_its_digits():
    """The characters that the calls of macros copy are those of names and of numbers. A
    whole number has up to 4300 digits, in an equation of a macro and as an argument,
    which stands wherever the macro writes its parameter, as a name does."""
    digits = "9" * 4000
    own = f"macro inner(a):\n  aux t = a + {digits}\n  return t\nend\n"
    error = _measured(_nested_macros(own, 20), 5, 40)  # 100 copies of the number a call
    assert isinstance(error, mn.ModelError) and "characters" in str(error)
    assert "5000000" in str(error) and "'y12'" in str(error)
    assert len(_measured(_nested_macros(own, 12), 30, 200).elements) == 12
    used = "macro inner(a):\n  return " + " + ".join(["a"] * 100) + "\nend\n"
    used += "macro mid(a):\n  return " + " + ".join(["inner(a)"] * 10) + "\nend\n"
    for argument in (digits, "-" + digits):  # 1000 places a call
        calls = "".join(f"aux y{i} = mid({argument})\n" for i in range(3))
        error = _measured(used + calls + "@sim stop=1\n", 5, 40)
        assert isinstance(error, mn.ModelError) and "characters" in str(error)
        assert "'y1'" in str(error)
    one = _measured(used + "aux y = mid(-7)\n@sim stop=1\n", 5, 40)
    assert one.run()["y"].iloc[-1] == -7000


def test_a_copy_of_an_element_keeps_the_tree_that_its_text_reads_as():
    """A copy of a module gives the checked tree of an equation other names and writes
    its text, and the compiler takes the tree. The text reads as that tree, for every
    element of the library under a module and in copies of copies, so nothing is compiled
    that the whitelist would not read from the text."""
    from moniac import library
    from moniac.core.expr import element_ir, parse_ir

    models = []
    for name in library.names():
        m = mn.Model("host")
        m.module("part", name)
        models.append(m)
        models.append(
            mn.parse(
                f'module a from "{name}"\nmodule b from "a"\nmodule c:\n  module d from "b"\nend\n'
            )
        )
    seen = 0
    for m in models:
        for e in m.elements.values():
            texts = [t for t in (e.equation, e.net, *(e.cases or {}).values()) if t]
            for text in texts:
                known = e.__dict__.get("_trees", {})
                if text in known:
                    assert known[text] == parse_ir(text, e.name)
                    seen += 1
                assert element_ir(e, text) == parse_ir(text, e.name)
        assert m.to_ir() == mn.from_ir(m.to_ir()).to_ir()
    assert seen > 400
    # an equation that a program changes is read anew
    m = mn.parse('module a:\n  aux x = 1\n  aux y = x + 1\nend\nmodule b from "a"\n@sim stop=1')
    assert m.run()["b.y"].iloc[-1] == 2
    m.elements["b.y"].equation = "b.x + 10"
    m.invalidate()
    assert m.run()["b.y"].iloc[-1] == 11
    m.elements["b.y"].equation = "b.x.__class__"
    m.invalidate()
    with pytest.raises(mn.EquationError):
        m.run()
    copy = m.copy()
    copy.elements["b.y"].equation = "b.x + 1"
    assert copy.run()["b.y"].iloc[-1] == 2


# --------------------------------------------------------------------------
# the hidden elements of stateful functions
# --------------------------------------------------------------------------


def _hidden(m: mn.Model) -> int:
    """The hidden stocks and auxiliaries in the expanded IR of ``m``."""
    expanded = m.explain(stage="expanded").ir
    return sum(e.name.startswith("__") and e.kind in ("stock", "aux") for e in expanded.elements)


@pytest.mark.spec("FN-STATE-2")
@pytest.mark.parametrize("function", ["SMOOTHN", "DELAYN"])
def test_the_order_of_a_smooth_or_a_delay_stops_at_a_limit(function):
    """The order had no upper limit, and every stage is a hidden stock: a document of 53
    bytes with an order of 40,000 took 2.8 s and 75 MB to compile, and with ten million
    it would take about 12 minutes and 19 GB. An order of infinity raised Python's
    ``OverflowError``."""
    base = "aux x = 1\nconst n = 10000000\nconst big = 1e999\n"
    for order in ("10000000", "1e15", "1" + "0" * 300, "n"):
        error = _measured(f"{base}aux y = {function}(x, 3, 0, {order})\n", 5, 5)
        assert isinstance(error, mn.ModelError)
        assert "'y'" in str(error) and function in str(error) and "100000" in str(error)
        assert len(str(error)) < 400
    for order in ("1e999", "big"):
        error = _measured(f"{base}aux y = {function}(x, 3, 0, {order})\n", 5, 5)
        assert isinstance(error, mn.EquationError)
    m = mn.Model("python")
    x = m.aux("x", 1)
    m.aux("y", (mn.smooth if function == "SMOOTHN" else mn.delay)(x, 3, order=10**7))
    with pytest.raises(mn.ModelError, match="100000"):
        m.compiled  # noqa: B018
    # an order that a model may have reads and runs as before
    df = mn.parse(f"aux x = 1\naux y = {function}(x, 3, 1, 200)\n@sim stop=2").run()
    assert df["y"].tolist() == [1, 1, 1]


#: Documents with what their stateful functions add by FN-STATE-2, and the hidden
#: elements that their macro calls copy besides. A SMOOTHN of order n adds n, a DELAYN
#: 2n, and an argument that is no name and no number one more.
_STATEFUL = {
    "plain": (
        "aux x = 1\n"
        "aux y = SMOOTHN(x, 3, 0, 5) + DELAYN(x + 1, 3, 0, 4) + DELAY3(x, 3)\n"
        "aux z = SMOOTH(x * 2, 4) + TREND(x, 3, 0) + DELAY_FIXED(x, 2, 0)\n",
        5 + (8 + 1) + 6 + (1 + 1) + 2 + 1,
        0,
    ),
    "nested": ("aux x = 1\naux y = SMOOTHN(DELAYN(x, 3, 0, 3), 2, 0, 4)\n", 6 + 4, 0),
    "macro": (
        "macro M(a):\n  aux d = DELAYN(a, 3, 0, 4)\n  return d\nend\n"
        "aux x = 1\naux y = M(x) + M(x) + M(x)\n",
        3 * 8,
        3,
    ),
    "module": (
        "module a:\n  aux x = 1\n  aux y = SMOOTHN(x, 3, 0, 6)\nend\n"
        'module b from "a"\nmodule c from "a"\n',
        3 * 6,
        0,
    ),
    "dimension": (
        "dim region: north, south, east\n"
        "aux x[region] = 1\n"
        "aux y[region] = DELAYN(x[region], 3, 0, 5)\n"
        "aux z[region] = SMOOTHN(x, 3, 0, 2)\n",
        (10 + 1) + 2,
        0,
    ),
    "others": (
        "aux x = 1\n"
        "aux y = FORECAST(x, 3, 2) + INITIAL(x + 1) + NPV(x, 0.1, 0, 1) + PINK_NOISE(0, 1, 2)\n"
        "aux z = SAMPLE_IF_TRUE(x > 0, x, 0) + DELAY_CONVEYOR(x, 2, 0) + QUEUE_FIFO(x, 1)\n"
        "aux w = ACTIVE_INITIAL(x, 1) + DELAY1I(x, 2, 3) + SMOOTH3I(x * 2, 2, x + 1)\n",
        2 + (1 + 1) + 2 + 2 + (1 + 1) + 1 + 1 + 1 + 2 + (3 + 2),
        0,
    ),
}


@pytest.mark.spec("FN-STATE-2")
@pytest.mark.parametrize("name", sorted(_STATEFUL))
def test_the_hidden_elements_of_stateful_functions_are_counted_over_the_model(name, monkeypatch):
    """The limit is of the model, not of a call: it counts what every call adds, in a
    macro, in the copy of a module and inside another call as well. With the limit at
    what the rule counts the document reads, and with one less it is an error."""
    from moniac.core import stateful

    text, counted, copied = _STATEFUL[name]
    assert _hidden(mn.parse(text)) == counted + copied
    monkeypatch.setattr(stateful, "MAX_HIDDEN", counted)
    mn.parse(text).compiled  # noqa: B018
    monkeypatch.setattr(stateful, "MAX_HIDDEN", counted - 1)
    with pytest.raises(mn.ModelError) as caught:
        mn.parse(text).compiled  # noqa: B018
    assert f"at most {counted - 1} " in str(caught.value)


@pytest.mark.spec("FN-STATE-2")
def test_a_model_at_the_limit_of_hidden_elements_compiles_in_seconds():
    """What the limit accepts costs seconds: 100,000 hidden stocks take about 2.5 s and
    115 MB to compile on a laptop under tracing. One more call is an error that names
    its variable."""
    at = "aux x = 1\n" + "".join(f"aux y{i} = SMOOTHN(x, 3, 0, 20000)\n" for i in range(5))
    m = _measured(at, 60, 600)
    assert isinstance(m, mn.Model) and _hidden(m) == 100_000
    error = _measured(at + "aux z = SMOOTH(x, 3)\n", 60, 600)
    assert isinstance(error, mn.ModelError) and "'z'" in str(error)
    # many variables with a delay of a high order each: the sixth passes the limit
    many = "aux x = 1\n" + "".join(f"aux y{i} = DELAYN(x, 3, 0, 10000)\n" for i in range(40))
    error = _measured(many, 60, 600)
    assert isinstance(error, mn.ModelError) and "'y5'" in str(error)
