"""Safety and release checks: where files go, what error messages show, the error
classes, the public names and the version number in every place that carries it."""

import importlib.util
import json
import re
import time
import unicodedata
import urllib.error
import warnings
from dataclasses import replace
from pathlib import Path
from xml.sax.saxutils import escape, quoteattr

import numpy as np
import pandas as pd
import pytest
import yaml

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
VENSIM_END = (
    "INITIAL TIME = 0 ~~|\nFINAL TIME = 2 ~~|\nTIME STEP = 1 ~~|\nSAVEPER = TIME STEP ~~|\n"
)
XMILE_DIMS = (
    '<xmile version="1.0" xmlns="http://docs.oasis-open.org/xmile/ns/XMILE/v1.0">'
    "<sim_specs><start>0</start><stop>2</stop><dt>1</dt></sim_specs>"
    "<dimensions>%s</dimensions><model><variables>"
    '<aux name="x"><dimensions><dim name="region"/></dimensions><eqn>1</eqn></aux>'
    "</variables></model></xmile>"
)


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


@pytest.mark.spec("LANG-DIM-1", "IR-DIM-1")
@pytest.mark.parametrize("label", NOT_ELEMENTS, ids=[ascii(x) for x in NOT_ELEMENTS])
def test_a_file_cannot_name_an_element_that_the_language_refuses(label):
    # T10, item 6: a name from a file names an element only if it passes LANG-DIM-1. The
    # readers end in a ParseError that shows the name, never in another name.
    quoted = f'region: zz, "{label}" ~~|\nx[region] = 1 ~~|\n' + VENSIM_END
    with pytest.raises(mn.ParseError, match="line 1") as info:
        mn.read_vensim(quoted)
    assert "\n" not in str(info.value) and "\r" not in str(info.value)
    xmile = (
        XMILE_DIMS % f'<dim name="region"><elem name="zz"/><elem name={quoteattr(label)}/></dim>'
    )
    with pytest.raises(mn.ParseError) as info:
        mn.read_xmile(xmile)
    assert "\n" not in str(info.value) and "\r" not in str(info.value)
    # the same name without quotes is either refused or, where the characters are syntax
    # of Vensim (a comma, nothing at all), read as what Vensim reads: elements that pass
    try:
        m = mn.read_vensim(f"region: zz, {label} ~~|\nx[region] = 1 ~~|\n" + VENSIM_END)
    except mn.ParseError:
        return
    assert label in ("a,b", "", " ", "\t")
    assert m.dims["region"].elements in (("zz", "a", "b"), ("zz",))


@pytest.mark.parametrize("name", ["so\nuth", 'so"uth', "so\\uth", "so[uth", "so]uth"])
def test_an_element_name_from_a_file_with_a_break_a_quote_a_backslash_or_a_bracket(name):
    started = time.perf_counter()
    for text in (
        f'region: north, "{name}" ~~|\nx[region] = 1 ~~|\n' + VENSIM_END,
        f"region: north, {name} ~~|\nx[region] = 1 ~~|\n" + VENSIM_END,
    ):
        with pytest.raises(mn.ParseError):
            mn.read_vensim(text)
    # as a subscript in an equation it is an element that the range lacks, or an
    # equation that cannot be read
    used = f"region: north, south ~~|\nx[region] = 1 ~~|\ny = x[{name}] ~~|\n" + VENSIM_END
    with pytest.raises((mn.ParseError, mn.EquationError)):
        mn.read_vensim(used)
    dims = f'<dim name="region"><elem name="north"/><elem name={quoteattr(name)}/></dim>'
    with pytest.raises(mn.ParseError, match="cannot name an element"):
        mn.read_xmile(XMILE_DIMS % dims)
    part = f"<element subscript={quoteattr(name)}><eqn>1</eqn></element>"
    with pytest.raises(mn.ParseError):
        mn.read_xmile(
            (XMILE_DIMS % '<dim name="region"><elem name="north"/></dim>').replace(
                "<eqn>1</eqn>", part
            )
        )
    # in an equation of XMILE a subscript that is no name leaves the variable out, with
    # an entry of the report, or is an equation that cannot be read
    used = (XMILE_DIMS % '<dim name="region"><elem name="north"/></dim>').replace(
        "</variables>", f'<aux name="y"><eqn>{escape("x[" + name + "]")}</eqn></aux></variables>'
    )
    try:
        m = mn.read_xmile(used)
    except mn.ParseError:
        pass
    else:
        assert "y" not in m.elements
        assert [e["action"] for e in m.meta["import"]["entries"]] == ["skipped"]
    assert time.perf_counter() - started < 1


def test_a_file_cannot_ask_for_more_elements_than_the_readers_build():
    from moniac.io.arrays import MAX_CELLS, MAX_ELEMENTS, MAX_PARTS

    big = 10**9
    files = [
        f"region: (a1-a{big}) ~~|\nx[region] = 1 ~~|\n",
        f"region: north, (a1-a{big}), (b1-b{big}) ~~|\nx[region] = 1 ~~|\n",
        f"region: (a1-a{10**30}) ~~|\nx[region] = 1 ~~|\n",
        f"inner: (a1-a{MAX_ELEMENTS}) ~~|\nouter: inner, b ~~|\nx[outer] = 1 ~~|\n",
        # no dimension is too large, the variable is
        "a: (a1-a2000) ~~|\nb: (b1-b2000) ~~|\nx[a, b] = 1 ~~|\n",
    ]
    for text in files:
        started = time.perf_counter()
        with pytest.raises(mn.ParseError, match=r"line \d+.*at most"):
            mn.read_vensim(text + VENSIM_END)
        assert time.perf_counter() - started < 1, text[:40]
    documents = [
        XMILE_DIMS % f'<dim name="region" size="{big}"/>',
        XMILE_DIMS % f'<dim name="region" size="{MAX_ELEMENTS + 1}"/>',
        (XMILE_DIMS % '<dim name="region" size="2000"/><dim name="b" size="2000"/>').replace(
            '<dim name="region"/>', '<dim name="region"/><dim name="b"/>'
        ),
    ]
    for text in documents:
        started = time.perf_counter()
        with pytest.raises(mn.ParseError, match="at most"):
            mn.read_xmile(text)
        assert time.perf_counter() - started < 1, text[-200:]
    # a size that is no whole number of ASCII digits is no size
    for size in ("1e9", "-1", "0", "\uff13", "9" * 40, ""):
        with pytest.raises(mn.ParseError, match="dimension"):
            mn.read_xmile(XMILE_DIMS % f'<dim name="region" size="{size}"/>')
    assert MAX_ELEMENTS == MAX_PARTS == 100_000 and MAX_CELLS == 1_000_000
    mn.set_lang("ko")
    with pytest.raises(mn.ParseError, match=f"원소가 {big}개인 차원.*{MAX_ELEMENTS}개까지"):
        mn.read_xmile(documents[0])


def test_a_dimension_at_the_limit_is_read_in_time():
    from moniac.io.arrays import MAX_ELEMENTS

    n = MAX_ELEMENTS
    started = time.perf_counter()
    m = mn.read_vensim(
        f"region: (r1-r{n}) ~~|\nsub: (r1-r{n - 1}) ~~|\nx[region] = 1 ~~|\n"
        f"y[sub] = x[sub] + region ~~|\ny[r{n}] = 3 ~~|\n" + VENSIM_END
    )
    assert len(m.dims["region"].elements) == n
    back = mn.read_xmile(XMILE_DIMS % f'<dim name="region" size="{n}"/>')
    assert back.dims["region"].elements[-1] == str(n)
    assert time.perf_counter() - started < 20  # seconds, where a quadratic pass takes minutes


def test_pysd_gets_no_name_of_a_dimension_or_an_element_that_it_would_not_escape():
    # PySD 3.15 writes the name of a dimension between two quotes of generated Python
    # code as it is; see moniac.io.pysd
    from moniac.io.pysd import xmile_for_pysd

    for label in ("a'b", "a b", "0-14", "a.b", "é", "1"):
        m = mn.Model("t", stop=1)
        try:
            m.dim("region", ["zz", label])
        except mn.DimensionError:
            continue  # no element of any model
        m.const("x", 1, dims="region")
        with pytest.raises(mn.ModelError, match="PySD"):
            xmile_for_pysd(m)
    m = mn.Model("t", stop=1)
    m.dim("지역", ["a", "b"])
    m.const("x", 1, dims="지역")
    with pytest.raises(mn.ModelError, match="지역"):
        xmile_for_pysd(m)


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


# Since T11 a dot in a name is the path of a member of a module (retailer.orders). A file
# of another tool has no modules of moniac, so no name of a file is such a path.
FULL_STOPS = [c for c in map(chr, range(0x110000)) if "." in unicodedata.normalize("NFKC", c)]


def _paths(model: mn.Model) -> list[str]:
    """Every name with a dot that the model holds: variables, dimensions, references."""
    tree = model.to_ir()
    names = [e.name for e in tree.elements] + [d.name for d in tree.dims]
    for e in tree.elements:
        for expr in (e.equation, e.rate, *(c.equation for c in e.cases)):
            for node in mn.ir.walk(expr) if expr is not None else ():
                if isinstance(node, mn.ir.Name):
                    names.append(node.id)
                elif isinstance(node, mn.ir.Call):
                    names.append(node.func)
    return [n for n in names if "." in unicodedata.normalize("NFKC", n)]


def _read_or_refuse(reader, text: str) -> mn.Model | None:
    try:
        model = reader(text)
    except (mn.ParseError, mn.EquationError):
        return None
    assert _paths(model) == [], ascii(text)
    assert not model.modules and not model.to_ir().modules
    return model


def test_the_characters_that_become_a_full_stop_are_known():
    assert {".", "\uff0e", "\u2024", "\ufe52"} <= set(FULL_STOPS) and len(FULL_STOPS) == 32


@pytest.mark.parametrize("dot", FULL_STOPS, ids=[f"U+{ord(c):04X}" for c in FULL_STOPS])
def test_a_name_from_a_vensim_file_is_never_the_path_of_a_module(dot):
    end = "\n" + VENSIM_END
    # a variable, with and without quotes: an identifier, and the report says so
    for name in (f"a{dot}b", f'"a{dot}b"'):
        m = _read_or_refuse(mn.read_vensim, f"{name} = 1 ~~|\ny = {name} * 2 ~~|{end}")
        if m is not None:
            assert list(m.elements) == ["y"] or "y" in m.elements
            assert all("." not in n for n in m.elements)
            assert m.run()["y"].iloc[-1] == 2
    # a name that the file does not define, and a function: the variable is left out
    for equation in (f"x + retailer{dot}orders", f"retailer{dot}orders(x)", f"x{dot}real"):
        m = _read_or_refuse(mn.read_vensim, f"x = 1 ~~|\ny = {equation} ~~|{end}")
        if m is not None:
            assert "y" not in m.elements
            entry = m.meta["import"]["entries"][-1]
            assert (entry["action"], entry["what"]) == ("skipped", "dotted_name")
            assert "'y'" in entry["message"]["en"] and "'y'" in entry["message"]["ko"]
    # a dimension and an element
    m = _read_or_refuse(
        mn.read_vensim,
        f"re{dot}gion: n, s ~~|\nx[re{dot}gion] = 1 ~~|\ny = SUM(x[re{dot}gion!]) ~~|{end}",
    )
    if m is not None:
        assert all("." not in d for d in m.dims) and m.run()["y"].iloc[-1] == 2
    for label in (f"n{dot}e", f'"n{dot}e"'):
        text = f"region: {label}, s ~~|\nx[region] = 1, 2 ~~|\ny = x[{label}] ~~|{end}"
        m = _read_or_refuse(mn.read_vensim, text)
        if m is not None:  # an element is a label, never a name: it stays text in brackets
            back = mn.parse(m.to_markdown())
            assert not back.modules and back.to_ir().elements == m.to_ir().elements
            assert m.run()["y"].iloc[-1] == 1


@pytest.mark.parametrize("dot", FULL_STOPS, ids=[f"U+{ord(c):04X}" for c in FULL_STOPS])
def test_a_name_from_an_xmile_file_is_never_the_path_of_a_module(dot):
    def document(dims: str, variables: str) -> str:
        return XMILE_DIMS.replace("%s", dims).replace(
            '<aux name="x"><dimensions><dim name="region"/></dimensions><eqn>1</eqn></aux>',
            variables,
        )

    for use in (f'"a{dot}b" * 2', f"a{dot}b * 2", f"retailer{dot}orders + 1", f"f{dot}g(1)"):
        variables = f'<aux name="a{dot}b"><eqn>1</eqn></aux><aux name="y"><eqn>{use}</eqn></aux>'
        m = _read_or_refuse(mn.read_xmile, document("", variables))
        if m is not None:
            assert all("." not in n for n in m.elements)
            if "y" not in m.elements:
                assert [e["action"] for e in m.meta["import"]["entries"]][-1] == "skipped"
    dims = f'<dim name="re{dot}gion"><elem name="n{dot}e"/><elem name="s"/></dim>'
    variables = (
        f'<aux name="x"><dimensions><dim name="re{dot}gion"/></dimensions><eqn>1</eqn></aux>'
        f'<aux name="y"><eqn>SUM(x[*]) + x["n{dot}e"]</eqn></aux>'
    )
    m = _read_or_refuse(mn.read_xmile, document(dims, variables))
    if m is not None:
        assert all("." not in d for d in m.dims)
        back = mn.read_xmile(m.to_xmile())
        assert not back.modules and _paths(back) == []


def test_xmile_and_pysd_get_no_model_with_modules_with_or_without_dimensions():
    from moniac.io.pysd import xmile_for_pysd

    plain = mn.load("solow_population")
    arrayed = mn.parse(
        "dim region: north, south\n"
        "const growth = 0.1\n"
        "module one:\n  input rate = growth\n  stock level[region] = 1\n"
        "  flow change[region]: -> level = level * rate\n  output level\nend\n"
        "aux total = SUM(one.level[region!])\n"
    )
    assert arrayed.dims and arrayed.modules and arrayed.run()["total"].iloc[-1] > 2
    with_pysd = importlib.util.find_spec("pysd") is not None  # an optional package
    for m in (plain, arrayed):
        writers = [m.to_xmile, lambda m=m: xmile_for_pysd(m), *([m.to_pysd] if with_pysd else [])]
        for write in writers:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")  # of PySD's own imports
                with pytest.raises(mn.ModelError, match="modules and macros to XMILE yet"):
                    write()


# --------------------------------------------------------------------------
# modules and macros: what a small file may ask for, and what an IR document may hold
# --------------------------------------------------------------------------


def _refused(text: str, seconds: float, error=mn.MoniacError) -> str:
    """The message of the error that reading and compiling ``text`` raises, in time."""
    import time

    began = time.perf_counter()
    with pytest.raises(error) as caught:
        mn.parse(text).compiled  # noqa: B018
    assert time.perf_counter() - began < seconds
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


# ---- a saved Markdown model reads back as the model that was saved (LANG-DOC-2) ---------
# The front matter holds text that a file gave: titles, descriptions, labels, the report of
# an import. No such text may end the front matter early, or write a line that the rest of
# the document reads as its own.

_NB = "\u00a0"
_INJECT = (
    "A" * 81
    + " ---"
    + _NB * 80
    + " ```sd"
    + _NB * 80
    + " const injected = 42"
    + _NB * 80
    + " @sim stop=3 dt=0.25"
    + _NB * 80
    + " ```"
    + _NB * 80
    + " end"
)
FRONT_MATTER_TEXTS = [
    "A" * 81 + " ---",  # PyYAML folded a long value, and " ---" stood on a line of its own
    "A" * 81 + " ...",
    "a" * 80 + " ---",
    _INJECT,
    "---",
    "...",
    " ---",
    "x\n---\ny",
    "x\r---\ry",
    "x\r\n---\r\ny",
    "x\x85---\x85y",
    "x\u2028---\u2028y",
    "x\u2029---\u2029y",
    "x\x0b---\x0cy",
    "x\x1c---\x1d---\x1ey",
    "a\n\n\n---\n\nb",
    "'\n---\n'",
    '"\n---\n"',
    "key: 'v\n---\nid: other",
    "x: |\n  ---\n",
    "```sd\nconst injected = 42\n```",
    "~~~sd\nconst injected = 42\n~~~",
    "    ```sd\n    const injected = 42\n    ```",
    "@sim stop=3 dt=0.25",
    "a: b",
    "- a",
    "# x",
    "'q'",
    '"q"',
    "a\\nb",
    "{a: 1}",
    "[1]",
    "*a",
    "&a",
    "!!python/object/apply:os.system ['true']",
    "|",
    ">",
    "%TAG ! tag:x,2000:",
    "\ufeffx",
    "a\tb",
    "null",
    "~",
    "1e3",
    "yes",
    " lead",
    "trail ",
    "한글 --- 제목",
    _NB * 200,
]
_IDS = [f"text{i}" for i in range(len(FRONT_MATTER_TEXTS))]
_SPECS = "<start>0</start><stop>7</stop><dt>0.5</dt>"
_VENSIM_7 = (
    "INITIAL TIME = 0 ~~|\nFINAL TIME = 7 ~~|\nTIME STEP = 0.5 ~~|\nSAVEPER = TIME STEP ~~|\n"
)


def _as_markdown_holds(e):
    """An element as SD-Markdown holds it: a unit and a description are one line each, a
    unit has no bracket and no ``#``, and the display label is not saved."""

    def one(text, drop=""):
        if not isinstance(text, str):
            return text
        return " ".join(re.sub(drop, " ", text).split() if drop else text.split()) or None

    return replace(e, label=None, unit=one(e.unit, r"[\[\]#]"), doc=one(e.doc))


def assert_saved_model_is_the_model(m: mn.Model, tmp_path: Path) -> mn.Model:
    path = tmp_path / "saved.md"
    m.save(path)
    back = mn.load(path)
    ours, theirs = m.to_ir(), back.to_ir()
    assert [e.name for e in theirs.elements] == [e.name for e in ours.elements]
    assert tuple(map(_as_markdown_holds, theirs.elements)) == tuple(
        map(_as_markdown_holds, ours.elements)
    )
    assert theirs.settings == ours.settings
    assert (back.start, back.stop, back.dt) == (m.start, m.stop, m.dt)
    assert back.title == m.title and back.description == m.description
    assert back.meta.get("labels") == m.meta.get("labels")
    assert back.meta.get("import") == m.meta.get("import")
    assert "injected" not in back.elements
    return back


def _xmile_with(title="t", unit='"u"', name='"v"', doc="d", units="u") -> str:
    return (
        f'<xmile version="1.0" xmlns="http://docs.oasis-open.org/xmile/ns/XMILE/v1.0">'
        f"<header><name>{title}</name></header><sim_specs time_units={unit}>{_SPECS}</sim_specs>"
        f"<model><variables><aux name={name}><eqn>5</eqn><doc>{doc}</doc><units>{units}</units>"
        f'</aux><stock name="savings"><eqn>100</eqn><outflow>spend</outflow></stock>'
        f'<flow name="spend"><eqn>savings*0.1</eqn></flow></variables></model></xmile>'
    )


@pytest.mark.parametrize("text", FRONT_MATTER_TEXTS, ids=_IDS)
def test_lang_doc_2_a_model_from_xmile_saved_as_markdown_reads_back_the_same(text, tmp_path):
    documents = [
        _xmile_with(title=escape(text)),
        _xmile_with(unit=quoteattr(text)),
        _xmile_with(name=quoteattr(text)),
        _xmile_with(doc=escape(text)),
        _xmile_with(units=escape(text)),
    ]
    for i, document in enumerate(documents):
        try:
            m = mn.read_xmile(text=document)
        except mn.MoniacError:
            continue  # refused when it is read: nothing is saved
        (tmp_path / str(i)).mkdir()
        assert_saved_model_is_the_model(m, tmp_path / str(i))


@pytest.mark.parametrize("text", FRONT_MATTER_TEXTS, ids=_IDS)
def test_lang_doc_2_a_model_from_vensim_saved_as_markdown_reads_back_the_same(text, tmp_path):
    quoted = '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'
    documents = [
        f"{quoted} = 5 ~ u ~ d |\ny = 1 ~~|\n",
        f"x = 5 ~ {text} ~ d |\ny = 1 ~~|\n",
        f"x = 5 ~ u ~ {text} |\ny = 1 ~~|\n",
        f"x = 5 ~ u ~ d ~ {text} |\ny = 1 ~~|\n",
    ]
    for i, document in enumerate(documents):
        try:
            m = mn.read_vensim(text=document + _VENSIM_7)
        except mn.MoniacError:
            continue
        (tmp_path / str(i)).mkdir()
        assert_saved_model_is_the_model(m, tmp_path / str(i))


@pytest.mark.parametrize("text", FRONT_MATTER_TEXTS, ids=_IDS)
def test_lang_doc_2_a_model_from_python_saved_as_markdown_reads_back_the_same(text, tmp_path):
    for i, where in enumerate(("title", "description", "unit", "doc", "label", "labels", "key")):
        model = {"title": "t", "description": "d"}
        element = {"unit": "u", "doc": "d", "label": "l"}
        if where in model:
            model[where] = text
        elif where in element:
            element[where] = text
        try:
            m = mn.Model("m", start=0, stop=7, dt=0.5, **model)
            m.const("v", 5, **element)
        except mn.MoniacError:
            continue
        if where == "labels":
            m.meta["labels"] = {"v": {"en": text, "ko": text}}
        if where == "key":
            m.meta["note"] = {text: [text, {"deep": text}]}
        (tmp_path / str(i)).mkdir()
        back = assert_saved_model_is_the_model(m, tmp_path / str(i))
        assert back.meta.get("note") == m.meta.get("note")


def test_lang_doc_2_the_six_files_of_the_review_read_back_as_they_were_saved(tmp_path):
    stock = (
        '<stock name="savings"><eqn>100</eqn><outflow>spend</outflow></stock>'
        '<flow name="spend"><eqn>savings*0.1</eqn></flow>'
    )

    def xmile(title="", variables=stock):
        header = f"<header><name>{title}</name></header>" if title else ""
        return mn.read_xmile(
            text='<xmile version="1.0" xmlns="http://docs.oasis-open.org/xmile/ns/XMILE/v1.0">'
            f"{header}<sim_specs>{_SPECS}</sim_specs><model><variables>{variables}</variables>"
            "</model></xmile>"
        )

    long_name = "a" * 80 + " ---"
    models = [
        xmile("A" * 81 + " ---"),  # 2a: stop and dt fell back to 100 and 1
        xmile(_INJECT),  # 2b: a constant and other settings were added
        xmile("A&#10;---&#10;B"),  # 2c: an error of YAML
        mn.read_vensim(text=f'"{long_name}" = 5 ~~|\ny = 1 ~~|\n' + _VENSIM_7),  # 2d
        mn.read_vensim(text="x = 5 ~ u ~ doc ~ :SUPPLEMENTARY\n---\nmore |\n" + _VENSIM_7),  # 2e
        xmile(variables=f'<aux name="{long_name}"><eqn>5</eqn></aux>'),  # 2f
    ]
    for i, m in enumerate(models):
        (tmp_path / str(i)).mkdir()
        back = assert_saved_model_is_the_model(m, tmp_path / str(i))
        assert (back.start, back.stop, back.dt) == (0, 7, 0.5)


def test_lang_doc_2_every_value_of_the_front_matter_stays_on_the_line_of_its_key():
    from moniac.dsl.writer import front_matter

    for text in FRONT_MATTER_TEXTS:
        written = front_matter({"title": text, "labels": {"v": {"en": text}}, "list": [text]})
        lines = written.split("\n")
        assert len(lines) == 6 and len(written.splitlines()) == 6, ascii(text)
        assert not any(line.rstrip(" \t") in ("---", "...") for line in lines)
        assert yaml.safe_load(written)["title"] == text


def test_lang_doc_2_the_front_matter_ends_at_a_mark_with_nothing_before_it():
    # an indented --- continues a value, as it does in YAML: files that older versions
    # wrote with folded values read as they always did
    old = "---\nid: m\ntitle: AAAA\n  ---\ntime:\n  stop: 7\n  dt: 0.5\n---\nconst x = 1\n"
    m = mn.parse(old)
    assert (m.title, m.stop, m.dt, list(m.elements)) == ("AAAA ---", 7, 0.5, ["x"])
    folded = "---\nid: m\ntitle: 'A\n\n  ---\n\n  B'\ntime: {stop: 7}\n---   \t\nconst x = 1\n"
    m = mn.parse(folded)
    assert (m.title, m.stop, list(m.elements)) == ("A\n---\nB", 7, ["x"])
    assert mn.parse("---\nid: m\ntime: {stop: 7}\n...\nconst x = 1\n").stop == 7
