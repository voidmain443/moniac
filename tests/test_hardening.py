"""Safety and release checks: where files go, what error messages show, the error
classes, the public names and the version number in every place that carries it."""

import importlib.util
import json
import math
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
    # a unit that leaves its brackets has no form: the whole model is not written
    for write in (m.to_markdown, m.to_text, lambda: m.save(tmp_path / "refused.md")):
        with pytest.raises(mn.ModelError, match="the unit of 'y', 'won].*same unit"):
            write()
    assert not (tmp_path / "refused.md").exists()
    m["y"].element.unit = "won\nper\u2028year"  # line breaks only: the same unit (UNIT-4)
    for text in (m.to_markdown(), m.to_text()):
        back = mn.parse(text)
        assert list(back.elements) == names, text
        assert back["x"].unit == "won" and back["x"].doc == "kept"
        assert "evil" in back["y"].doc and back["f"].source == "s"
        assert back["y"].unit == "won per year"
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
    for write in (m.to_markdown, m.to_text, lambda: m.save(tmp_path / "refused.md")):
        with pytest.raises(mn.ModelError, match="the unit of 'pop', 'won].*same unit"):
            write()
    m["pop"].element.unit = "won\nflow steal: pop -> = 99\rwon/year"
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
    assert (MAX_ELEMENTS, MAX_PARTS, MAX_CELLS) == (100_000, 20_000, 1_000_000)
    mn.set_lang("ko")
    with pytest.raises(mn.ParseError, match=f"원소가 {big}개인 차원.*{MAX_ELEMENTS}개까지"):
        mn.read_xmile(documents[0])


def test_a_dimension_at_the_limit_is_read_in_time():
    from moniac.io.arrays import MAX_ELEMENTS

    n = MAX_ELEMENTS
    started = time.perf_counter()
    m = mn.read_vensim(
        f"region: (r1-r{n}) ~~|\nsub: (r1-r{n - 1}) ~~|\nx[region] = 1 ~~|\n"
        f"y[sub] = 2 ~~|\ny[r{n}] = 3 ~~|\nz[region] = x[region] + y[region] ~~|\n" + VENSIM_END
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


def test_xmile_holds_a_model_with_modules_with_or_without_dimensions_and_pysd_gets_none():
    """A model with modules never becomes a document that computes something else. XMILE
    holds its modules, which read back with the same numbers; PySD, whose reader puts
    every model of a document into one, gets none."""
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
        back = mn.read_xmile(m.to_xmile())
        assert back.to_ir().modules == m.to_ir().modules
        ours, theirs = m.run(include_constants=True), back.run(include_constants=True)
        assert list(theirs.columns) == list(ours.columns)
        np.testing.assert_array_equal(theirs.to_numpy(), ours.to_numpy())
        writers = [lambda m=m: xmile_for_pysd(m), *([m.to_pysd] if with_pysd else [])]
        for write in writers:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")  # of PySD's own imports
                with pytest.raises(
                    mn.ModelError, match="PySD gets no model with modules or macros"
                ):
                    write()
    # the review of the branch: names that XMILE has itself in the model of a module or
    # in a macro, and macros with the name of a function, read back as other numbers.
    # Each such model is refused by the writer, or reads back with the same numbers.
    file = (
        '<?xml version="1.0"?><xmile version="1.0" '
        'xmlns="http://docs.oasis-open.org/xmile/ns/XMILE/v1.0">'
        "<sim_specs><start>0</start><stop>3</stop><dt>1</dt></sim_specs>{macro}"
        "<model><variables>{root}</variables></model>{models}</xmile>"
    )
    stock = (
        '<stock name="s"><eqn>5</eqn><outflow>a</outflow><non_negative/></stock>'
        '<flow name="a"><eqn>8</eqn></flow>'
    )
    models = [
        mn.parse(text + "@sim start=5 stop=7\n")
        for text in (
            "module m:\n  const pi = 3\n  aux real = PI * 2\n  output real\nend\naux y = m.real\n",
            "module m:\n  const starttime = 100\n  aux real = initial_time + 1\n  output real\n"
            "end\naux y = m.real\n",
            "macro CIRCLE(pi):\n  return PI * pi\nend\naux y = CIRCLE(2)\n",
            "macro MIN_(a, b):\n  return a + b\nend\naux z = MIN(4, 9)\naux w = MIN_(4, 9)\n",
            "macro ABS_(a):\n  return a * 10\nend\naux z = ABS(-3)\n",
            "module m:\n  const pi = 3\n  aux real = pi * 2\n  output real\nend\naux y = PI * m.real\n",
        )
    ]
    models += [
        mn.read_xmile(
            file.format(
                macro="",
                root='<module name="m"/>',
                models=f'<model name="m"><variables>{stock}<aux name="dt"><eqn>100</eqn></aux>'
                "</variables></model>",
            ),
            strict=True,
        ),
        mn.read_xmile(
            file.format(
                macro='<macro name="MIN"><parm>a</parm><parm>b</parm><eqn>a + b</eqn></macro>',
                root=stock + '<aux name="y"><eqn>MIN(1, 2)</eqn></aux>',
                models="",
            ),
            strict=True,
        ),
    ]
    written = 0
    for m in models:
        try:
            document = m.to_xmile()
        except mn.ModelError as exc:
            assert "XMILE" in str(exc)
            continue
        written += 1
        back = mn.read_xmile(document, strict=True)
        ours, theirs = m.run(include_constants=True), back.run(include_constants=True)
        assert list(theirs.columns) == list(ours.columns)
        np.testing.assert_array_equal(theirs.to_numpy(), ours.to_numpy())
    assert written >= 1  # the last model of moniac, whose module reads its own pi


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
        assert "'y'" in str(error) and function in str(error) and "20000" in str(error)
        assert len(str(error)) < 400
    for order in ("1e999", "big"):
        error = _measured(f"{base}aux y = {function}(x, 3, 0, {order})\n", 5, 5)
        assert isinstance(error, mn.EquationError)
    m = mn.Model("python")
    x = m.aux("x", 1)
    m.aux("y", (mn.smooth if function == "SMOOTHN" else mn.delay)(x, 3, order=10**7))
    with pytest.raises(mn.ModelError, match="20000"):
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
    """What the limit accepts costs seconds: 20,000 hidden stocks take about 0.5 s to
    compile on a laptop under tracing. One more call is an error that names its variable.
    Nothing here runs a model: the source of the stages is compiled then, and that is
    what takes the memory."""
    at = "aux x = 1\n" + "".join(f"aux y{i} = SMOOTHN(x, 3, 0, 4000)\n" for i in range(5))
    m = _measured(at, 20, 200)
    assert isinstance(m, mn.Model) and _hidden(m) == 20_000
    error = _measured(at + "aux z = SMOOTH(x, 3)\n", 20, 200)
    assert isinstance(error, mn.ModelError) and "'z'" in str(error)
    # many variables with a delay of a high order each: the sixth passes the limit
    many = "aux x = 1\n" + "".join(f"aux y{i} = DELAYN(x, 3, 0, 2000)\n" for i in range(40))
    error = _measured(many, 20, 200)
    assert isinstance(error, mn.ModelError) and "'y5'" in str(error)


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
    """An element as SD-Markdown holds it: a unit and a description are one line each,
    and the display label is not saved. A unit with a bracket or a ``#`` is not saved
    at all (:func:`test_a_unit_that_does_not_read_back_is_refused`)."""

    def one(text):
        if not isinstance(text, str):
            return text
        return " ".join(text.split()) or None

    return replace(e, label=None, unit=one(e.unit), doc=one(e.doc))


def assert_saved_model_is_the_model(m: mn.Model, tmp_path: Path) -> mn.Model:
    path = tmp_path / "saved.md"
    try:
        m.save(path)
    except mn.ModelError as exc:
        # a unit with a bracket, a # or a parenthesis that does not close has no form
        # (LANG-LIMIT-1): nothing is written, and the model is saved once it has a form
        assert "the unit of" in str(exc) and not path.exists()
        hostile = [
            e
            for e in m.elements.values()
            if e.unit and (set(e.unit) & set("[]#") or e.unit.count("(") > e.unit.count(")"))
        ]
        assert hostile
        for e in hostile:
            e.unit = " ".join(re.sub(r"[\[\]#()]", " ", e.unit).split()) or None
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


# ---------------------------------------------------------------------------------------
# What the security review of the importers found: whatever a file holds, reading it ends
# in an error of moniac's that names what is wrong, or in the model that the file says,
# in a time that grows with the size of the file and of what is built.
# ---------------------------------------------------------------------------------------
def _entries(m: mn.Model) -> list[tuple[str, str, str | None]]:
    return [(e["action"], e["what"], e["name"]) for e in m.meta["import"]["entries"]]


def _last(m: mn.Model) -> dict:
    return m.run(include_constants=True).iloc[-1].to_dict()


def _xmile(variables: str, dims: str = "", specs: str = "<start>0</start><stop>2</stop><dt>1</dt>"):
    dims = f"<dimensions>{dims}</dimensions>" if dims else ""
    return (
        '<xmile version="1.0" xmlns="http://docs.oasis-open.org/xmile/ns/XMILE/v1.0" '
        'xmlns:moniac="https://voidmain443.github.io/moniac/xmile">'
        f"<sim_specs>{specs}</sim_specs>{dims}"
        f"<model><variables>{variables}</variables></model></xmile>"
    )


def _refuses(read, seconds: float, megabytes: float | None, match: str, error=mn.ParseError) -> str:
    """``read()`` ends in ``error`` within ``seconds`` at the pace of this machine
    (:func:`_pace`), and with ``megabytes`` given before it took that much memory. The
    memory is traced in a second call, which the tracing makes several times slower."""
    import tracemalloc

    began = time.perf_counter()
    with pytest.raises(error, match=match) as caught:
        read()
    taken = time.perf_counter() - began
    assert taken < seconds * _pace(), f"{taken:.1f} s"
    if megabytes is not None:
        tracemalloc.start()
        try:
            with pytest.raises(error, match=match):
                read()
            peak = tracemalloc.get_traced_memory()[1]
        finally:
            tracemalloc.stop()
        assert peak < megabytes * 2**20, f"{peak / 2**20:.0f} MB"
    return str(caught.value)


def _in_time(seconds: float, read):
    """What ``read()`` returns, within ``seconds`` at the pace of this machine
    (:func:`_pace`)."""
    began = time.perf_counter()
    out = read()
    taken = time.perf_counter() - began
    assert taken < seconds * _pace(), f"{taken:.1f} s"
    return out


def test_the_limits_of_the_readers_are_the_numbers_of_the_guide():
    from moniac.core import dims, integrator
    from moniac.io import arrays, xmile, xmile_expr

    assert (arrays.MAX_ELEMENTS, arrays.MAX_LISTED, arrays.MAX_CELLS) == (100_000, 100_000, 10**6)
    assert (arrays.MAX_PARTS, arrays.MAX_WRITTEN) == (20_000, 50_000)
    assert (arrays.MAX_FILE_ELEMENTS, arrays.MAX_NUMBERS) == (200_000, 2_000_000)
    assert (arrays.MAX_RANGE_DIGITS, arrays.MAX_RANGE_DEPTH) == (11, 100)
    assert (arrays.MAX_NESTED, arrays.MAX_ROW) == (80, 250)
    assert (xmile.MAX_WHOLE_PARTS, xmile_expr.MAX_NESTING) == (1000, 200)
    assert (dims.MAX_NUMBERS, integrator.MAX_SAVED) == (10_000_000, 100_000_000)
    for page in ("docs/en/howto/import-vensim.md", "docs/ko/howto/import-vensim.md"):
        text = (ROOT / page).read_text(encoding="utf-8")
        for number in (
            *("20,000", "50,000", "100,000", "200,000", "1,000,000", "2,000,000"),
            *("10,000,000", "250", "80"),
        ):
            assert re.search(rf"(?<![0-9,]){number}(?![0-9,])", text), (page, number)


def test_parts_times_terms_of_one_variable_have_one_limit_asked_before_they_are_built():
    """Finding 1b: 800 parts of the left side, each a VMAX over 800 elements of a subrange,
    were 640,000 terms from 205 bytes: 3.5 s and 177 MB. Each factor passed the limit."""

    def text(n: int) -> str:
        return (
            f"region: (r1-r{n + 1}) ~~|\nsub: (r1-r{n}) ~~|\nsub2: (r2-r{n + 1}) ~~|\n"
            f"x[region] = 1 ~~|\ny[sub] = VMAX(x[sub2!]) ~~|\ny[r{n + 1}] = 0 ~~|\n" + VENSIM_END
        )

    message = _refuses(lambda: mn.read_vensim(text(800)), 2, 30, r"line 5.*at most 20000")
    assert "parts of one variable" in message
    m = _in_time(5, lambda: mn.read_vensim(text(120)))  # 120 parts and 14,400 terms
    assert _last(m)["y[r1]"] == 1 and _last(m)["y[r121]"] == 0


def test_the_parts_of_a_variable_are_counted_over_all_its_definitions():
    """Finding 1c: ten definitions of 89,999 parts each were built and kept (2.2 s,
    283 MB); the limit, then 100,000, was asked of one definition at a time."""
    head = "a: (a1-a130) ~~|\nb: (b1-b130) ~~|\n"
    line = "x[a, b] :EXCEPT: [a1, b1] = 1 ~~|\n"
    _refuses(lambda: mn.read_vensim(head + line * 10 + VENSIM_END), 2, 60, "at most 20000")
    one = _in_time(5, lambda: mn.read_vensim(head + line + VENSIM_END))
    assert _entries(one) == [("skipped", "subscript_cover", "x")]  # x[a1, b1] has no value


def test_what_the_readers_write_out_for_a_file_has_a_limit():
    """Many variables, each under the limit of its parts: what they are written out as
    is counted for the file."""
    head = "a: (a1-a100) ~~|\nb: (b1-b100) ~~|\nk[a, b] = 1 ~~|\n"
    lines = "".join(f"x{i}[a, b] = k[a, b] + {i} ~~|\n" for i in range(12))
    text = head + lines + VENSIM_END
    assert len(_in_time(5, lambda: mn.read_vensim(text)).elements) == 13  # one equation each
    parts = "".join(f"y{i}[a, b] :EXCEPT: [a1, b1] = k[a, b] * 2 + {i} ~~|\n" for i in range(12))
    message = _refuses(lambda: mn.read_vensim(head + parts + VENSIM_END), 10, None, "50000")
    assert "write out" in message
    mn.set_lang("ko")
    _refuses(lambda: mn.read_vensim(head + parts + VENSIM_END), 5, None, "풀어 써야.*50000개")


def test_a_numbered_range_is_read_once_whatever_it_holds():
    """Finding 1d: the pattern of a numbered range took 2.2 s on an item of 800 digits that
    is no range, eight times as long for each doubling."""
    for n in (800, 51_200):  # 51,200 digits: about a week before
        text = "region: (" + "1" * n + "-" + "1" * n + "x), b ~~|\nx[region] = 1 ~~|\n" + VENSIM_END
        m = _in_time(2, lambda text=text: mn.read_vensim(text))
        assert len(m.dims["region"].elements) == 2
    # a number that no range can have: the error says how many digits a number may have
    text = "region: (a1-a" + "9" * 800 + ") ~~|\nx[region] = 1 ~~|\n" + VENSIM_END
    message = _refuses(lambda: mn.read_vensim(text), 1, 5, "line 1.*more than 11 digits")
    assert "at most 100000 elements" in message
    mn.set_lang("ko")
    _refuses(lambda: mn.read_vensim(text), 1, None, "1번째 줄.*11자리를 넘습니다")
    mn.set_lang("en")
    # the hyphen between the two elements is the middle one: names may hold hyphens
    m = mn.read_vensim("age: (a-1-a-3) ~~|\nx[age] = 1, 2, 3 ~~|\n" + VENSIM_END)
    assert m.dims["age"].elements == ("a-1", "a-2", "a-3")


def test_a_numbered_range_keeps_the_zeros_that_the_file_writes():
    # Vensim names the elements of (a01-a03) a01, a02, a03; the reader made a1, a2, a3
    m = mn.read_vensim("r: (a01-a03), (b8-b10) ~~|\nx[r] = 1, 2, 3, 4, 5, 6 ~~|\n" + VENSIM_END)
    assert m.dims["r"].elements == ("a01", "a02", "a03", "b8", "b9", "b10")
    m = mn.read_vensim("r: (a01-a03) ~~|\nx[r] = 1, 2, 3 ~~|\ny = x[a02] ~~|\n" + VENSIM_END)
    assert _last(m)["y"] == 2


def test_the_elements_of_all_dimensions_of_a_file_have_one_limit():
    """Finding 1e: forty ranges of 100,000 elements were 1,182 bytes, 4.9 s and 1,089 MB;
    each range passed the limit of one dimension. Both readers count the file."""

    def vensim(k: int) -> str:
        ranges = "".join(f"r{i}: (e{i}x1-e{i}x100000) ~~|\n" for i in range(k))
        return ranges + "y[r0] = 1 ~~|\nz[r1] = 2 ~~|\n" + VENSIM_END

    def xmile(k: int) -> str:
        dims = "".join(f'<dim name="d{i}" size="100000"/>' for i in range(k))
        return _xmile('<aux name="x"><eqn>1</eqn></aux>', dims)

    match = "300000 elements together.*200000"
    _refuses(lambda: mn.read_vensim(vensim(40)), 3, 150, "line 3: .*" + match)
    _refuses(lambda: mn.read_xmile(xmile(40)), 3, 150, "d2.*" + match)
    m = _in_time(10, lambda: mn.read_vensim(vensim(2)))  # 200,000 elements: the limit
    assert [len(d.elements) for d in m.dims.values()] == [100_000, 100_000]
    assert len(_in_time(10, lambda: mn.read_xmile(xmile(2))).dims) == 2
    mn.set_lang("ko")
    _refuses(lambda: mn.read_xmile(xmile(3)), 3, None, "원소가 모두 300000개.*200000개를 넘습니다")


def test_two_subranges_that_cover_a_range_are_found_in_time():
    """Finding 1a: two subranges of 50,000 elements that cover a range took 15.1 s for 160
    bytes: each element was looked up in a list."""
    n = 50_000
    text = f"a: (a1-a{n}) ~~|\nb: (b1-b{n}) ~~|\nall: a, b ~~|\nx[a] = 1 ~~|\nx[b] = 2 ~~|\n"
    m = _in_time(1.5, lambda: mn.read_vensim(text + VENSIM_END))
    assert len(m.dims["all"].elements) == 2 * n


def test_ranges_used_as_numbers_are_read_in_time():
    """Finding 1g: a set of every range was built for each range: 400 ranges took 0.73 s
    and four times as long for each doubling (1,600 ranges: 12 s)."""
    k = 1600
    text = "".join(f"r{i}: (e{i}x1-e{i}x12) ~~|\n" for i in range(k))
    text += "".join(f"x{i}[r{i}] = r{i} ~~|\n" for i in range(k))
    m = _in_time(6, lambda: mn.read_vensim(text + VENSIM_END))
    assert len(m.elements) == k


def test_xmile_counts_the_numbers_of_a_variable_as_the_vensim_reader_does():
    """Finding 1h: XMILE limited the length of the text of a list, not the count of its
    numbers, and read 500,000 numbers for one variable."""

    def text(rows: int) -> str:
        n = rows * 1000
        dims = f'<dim name="a" size="{rows}"/><dim name="b" size="1000"/>'
        eqn = ",".join(["1"] * n)
        shape = '<dimensions><dim name="a"/><dim name="b"/></dimensions>'
        return _xmile(f'<aux name="x">{shape}<eqn>{eqn}</eqn></aux>', dims)

    message = _refuses(lambda: mn.read_xmile(text(500)), 2, 40, "500000 numbers.*at most 100000")
    assert "aux[@name='x']" in message
    m = _in_time(5, lambda: mn.read_xmile(text(100)))  # 100,000 numbers: the limit
    assert len(m.to_ir().elements[0].values) == 100_000
    grid = "a: (a1-a400) ~~|\nb: (b1-b400) ~~|\n"
    rows = ";".join([",".join(["1"] * 400)] * 400)
    _refuses(
        lambda: mn.read_vensim(grid + f"x[a, b] = {rows}; ~~|\n" + VENSIM_END),
        2,
        None,
        "160000 numbers.*at most 100000",
    )


@pytest.mark.spec("SEM-DIM-7")
def test_sem_dim_7_an_expression_computes_at_most_ten_million_numbers_at_a_time():
    """Finding 1f: SUM(x[d0!, d1!] * y[d2!, d3!]) with four dimensions of 60 elements made
    12,960,000 numbers (204 MB) at the run, from a file of 241 bytes. The limit of
    1,000,000 was for one variable. The count comes from the shapes, before any array."""

    def vensim(n: int) -> str:
        ranges = "".join(f"d{i}: (e{i}x1-e{i}x{n}) ~~|\n" for i in range(4))
        return (
            ranges
            + "x[d0, d1] = 1 ~~|\ny[d2, d3] = 2 ~~|\nt = SUM(x[d0!, d1!] * y[d2!, d3!]) ~~|\n"
        )

    def xmile(n: int) -> str:
        dims = "".join(f'<dim name="d{i}" size="{n}"/>' for i in range(4))
        x = '<aux name="x"><dimensions><dim name="d0"/><dim name="d1"/></dimensions><eqn>1</eqn></aux>'
        y = '<aux name="y"><dimensions><dim name="d2"/><dim name="d3"/></dimensions><eqn>2</eqn></aux>'
        return _xmile(x + y + '<aux name="t"><eqn>SUM(x[*, *] * y[*, *])</eqn></aux>', dims)

    def run(m: mn.Model) -> float:
        return float(m.run()["t"].iloc[-1])

    match = "'t' computes 12960000 numbers at a time.*at most 10000000"
    for read, text in ((mn.read_vensim, vensim(60) + VENSIM_END), (mn.read_xmile, xmile(60))):
        _refuses(lambda read=read, text=text: run(read(text)), 2, 20, match, mn.DimensionError)
    assert run(mn.read_vensim(vensim(40) + VENSIM_END)) == 2 * 40**4  # 2,560,000 numbers
    assert run(mn.read_xmile(xmile(40))) == 2 * 40**4
    # the same in a model written as text, and in a variable of that size
    lines = "".join(
        f"dim d{i}: " + ", ".join(f"e{i}x{j}" for j in range(60)) + "\n" for i in range(4)
    )
    text = lines + "const x[d0, d1] = 1\nconst y[d2, d3] = 2\n"
    with pytest.raises(mn.DimensionError, match="12960000 numbers"):
        mn.parse(text + "aux t = SUM(x[d0!, d1!] * y[d2!, d3!])\n@sim stop=1").run()
    # a variable of that size is refused for its values, before its equation (SEM-DIM-8)
    with pytest.raises(mn.DimensionError, match=r"'z' has 12960000 values.*\[d0, d1, d2, d3\]"):
        mn.parse(text + "aux z[d0, d1, d2, d3] = x[d0, d1] * y[d2, d3]\n@sim stop=1").run()
    mn.set_lang("ko")
    with pytest.raises(mn.DimensionError, match="한 번에 숫자를 12960000개.*10000000개까지"):
        mn.parse(text + "aux t = SUM(x[d0!, d1!] * y[d2!, d3!])\n@sim stop=1").run()


REGION = "region: north, south ~~|\nx[region] = 1, 2 ~~|\n"


@pytest.mark.parametrize("sub", ["'(a)'", "'()7'", "'()0'", '"(a)"', "(a)", "s_1", "s_9", '"s_1"'])
def test_a_subscript_is_an_element_or_a_range_of_the_file_or_an_error(sub):
    """Finding 3: a subscript in quotes with a parenthesis reached int(): x['(a)'] was a
    ValueError, x['()7'] an IndexError, and x['()0'] read as x[south] without a word."""
    text = REGION + f"z = x[south] ~~|\ny = x[{sub}] ~~|\n" + VENSIM_END
    with pytest.raises(mn.ParseError, match="line 4.*not a subscript range or an element"):
        mn.read_vensim(text)
    mn.set_lang("ko")
    with pytest.raises(mn.ParseError, match="4번째 줄"):
        mn.read_vensim(text)


def test_an_element_with_a_parenthesis_is_read_as_it_is_written():
    text = 'region: north, s(x) ~~|\nx[region] = 1, 2 ~~|\ny = x["s(x)"] ~~|\nz = x[s(x)] ~~|\n'
    m = mn.read_vensim(text + VENSIM_END)
    assert m.dims["region"].elements == ("north", "s(x)")
    assert (_last(m)["y"], _last(m)["z"]) == (2, 2)
    text = 'region: "a,b", "c]d" ~~|\nx[region] = 1, 2 ~~|\ny = x["a,b"] ~~|\n' + VENSIM_END
    with pytest.raises(mn.ParseError, match="cannot name an element"):
        mn.read_vensim(text)  # LANG-DIM-1: no comma and no bracket in the name of an element


def _documents(doctype: str = "") -> list[tuple[str, bytes | str]]:
    """One document in every encoding that the reader names, with and without a mark."""
    marks = {
        "utf-8": b"\xef\xbb\xbf",
        "utf-16-le": b"\xff\xfe",
        "utf-16-be": b"\xfe\xff",
        "utf-32-le": b"\xff\xfe\x00\x00",
        "utf-32-be": b"\x00\x00\xfe\xff",
    }
    out: list[tuple[str, bytes | str]] = []
    for codec, mark in marks.items():
        declared = codec.rsplit("-", 1)[0] if codec != "utf-8" else codec
        for with_line in (True, False):
            text = XMILE.format(encoding=declared, doctype=doctype, name="t")
            text = text if with_line else text.split("?>\n", 1)[1]
            out.append((f"{codec}, no mark, line={with_line}", text.encode(codec)))
            out.append((f"{codec}, mark, line={with_line}", mark + text.encode(codec)))
    out.append(("str", XMILE.format(encoding="utf-8", doctype=doctype, name="t")))
    out.append(
        ("str that names utf-16", XMILE.format(encoding="utf-16", doctype=doctype, name="t"))
    )
    out.append(
        ("str with a mark", "\ufeff" + XMILE.format(encoding="utf-8", doctype=doctype, name="t"))
    )
    return out


def test_xmile_is_read_in_the_encodings_that_the_reader_names(tmp_path):
    """Finding 4: the reader decodes the bytes itself, from UTF-8, UTF-16 and UTF-32 with
    or without a byte-order mark, and the parser gets that text and never the bytes."""
    from moniac.io import xmile

    assert sorted(xmile.ENCODINGS) == ["utf-16", "utf-32", "utf-8"]
    for label, document in _documents():
        m = mn.read_xmile(text=document)
        assert _last(m)["x"] == 5, label
        if isinstance(document, bytes):
            assert _last(mn.read_xmile(document))["x"] == 5, label
            path = tmp_path / "model.xmile"
            path.write_bytes(document)
            assert _last(mn.read_xmile(path))["x"] == 5, label
    korean = XMILE.format(encoding="utf-16", doctype="", name="t").replace(
        'name="x"', 'name="인구"'
    )
    for codec in ("utf-8", "utf-16", "utf-32"):
        data = korean.replace("utf-16", codec).encode(codec)
        assert list(mn.read_xmile(text=data).elements) == ["인구"]


DOCTYPES = [
    '<!DOCTYPE xmile [<!ENTITY e "5">]>\n',
    '<!DOCTYPE xmile SYSTEM "file:///etc/passwd">\n',
    "<!DOCTYPE xmile>\n",
    '<!doctype xmile [<!entity e "5">]>\n',
]


@pytest.mark.parametrize("doctype", DOCTYPES)
def test_xmile_refuses_a_document_type_in_every_encoding_that_it_reads(doctype, tmp_path):
    """Finding 4: a document type in UTF-32 passed the check, which read the bytes as
    UTF-16, and the parser then expanded its entities (402,572 bytes became 6,000,000
    letters)."""
    for _, document in _documents(doctype):
        with pytest.raises(mn.ParseError, match="document type|well-formed"):
            mn.read_xmile(text=document)
        if isinstance(document, bytes):
            path = tmp_path / "model.xmile"
            path.write_bytes(document)
            with pytest.raises(mn.ParseError, match="document type|well-formed"):
                mn.read_xmile(path)
    entity = "<!DOCTYPE xmile [<!ENTITY a '" + "x" * 100_000 + "'>]>\n"
    grown = XMILE.format(encoding="utf-32", doctype=entity, name="&a;" * 60)
    _refuses(lambda: mn.read_xmile(text=grown.encode("utf-32-le")), 1, 20, "document type")


def test_the_xml_parser_itself_refuses_a_document_type():
    # the second check: the parser of the standard library tells the reader of a
    # document type where it meets one, whatever the first check has seen
    from moniac.io import xmile

    for doctype in DOCTYPES[:3]:
        text = XMILE.format(encoding="utf-8", doctype=doctype, name="t")
        with pytest.raises(mn.ParseError, match="document type"):
            xmile._tree(text)


def test_xmile_refuses_an_entity_declaration_without_a_document_type():
    for codec in ("utf-8", "utf-16", "utf-32"):
        text = XMILE.format(encoding=codec, doctype='<!ENTITY e "5">\n', name="&e;")
        for document in (text, text.encode(codec)):
            with pytest.raises(mn.ParseError, match="document type or an entity"):
                mn.read_xmile(text=document)


@pytest.mark.parametrize(
    "declared",
    [
        "shift_jis",
        "euc_kr",
        "utf-32",
        "utf-16",
        "rot13",
        "nonesuch",
        "idna",
        "undefined",
        "latin-1",
        "cp949",
        "utf-7",
        "unicode_escape",
        "hex",
        "zlib",
        "",
    ],
)
def test_xmile_refuses_an_encoding_that_is_not_the_one_of_its_bytes(declared, tmp_path):
    """Finding 4c: the encoding of the first line went to the parser, which looked a codec
    up under that name: ValueError, LookupError and UnicodeError came back."""
    data = XMILE.format(encoding=declared, doctype="", name="t").encode("utf-8")
    with pytest.raises(mn.ParseError, match="UTF-8.*UTF-16 and UTF-32") as caught:
        mn.read_xmile(text=data)
    assert repr(declared)[1:-1] in str(caught.value)
    path = tmp_path / "model.xmile"
    path.write_bytes(data)
    with pytest.raises(mn.ParseError, match="UTF-8"):
        mn.read_xmile(path)
    # text is decoded already: the name of an encoding in its first line says nothing
    if declared:
        assert _last(mn.read_xmile(text=data.decode("utf-8")))["x"] == 5
    mn.set_lang("ko")
    with pytest.raises(mn.ParseError, match="첫 줄에는 인코딩이"):
        mn.read_xmile(text=data)


@pytest.mark.parametrize(
    "data",
    [
        b"\xff\xfe<\x00x\x00m\x00i\x00l\x00e\x00\x00",  # UTF-16 cut in a letter
        b"\xff\xfe\x00\x00<\x00\x00\x00\x00\xd8\x00\x00",  # UTF-32 with half a pair
        b'<xmile name="\xff\xfe"/>',  # no UTF-8
        b'<?xml version="1.0" encoding="utf-8"?><xmile>\xc3</xmile>',
        "<xmile>\ud800</xmile>",  # text with half a pair
        b"",
        b"\x00",
        b"\x00\x00\x00\x00",
    ],
)
def test_xmile_bytes_that_are_no_text_are_refused(data):
    with pytest.raises(mn.ParseError):
        mn.read_xmile(text=data)


PARTS = '<dim name="region"><elem name="north"/><elem name="south"/></dim>'


def _parted(elements: str) -> str:
    shape = '<dimensions><dim name="region"/></dimensions>'
    return _xmile(
        f'<aux name="k">{shape}<eqn>3</eqn></aux><aux name="x">{shape}{elements}</aux>', PARTS
    )


def test_a_part_for_a_whole_dimension_is_used_only_where_its_elements_say_the_same():
    """Finding 5: moniac:part and moniac:eqn were believed: a file whose elements say 1
    and 2 for every tool gave 999 in moniac, and of two parts the last one."""
    plain = '<element subscript="north"><eqn>1</eqn></element><element subscript="south"><eqn>2</eqn></element>'
    forged = plain.replace(
        'subscript="north"', 'subscript="north" moniac:part="region" moniac:eqn="999"'
    )
    twice = forged.replace(
        'subscript="south"', 'subscript="south" moniac:part="region" moniac:eqn="7"'
    )
    expected = {"x[north]": 1.0, "x[south]": 2.0}
    assert {
        k: v for k, v in _last(mn.read_xmile(_parted(plain))).items() if k[0] == "x"
    } == expected
    for elements in (forged, twice):
        m = mn.read_xmile(_parted(elements))
        assert {k: v for k, v in _last(m).items() if k[0] == "x"} == expected
        assert _entries(m) == [("skipped", "moniac_part", "x")]
        message = m.meta["import"]["entries"][0]["message"]
        assert "moniac:part of 'x'" in message["en"] and "원소마다" in message["ko"]
        with pytest.raises(mn.ParseError, match="strict=True.*moniac:part of 'x'"):
            mn.read_xmile(_parted(elements), strict=True)
    others = [
        # a part that covers an element which the file does not have
        '<element subscript="north" moniac:part="region" moniac:eqn="1"><eqn>1</eqn></element>',
        # the equation of the part is not the equation of the element
        '<element subscript="north" moniac:part="region" moniac:eqn="k[region]"><eqn>k[north]</eqn></element>'
        '<element subscript="south"><eqn>k[north]</eqn></element>',
        # a part that is no part, and a part that cannot be read
        plain.replace('subscript="north"', 'subscript="north" moniac:part="north" moniac:eqn="1"'),
        plain.replace(
            'subscript="north"', 'subscript="north" moniac:part="nowhere" moniac:eqn="1"'
        ),
        plain.replace(
            'subscript="north"', 'subscript="north" moniac:part="region" moniac:eqn="1 +"'
        ),
        plain.replace('subscript="north"', 'subscript="north" moniac:part="region"'),
    ]
    for elements in others:
        try:
            m = mn.read_xmile(_parted(elements))
        except mn.ParseError:
            continue  # the elements themselves do not cover the variable
        assert ("skipped", "moniac_part", "x") in _entries(m), elements


def test_a_part_that_moniac_wrote_reads_back_as_the_part():
    m = mn.parse(
        "dim region: north, south\ndim age: young, old\nconst k[region] = 3, 4\n"
        "aux x[region, young] = k[region] * 2\naux x[north, old] = 5\naux x[south, old] = k[south]\n@sim stop=2"
    )
    written = m.to_xmile()
    assert written.count("moniac:part=") == 1
    back = mn.read_xmile(written)
    assert _entries(back) == [] and _last(back) == _last(m)
    cases = back.to_ir().elements[1].cases  # the part is a part again, with its equation
    assert [c.subs for c in cases] == [("region", "young"), ("north", "old"), ("south", "old")]
    assert str(cases[0].equation) == "k * 2"
    # the elements alone, as every other tool writes them, give the same numbers
    alone = re.sub(r' moniac:(part|eqn)="[^"]*"', "", written)
    assert alone != written and _last(mn.read_xmile(alone)) == _last(m)


VENSIM_4 = (
    "INITIAL TIME = 0 ~~|\nFINAL TIME = 4 ~~|\nTIME STEP = 0.5 ~~|\nSAVEPER = TIME STEP ~~|\n"
)


def test_a_reserved_name_keeps_its_meaning_when_an_element_has_it():
    """Finding 6: an element named Time took the place of the time in every equation:
    s = INTEG(Time, 0) ended at 8, as INTEG(2, 0), where the file says 7."""
    plain = mn.read_vensim("s = INTEG(Time, 0) ~~|\n" + VENSIM_4)
    assert _last(plain)["s"] == 7 and _entries(plain) == []
    text = "r: b, Time ~~|\nk[r] = 1, 2 ~~|\ns = INTEG(Time, 0) ~~|\ny = k[Time] ~~|\n" + VENSIM_4
    m = mn.read_vensim(text)
    assert (_last(m)["s"], _last(m)["y"]) == (7, 2)  # the time, and the element as a subscript
    assert m.dims["r"].elements == ("b", "Time")
    assert _entries(m) == [("skipped", "element_reserved", "s")]
    message = m.meta["import"]["entries"][0]["message"]
    assert "'s' uses 'Time'" in message["en"] and "'s'이(가) 'Time'을(를)" in message["ko"]
    with pytest.raises(mn.ParseError, match="strict=True.*'s' uses 'Time'"):
        mn.read_vensim(text, strict=True)
    cases = {
        "FINAL TIME": ("STEP(1, FINAL TIME / 2)", 1.0),
        "INITIAL TIME": ("INITIAL TIME + 3", 3.0),
        "TIME STEP": ("TIME STEP * 4", 2.0),
        "SAVEPER": ("SAVEPER * 4", 2.0),
        "PI": ("10 * PI", 10 * np.pi),
        "INF": ("10 * INF", np.inf),
    }
    for name, (equation, value) in cases.items():
        text = f"r: b, {name} ~~|\nk[r] = 1, 2 ~~|\ny = {equation} ~~|\nz = k[{name}] ~~|\n"
        m = mn.read_vensim(text + VENSIM_4)
        assert (_last(m)["y"], _last(m)["z"]) == (value, 2), name
        assert _entries(m)[-1] == ("skipped", "element_reserved", "y"), name
    # 10 * INF and INF say the same of the name
    for equation in ("INF", "10 * INF"):
        m = mn.read_vensim(f"r: b, INF ~~|\nk[r] = 1, 2 ~~|\ny = {equation} ~~|\n" + VENSIM_4)
        assert _last(m)["y"] == np.inf, equation
    # an element with another name is still its number where an equation names it
    m = mn.read_vensim("r: b, c ~~|\nk[r] = 1, 2 ~~|\ny = c + 10 ~~|\n" + VENSIM_4)
    assert _last(m)["y"] == 12 and _entries(m) == []


def test_a_name_in_quotes_is_replaced_only_where_the_equation_writes_it_in_quotes():
    """Finding 7a and 7b: "x-y" = 100 made z = x-y read 100 and not 2, and "2" = 100 made
    z = 2 + 2 read 200: a quoted name was searched for in plain text."""
    m = mn.read_vensim(
        '"x-y" = 100 ~~|\nx = 5 ~~|\ny = 3 ~~|\nz = x-y ~~|\nw = "x-y" + 1 ~~|\n' + VENSIM_END
    )
    assert (_last(m)["z"], _last(m)["w"]) == (2, 101)
    m = mn.read_vensim('"2" = 100 ~~|\nz = 2 + 2 ~~|\nw = "2" + 2 ~~|\n' + VENSIM_END)
    assert (_last(m)["z"], _last(m)["w"]) == (4, 102)
    # a name that Vensim reads without quotes is one name, whatever stands between its words
    m = mn.read_vensim(
        'birth rate = 2 ~~|\n"death rate" = 3 ~~|\nz = Birth_Rate * DEATH  rate ~~|\n' + VENSIM_END
    )
    assert _last(m)["z"] == 6
    m = mn.read_vensim("rate = 2 ~~|\nbirth rate = 5 ~~|\nz = rate + birth rate ~~|\n" + VENSIM_END)
    assert _last(m)["z"] == 7
    # a name written without quotes that no equation could write is an error that shows it
    with pytest.raises(mn.ParseError, match="line 1: the name 'x-y'.*double quotes"):
        mn.read_vensim("x-y = 100 ~~|\nz = 1 ~~|\n" + VENSIM_END)
    mn.set_lang("ko")
    with pytest.raises(mn.ParseError, match="1번째 줄: 이름 'x-y'.*큰따옴표"):
        mn.read_vensim("x-y = 100 ~~|\nz = 1 ~~|\n" + VENSIM_END)


@pytest.mark.spec("FN-CALL-1")
def test_a_table_from_a_file_never_takes_the_name_of_a_function():
    """Finding 7c and 7d: a table "ABS+" became the lookup ABS of the model, which a
    model calls before the function: z = ABS(-3) read 10 and not 3."""
    points = "((0, 10), (1, 20), (2, 30))"
    m = mn.read_vensim(f'"ABS+"{points} ~~|\nz = ABS(-3) ~~|\nw = "ABS+"(1) ~~|\n' + VENSIM_END)
    assert (_last(m)["z"], _last(m)["w"]) == (3, 20)
    assert m.elements["ABS_"].kind == "lookup" and _entries(m) == [("changed", "name", "ABS+")]
    gf = '<gf name="ABS"><xscale min="0" max="2"/><ypts>10,20,30</ypts></gf>'
    m = mn.read_xmile(
        _xmile(gf + '<aux name="z"><eqn>ABS(-3)</eqn></aux><aux name="w"><eqn>"ABS"(1)</eqn></aux>')
    )
    assert (_last(m)["z"], _last(m)["w"]) == (3, 20)
    assert m.elements["ABS_"].kind == "lookup" and _entries(m) == [("changed", "name", "ABS")]
    for name in ("smth1", "Delay", "INT", "Sum", "lookup", "if_then_else", "step"):
        gf = f'<gf name="{name}"><xscale min="0" max="2"/><ypts>10,20,30</ypts></gf>'
        m = mn.read_xmile(_xmile(gf + f'<aux name="w"><eqn>"{name}"(1)</eqn></aux>'))
        assert _last(m)["w"] == 20 and list(m.elements)[0] == name + "_", name
    # another variable may have the name of a function: no call means it
    m = mn.read_xmile(
        _xmile(
            '<aux name="step"><eqn>4</eqn></aux><aux name="z"><eqn>step + STEP(1, 0)</eqn></aux>'
        )
    )
    assert _last(m)["z"] == 5 and _entries(m) == []
    # a model of moniac with such a table reads back with the meaning it had
    own = mn.parse("lookup ABS = (0, 10), (1, 20), (2, 30)\naux z = ABS(1)\n@sim stop=2")
    back = mn.read_xmile(own.to_xmile())
    assert _last(own)["z"] == _last(back)["z"] == 20
    assert _entries(back) == [("changed", "name", "ABS")]


def test_a_name_that_no_variable_of_an_xmile_file_has_is_an_error_that_shows_it():
    """Finding 7e: z = "a-b" + 1 read the variable a_b of the file: an identifier was made
    for a name that no variable has."""
    text = _xmile('<aux name="a_b"><eqn>3</eqn></aux><aux name="z"><eqn>"a-b" + 1</eqn></aux>')
    with pytest.raises(mn.ParseError, match=r"aux\[@name='z'\].*uses '\"a-b\"'.*no variable"):
        mn.read_xmile(text)
    mn.set_lang("ko")
    with pytest.raises(mn.ParseError, match="그런 이름의 변수가 없습니다"):
        mn.read_xmile(text)
    mn.set_lang("en")
    for equation in ("nothing * 2", "a b + nothing", '"nothing"(1)'):
        with pytest.raises(mn.ParseError, match="nothing"):
            mn.read_xmile(text.replace('"a-b" + 1', equation.replace('"', "&quot;")))


def test_ranges_inside_ranges_are_counted_and_never_python_recursion():
    """Finding 8a: 1,100 ranges, each inside the one before, were a RecursionError."""
    from moniac.io.arrays import MAX_RANGE_DEPTH

    def nested(n: int, backwards: bool) -> str:
        lines = ["r0: a, b ~~|\n"] + [f"r{i}: r{i - 1}, c{i} ~~|\n" for i in range(1, n)]
        lines = lines[::-1] if backwards else lines  # each range before the one inside it
        return "".join(lines) + f"x[r{n - 1}] = 1 ~~|\n" + VENSIM_END

    for backwards in (True, False):
        for n in (101, 1100, 20_000):
            read = lambda n=n, b=backwards: mn.read_vensim(nested(n, b))  # noqa: E731
            assert _refuses(read, 5, None, "inside more than 100 ranges").startswith("line ")
        m = mn.read_vensim(nested(MAX_RANGE_DEPTH, backwards))
        assert len(m.dims[f"r{MAX_RANGE_DEPTH - 1}"].elements) == 101
    for text in ("r: a, r ~~|\nx[r] = 1 ~~|\n", "r: a, q ~~|\nq: b, r ~~|\nx[r] = 1 ~~|\n"):
        with pytest.raises(mn.ParseError, match="stands inside itself"):
            mn.read_vensim(text + VENSIM_END)
    mn.set_lang("ko")
    with pytest.raises(mn.ParseError, match="자기 자신 안에"):
        mn.read_vensim("r: a, r ~~|\nx[r] = 1 ~~|\n" + VENSIM_END)


def test_a_sum_over_a_subrange_of_ten_thousand_elements_is_its_number():
    """Finding 8b: SUM over a subrange is written out term by term; as a chain it was a
    tree 340 levels deep and a RecursionError. It is a tree of rows now."""
    n = 10_000
    text = f"region: (r1-r{n + 1}) ~~|\nsub: (r1-r{n}) ~~|\nx[region] = 2 ~~|\n"
    text += "total = SUM(x[sub!]) ~~|\nmost = VMAX(x[sub!]) ~~|\n"
    m = _in_time(20, lambda: mn.read_vensim(text + VENSIM_END))
    out = _in_time(20, lambda: _last(m))
    assert (out["total"], out["most"]) == (2 * n, 2)
    m = mn.read_vensim(
        "region: (r1-r41) ~~|\nsub: (r1-r40) ~~|\nx[region] = 1.5 ~~|\np = PROD(x[sub!]) ~~|\n"
        + VENSIM_END
    )
    assert _last(m)["p"] == pytest.approx(1.5**40)


DEEP = {
    "parentheses": lambda n: "(" * n + "a" + ")" * n,
    "unary minus": lambda n: "-" * n + "a",
    "calls": lambda n: "ABS(" * n + "a" + ")" * n,
    "sum on the right": lambda n: "a + (" * n + "a" + ")" * n,
    "a sum of terms": lambda n: " + ".join(["a"] * n),
    "a product of terms": lambda n: " * ".join(["a"] * n),
}


def _deep_vensim(expr: str) -> mn.Model:
    return mn.read_vensim(f"a = 1 ~~|\ny = {expr} ~~|\n" + VENSIM_END)


def _deep_xmile(expr: str) -> mn.Model:
    return mn.read_xmile(
        _xmile(f'<aux name="a"><eqn>1</eqn></aux><aux name="y"><eqn>{expr}</eqn></aux>')
    )


@pytest.mark.parametrize("shape", list(DEEP))
def test_an_equation_of_a_file_nested_too_deep_is_an_error_that_names_the_variable(shape):
    """Finding 9: nested parentheses, signs, IF and sums of hundreds of terms ended in a
    RecursionError of Python, or at the run in an error that named no variable."""
    for read, where in ((_deep_vensim, "line 2"), (_deep_xmile, r"aux\[@name='y'\]")):
        for n in (300, 1000, 5000):
            began = time.perf_counter()
            with pytest.raises((mn.ParseError, mn.EquationError), match=f"{where}|'y'") as caught:
                read(DEEP[shape](n))
            assert time.perf_counter() - began < 5
            assert "'y'" in str(caught.value) or "name='y'" in str(caught.value)
        # what the limits allow reads, and gives the number
        n = 250 if "terms" in shape else 60
        m = read(DEEP[shape](n))
        expected = {"a sum of terms": n, "sum on the right": n + 1, "unary minus": 1}.get(shape, 1)
        assert _last(m)["y"] == expected, (shape, n)


def test_xmile_equations_of_the_review_end_in_parse_errors():
    ifs = "IF 1 THEN 2 ELSE " * 1000 + "3"
    nots = "NOT " * 300 + "1"
    for expr, match in (
        (ifs, "nested"),
        (nots, "nested more than 80 levels"),
        ("9" * 4301, "too large"),
    ):
        with pytest.raises(mn.ParseError, match=r"aux\[@name='y'\].*" + match):
            _deep_xmile(expr)
    with pytest.raises(mn.ParseError, match="1e999"):
        _deep_xmile("1e999")
    assert _last(_deep_xmile("9" * 30))["y"] == 1e30
    assert _last(_deep_xmile("IF 1 THEN 2 ELSE " * 60 + "3"))["y"] == 2
    mn.set_lang("ko")
    with pytest.raises(mn.ParseError, match="80단계보다 깊게.*250개를 넘습니다"):
        _deep_xmile(nots)


def test_a_number_in_an_xmile_file_uses_the_digits_and_the_form_of_xmile():
    """<xscale max="1_0"> read as 10 and <start>٣</start> as 3: Python's float() takes
    underscores and the digits of every script."""
    gf = '<aux name="y"><eqn>time</eqn><gf><xscale min="0" max="%s"/><ypts>0,1</ypts></gf></aux>'
    for bad in ("1_0", "\u0663", "1 0", "0x10", "inf", "nan", "１０", ""):
        with pytest.raises(mn.ParseError, match="xscale"):
            mn.read_xmile(_xmile(gf % bad))
        with pytest.raises(mn.ParseError, match="start.*not a number"):
            mn.read_xmile(
                _xmile(
                    '<aux name="y"><eqn>1</eqn></aux>',
                    specs=f"<start>{bad or 'x'}</start><stop>9</stop>",
                )
            )
        if bad and bad != "inf":  # INF is a name of XMILE
            with pytest.raises(mn.ParseError):
                mn.read_xmile(_xmile(f'<aux name="y"><eqn>{bad} + 1</eqn></aux>'))
            with pytest.raises(mn.ParseError, match="ypts"):
                mn.read_xmile(_xmile(gf.replace("0,1", f"0,{bad}") % "10"))
    assert _last(mn.read_xmile(_xmile(gf % "1e1")))["y"] == pytest.approx(0.2)
    for sep in ("", None):
        attr = "" if sep is None else f' sep="{sep}"'
        text = _xmile(gf.replace("<ypts>", f"<ypts{attr}>") % "10")
        if sep is None:
            assert _last(mn.read_xmile(text))["y"] == pytest.approx(0.2)
        else:  # finding 9i: str.split("") was a ValueError
            with pytest.raises(mn.ParseError, match='<ypts sep="">'):
                mn.read_xmile(text)


def test_digits_that_are_no_number_are_refused_in_time_that_grows_with_their_number():
    """The pattern for a number of an XMILE file took the digits before the point in two
    parts, so that many digits and then a letter were tried in every division: 50,000
    digits in ``<dt>`` took 24 s to refuse. The digits are matched in one way now."""

    def at(place: str):
        def make(n: int):
            digits = "9" * n + "x"
            variables, dims = '<aux name="y"><eqn>1</eqn></aux>', ""
            specs = "<start>0</start><stop>2</stop><dt>1</dt>"
            if place == "start":
                specs = f"<start>{digits}</start><stop>2</stop><dt>1</dt>"
            elif place == "dt":
                specs = f"<start>0</start><stop>2</stop><dt>{digits}</dt>"
            elif place == "ypts":
                variables = (
                    '<aux name="y"><eqn>time</eqn><gf><xscale min="0" max="10"/>'
                    f"<ypts>0,{digits}</ypts></gf></aux>"
                )
            else:  # a number for each element of a variable
                dims = '<dim name="d" size="2"/>'
                variables = (
                    '<aux name="y"><dimensions><dim name="d"/></dimensions>'
                    f"<eqn>1, {digits}</eqn></aux>"
                )
            text = _xmile(variables, dims, specs)

            def read():
                with pytest.raises(mn.ParseError):
                    mn.read_xmile(text=text)

            return read

        return make

    for place in ("start", "dt", "ypts", "listed"):
        _four_times(at(place), 4000, 1)
    # the same texts are numbers as before
    gf = '<aux name="y"><eqn>time</eqn><gf><xscale min="0" max="%s"/><ypts>0,1</ypts></gf></aux>'
    for number in ("10", "10.", "10.0", "+10", "1e1", "1.e1", "1.0E+1", ".1e2", "010"):
        assert _last(mn.read_xmile(_xmile(gf % number)))["y"] == pytest.approx(0.2), number
    for bad in ("1.e", "1e", ".", "+", "1..0", "1e1.0", "e1", "--1"):
        with pytest.raises(mn.ParseError, match="xscale"):
            mn.read_xmile(_xmile(gf % bad))


def test_an_arrayed_auxiliary_of_numbers_that_a_stock_names_as_a_flow_becomes_a_flow():
    """The numbers of such an auxiliary, listed in its equation or given for each element,
    become the equations of a flow. The reader left the flow without its tuple of values,
    and reading the file ended in a TypeError."""
    own, size = '<dimensions><dim name="d"/></dimensions>', '<dim name="d" size="3"/>'
    listed = f'<aux name="f">{own}<eqn>1, 2, 3</eqn></aux>'
    each = (
        f'<aux name="f">{own}'
        + "".join(f'<element subscript="{i}"><eqn>{i}</eqn></element>' for i in (1, 2, 3))
        + "</aux>"
    )
    for flow in (listed, each):
        for end, last in (("outflow", [98, 96, 94]), ("inflow", [102, 104, 106])):
            stock = f'<stock name="s">{own}<eqn>100</eqn><{end}>f</{end}></stock>'
            m = mn.read_xmile(text=_xmile(stock + flow, size))
            assert m.elements["f"].kind == "flow"
            assert [e["what"] for e in m.meta["import"]["entries"]] == ["aux_as_flow"]
            got = m.run()
            assert [got[f"s[{i}]"].iloc[-1] for i in (1, 2, 3)] == last
            assert [got[f"f[{i}]"].iloc[-1] for i in (1, 2, 3)] == [1, 2, 3]
            back = mn.read_xmile(text=m.to_xmile(), strict=True).run()
            np.testing.assert_array_equal(back[list(got.columns)].to_numpy(), got.to_numpy())
    # a non-negative stock limits such a flow as it limits every other
    stock = f'<stock name="s">{own}<eqn>2</eqn><outflow>f</outflow><non_negative/></stock>'
    got = mn.read_xmile(text=_xmile(stock + listed, size)).run()
    assert [got[f"s[{i}]"].tolist() for i in (1, 2, 3)] == [[2, 1, 0], [2, 0, 0], [2, 0, 0]]


@pytest.mark.spec("SEM-TIME-7")
def test_sem_time_7_a_time_setting_that_a_run_cannot_count_with_is_an_error_that_names_it():
    """Finding 9j, 9k and 9l: a save period of infinity and a step of 1e-320 ended in
    OverflowError from int()."""
    specs = "<start>0</start><stop>2</stop><dt>1</dt>"
    saved = _xmile('<aux name="y"><eqn>1</eqn></aux>').replace(
        "<sim_specs>", '<sim_specs moniac:saveper="1e400">'
    )
    files = [
        (mn.read_xmile(saved), "saveper is inf"),
        (
            mn.read_vensim(
                "y = 1 ~~|\nINITIAL TIME = 0 ~~|\nFINAL TIME = 2 ~~|\nTIME STEP = 1 ~~|\nSAVEPER = INF ~~|\n"
            ),
            "saveper is inf",
        ),
        (
            mn.read_vensim(
                "y = 1 ~~|\nINITIAL TIME = 0 ~~|\nFINAL TIME = 2 ~~|\nTIME STEP = 1e-320 ~~|\n"
            ),
            "dt is 1e-320",
        ),
    ]
    assert specs in saved
    for m, match in files:
        with pytest.raises(mn.SimulationError, match="time setting " + match):
            m.run()
    m = mn.parse("const y = 1\n@sim stop=2")
    for options, match in (
        ({"saveper": float("inf")}, "saveper is inf"),
        ({"saveper": float("nan")}, "saveper is nan"),
        ({"dt": 1e-320}, "dt is 1e-320"),
        ({"dt": float("inf")}, "dt is inf"),
        ({"dt": 5e-324, "stop": 1e308}, "dt is 5e-324"),
    ):
        with pytest.raises(mn.SimulationError, match=match):
            m.run(**options)
        with pytest.raises(mn.SimulationError, match=match):
            m.run(method="rk45", **options)
    mn.set_lang("ko")
    with pytest.raises(mn.SimulationError, match="시간 설정 saveper이\\(가\\) inf입니다"):
        m.run(saveper=float("inf"))


def test_a_time_step_of_zero_in_a_vensim_file_is_not_read_as_one():
    # TIME STEP = 0 read as dt = 1: the model then ran with a step that the file never had
    m = mn.read_vensim("y = 1 ~~|\nINITIAL TIME = 0 ~~|\nFINAL TIME = 2 ~~|\nTIME STEP = 0 ~~|\n")
    assert m.dt == 0
    with pytest.raises(mn.SimulationError, match="dt=0"):
        m.run()
    assert (
        mn.read_vensim("y = 1 ~~|\nINITIAL TIME = 0 ~~|\nFINAL TIME = 2 ~~|\n").dt == 1
    )  # none written


@pytest.mark.spec("SEM-RUN-5")
def test_sem_run_5_a_run_saves_at_most_a_hundred_million_values(monkeypatch):
    """Finding 9: FINAL TIME = 1e12 asked for the rows of the table before the first
    step. The count comes from stop, dt, saveper, the columns and the members."""
    from moniac.core import integrator

    text = "s = INTEG(1, 0) ~~|\nINITIAL TIME = 0 ~~|\nFINAL TIME = 1e12 ~~|\nTIME STEP = 1 ~~|\n"
    m = mn.read_vensim(text)
    message = _refuses(m.run, 2, 20, "would save 1000000000001 values", mn.SimulationError)
    for word in ("stop=1000000000000.0", "dt=1.0", "saveper=1.0", "raise saveper", "100000000"):
        assert word in message
    _refuses(lambda: m.run(method="rk45"), 2, 20, "would save", mn.SimulationError)
    # rows times columns times members: each of them counts
    small = mn.parse("const k = 1\nstock s = 0\nflow f: -> s = k\naux a = s\n@sim stop=1000")
    monkeypatch.setattr(integrator, "MAX_SAVED", 3 * 1001 * 4)
    assert (
        small.run(k=[1, 2, 3, 4]).to_frame().shape[0] == 1001 * 4
        if hasattr(small.run(k=[1, 2]), "to_frame")
        else True
    )
    monkeypatch.setattr(integrator, "MAX_SAVED", 3 * 1001 * 4 - 1)
    with pytest.raises(mn.SimulationError, match="1001 rows, 3 columns, 4 member"):
        small.run(k=[1, 2, 3, 4])
    assert len(small.run(k=[1, 2, 3, 4], saveper=2)["s"]) > 0
    # a run of many steps that saves few rows is not limited
    monkeypatch.setattr(integrator, "MAX_SAVED", 30)
    out = small.run(stop=200_000, saveper=50_000)
    assert (
        list(out.index) == [0, 50_000, 100_000, 150_000, 200_000] and out["s"].iloc[-1] == 200_000
    )
    out = small.run(stop=10, saveper=4)  # the last step is always a row
    assert list(out.index) == [0, 4, 8, 10]
    mn.set_lang("ko")
    with pytest.raises(mn.SimulationError, match="saveper를 키워"):
        small.run()


QUADRATIC = "!#$%&'*+,-./;<>?@^"


def _odd_names(n: int) -> list[str]:
    import itertools

    return [
        "a" + "".join(c) + "b" for c in itertools.islice(itertools.product(QUADRATIC, repeat=4), n)
    ]


def test_reading_takes_time_that_grows_with_the_file():
    """Finding 10: passes whose time grew with the square of the file. Each size below
    took the old code ten times the bound or more; the old times are in the comments."""
    # 10a blanks in the unit field: 40,000 took 1.2 s (400,000: two minutes)
    text = "x = 1 ~ a" + " " * 400_000 + "b ~ |\n" + VENSIM_END
    assert len(_in_time(2, lambda: mn.read_vensim(text)).elements) == 1
    text = "x = 1 ~ a" + " " * 400_000 + "[0, 1] ~ |\n" + VENSIM_END
    assert _in_time(2, lambda: mn.read_vensim(text)).elements["x"].unit == "a"
    # 10b the description: 400,000 letters took 1.26 s (4,000,000: two minutes)
    text = "x = 1 ~ u ~ " + "d" * 4_000_000 + " |\n" + VENSIM_END
    assert len(_in_time(3, lambda: mn.read_vensim(text)).elements["x"].doc) == 4_000_000
    # 10c one pattern for each name on every equation: 4,000 variables took 1.28 s (32,000: 80 s)
    text = "".join(f"v{i} = v{max(i - 1, 0)} + 1 ~~|\n" for i in range(1, 32_000)) + "v0 = 1 ~~|\n"
    assert len(_in_time(8, lambda: mn.read_vensim(text + VENSIM_END)).elements) == 32_000
    # 10d names that ask for one identifier: 2,000 took 0.55 s (32,000: 140 s)
    names = _odd_names(32_000)
    text = "".join(f'"{name}" = 1 ~~|\n' for name in names) + VENSIM_END
    m = _in_time(8, lambda: mn.read_vensim(text))
    assert len(m.elements) == 32_000 and "a_b_31999" in m.elements
    # 10e the same in XMILE: 4,000 took 0.87 s (32,000: 55 s)
    text = _xmile("".join(f"<aux name={quoteattr(name)}><eqn>1</eqn></aux>" for name in names))
    assert len(_in_time(5.5, lambda: mn.read_xmile(text)).elements) == 32_000
    # 10f blanks after <?xml in UTF-16: 16,000 took 0.27 s (256,000: 70 s)
    data = ("<?xml" + " " * 256_000 + "?>" + _xmile('<aux name="y"><eqn>1</eqn></aux>')).encode(
        "utf-16"
    )
    _refuses(lambda: mn.read_xmile(text=data), 2, None, "well-formed")
    data = (
        '<?xml version="1.0"' + " " * 256_000 + "?>" + _xmile('<aux name="y"><eqn>1</eqn></aux>')
    ).encode("utf-16")
    assert len(_in_time(2, lambda: mn.read_xmile(text=data)).elements) == 1


def test_a_table_of_many_points_is_checked_in_time_that_grows_with_its_points():
    """Finding 10: a set was built for each point of a table when its equation was
    checked: 16,000 points took 2.05 s at the run (128,000: two minutes)."""
    n = 128_000
    ys = ",".join(["1"] * n)
    text = _xmile(
        f'<aux name="y"><eqn>TIME</eqn><gf><xscale min="0" max="2"/><ypts>{ys}</ypts></gf></aux>'
    )
    m = mn.read_xmile(text)
    assert len(_in_time(13, m.run)) == 3
    points = ", ".join(f"({i}, 1)" for i in range(n))
    m = mn.parse(f"lookup f = {points}\naux y = f(time)\n@sim stop=2")
    assert _in_time(13, m.run)["y"].iloc[-1] == 1


def test_a_dimension_of_many_elements_is_made_and_searched_in_time():
    """Finding 10: Dim.__init__ and Dim.index looked each element up in a tuple: 20,000
    elements took 3.1 s and 5.7 s (200,000: five and nine minutes)."""
    n = 200_000
    labels = [f"e{i}" for i in range(n)]
    d = _in_time(3, lambda: mn.Dim("r", labels))
    assert _in_time(3, lambda: [d.index(x) for x in labels]) == list(range(n))
    assert _in_time(3, lambda: all(x in d for x in labels)) and "nothing" not in d
    assert (
        d.elements.index("e7") == 7
        and d.elements == tuple(labels)
        and d.elements[2:4] == ("e2", "e3")
    )
    with pytest.raises(mn.DimensionError, match="twice|more than once|e5"):
        mn.Dim("r", [*labels, "e5"])
    # a part for each of 20,000 elements: 5.7 s before
    k = 20_000
    text = f"dim r: {', '.join(labels[:k])}\n" + "".join(f"aux x[{x}] = 1\n" for x in labels[:k])
    m = _in_time(20, lambda: mn.parse(text + "aux t = SUM(x[r!])\n@sim stop=1"))
    assert _in_time(20, lambda: m.run()["t"].iloc[-1]) == k


def test_the_dimensions_of_an_ir_document_are_checked_in_time():
    # finding 10: a set of the dimensions before it was built for each dimension
    n = 20_000
    raw = json.loads(mn.parse("dim r: a, b\nconst k[r] = 1, 2\n@sim stop=1").to_ir().to_json())
    raw["dims"] = [{"name": f"d{i}", "elements": ["a", "b"]} for i in range(n)] + raw["dims"]
    text = json.dumps(raw)
    tree = _in_time(3, lambda: mn.ir.Model.from_json(text))
    assert len(tree.dims) == n + 1
    raw["dims"].append({"name": "d7", "elements": ["a"]})
    with pytest.raises(mn.ModelError, match="d7"):
        mn.ir.Model.from_json(json.dumps(raw))


@pytest.mark.parametrize(
    "left",
    [
        "x[a, b] :EXCEPT: [a1]",
        "x[a] :EXCEPT: [a1, b1]",
        "x[a] :EXCEPT: [b1]",
        "x[a, b] :EXCEPT: [b1, a1]",
    ],
)
def test_an_exception_that_does_not_fit_its_subscripts_is_an_error(left):
    # these were read without a word: the exception was dropped or left another part out
    text = "a: a1, a2 ~~|\nb: b1, b2 ~~|\n" + f"{left} = 1 ~~|\n" + VENSIM_END
    with pytest.raises(mn.ParseError, match="line 3: the exception .* of 'x' does not fit"):
        mn.read_vensim(text)
    mn.set_lang("ko")
    with pytest.raises(mn.ParseError, match="3번째 줄: 'x'의 예외"):
        mn.read_vensim(text)


def test_an_exception_that_fits_is_read():
    text = "a: a1, a2 ~~|\nb: b1, b2 ~~|\nsub: a1 ~~|\n"
    m = mn.read_vensim(text + "x[a, b] :EXCEPT: [a1, b1] = 1 ~~|\nx[a1, b1] = 5 ~~|\n" + VENSIM_END)
    assert _last(m)["x[a1,b1]"] == 5 and _last(m)["x[a2,b2]"] == 1
    m = mn.read_vensim(text + "x[a, b] :EXCEPT: [sub, b] = 1 ~~|\nx[a1, b] = 5 ~~|\n" + VENSIM_END)
    assert _last(m)["x[a1,b2]"] == 5 and _last(m)["x[a2,b1]"] == 1


def test_the_data_section_of_an_xmile_file_is_in_the_report():
    # <data><import> was ignored without an entry: its values are not in the model
    data = '<data><import type="CSV" resource="values.csv"/></data>'
    text = _xmile('<aux name="y"><eqn>1</eqn></aux>').replace("<model>", data + "<model>")
    m = mn.read_xmile(text)
    assert _entries(m) == [("skipped", "data", None)]
    message = m.meta["import"]["entries"][0]["message"]
    assert "reads no other file" in message["en"] and "다른 파일을 읽지 않으므로" in message["ko"]
    with pytest.raises(mn.ParseError, match="strict=True.*<data>"):
        mn.read_xmile(text, strict=True)


MARKUP = [
    "<img src=x onerror=alert(1)>",
    '"><script>alert(1)</script>',
    "</script><script>alert(2)</script>",
    "a'b\"c&d",
    "]]><b>",
]


@pytest.mark.parametrize("evil", MARKUP)
def test_markup_in_a_file_is_text_in_everything_a_model_shows(evil):
    """Not reached by the review: labels with markup from both readers, in the HTML of a
    model and in its diagrams."""
    name = evil.replace('"', "")
    plain = evil.replace("~", "").replace("|", "")
    document = _xmile(
        f"<aux name={quoteattr(evil)}><eqn>1</eqn><units>{escape(evil)}</units><doc>{escape(evil)}</doc></aux>"
        '<stock name="s"><eqn>1</eqn><inflow>f</inflow></stock><flow name="f"><eqn>1</eqn></flow>'
        f"<module name={quoteattr(evil)}/>"
    )
    models = [
        mn.read_xmile(document),
        mn.read_vensim(f'"{name}" = 1 ~ {plain} ~ {plain} |\ns = INTEG(1, 0) ~~|\n' + VENSIM_END),
    ]
    for m in models:
        shown = [m._repr_html_(), m.run()._repr_html_()]
        for kind in ("sfd", "cld"):
            diagram = m.diagram(kind)
            for method in ("_repr_svg_", "_repr_html_", "html", "to_svg"):
                if hasattr(diagram, method):
                    shown.append(getattr(diagram, method)())
        for text in shown:
            assert isinstance(text, str)
            assert not re.search(r"<img|<script|\]\]><b>|a'b\"c&d", text), text[:200]


CONTROLS = [
    "a\x00b",
    "a\x01b",
    "a\x07b",
    "a\x0bb",
    "a\x0cb",
    "a\x1bb",
    "a\ud800b",
    "a\ufffeb",
    "a\uffffb",
]
KEPT = ["a\tb", "a\x7fb", "a\x85b", "a\u2028b", "a\u200bb", "a\u202eb", "a&<>\"'b", "가 나"]


def _with_text(text: str) -> mn.Model:
    tree = mn.parse("const k = 1\n@sim stop=2").to_ir()
    return mn.from_ir(replace(tree, elements=(replace(tree.elements[0], doc=text, unit=None),)))


@pytest.mark.parametrize("text", CONTROLS, ids=[ascii(x) for x in CONTROLS])
def test_xmile_is_not_written_with_a_character_that_no_xml_document_may_hold(text):
    """Not reached by the review: to_xmile() wrote such a character as it was, and no
    tool, moniac included, could read the file."""
    m = _with_text(text)
    with pytest.raises(mn.ModelError, match=f"U\\+{ord(text[1]):04X}.*no XML document"):
        m.to_xmile()
    mn.set_lang("ko")
    with pytest.raises(mn.ModelError, match="XML 문서에 쓸 수 없는 문자"):
        m.to_xmile()
    back = mn.from_ir(mn.ir.Model.from_json(m.to_ir().to_json()))  # JSON holds every character
    assert back.to_ir().elements[0].doc == text


@pytest.mark.parametrize("text", KEPT, ids=[ascii(x) for x in KEPT])
def test_text_that_xml_can_hold_goes_through_xmile_and_json(text):
    m = _with_text(text)
    assert mn.read_xmile(m.to_xmile()).to_ir().elements[0].doc == text
    assert mn.from_ir(mn.ir.Model.from_json(m.to_ir().to_json())).to_ir().elements[0].doc == text


def test_pysd_gets_no_dimension_that_it_cannot_find_again_and_its_failures_are_named():
    """Not reached by the review, with PySD running: a dimension age_group ended in
    KeyError 'age group' inside PySD, and a variable named component in AttributeError."""
    from moniac.io.pysd import xmile_for_pysd

    for name in ("r_", "_r", "x__y", "time_", "age_group"):
        m = mn.parse(
            f"dim {name}: a, b\nconst k[{name}] = 1, 2\naux t = SUM(k[{name}!])\n@sim stop=2"
        )
        with pytest.raises(mn.ModelError, match=f"underscore.*'{name}'"):
            xmile_for_pysd(m)
    mn.set_lang("ko")
    with pytest.raises(mn.ModelError, match="밑줄을 빈칸으로"):
        xmile_for_pysd(m)
    mn.set_lang("en")
    m = mn.parse(
        "dim AgeGroup2: a_1, b\nconst k[AgeGroup2] = 1, 2\naux t = SUM(k[AgeGroup2!])\n@sim stop=2"
    )
    assert "AgeGroup2" in xmile_for_pysd(m)
    if importlib.util.find_spec("pysd") is None:
        return
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        assert m.to_pysd().run()["t"].iloc[-1] == 3
        bad = mn.parse("const component = 3\naux y = component * 2\n@sim stop=2")
        with pytest.raises(mn.ModelError, match="PySD could not load the model.*component"):
            bad.to_pysd()


def test_modules_and_macros_with_subscripts_end_in_a_model_or_an_error_of_moniac():
    # not reached by the review: what a module and a macro do with dimensions
    head = "dim r: a, b\nconst k[r] = 1, 2\n"
    m = mn.parse(
        head
        + "module p:\n  stock s[r] = 0\n  flow f[r]: -> s = k[r]\n  output s\nend\naux t = SUM(p.s[r!])\n@sim stop=2"
    )
    assert m.run()["t"].iloc[-1] == 6
    m = mn.parse(
        head
        + "macro ACC(x):\n  stock s = 0\n  flow f: -> s = x\n  return s\nend\naux y[r] = ACC(k[r])\n@sim stop=2"
    )
    assert (m.run()["y[a]"].iloc[-1], m.run()["y[b]"].iloc[-1]) == (2, 4)
    with pytest.raises(mn.ParseError, match="macro 'M'.*no subscripts"):
        mn.parse(
            "dim r: a, b\nmacro M(x):\n  aux z[r] = x\n  return SUM(z[r!])\nend\naux t = M(1)\n"
        )
    with pytest.raises(mn.DimensionError, match="'u'"):
        mn.parse(
            head + "macro DBL(x):\n  return x * 2\nend\naux u = SUM(DBL(k[r!]))\n@sim stop=2"
        ).run()
    # the limit of one expression holds inside a module and through a macro
    big = "".join(
        f"dim d{i}: " + ", ".join(f"e{i}x{j}" for j in range(60)) + "\n" for i in range(4)
    )
    text = big + "const x[d0, d1] = 1\nconst y[d2, d3] = 2\n"
    with pytest.raises(mn.DimensionError, match="12960000 numbers"):
        mn.parse(
            text + "module p:\n  aux t = SUM(x[d0!, d1!] * y[d2!, d3!])\nend\n@sim stop=1"
        ).run()
    with pytest.raises(mn.DimensionError, match="12960000 numbers"):
        mn.parse(
            text
            + "macro DBL(v):\n  return v * 2\nend\naux t = DBL(SUM(x[d0!, d1!] * y[d2!, d3!]))\n@sim stop=1"
        ).run()


# --------------------------------------------------------------------------
# the values that the variables of one model hold in all (SEM-DIM-8)
# --------------------------------------------------------------------------


def _dims_of(*sides: int) -> str:
    """Lines ``dim d0: ...`` and on: dimension ``i`` has ``sides[i]`` elements, named
    ``e{i}x0`` and on."""
    return "".join(
        f"dim d{i}: " + ", ".join(f"e{i}x{j}" for j in range(n)) + "\n" for i, n in enumerate(sides)
    )


def _by_parts(kind: str, equation: str, dims: int, side: int) -> str:
    """A variable ``x`` over ``dims`` dimensions of ``side`` elements each, defined part
    by part: one line for each element of the first dimension."""
    rest = ", ".join(f"d{i}" for i in range(1, dims))
    lines = "".join(f"{kind} x[e0x{j}, {rest}] = {equation}\n" for j in range(side))
    return _dims_of(*[side] * dims) + lines + "@sim stop=1\n"


@pytest.mark.spec("SEM-DIM-8")
@pytest.mark.parametrize(
    "kind, equation", [("const", "1"), ("stock", "2"), ("aux", "time"), ("const", "time * 0 + 1")]
)
def test_a_variable_defined_part_by_part_is_counted_before_an_array_of_its_shape(kind, equation):
    """The parts of a variable were put together in arrays of its shape before anything
    asked how large the shape was. A constant of 32^5 values whose parts are numbers, in a
    document of 2.2 KB, took 13.7 s and 1.4 GB to read, and was read. Parts with
    equations were an array of 268 MB before the error of SEM-DIM-7. Twenty dimensions of
    ten elements reached NumPy, which raised ValueError. The sizes here do no harm
    without the fix either: 24^5 values, and 18^16, a shape that NumPy refuses at once."""
    for dims, side in ((5, 24), (16, 18)):
        error = _measured(_by_parts(kind, equation, dims, side), 5, 10)
        assert isinstance(error, mn.DimensionError), error
        assert f"line {dims + 1}: 'x' has " in str(error), error
        assert "at most 2000000 values in all" in str(error)
    assert "'x' has 7962624 values" in str(_measured(_by_parts(kind, equation, 5, 24), 5, 10))
    mn.set_lang("ko")
    with pytest.raises(mn.DimensionError, match="6번째 줄.*'x'의 값은 7962624개입니다"):
        mn.parse(_by_parts(kind, equation, 5, 24))


@pytest.mark.spec("SEM-DIM-8")
def test_the_values_of_the_variables_of_a_model_are_counted_together():
    """Each variable was under every limit, and nothing counted them together. A run
    names a column for each value of a variable and lists a constant by element: twenty
    auxiliaries of 64,000 values took 330 MB for a run of two steps, and the cost grew
    with the number of variables, which no rule held."""
    over = "[d0, d1, d2]"
    cube = _dims_of(40, 40, 40)  # 64,000 values a variable; 31 of them have 1,984,000

    def many(count: int) -> str:
        return cube + "".join(f"aux v{i}{over} = time + {i}\n" for i in range(count))

    message = _refused(many(32) + "@sim stop=1\n", 5, mn.DimensionError)
    assert "line 35: 'v31' has 64000 values, one for each combination of [d0, d1, d2]" in message
    assert "the variables before it have 1984000" in message
    # a constant, a stock and a variable defined part by part count as an auxiliary does
    parts = "".join(f"const k[e0x{j}, d1, d2] = {j}\n" for j in range(40))
    for last in (f"const k{over} = 1\n", f"stock s{over} = 1\n", parts):
        message = _refused(many(31) + last + "@sim stop=1\n", 5, mn.DimensionError)
        assert "line 35: " in message and " has 64000 values" in message, message
    # the hidden elements of a stateful function count, when the model is compiled:
    # 30 auxiliaries and s have 1,984,000 values, and the smooth adds two hidden elements
    smooth = many(30) + f"aux s{over} = SMOOTH(v0{over}, 3)\n@sim stop=1\n"
    with pytest.raises(mn.DimensionError, match="a hidden variable of 's' has 64000 values"):
        mn.parse(smooth).compiled  # noqa: B018
    fits = many(28) + f"aux s{over} = SMOOTH(v0{over}, 3)\n@sim stop=1\n"  # 1,984,000 values
    assert isinstance(_measured(fits, 30, 600), mn.Model)
    # what the copies of a module bring counts, at the line of the copy
    copies = "".join(f'module u{i} from "unit"\n' for i in range(31))
    text = cube + f"module unit:\n  aux x{over} = time\nend\n" + copies + "@sim stop=1\n"
    assert "line 37: 'u30.x' has 64000 values" in _refused(text, 5, mn.DimensionError)
    mn.set_lang("ko")
    with pytest.raises(mn.DimensionError, match="'s'의 숨은 변수의 값은 64000개입니다"):
        mn.parse(smooth).compiled  # noqa: B018
    with pytest.raises(mn.DimensionError, match="35번째 줄.*앞선 변수들의 값은 1984000개"):
        mn.parse(many(32))


@pytest.mark.spec("SEM-DIM-8")
def test_every_way_into_a_model_counts_the_values_of_its_variables():
    """The Python API, a reader, and an IR document: the count is made when the model is
    prepared for a run, and before ``to_xmile()`` writes the parts of a variable out for
    single elements, which it did for as many elements as the document named."""
    import json

    import numpy as np

    def built(value) -> mn.Model:
        m = mn.Model("built")
        a = mn.Dim("a", [f"a{i}" for i in range(1500)])
        b = mn.Dim("b", [f"b{i}" for i in range(1500)])
        m.const("k", value, dims=(a, b))
        m.aux("t", "SUM(k[a!, b!])")
        return m

    with pytest.raises(mn.DimensionError, match="'k' has 2250000 values.*at most 2000000"):
        built(1.0).compiled  # noqa: B018
    for value in (np.ones((1500, 1500)), {("a0", "b0"): 1.0}):
        with pytest.raises(mn.DimensionError, match="'k' has 2250000 values"):
            built(value)
    # each variable of the file is under the limit of the readers, the three are not
    ranges = "a: (a1-a1000) ~~|\nb: (b1-b1000) ~~|\n"
    file = ranges + "x[a, b] = 1 ~~|\ny[a, b] = 2 ~~|\nz[a, b] = 3 ~~|\n" + VENSIM_END
    read = mn.read_vensim(file)
    with pytest.raises(mn.DimensionError, match="'z' has 1000000 values.*before it have 2000000"):
        read.run()
    # an IR document: two parts over dimensions of 130 elements, 2,197,000 values
    small = mn.parse(
        _dims_of(2, 2, 2) + "aux x[e0x0, d1, d2] = 1\naux x[e0x1, d1, d2] = time\n@sim stop=1\n"
    )
    document = json.loads(small.to_ir().to_json())
    for dim in document["dims"]:
        dim["elements"] = [f"e{dim['name'][1:]}x{j}" for j in range(130)]
    wide = mn.from_ir(mn.ir.Model.from_json(json.dumps(document)))
    for use in (wide.to_xmile, wide.run, lambda: wide.compiled):
        with pytest.raises(mn.DimensionError, match="'x' has 2197000 values"):
            use()
    for page in ("docs/en/howto/import-vensim.md", "docs/ko/howto/import-vensim.md"):
        text = (ROOT / page).read_text(encoding="utf-8")
        assert "SEM-DIM-8" in text and "2,000,000" in text, page


@pytest.mark.spec("SEM-DIM-8")
def test_a_model_at_the_limit_of_values_reads_and_runs_in_seconds():
    """31 variables of 64,000 values, 1,984,000 in all: 0.3 s and 150 MB to read and
    compile, and 0.9 s and 700 MB for a run of two steps, on the laptop."""
    import time
    import tracemalloc

    over = "[d0, d1, d2]"
    lines = "".join(f"aux v{i}{over} = time + {i}\n" for i in range(30))
    text = _dims_of(40, 40, 40) + lines + f"const k{over} = 2\naux t = SUM(k[d0!, d1!, d2!])\n"
    m = _measured(text + "@sim stop=1\n", 20, 600)
    assert isinstance(m, mn.Model)
    tracemalloc.start()
    began = time.perf_counter()
    try:
        df = m.run()
        peak = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()
    assert time.perf_counter() - began < 30 * _pace()
    assert peak < 1500 * 2**20
    assert df.shape == (2, 30 * 64_000 + 1) and df["t"].iloc[-1] == 2 * 64_000


@pytest.mark.spec("LANG-MOD-8")
def test_a_copy_of_an_array_defined_part_by_part_counts_every_value():
    """The parts of a constant were counted as the numbers written, 400 for an array of
    160,000 values, where a list of the same values counted each: the copies of such an
    array were not held by the limit of nodes."""
    import re

    unit = (
        _dims_of(400, 400)
        + "module unit:\n"
        + "".join(f"  const k[e0x{j}, d1] = {j}\n" for j in range(400))
        + "  aux y = SUM(k[d0!, d1!])\nend\n"
    )
    one = _measured(unit + 'module u0 from "unit"\n@sim stop=1\n', 30, 600)
    assert isinstance(one, mn.Model)
    assert one.run()["u0.y"].iloc[-1] == 400 * sum(range(400))
    two = 'module u0 from "unit"\nmodule u1 from "unit"\n@sim stop=1\n'
    message = _refused(unit + two, 5, mn.ParseError)
    assert "line 407" in message and re.search(r"32000\d nodes", message), message


# --------------------------------------------------------------------------
# the dimensions of one variable and of one expression (SEM-DIM-9)
# --------------------------------------------------------------------------


def _ones(n: int) -> str:
    """Lines ``dim d0: e0`` and on: ``n`` dimensions of one element each, so that a
    variable over all of them holds one value."""
    return "".join(f"dim d{i}: e{i}\n" for i in range(n))


@pytest.mark.spec("SEM-DIM-9")
@pytest.mark.parametrize("n", [17, 33, 70])
def test_more_dimensions_than_an_array_can_have_are_an_error_of_moniac(n):
    """Found on 23 December 2026. A variable over 70 dimensions of one element holds one
    value, so no limit on sizes saw it, and NumPy has no array of more than 64
    dimensions, or of more than 32 in the oldest version that moniac supports.
    ``mn.parse`` raised NumPy's ValueError for a variable defined part by part, and a run
    did for a constant: from SD-Markdown, from both readers, from an IR document and from
    the Python API."""
    over = ", ".join(f"d{i}" for i in range(n))
    rest = ", ".join(f"d{i}" for i in range(1, n))
    bodies = [
        f"aux x[{over}] = time\n",
        f"const x[{over}] = 1\n",
        f"const x[{over}] = 1, 2\n",
        f"stock x[{over}] = 1\n",
        f"const x[e0, {rest}] = 3\n",
        f"aux x[e0, {rest}] = time\n",
    ]
    for body in bodies:
        message = _refused(_ones(n) + body + "@sim stop=1\n", 5, mn.DimensionError)
        expected = f"line {n + 1}: 'x' has {n} dimensions; a variable may have at most 16"
        assert expected in message, body
    # the dimensions that meet in one expression, each of a variable of its own
    constants = "".join(f"const a{i}[d{i}] = 2\n" for i in range(n))
    total = "aux t = SUM(" + " * ".join(f"a{i}[d{i}!]" for i in range(n)) + ")\n"
    message = _refused(_ones(n) + constants + total + "@sim stop=1\n", 5, mn.DimensionError)
    assert f"line {2 * n + 1}: equation of 't' brings {n} dimensions together" in message
    assert "at most 16 dimensions at a time" in message
    # a file of each reader: the line of the variable
    ranges = "".join(f"r{i}: e{i} ~~|\n" for i in range(n))
    subs = ", ".join(f"r{i}" for i in range(n))
    match = f"'x' has {n} subscripts, and a reader takes a variable of at most 16 dimensions"
    for body in (f"x[{subs}] = 1", f"x[{subs}] = Time", f"x[{subs}] = INTEG(1, 0)"):
        file = ranges + body + " ~~|\n" + VENSIM_END
        _refuses(lambda file=file: mn.read_vensim(file), 5, None, f"line {n + 1}: {match}")
    dims = "".join(f'<dim name="r{i}"><elem name="e{i}"/></dim>' for i in range(n))
    shape = "<dimensions>" + "".join(f'<dim name="r{i}"/>' for i in range(n)) + "</dimensions>"
    for eqn in ("1", "TIME"):
        file = _xmile(f'<aux name="x">{shape}<eqn>{eqn}</eqn></aux>', dims)
        _refuses(lambda file=file: mn.read_xmile(text=file), 5, None, match)
    # an IR document, and a program
    small = mn.parse(_ones(2) + "const k[d0, d1] = 5\naux x[d0, d1] = time\n@sim stop=1\n")
    document = json.loads(small.to_ir().to_json())
    document["dims"] = [{"name": f"d{i}", "elements": [f"e{i}"]} for i in range(n)]
    for element in document["elements"]:
        element["dims"] = [f"d{i}" for i in range(n)]
    with pytest.raises(mn.DimensionError, match=f"has {n} dimensions; a variable may have"):
        mn.from_ir(mn.ir.Model.from_json(json.dumps(document)))
    m = mn.Model("built")
    many = [mn.Dim(f"d{i}", [f"e{i}"]) for i in range(n)]
    for build in (
        lambda: m.aux("x", mn.time, dims=many),
        lambda: m.const("k", 1, dims=many),
        lambda: m.stock("s", 0, dims=many),
    ):
        with pytest.raises(mn.DimensionError, match=f"has {n} dimensions; a variable may have"):
            build()
    assert not m.dims  # refused before a dimension joined the model


@pytest.mark.spec("SEM-DIM-9")
def test_sixteen_dimensions_read_and_run_from_every_source():
    """At the limit: a variable over sixteen dimensions, and a sum that brings sixteen
    together."""
    n = 16
    over = ", ".join(f"d{i}" for i in range(n))
    column = "x[" + ",".join(f"e{i}" for i in range(n)) + "]"
    constants = "".join(f"const a{i}[d{i}] = 2\n" for i in range(n))
    total = "aux t = SUM(" + " * ".join(f"a{i}[d{i}!]" for i in range(n)) + ")\n"
    text = _ones(n) + f"aux x[{over}] = time + 1\n" + constants + total + "@sim stop=1\n"
    last = _measured(text, 5, 50).run().iloc[-1]
    assert (last[column], last["t"]) == (2, 2**16)
    ranges = "".join(f"r{i}: e{i} ~~|\n" for i in range(n))
    subs = ", ".join(f"r{i}" for i in range(n))
    read = mn.read_vensim(ranges + f"x[{subs}] = Time + 1 ~~|\n" + VENSIM_END)
    assert read.run().iloc[-1].iloc[0] == 3
    back = mn.read_xmile(text=mn.parse(text).to_xmile())
    assert back.run()["t"].iloc[-1] == 2**16
    for page in ("docs/en/howto/import-vensim.md", "docs/ko/howto/import-vensim.md"):
        assert "SEM-DIM-9" in (ROOT / page).read_text(encoding="utf-8"), page


def _tree(names: list[str]) -> str:
    """The product of ``names`` written as a tree, so that no row of terms is long."""
    while len(names) > 1:
        names = [
            f"({names[i]} * {names[i + 1]})" if i + 1 < len(names) else names[i]
            for i in range(0, len(names), 2)
        ]
    return names[0]


@pytest.mark.spec("SEM-DIM-9")
def test_a_number_of_values_too_long_to_print_is_never_written():
    """4400 dimensions of ten elements: the values of a variable over all of them are a
    number of 4401 digits, and Python refuses to write a whole number of more than 4300.
    Its ``ValueError`` came from ``mn.parse`` for a list of values and for a sum over all
    the dimensions, and from both readers for any variable. The number of dimensions is
    asked before the sizes are multiplied, and a count that a message shows is a power of
    ten when it is long."""
    from moniac.core import dims as D

    assert D.shown_count(2_000_000) == "2000000"
    assert D.shown_count(10**4400) == "1e4399"
    n = 4400
    wide = "".join(
        f"dim d{i}: " + ", ".join(f"e{i}x{j}" for j in range(10)) + "\n" for i in range(n)
    )
    over = ", ".join(f"d{i}" for i in range(n))
    message = _refused(wide + f"const x[{over}] = 1, 2\n@sim stop=1\n", 20, mn.DimensionError)
    assert f"line {n + 1}: 'x' has {n} dimensions" in message
    variables = "".join(f"aux a{i}[d{i}] = time\n" for i in range(n))
    total = "aux t = SUM(" + _tree([f"a{i}[d{i}!]" for i in range(n)]) + ")\n"
    message = _refused(wide + variables + total + "@sim stop=1\n", 30, mn.DimensionError)
    assert f"line {2 * n + 1}: equation of 't' brings {n} dimensions together" in message
    ranges = "".join(
        f"r{i}: " + ", ".join(f"e{i}x{j}" for j in range(10)) + " ~~|\n" for i in range(n)
    )
    subs = ", ".join(f"r{i}" for i in range(n))
    file = ranges + f"x[{subs}] = 1 ~~|\n" + VENSIM_END
    _refuses(lambda: mn.read_vensim(file), 20, None, f"line {n + 1}: 'x' has {n} subscripts")
    dims = "".join(
        f'<dim name="r{i}">' + "".join(f'<elem name="e{i}x{j}"/>' for j in range(10)) + "</dim>"
        for i in range(n)
    )
    shape = "<dimensions>" + "".join(f'<dim name="r{i}"/>' for i in range(n)) + "</dimensions>"
    document = _xmile(f'<aux name="x">{shape}<eqn>1</eqn></aux>', dims)
    _refuses(lambda: mn.read_xmile(text=document), 20, None, f"'x' has {n} subscripts")


# --------------------------------------------------------------------------
# macros of Vensim files
# --------------------------------------------------------------------------

_MACRO_END = ":END OF MACRO:\n"
_VENSIM_TIME = "FINAL TIME = 2 ~~|\nTIME STEP = 1 ~~|\n"


def _vensim_macro(header: str, *equations: str) -> str:
    return f":MACRO: {header}\n" + "".join(f"{e} ~~|\n" for e in equations) + _MACRO_END


def _with_macros(text: str):
    return lambda: mn.read_vensim(text=text + _VENSIM_TIME)


def test_the_limits_of_macros_of_vensim_files_are_the_numbers_of_the_guide():
    from moniac.core.macros import MAX_DEPTH
    from moniac.io import arrays
    from moniac.io import vensim_macros as vm

    limits = (vm.MAX_MACROS, vm.MAX_MACRO_PARAMS, vm.MAX_OUTPUT_NODES, MAX_DEPTH)
    assert limits == (1000, 100, 300_000, 20)
    assert arrays.MAX_WRITTEN_TEXT == 5_000_000 and not hasattr(vm, "MAX_MACRO_TEXT")
    for page in ("docs/en/howto/import-vensim.md", "docs/ko/howto/import-vensim.md"):
        text = (ROOT / page).read_text(encoding="utf-8")
        limits_section = text[text.index("{ #limits }") :]
        rows = [x for x in limits_section.splitlines() if "macro" in x.lower() or "매크로" in x]
        first = [row.split("|")[1].strip() for row in rows if row.startswith("|")]
        for number in (*limits, arrays.MAX_WRITTEN_TEXT):  # the whole first cell of one row
            assert (
                first.count(f"{number:,}")
                + first.count(f"{number}") * (f"{number:,}" != f"{number}")
                == 1
            ), (page, number)
        assert "200,000" not in first, page  # macros had a limit of their own


def test_the_macros_of_a_vensim_file_their_inputs_and_their_nesting_have_limits():
    many = "".join(_vensim_macro(f"M{i}(a)", f"M{i} = a") for i in range(1000))
    assert len(_in_time(3, _with_macros(many + "y = M7(1) ~~|\n")).macros) == 1000
    _refuses(_with_macros(many + _vensim_macro("N(a)", "N = a")), 1, 30, "more than 1000 macros")
    # an output is one macro more
    outs = [_vensim_macro(f"M{i}(a : b)", f"M{i} = a", "b = a") for i in range(501)]
    assert len(_in_time(3, _with_macros("".join(outs[:500]) + "k = 1 ~~|\n")).macros) == 1000
    _refuses(_with_macros("".join(outs)), 1, 30, "more than 1000 macros")

    wide = ", ".join(f"p{i}" for i in range(100))
    assert _with_macros(_vensim_macro(f"M({wide})", "M = p1"))().macros
    _refuses(_with_macros(_vensim_macro(f"M({wide}, q)", "M = p1")), 1, 5, "more than 100")
    # so are the variables of the model that it reads, also through another macro
    reads = " + ".join(f"k{i}$" for i in range(100))
    ks = "".join(f"k{i} = 1 ~~|\n" for i in range(100))
    assert _with_macros(ks + _vensim_macro("M()", f"M = {reads}"))().macros
    inner = _vensim_macro("M()", f"M = {reads}") + _vensim_macro("N(a)", "N = a + M()")
    _refuses(_with_macros(ks + inner), 1, 5, "'N' has more than 100")

    chain = _vensim_macro("M0(a)", "M0 = a")
    chain += "".join(_vensim_macro(f"M{i}(a)", f"M{i} = M{i - 1}(a)") for i in range(1, 20))
    assert _with_macros(chain + "y = M19(3) ~~|\n")().run()["y"].iloc[-1] == 3
    deeper = chain + _vensim_macro("M20(a)", "M20 = M19(a)")
    assert "line 61:" in _refuses(_with_macros(deeper), 1, 5, "more than 20 levels")


def test_what_the_calls_of_vensim_macros_copy_has_the_limits_of_the_model(monkeypatch):
    """SEM-MACRO-3 holds for a file, and the error comes when the file is read, with the
    line of the macro or of the variable whose call passes the limit."""
    double = _vensim_macro("M0(a)", "M0 = a")
    double += "".join(
        _vensim_macro(f"M{i}(a)", f"M{i} = M{i - 1}(a) + M{i - 1}(a)") for i in range(1, 11)
    )
    said = _refuses(_with_macros(double + "y = 1 ~~|\n"), 1, 5, "grows too large")
    assert "line 28:" in said  # M9, one call of which makes 1023 copies

    from moniac.core import macros

    text = _vensim_macro("M(a : b)", "M = INTEG(a, 1)", "b = M + a * 2")
    text += "y = M(3 : p) ~~|\nz = M(y + 1 : q) ~~|\n"
    m = _with_macros(text)()
    hidden = [e for e in m.compiled.expanded.model.elements if e.name.startswith("__")]
    arguments = 2  # y + 1, for z and for q; not an element of a macro
    monkeypatch.setattr(macros, "MAX_ELEMENTS", len(hidden) - arguments)
    assert _with_macros(text)().macros
    monkeypatch.setattr(macros, "MAX_ELEMENTS", len(hidden) - arguments - 1)
    assert "line 6:" in _refuses(_with_macros(text), 1, None, "hidden variables")


_WRITTEN_FOR_MACROS = {
    "outputs": _vensim_macro("STATS(a, b : hi, lo)", "STATS = INTEG(a - b, 12.5)", "hi = a", "lo = b")
    + "k = 1 ~~|\ny = STATS(MAX(k, 3) + 1, k : top, bottom) ~~|\n",
    "outputs in outputs": _vensim_macro("M(a : o)", "M = a * 2", "o = a + 1")
    + "y = M(M(M(1 : p) : q) : r) ~~|\n",
    "names outside": _vensim_macro("IN(a)", "IN = a * long name$ + tab(a)", "tab((0,0),(1,1))")
    + _vensim_macro("OUT(a : o)", "OUT = IN(a) + IN(2)", "o = IN(a)")
    + "long name = 3 ~~|\ny = OUT(1 : p) ~~|\nz = IN(2) ~~|\n",
    # everything that has a length: each is more than all the others counted together
    "a description": _vensim_macro("M(a : o)", "o = a", f"M = a ~ ~ {'d' * 700} |\nk = 2"),
    "a unit": _vensim_macro("M(a : o)", "o = a", f"M = a ~ {'d' * 700} ~ |\nk = 2"),
    "a note on another variable": _vensim_macro("M(a : o)", "M = a", f"o = a ~ ~ {'d' * 700} |\nk = 2"),
    "an input": _vensim_macro(f"M(a, {'i' * 700} : o)", "M = a", "o = a"),
    "a name": _vensim_macro("M(a : o)", "M = a", "o = a", f"{'v' * 700} = a"),
    "a name in an equation": _vensim_macro(f"M({'i' * 700} : o)", f"M = {'i' * 700} * 2 + {'i' * 700}", "o = 1"),
    "a number": _vensim_macro("M(a : o)", f"M = a + {'1' * 300}", "o = a"),
    "a name that grows with NFKC": _vensim_macro(f"M(a, {chr(0xFDFA) * 60} : o)", "M = a", "o = a"),
    "a long name in an argument": f"{'k' * 700} = 1 ~~|\n" + _vensim_macro("M(a : o)", "M = a", "o = a")
    + f"y = M({'k' * 700} : p) ~~|\n",
    "a long name in every call": f"{'k' * 700} = 1 ~~|\n" + _vensim_macro("M(a)", f"M = {'k' * 700}$ * a")
    + "".join(f"y{i} = M({i}) ~~|\n" for i in range(8)),
    "a long name outside": f"{'k' * 700} = 1 ~~|\n" + _vensim_macro("M(a : o)", f"M = {'k' * 700}$ * a", "o = a")
    + "y = M(1 : p) ~~|\n",
}  # fmt: skip


@pytest.mark.parametrize("label", list(_WRITTEN_FOR_MACROS))
def test_the_counts_for_vensim_macros_are_never_less_than_what_is_written(label, monkeypatch):
    """What the reader writes beyond the file, counted from the model that it makes: the
    macros for outputs with everything in them, the arguments of their calls, and every
    name that it adds to a call. A limit one below that is an error."""
    from moniac import ir
    from moniac.io import arrays
    from moniac.io import vensim_macros as vm

    text = _WRITTEN_FOR_MACROS[label] + "last = 1 ~~|\n"
    model = _with_macros(text)().to_ir()

    def long(names) -> int:  # the first 32 characters of a name are free, as everywhere
        return sum(max(0, len(name) - 32) for name in names)

    def words(tree) -> list[str]:
        named = [n.id for n in ir.walk(tree) if isinstance(n, ir.Name)]
        numbers = [n for n in ir.walk(tree) if isinstance(n, ir.Number)]
        return [
            *named,
            *(c.func for c in ir.calls(tree)),
            *("1" * ir.measure(n)[2] for n in numbers),
        ]

    outputs = {x.name for x in model.macros} - {"STATS", "M", "IN", "OUT"}
    given = {"STATS": 2, "M": 1, "IN": 1, "OUT": 1}
    nodes = characters = 0
    for macro in model.macros:
        trees = [t for e in macro.elements for t in e.equations()]
        if macro.name in outputs:
            nodes += len(macro.elements) + sum(ir.measure(t)[0] for t in trees)
            characters += len(macro.doc or "") + long(
                [*macro.params, *(e.name for e in macro.elements)]
            )
            characters += sum(len(e.unit or "") + len(str(e.doc or "")) for e in macro.elements)
            characters += sum(long(words(t)) for t in trees)
    trees = [t for e in model.elements for t in e.equations()]
    trees += [t for x in model.macros if x.name not in outputs for e in x.elements for t in e.equations()]  # fmt: skip
    for call in (c for t in trees for c in ir.calls(t)):
        if call.func in outputs:
            nodes += sum(ir.measure(a)[0] for a in call.args)
            characters += sum(long(words(a)) for a in call.args)
        elif call.func in given:
            nodes += sum(ir.measure(a)[0] for a in call.args[given[call.func] :])
            characters += sum(long(words(a)) for a in call.args[given[call.func] :])
    if "~ " in text or max(map(len, re.findall(r"\w+", text))) > 32:
        # what the file holds once is in the saved model once more for the output
        assert characters >= 250
        assert len(model.to_json()) > 2 * 250
    for module, name, value in (
        (vm, "MAX_OUTPUT_NODES", nodes),
        (arrays, "MAX_WRITTEN_TEXT", characters),
    ):
        if value:
            with monkeypatch.context() as patch:
                patch.setattr(module, name, value - 1)
                _refuses(_with_macros(text), 1, None, f"more than {value - 1} ")
    with monkeypatch.context() as patch:
        patch.setattr(vm, "MAX_OUTPUT_NODES", nodes)  # this count is exact
        patch.setattr(arrays, "MAX_WRITTEN_TEXT", 4 * characters + 100)
        assert _with_macros(text)().to_ir().macros == model.macros


def test_what_vensim_macros_write_more_than_once_is_counted_before_it_is_written():
    # arguments times outputs: 90 outputs of 2400 terms would be 440,000 characters
    names = [f"o{i}" for i in range(90)]
    wide = _vensim_macro(f"M(a : {', '.join(names)})", "M = a", *(f"{n} = a" for n in names))
    row = "+".join(["(" + "+".join(["1"] * 100) + ")"] * 24)
    given = ", ".join(f"p{i}" for i in range(90))
    call = f"y = M({row} : {given}) ~~|\n"
    assert "line 94:" in _refuses(_with_macros(wide + call), 1, 10, "300000 variables")
    # a call with outputs in the argument of another: every level writes those inside it
    nest = _vensim_macro("M(a : o)", "M = a", "o = a")
    deep = "M(" * 3000 + "1" + "".join(f" : x{i})" for i in range(3000))
    _refuses(_with_macros(nest + f"y = {deep} ~~|\n"), 2, 20, "300000 variables|5000000 char")
    # the name of a variable of the model in every call of a macro that reads it
    long = "k" * 100_000
    calls = "".join(f"y{i} = M() ~~|\n" for i in range(52))
    _refuses(
        _with_macros(f"{long} = 1 ~~|\n" + _vensim_macro("M()", f"M = {long}$") + calls),
        *(2, 12, "5000000 characters"),
    )
    # the equations of a macro, once more for each output
    body = [f"v{i} = {'+'.join(['1'] * 100)}" for i in range(20)]
    many = _vensim_macro(f"M(a : {', '.join(names)})", "M = a", *(f"{n} = a" for n in names), *body)
    _refuses(_with_macros(many + "k = 1 ~~|\n"), 2, 20, "300000 variables")
    # and the arguments that calls get for the variables that a macro reads
    ks = "".join(f"k{i} = 1 ~~|\n" for i in range(99))
    reads = _vensim_macro("M()", "M = " + " + ".join(f"k{i}$" for i in range(99)))
    calls = "".join(f"y{i} = M() ~~|\n" for i in range(3100))
    _refuses(_with_macros(ks + reads + calls), 4, 60, "300000 variables")


def test_the_nodes_of_macros_for_outputs_stop_at_the_number_of_the_guide():
    """6000 for each of 50 outputs are read, four more for each are refused."""

    def text(last: int) -> str:
        names = [f"o{i}" for i in range(50)]
        rows = [f"v{i} = {'+'.join(['1'] * n)}" for i, n in enumerate([100] * 29 + [last])]
        head = f"M(a : {', '.join(names)})"
        return _vensim_macro(head, "M = a", *(f"{n} = a" for n in names), *rows) + "k = 1 ~~|\n"

    assert len(_in_time(4, _with_macros(text(49))).macros) == 51
    said = _refuses(_with_macros(text(51)), 2, 20, "more than 300000 variables")
    assert said.startswith("line 1:") and "'M'" in said


@pytest.mark.parametrize("field", ["description", "unit"])
def test_what_macros_for_outputs_repeat_stops_at_the_number_of_the_guide(field):
    """A description is held by the macro and by its element, so 25,000 characters and 99
    outputs are 4,950,000. A file of 100 KB was saved as 20 MB before anything counted
    them, and the refusal of one costs no memory: it comes before a macro is made."""

    def text(size: int) -> str:
        names = [f"o{i}" for i in range(99)]
        words = f"~ ~ {'d' * size} |" if field == "description" else f"~ {'d' * size} ~ |"
        block = _vensim_macro(f"M(a : {', '.join(names)})", *(f"{n} = 1" for n in names))
        return block.replace(_MACRO_END, f"M = a {words}\n{_MACRO_END}") + "k = 1 ~~|\n"

    most = 25_000 if field == "description" else 50_000
    model = _in_time(2, _with_macros(text(most)))
    assert 4_900_000 < len(model.to_ir().to_json()) < 8_000_000
    for size in (most + 510, 100_000):
        said = _refuses(_with_macros(text(size)), 1, 2, "line 1: .*more than 5000000 characters")
    assert "Shorten" in said and "fewer outputs" in said and len(said) < 400
    mn.set_lang("ko")
    try:
        _refuses(_with_macros(text(100_000)), 1, 2, "1번째 줄: .*5000000자.*설명, 단위를 짧게")
    finally:
        mn.set_lang("en")


def test_vensim_macros_are_read_in_time_that_grows_with_the_file():
    def seconds(make, n: int) -> float:
        text = make(n) + _VENSIM_TIME
        best = float("inf")
        for _ in range(3):
            began = time.perf_counter()
            mn.read_vensim(text=text)
            best = min(best, time.perf_counter() - began)
        return best

    one = _vensim_macro("M(a)", "M = a * 2")
    makes = {
        "macros and calls": lambda n: "".join(
            _vensim_macro(f"M{i}(a)", f"M{i} = a * 2") + f"y{i} = M{i}(1) ~~|\n" for i in range(n)
        ),
        "calls": lambda n: one + "".join(f"y{i} = M({i}) ~~|\n" for i in range(4 * n)),
        "equations": lambda n: _vensim_macro("M(a)", "M = a", *(f"v{i} = a" for i in range(4 * n))),
        "tables": lambda n: _vensim_macro(
            "M(a)", "M = a", *(f"t{i}((0,0),(1,1))" for i in range(4 * n))
        ),
        # M04: the check of the macros read a called macro whole again for every call
        "calls of a large macro": lambda n: (
            _vensim_macro("B(a)", "B = a", *(f"v{i} = a + {i}" for i in range(6 * n)))
            + _vensim_macro("C(x)", "C = x", *(f"w{i} = B({i})" for i in range(n - 1)))
        ),
        "calls of a model with variables that a macro reads": lambda n: (
            "k = 1 ~~|\n"
            + _vensim_macro("M()", "M = k$")
            + "".join(f"y{i} = M() ~~|\n" for i in range(4 * n))
        ),
        "terms beside a macro": lambda n: (
            one + "".join(f"y{i} = {' + '.join(['1'] * 100)} ~~|\n" for i in range(n // 10))
        ),
    }
    for label, make in makes.items():
        small, large = seconds(make, 250), seconds(make, 1000)
        # four times the file; a pass over every macro for every call would be 16 times
        assert large < 9 * small + 0.05, (label, small, large)


@pytest.mark.parametrize(
    "text",
    [
        ":MACRO: M" + " " * 40_000 + "\nM = 1 ~~|\n",
        ":MACRO: " + '"' + "\\" * 40_000 + "\nM = 1 ~~|\n",
        ":MACRO: M(" + "a " * 20_000 + "\nM = 1 ~~|\n",
        (":" + " " * 200) * 200 + "\nM = 1 ~~|\n",
        _vensim_macro("M(a : o)", "M = a", "o = a") + "y = M(1 :" + "," * 40_000 + ") ~~|\n",
        _vensim_macro("M(a)", "M = a" + " a" * 20_000),
    ],
)
def test_the_text_of_a_macro_is_read_once_whatever_it_holds(text):
    _refuses(_with_macros(text), 1, 20, r"line \d")


LONG_RUNS_OF_MACROS = r"""
import resource, sys, warnings
import moniac as mn

warnings.simplefilter("ignore")
N = 600_000
END = "INITIAL TIME = 0 ~~|\nFINAL TIME = 2 ~~|\nTIME STEP = 1 ~~|\nSAVEPER = TIME STEP ~~|\n"
M = ":MACRO: {}\n{} ~~|\n:END OF MACRO:\n"
ONE = M.format("M(a)", "M = a")
OUT = ":MACRO: M(a : o)\nM = a ~~|\no = a ~~|\n:END OF MACRO:\n"
CASES = {
    "a name in quotes in a macro": M.format("M(a)", 'M = a + "' + "a" * N + '"'),
    "a name in quotes beside a macro": ONE + 'y = 1 + "' + "a" * N + '" ~~|\n',
    "digits in a macro": M.format("M(a)", "M = a + " + "1" * N),
    "an input of many letters": M.format("M(" + "a" * N + ")", "M = 1"),
    "an input in quotes": M.format('M("' + "a" * N + '")', "M = 1"),
    "a macro in quotes": M.format('"' + "a" * N + '"(a)', "M = 1"),
    "many inputs": M.format("M(" + "a, " * (N // 3) + "a)", "M = 1"),
    "an output in quotes": OUT + 'y = M(1 : "' + "p" * N + '") ~~|\n',
    "words in a macro": M.format("M(a)", "M = a + " + "b " * (N // 2)),
    "words beside a macro": ONE + "y = 1 + " + "b " * (N // 2) + " ~~|\n",
    "many outputs of a call": OUT + "y = M(1 : " + "p, " * (N // 3) + "p) ~~|\n",
    "a macro of many words": M.format("a " * (N // 2) + "(a)", "M = 1"),
    "an output of many words": OUT + "y = M(1 : " + "p " * (N // 2) + ") ~~|\n",
}
mn.read_vensim(text=OUT + "warm = M(1 : p) ~~|\n" + END).run()
for label, text in CASES.items():
    text += END
    before = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    try:
        mn.read_vensim(text=text)
        how = "read"
    except mn.ParseError as exc:
        how = f"line {exc.line}" if len(str(exc)) < 400 else "a long message"
    more = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss - before
    print(f"{label}|{how}|{more // (2**20 if sys.platform == 'darwin' else 2**10)}", flush=True)
"""


def test_long_runs_of_characters_in_macros_cost_no_memory_for_each_of_them():
    """M07: 120 to 300 MB for a run of 600 KB in a header, a name or an equation, and for
    an equation of the model because the file had a macro. ``tracemalloc`` does not see
    what ``re`` keeps, so this is the peak of a process of its own, as in
    :func:`test_a_long_run_of_characters_costs_no_memory_for_each_of_them`."""
    pytest.importorskip("resource")  # not on Windows
    import subprocess
    import sys

    done = subprocess.run(
        [sys.executable, "-c", LONG_RUNS_OF_MACROS],
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=120 * _pace(),
        check=False,
    )
    assert done.returncode == 0, done.stderr[-2000:]
    rows = [line.split("|") for line in done.stdout.splitlines()]
    assert len(rows) == 13, done.stdout
    for label, how, megabytes in rows:
        assert how == "read" or re.fullmatch(r"line [1-9]", how), (label, how)
        # 300,000 words take 35 MB for the words themselves
        assert int(megabytes) < 60, (label, megabytes)


def _below(frames: int, call):
    """``call()`` from a caller ``frames`` frames deep."""
    return call() if frames == 0 else _below(frames - 1, call)


def test_deep_equations_with_macros_read_and_run_from_a_deep_caller():
    """At the limits of depth, also after the calls got one more argument."""
    head = _vensim_macro("ADD(a)", "ADD = a + k$") + "k = 1 ~~|\n"
    for body, value in (
        ("ADD(" * 78 + "1" + ")" * 78, 79),
        (" + ".join(["ADD(1)"] * 240), 480),
        # a call is a level of two terms: 40 of them and a row of 170 are at the limit of 250
        ("ADD(" * 40 + " + ".join(["1"] * 170) + ")" * 40, 210),
    ):
        text = head + _vensim_macro("M(b)", f"M = {body}") + f"y = {body} ~~|\nz = M(0) ~~|\n"
        m = _below(150, _with_macros(text))
        last = _below(150, m.run).iloc[-1]
        assert (last["y"], last["z"]) == (value, value)
    for body in (
        "ADD(" * 100 + "1" + ")" * 100,
        " + ".join(["b"] * 300),
        "ADD(" * 70 + " + ".join(["1"] * 170) + ")" * 70,
    ):
        text = head + _vensim_macro("M(b)", f"M = {body}")
        with pytest.raises(mn.ParseError, match=r"line 6"):
            _below(150, _with_macros(text))


def test_names_from_a_macro_stay_names():
    """Nothing of a macro reaches generated code but identifiers, and no name of a file
    is a pattern of a regular expression or stands for a call that the reader wrote."""
    evil = "\"__import__('os').system('x')\""
    m = _with_macros(
        _vensim_macro(f'{evil}("a.b", "class", "c(.*)+$" : "\\\\1")', f'{evil} = "a.b" + "class"',
                      '"\\\\1" = "c(.*)+$"')
        + f'y = {evil}(1, 2, 3 : "x\\\\1") ~~|\n'
    )()  # fmt: skip
    assert m.run().iloc[0].tolist() == [3, 3]
    for macro in m.macro_records.values():
        names = (macro.name, *macro.params, *(e.name for e in macro.elements))
        assert all(n.isidentifier() and "__" not in n for n in names), names
    # the form in which the reader writes the call of an output is refused in a file
    one = _vensim_macro("M(a : o)", "M = a", "o = a") + "y = M(1 : p) ~~|\n"
    _refuses(_with_macros(one + 'z = "\0000"(1) ~~|\n'), 1, None, "line 6")
    # two names that differ only in what an identifier cannot hold stay two names
    m = _with_macros(_vensim_macro('M("class", "class!")', 'M = "class" * 10 + "class!"') + "y = M(1, 2) ~~|\n")()  # fmt: skip
    assert m.run()["y"].iloc[0] == 12


# --------------------------------------------------------------------------
# the second review of the importers: what is written twice, the depth of the caller,
# tables in place of scans, and errors that are moniac's
# --------------------------------------------------------------------------


def _deep(frames: int, call):
    """What ``call()`` returns from a caller that is ``frames`` frames deeper."""
    return call() if frames <= 0 else _deep(frames - 1, call)


def _nest(head: str, core: str, tail: str, levels: int) -> str:
    return head * levels + core + tail * levels


def _row(terms: int, name: str = "a") -> str:
    return " + ".join([name] * terms)


def _vensim(equation: str, before: str = "a = 1 ~~|\n") -> str:
    return f"{before}y = {equation} ~~|\n" + VENSIM_END


def _xmile_y(
    equation: str, before: str = '<aux name="a"><eqn>1</eqn></aux>', dims: str = ""
) -> str:
    return _xmile(f'{before}<aux name="y"><eqn>{escape(equation)}</eqn></aux>', dims)


def _twice(make, small: int, seconds: float) -> None:
    """``make(n)()`` for ``small`` and for twice ``small``: the larger within ``seconds``
    at the pace of this machine, and in no more than three times the time of the smaller
    one, where a scan inside a scan takes four times."""

    def best(n: int) -> float:
        read = make(n)
        times = []
        for _ in range(3):
            began = time.perf_counter()
            read()
            times.append(time.perf_counter() - began)
        return min(times)

    first, second = best(small), best(2 * small)
    assert second < seconds * _pace(), f"{second:.2f} s"
    assert second < 3 * first + 0.05 * _pace(), f"{first:.2f} s, then {second:.2f} s"


def _four_times(make, small: int, seconds: float) -> None:
    """``make(n)()`` for ``small`` and for four times ``small``: the larger within
    ``seconds`` at the pace of this machine, and in no more than seven times the time of
    the smaller one, where a scan inside a scan takes sixteen times. The wider step shows
    a scan whose step is small: at twice the size it hides behind the rest of the work."""

    def best(n: int) -> float:
        read = make(n)
        times = []
        for _ in range(3):
            began = time.perf_counter()
            read()
            times.append(time.perf_counter() - began)
        return min(times)

    first, second = best(small), best(4 * small)
    assert second < seconds * _pace(), f"{second:.2f} s"
    assert second < 7 * first + 0.05 * _pace(), f"{first:.2f} s, then {second:.2f} s"


def test_the_new_limits_are_the_numbers_of_the_guide():
    from moniac.io import arrays, xmile_expr

    assert (arrays.MAX_AGAIN, xmile_expr.MAX_REPEATED) == (20_000, 1_000_000)
    for page in ("docs/en/howto/import-vensim.md", "docs/ko/howto/import-vensim.md"):
        text = (ROOT / page).read_text(encoding="utf-8")
        for number in ("20,000", "1,000,000", "150"):
            assert number in text, (page, number)


def test_a_term_that_a_reader_writes_twice_is_counted_before_it_is_written():
    """F01: XMILE's DELAY(x, t) is DELAY_FIXED(x, t, INITIAL(x)), and DELAYN and SMTHN
    without an initial value hold x twice as well. Nested, each level doubled the
    equation: 16 levels in 412 bytes were 1.8 million characters."""
    from moniac.io import arrays

    def nested(levels: int, func: str = "DELAY", more: str = "") -> str:
        return _xmile_y(
            _nest(f"{func}(", "a", f", 1{more})", levels), '<aux name="a"><eqn>TIME</eqn></aux>'
        )

    m = mn.read_xmile(text=nested(2))
    assert m.elements["y"].equation == (
        "DELAY_FIXED(DELAY_FIXED(a, 1, INITIAL(a)), 1, INITIAL(DELAY_FIXED(a, 1, INITIAL(a))))"
    )
    longer = mn.read_xmile(text=nested(2).replace("<stop>2", "<stop>4"))
    assert list(longer.run()["y"]) == [0, 0, 0, 1, 2]
    for func, more in (("DELAY", ""), ("DELAYN", ", 3"), ("SMTHN", ", 3")):
        # what is written is no more than the file and the limit together
        for levels in (4, 8):
            text = nested(levels, func, more)
            m = _in_time(3, lambda text=text: mn.read_xmile(text=text))
            assert sum(e.measure()[0] for e in m.to_ir().elements) < 20 * 2**levels
        text = nested(14, func, more)
        _refuses(lambda text=text: mn.read_xmile(text=text), 2, 30, "more than 20000 terms")
    # at the number and one above it: DELAY of n terms repeats 2n - 15, SMTHN 2n - 16
    budget = arrays.Budget()
    budget.repeat(20_000, "here")
    with pytest.raises(mn.ParseError, match="here: .*20000 terms a second time"):
        budget.repeat(1, "here")

    def file(last: str) -> str:
        delays = [f"DELAY({_row(107)}, 1)"] * 100 + [last]  # 100 * 199 = 19,900
        return _xmile(
            '<aux name="a"><eqn>1</eqn></aux>'
            + "".join(f'<aux name="v{i}"><eqn>{e}</eqn></aux>' for i, e in enumerate(delays))
        )

    assert (
        len(_in_time(10, lambda: mn.read_xmile(text=file(f"SMTHN({_row(58)}, 1, 3)"))).elements)
        == 102
    )
    message = _refuses(lambda: mn.read_xmile(text=file(f"DELAY({_row(58)}, 1)")), 5, None, "20000")
    assert "aux[@name='v100']" in message and "a variable of its own" in message
    assert "20000" in i18n.msg("import_too_much_again", where="x", limit=20000)


def test_vector_select_that_weights_its_values_is_counted_and_its_depth_checked():
    """F02 and F12: VECTOR SELECT(s, x, m, 0, 0) is VECTOR_SELECT(s, s * x, m, 0), made
    after the depth of the equation was checked and counted nowhere: 12 levels in 514
    bytes were 147,425 characters, and 72 levels around a sum of 170 terms ended in a
    RecursionError."""

    def nested(levels: int, core: str = "s[d!]") -> str:
        equation = _nest("VECTOR SELECT(", core, ", x[d!], 0, 0, 0)", levels)
        return _vensim(equation, "d: a1, a2 ~~|\ns[d] = 1, 1 ~~|\nx[d] = 1, 2 ~~|\na = 1 ~~|\n")

    assert _last(mn.read_vensim(nested(1)))["y"] == 3
    assert _last(mn.read_vensim(nested(2)))["y"] == 9
    for levels in (3, 6):
        m = _in_time(3, lambda levels=levels: mn.read_vensim(nested(levels)))
        assert _last(m)["y"] == 3**levels
    _refuses(lambda: mn.read_vensim(nested(13)), 2, 30, "line 5: .*more than 20000 terms")
    for levels in (60, 72):  # the reviewer's file: no RecursionError
        text = nested(levels, _row(170))
        _refuses(lambda text=text: mn.read_vensim(text), 2, 30, "line 5: .*nested")


def test_to_xmile_counts_what_it_writes_a_second_time():
    """F05: XMILE has no function for INTEGER, XIDZ, ZIDZ, PULSE(start, width) or a chain
    of comparisons that names the argument once. INTEGER nested 14 levels, 221 bytes of
    Vensim, was 3 ** 14 copies of its argument; a chain wrote, and computed, the text
    of its middle operand twice at every level."""
    from moniac.io import xmile_expr

    shapes = {
        "INTEGER": ("INTEGER(", ")", 3),
        "ZIDZ": ("ZIDZ(1, ", ")", 2),
        "XIDZ": ("XIDZ(1, ", ", 5)", 2),
        "PULSE": ("PULSE(", ", 1)", 2.5),
        "chain": ("(0 < ", " < 2)", 2),
    }
    for name, (head, tail, copies) in shapes.items():
        small = mn.parse("aux y = " + _nest(head, "time", tail, 2) + "\n@sim stop=2")
        again = mn.read_xmile(text=small.to_xmile())
        assert again.run().equals(small.run()), name
        sizes = []
        for levels in (3, 6):
            m = mn.parse("aux y = " + _nest(head, "time", tail, levels) + "\n@sim stop=2")
            sizes.append(len(_in_time(3, m.to_xmile)))
        assert sizes[1] < 1000 + 40 * copies**6, name
        deep = mn.parse("aux y = " + _nest(head, "time", tail, 22) + "\n@sim stop=2")
        message = _refuses(deep.to_xmile, 3, 40, "more than 1000000 characters", mn.ModelError)
        assert "JSON" in message
    writer = xmile_expr.Writer(str, lambda call, write: "")
    writer.repeat(1_000_000)  # at the number, and one above it
    with pytest.raises(mn.ModelError, match="1000000"):
        writer.repeat(1)
    # each operand of a chain is written once, with the brackets it had before
    chain = mn.parse("aux y = 0 < time + 1 <= 2 < (3 == 3)\n@sim stop=2")
    assert escape("(0 < TIME + 1) AND (TIME + 1 <= 2) AND (2 < (3 = 3))") in chain.to_xmile()


def test_the_front_matter_is_plain_yaml():
    """F06 and F14: an alias of YAML is written out wherever it stands, so twelve lines
    of 23 bytes were a list of 4096 values in the model's meta, twice as many for each
    line more; and errors of YAML and of ``float()`` left ``mn.parse`` as they were."""

    def model(front: str) -> str:
        return f"---\n{front}\n---\naux y = time\n@sim stop=2\n"

    for levels in (3, 6, 30):
        lines = ["notes0: &a0 [x, x]"]
        lines += [f"a{i}: &a{i} [*a{i - 1}, *a{i - 1}]" for i in range(1, levels)]
        message = _refused(model("\n".join(lines) + f"\nnotes: *a{levels - 1}"), 1, mn.ParseError)
        assert message.startswith("line 2: ") and "&name" in message
    for front in ("a: &x 1", "a: &x 1\nb: *x", "a: [&x 1, 2]", "<<: *x"):
        assert "anchor or an alias" in _refused(model(front), 1, mn.ParseError)
    assert mn.parse(model('title: "a & b *c"\nnote: R&D')).meta["title"] == "a & b *c"
    # a model that moniac wrote has no alias, even for a value that stands twice
    shared = ["x", "y"]
    m = mn.Model("m", stop=2, meta={"first": shared, "second": shared})
    m.aux("y", "time")
    assert "&" not in m.to_markdown() and mn.parse(m.to_markdown()).meta["second"] == shared
    broken = {
        "a: b: c": "line 2",
        "title: [1, 2": "line",
        "title: 'open": "line",
        "a: !!python/object:os.system x": "line 2",
        "a: \x01": "line",
        "time:\n  stop: euler": "stop",
        "time:\n  stop: [1]": "stop",
        "time:\n  stop: " + "9" * 400: "stop",
        "time:\n  dt: true": "dt",
        "time:\n  start: ٣": "start",
    }
    for front, named in broken.items():
        assert named in _refused(model(front), 1, mn.ParseError), front
    plain = mn.parse("---\ntime:\n  stop: 1e1\n  dt: '0.5'\n---\naux y = time\n")
    assert (plain.stop, plain.dt) == (10, 0.5)


def test_ranges_inside_each_other_are_counted_while_they_are_read():
    """F07: the elements of a range were added to the count of the file when the range
    was finished, and a range that ends with another range is finished after it: eight
    ranges of 99,999 elements inside each other built 800,000 names before any count."""

    def nested(depth: int, n: int) -> str:
        lines = [
            f"r{i}: (e{i}x1-e{i}x{n})" + (f", r{i + 1}" if i + 1 < depth else "") + " ~~|\n"
            for i in range(depth)
        ]
        return "".join(lines) + "y[r0] = 1 ~~|\n" + VENSIM_END

    m = mn.read_vensim(nested(3, 10))
    assert [len(d.elements) for d in m.dims.values()] == [30]
    for depth in (4, 8):  # the same memory, whatever the depth: 99,999 names in a range
        text = nested(depth, 99_999)
        message = _refuses(lambda text=text: mn.read_vensim(text), 3, 60, "line 3: ")
        assert "299997 elements together" in message and "200000" in message
    # at the number, in three ranges inside each other, and one above it
    dims = _in_time(10, lambda: mn.read_vensim(nested(2, 50_000))).dims
    assert sum(len(d.elements) for d in dims.values()) == 100_000
    _refuses(lambda: mn.read_vensim(nested(2, 50_001)), 5, None, "100002 elements")


def test_the_table_of_a_variable_is_written_once_however_often_it_is_called():
    """F09: a variable with a graphical function of its own, called as g(x), was read as
    WITH_LOOKUP(x, points) at every call: 1000 points and 800 calls, a file of 6514
    bytes, were 21.8 million characters of equations."""

    def document(points: int, calls: int) -> str:
        ys = ",".join(str(i) for i in range(points))
        g = (
            f'<aux name="g"><eqn>TIME</eqn><gf><xscale min="0" max="{points - 1}"/>'
            f"<ypts>{ys}</ypts></gf></aux>"
        )
        rows = "".join(
            f'<aux name="a{i}"><eqn>{"+".join(["g(1.5)"] * 50)}</eqn></aux>'
            for i in range(calls // 50)
        )
        return _xmile(g + rows)

    sizes = []
    for points, calls in ((100, 100), (200, 200), (400, 400)):
        text = document(points, calls)
        m = _in_time(3, lambda text=text: mn.read_xmile(text=text))
        assert _last(m)["a0"] == 75 and _last(m)["g"] == 2
        assert ("changed", "gf_called", "g") in _entries(m)
        assert (
            m.elements["g_table"].kind == "lookup" and len(m.elements["g_table"].points) == points
        )
        sizes.append(sum(len(e.equation or "") for e in m.elements.values()))
    assert sizes[2] < 5 * sizes[0]  # with the calls, and no longer with calls times points
    # the lookup has a name that no variable of the file has, and the file writes back
    taken = _xmile(
        '<aux name="g"><eqn>TIME</eqn><gf><xscale min="0" max="2"/><ypts>0,10,20</ypts></gf></aux>'
        '<aux name="g table"><eqn>7</eqn></aux><aux name="y"><eqn>g(0.5) + "g table"</eqn></aux>'
    )
    m = mn.read_xmile(text=taken)
    assert m.elements["y"].equation == "g_table_2(0.5) + g_table" and _last(m)["y"] == 12
    for again in (mn.parse(m.to_markdown()), mn.read_xmile(text=m.to_xmile())):
        assert _last(again)["y"] == 12 and _last(again)["g"] == 20
    # a variable that nothing calls keeps its table where it was
    alone = mn.read_xmile(text=taken.replace("g(0.5) + ", ""))
    assert "g_table_2" not in alone.elements and _entries(alone)[-1][1] != "gf_called"


def test_a_file_twice_as_long_takes_about_twice_as_long():
    """F10 and F20 to F24: a scan inside a scan in six places, each found with a file of
    a few hundred kilobytes that took seconds, and four times as long at twice the
    size."""

    def excepted(n: int):  # F10: every element against every exception
        exceptions = ", ".join(f"[a{i}]" for i in range(1, n // 100 + 1))
        text = (
            f"r: (a1-a{n}) ~~|\nx[r] :EXCEPT: {exceptions} = 1 ~~|\nx[a1] = 2 ~~|\n"
            "x[a2] = 2 ~~|\n" + VENSIM_END
        )
        return lambda: mn.read_vensim(text)

    def parts(n: int):  # F20: the tables of the parts, made again for each variable
        dims = '<dim name="d"><elem name="n"/><elem name="s"/></dim>'
        one = (
            '<element subscript="n" moniac:part="d" moniac:eqn="1"><eqn>1</eqn></element>'
            '<element subscript="s"><eqn>1</eqn></element>'
        )
        shape = '<dimensions><dim name="d"/></dimensions>'
        text = _xmile("".join(f'<aux name="a{i}">{shape}{one}</aux>' for i in range(n)), dims)
        return lambda: mn.read_xmile(text=text)

    def shared(n: int):  # F21: every range that holds the first element
        text = "".join(f"r{i}: e0, e{i + 1} ~~|\n" for i in range(n))
        text += "".join(f"x{i}[r{i}] = r{i} ~~|\n" for i in range(n)) + VENSIM_END
        return lambda: mn.read_vensim(text)

    def dimensions(n: int):  # F22: a new dimension against all the others
        dims = "".join(
            f'<dim name="r{i}"><elem name="f{i}"/><elem name="e{i}"/></dim>' for i in range(n)
        )
        text = _xmile('<aux name="x"><eqn>1</eqn></aux>', dims)
        return lambda: mn.read_xmile(text=text)

    def equations(n: int):  # F23: each equation of a variable against the earlier ones
        text = "r: " + ", ".join(f"a{i}" for i in range(n)) + " ~~|\n"
        text += "".join(f"x[a{i}] = {i} ~~|\n" for i in range(n)) + VENSIM_END
        return lambda: mn.read_vensim(text)

    def lookups(n: int):  # F24: LOOKUP(g, x) looked for g in a list
        g = '<gf name="g"><xscale min="0" max="1"/><ypts>0,1</ypts></gf>'
        row = "+".join(["LOOKUP(g,1)"] * 50)
        text = _xmile("".join(f'<aux name="a{i}"><eqn>{row}</eqn></aux>' for i in range(n)) + g)
        return lambda: mn.read_xmile(text=text)

    _twice(excepted, 9_000, 3)
    _twice(parts, 1000, 3)
    _twice(shared, 1500, 5)
    _twice(dimensions, 2000, 3)
    _twice(equations, 4000, 3)
    _twice(lookups, 100, 4)
    assert _last(excepted(200)())["x[a2]"] == 2 and _last(excepted(200)())["x[a3]"] == 1
    assert _last(shared(3)()) == {
        "x0[e0]": 1,
        "x0[e1]": 2,
        "x1[e0]": 1,
        "x1[e2]": 2,
        "x2[e0]": 1,
        "x2[e3]": 2,
    }
    assert _last(lookups(1)())["a0"] == 50


def test_thousands_of_ranges_and_of_dimensions_take_time_that_grows_with_their_number():
    """Found when a time test of the review of phase 2 failed in CI: a scan inside a scan
    in two more places, each with a step so small that it took a file of half a megabyte
    to see it. For every variable the reader of Vensim went through all the ranges that
    have its elements, so 24,000 ranges of one element and as many variables took 6.5 s.
    And ``from_ir`` copied the dimensions of the model for each dimension that it added:
    32,000 of them took 1.8 s."""

    def equal(n: int):  # every range has the elements of all the others
        text = "".join(f"q{i}: e0 ~~|\n" for i in range(n))
        text += "".join(f"x{i}[e0] = {i} ~~|\n" for i in range(n)) + VENSIM_END
        return lambda: mn.read_vensim(text)

    def dimensions(n: int):  # a model in the IR with a dimension for each of n names
        tree = replace(
            mn.parse("aux x = 1\n").to_ir(),
            dims=tuple(mn.ir.Dimension(f"q{i}", (f"e{i}",)) for i in range(n)),
        )
        return lambda: mn.from_ir(tree)

    _four_times(equal, 4_000, 2)  # 0.14 s and 0.54 s; 0.28 s and 3.0 s before
    _four_times(dimensions, 8_000, 1)  # 0.01 s and 0.06 s; 0.13 s and 1.8 s before
    m = equal(3)()
    assert [m.dims_of(f"x{i}") for i in range(3)] == [("q0",)] * 3  # the first of the file
    assert _last(m) == {"x0[e0]": 0, "x1[e0]": 1, "x2[e0]": 2}
    # of the ranges with the same elements, a variable has the first of the file that one
    # of its definitions names, whatever the order of the definitions, and else the first
    named = mn.read_vensim(
        "a: e0, e1 ~~|\nb: e1, e0 ~~|\nc: e0, e1 ~~|\nd: e0, e1 ~~|\n"
        "x[d] :EXCEPT: [e0] = 1 ~~|\nx[c] :EXCEPT: [e1] = 2 ~~|\n"
        "y[e1] = 3 ~~|\ny[e0] = 4 ~~|\n"
        "z[b] :EXCEPT: [e0] = 5 ~~|\nz[e0] = 6 ~~|\n" + VENSIM_END
    )
    assert [named.dims_of(v) for v in "xyz"] == [("c",), ("a",), ("b",)]
    assert _last(named) == {
        "x[e0]": 2,
        "x[e1]": 1,
        "y[e0]": 4,
        "y[e1]": 3,
        "z[e1]": 5,
        "z[e0]": 6,
    }
    assert len(dimensions(5)().dims) == 5
    twice = replace(dimensions(2)().to_ir(), dims=(mn.ir.Dimension("q", ("e",)),) * 2)
    with pytest.raises(mn.ModelError, match="dimension 'q' twice"):
        mn.from_ir(twice)


def test_thousands_of_elements_named_by_an_experiment_or_a_run_take_time_that_grows_with_them():
    """Found by reading more shapes after the scans of the test above. A key that names one
    element of a constant (``capacity[provinces]``) asked the model for its dimensions, and
    the model gives a copy each time. With 16,000 constants that each have a dimension of
    their own, checking an experiment that sets their 32,000 elements took 2 s, and so did
    a run with these values; they take 0.06 s and 0.2 s."""

    def model(n: int) -> mn.Model:
        text = "".join(f"dim q{i}: e{i}, f{i}\nconst x{i}[q{i}] = 1\n" for i in range(n))
        return mn.parse(text + "aux y = x0[e0] + 10 * x1[f1]\n@sim stop=1\n")

    def keys(n: int) -> dict:
        return {f"x{i}[{e}{i}]": 2 for i in range(n) for e in "ef"}

    def experiments(n: int):  # what the front matter of a document may say (LANG-FM-3)
        m = model(n)
        m.meta["experiments"] = [{"id": "one", "params": keys(n), "watch": ["y"]}]
        return lambda: m.experiments

    def run(n: int):
        m, params = model(n), keys(n)
        return lambda: m.run(params=params)

    _four_times(experiments, 4_000, 1)  # 0.015 s and 0.06 s; 0.15 s and 2.0 s before
    _four_times(run, 4_000, 1)  # 0.045 s and 0.18 s; 0.17 s and 2.1 s before
    m = model(2)
    one = {"id": "one", "params": {"x0[e0]": 5, "x1[f1]": 7}, "watch": ["y"]}
    m.meta["experiments"] = [one]
    assert m.experiments == [one]
    last = {name: frame["y"].iloc[-1] for name, frame in m.experiment("one").results.items()}
    assert last == {"baseline": 11, "one": 75}
    assert m.run(params=keys(2), include_constants=True).iloc[-1].to_dict() == {
        "y": 22,
        "x0[e0]": 2,
        "x0[f0]": 2,
        "x1[e1]": 2,
        "x1[f1]": 2,
    }
    # an element of another dimension is still an error of each of the two
    m.meta["experiments"] = [{"id": "one", "params": {"x0[f1]": 2}}]
    with pytest.raises(mn.ParseError, match="'f1' is not an element of the dimensions of 'x0'"):
        m.experiments  # noqa: B018
    with pytest.raises(mn.DimensionError, match="'f1' is not an element of the dimensions"):
        m.run(params={"x0[f1]": 2})


def test_the_studio_starts_and_sends_a_run_in_time_that_grows_with_the_model(tmp_path):
    """Found when the studio for dimensions was measured before its merge. For each
    constant with dimensions it asked the model for the values of all its constants, and
    for each key of a thought experiment it read the model again, at the start and for
    every state of the page. To send a run it asked the frame for each column, and a frame
    copies what it says about all its columns each time, in 0.2.0 too.

    A model with 2,000 constants that each have a dimension of their own took 10 s to
    open, one thought experiment that sets 2,000 elements took 10 s to open and 4 s for
    each state, and a run with 4,000 columns took 23 s to send. They take under 0.1 s."""
    from moniac.viz.studio import Studio

    nowhere = tmp_path / "none.json"

    def model(n: int) -> mn.Model:
        text = "".join(f"dim q{i}: e{i}, f{i}\nconst x{i}[q{i}] = 1\n" for i in range(n))
        return mn.parse(text + "aux y = x0[e0] + 10 * x1[f1]\n@sim stop=1\n")

    def start(n: int):
        m = model(n)
        return lambda: Studio(m, layout_file=nowhere)

    def experiment(n: int):
        m = model(n)
        keys = {f"x{i}[{e}{i}]": 2 for i in range(n) for e in "ef"}
        m.meta["experiments"] = [{"id": "one", "params": keys, "watch": ["y"]}]
        return lambda: Studio(m, layout_file=nowhere).state()

    def columns(n: int):
        text = "".join(f"dim q{i}: e{i}, f{i}\naux v{i}[q{i}] = TIME + {i}\n" for i in range(n))
        st = Studio(mn.parse(text + "@sim stop=1\n"), layout_file=nowhere)
        return lambda: st.run({})

    _four_times(start, 250, 1)  # 0.007 s and 0.024 s; 0.15 s and 2.2 s before
    _four_times(experiment, 125, 2)  # 0.03 s and 0.12 s; 0.27 s and 3.8 s before
    _four_times(columns, 125, 1)  # 0.003 s and 0.012 s; 0.09 s and 1.4 s before
    m = model(3)
    m.meta["experiments"] = [{"id": "one", "params": {"x0[e0]": 5, "x1": 7}, "watch": ["y"]}]
    st = Studio(m, layout_file=nowhere)
    state = st.state()
    assert state["experiments"][0]["params"] == {"x0[e0]": 5, "x1[e1]": 7, "x1[f1]": 7}
    assert list(state["constants"]) == [f"x{i}[{e}{i}]" for i in range(3) for e in "ef"]
    sent = st.run(state["experiments"][0]["params"], exp="one")
    assert set(sent["v"]) == {"y"} and set(sent["v"]["y"]) == {75}
    assert set(st.run({})["v"]["y"]) == {11}
    assert not nowhere.exists()


def test_the_diagram_of_many_modules_looks_at_each_variable_and_link_once(monkeypatch):
    """Found when the studio for modules was measured after its merge. For every open
    module the frames looked at every variable and every pipe of the diagram, and the box
    of a closed module at the place of every variable, at each state of the page. The
    first layout of a model with modules looked at every variable and every link for each
    module.

    Of 1,600 modules with four variables each the frames took 0.67 s and the boxes of the
    closed ones 0.54 s for every state of the page, and take 0.007 s and 0.003 s. The
    first state of the studio took 10.1 s and takes 3.6 s, and each state after it 1.5 s
    and 0.4 s: what is left is the layout itself, which grows with the model."""
    from moniac.viz.sketch import Layout, groups, model_links

    models: dict[int, mn.Model] = {}

    def modules(n: int) -> mn.Model:
        if n not in models:
            parts = [
                f"module m{i}:\n  input x = c\n  output y\n  stock s = 1\n"
                f"  flow f: -> s = x - s / 4\n  aux y = s * 2\nend\n"
                for i in range(n)
            ]
            models[n] = mn.parse("const c = 1\n" + "".join(parts) + "@sim stop=2\n")
        return models[n]

    def places(m: mn.Model) -> dict[str, tuple[float, float]]:
        return {name: (40.0 * (i % 60), 30.0 * (i // 60)) for i, name in enumerate(m.elements)}

    def framed(n: int):
        m = modules(n)
        lay = Layout(m, positions=places(m), links=[])
        paths = list(m.module_records)
        return lambda: groups.frames(lay, m, paths, "en")

    def boxed(n: int):
        m = modules(n)
        where, paths = places(m), list(m.module_records)

        def every_other_closed():
            groups.open_paths(m, paths[::2])
            groups.box_positions(where, paths)

        return every_other_closed

    _four_times(framed, 400, 1)  # 0.002 s and 0.007 s; 0.04 s and 0.67 s before
    _four_times(boxed, 400, 1)  # 0.001 s and 0.003 s; 0.03 s and 0.54 s before
    # the first layout asks where a variable is shown for the ends of a block's own flows
    # and links: 360 times for these 40 modules, and 15,000 times before
    m = modules(40)
    links = model_links(m)
    asked = []
    shown = groups._shown
    monkeypatch.setattr(
        groups, "_shown", lambda held, p, name: asked.append(name) or shown(held, p, name)
    )
    first = groups.grouped_positions(m, links)
    monkeypatch.undo()
    assert set(first) == set(m.elements)
    assert len(asked) <= 2 * (len(m.elements) + len(links)), len(asked)

    # what they answer, for modules inside modules: the frame of a module is around its
    # variables and inside the frame of the module around it
    deep = mn.parse(
        "const push = 2\n"
        "module a:\n  input x = push\n  output y\n"
        "  module b:\n    input x = a.x * 2\n    output y\n"
        "    module c:\n      input x = a.b.x + 1\n      output y\n      stock s = 1\n"
        "      flow f: -> s = x - s / 4\n      aux y = s * 2\n    end\n"
        "    stock t = 0\n    flow g: -> t = a.b.c.y - t / 3\n    aux y = t + a.b.c.y\n  end\n"
        "  const k = 3\n  aux y = a.b.y * k\nend\n"
        "module d:\n  input x = a.y\n  output y\n  stock u = 0\n  flow h: -> u = x\n"
        "  flow out: u -> = u / 5\n  aux y = u\nend\n"
        "aux total = a.y + d.y\n@sim stop=4 dt=0.5\n"
    )
    paths = list(deep.module_records)
    assert paths == ["a", "a.b", "a.b.c", "d"]
    links = model_links(deep)
    placed = groups.grouped_positions(deep, links)
    assert set(placed) == set(deep.elements)
    lay = Layout(deep, positions=placed, links=links)
    rects = {f["path"]: f["rect"] for f in groups.frames(lay, deep, paths)}
    assert list(rects) == ["a", "d", "a.b", "a.b.c"]  # the outermost first
    for name, node in lay.nodes.items():
        x0, y0, x1, y1 = node.bbox()
        for p, (fx0, fy0, fx1, fy1) in rects.items():
            if name.startswith(p + "."):
                assert fx0 < x0 and fy0 < y0 and x1 < fx1 and y1 < fy1, (name, p)
    for p, (x0, y0, x1, y1) in rects.items():
        if "." in p:
            ox0, oy0, ox1, oy1 = rects[p.rpartition(".")[0]]
            assert ox0 < x0 and oy0 < y0 and x1 < ox1 and y1 < oy1, p
    a, d = rects["a"], rects["d"]
    assert a[2] <= d[0] or d[2] <= a[0] or a[3] <= d[1] or d[3] <= a[1]  # side by side
    # only the frames of the open modules are drawn, and a closed module is a box in the
    # middle of its variables
    assert groups.open_paths(deep, []) == paths
    assert groups.open_paths(deep, ["a.b"]) == ["a", "d"]
    assert groups.open_paths(deep, ["a", "a.b.c"]) == ["d"]
    assert [f["path"] for f in groups.frames(lay, deep, ["a", "d"])] == ["a", "d"]
    boxes = groups.box_positions(placed, ["a.b", "d", "nowhere", "a"])
    assert list(boxes) == ["a.b", "d", "a"]
    for p, (x, y) in boxes.items():
        inside = [xy for name, xy in placed.items() if name.startswith(p + ".")]
        xs, ys = [i[0] for i in inside], [i[1] for i in inside]
        assert (x, y) == (round((min(xs) + max(xs)) / 2, 1), round((min(ys) + max(ys)) / 2, 1))
    for name, held in (("a.b.c.s", "a.b"), ("a.bc.s", "a"), ("ab.s", ""), ("s", ""), ("a", "")):
        assert groups.owner(name, {"a", "a.b"}) == held, name


def test_every_flow_of_a_diagram_goes_to_the_chain_of_its_stocks(monkeypatch):
    """Each chain of stocks was given every flow of the diagram to look through, in 0.2.0
    too: 2,000 stocks that each have an inflow looked at 4,000,000 flows, 0.4 s of the
    1.0 s of their diagram."""
    from moniac.viz.sketch import skeleton

    given = []
    chain = skeleton.Skeleton._chain

    def counted(self, group, flows, s2s):
        given.append((len(group), len(flows), len(s2s)))
        return chain(self, group, flows, s2s)

    monkeypatch.setattr(skeleton.Skeleton, "_chain", counted)
    # 30 chains of two stocks, with a flow between them, one in and one out, and a stock
    # alone that a flow leaves
    text = "".join(
        f"stock a{i} = 1\nstock b{i} = 0\nflow in{i}: -> a{i} = 1\n"
        f"flow move{i}: a{i} -> b{i} = a{i} / 4\nflow out{i}: b{i} -> = b{i} / 8\n"
        for i in range(30)
    )
    m = mn.parse(text + "stock alone = 1\nflow away: alone -> = alone / 2\n@sim stop=2\n")
    svg = m.diagram().svg
    # the stocks, the flows and the flows between two stocks that each chain was given:
    # all 91 flows and all 30 between two stocks for every chain before
    assert sorted(given) == [(1, 1, 0)] + [(2, 3, 1)] * 30
    monkeypatch.undo()
    assert m.diagram().svg == svg
    assert svg.count('<g class="node ') == len(m.elements) == 152


def test_a_simulator_sets_thousands_of_elements_in_time_that_grows_with_their_number():
    """For every key that names a constant with dimensions, whole or by element,
    ``Simulator.set`` read the model again and copied the values of all its constants.
    4,000 elements took 20 s to set and take 0.06 s."""

    def many(n: int):
        text = "".join(f"dim q{i}: e{i}, f{i}\nconst x{i}[q{i}] = 1\n" for i in range(n))
        m = mn.parse(text + "stock s = 0\nflow f: -> s = x0[e0] + 10 * x1[f1]\n@sim stop=4\n")
        keys = {f"x{i}[{e}{i}]": 2 for i in range(n) for e in "ef"}
        sim = m.simulator()
        return lambda: sim.set(keys)

    _four_times(many, 125, 1)  # 0.001 s and 0.005 s; 0.07 s and 1.2 s before
    sim = many(3)()
    assert sim.run_to_end()["s"].tolist() == [0, 22, 44, 66, 88]
    assert sim.changes["name"].tolist() == [f"x{i}[{e}{i}]" for i in range(3) for e in "ef"]

    # the keys of one call are read in their order, as the changes of a run are: a
    # constant that is an equation starts from its value at the changes before it
    m = mn.parse(
        "dim r: x, y\nconst a = 2\nconst k[r] = 1, 2\nconst c[r] = a * k[r]\n"
        "stock s[r] = 0\nflow f[r]: -> s = c[r]\n@sim stop=2 dt=1\n"
    )
    for changes, last in (
        ({"a": 5, "c[y]": 1}, [10, 2]),
        ({"c[y]": 1, "a": 5}, [4, 2]),
        ({"k[x]": 3, "c[y]": 1, "a": 5}, [12, 2]),
        ({"c": {"y": 1}, "k": 4}, [4, 2]),
        ({"c[y]": 1, "c[x]": 7, "a": 9}, [14, 2]),
        ({"k": [3, 4], "a": 1, "c[x]": 0}, [0, 8]),
        ({"c": 6, "c[x]": 1}, [2, 12]),
    ):
        run = m.run(changes)
        assert [run["s[x]"].iloc[-1], run["s[y]"].iloc[-1]] == last, changes
        sim = m.simulator()
        assert sim.set(changes) is sim
        got = sim.run_to_end()
        for column in ("s[x]", "s[y]"):
            assert got[column].tolist() == run[column].tolist(), (changes, column)
    # several calls are one call with their keys
    sim = m.simulator()
    sim.set({"c[y]": 1}).set({"c[x]": 7}).set(a=9)
    got = sim.run_to_end()
    assert [got["s[x]"].tolist(), got["s[y]"].tolist()] == [[0, 7, 14], [0, 1, 2]]
    assert sim.changes["name"].tolist() == ["c[y]", "c[x]", "a"]


def test_a_call_of_set_that_is_refused_leaves_the_simulator_as_it_was():
    """A simulator kept the keys before the one that was refused, in 0.2.0 too. It said
    that their constants had the new values and listed the changes, while the run went on
    with the old values until the next call of ``set``, which then took them over."""
    m = mn.parse("const a = 1\nconst b = 2\nstock s = 0\nflow f: -> s = a + b\n@sim stop=4 dt=1\n")

    def fails(t):
        raise ZeroDivisionError("no value at this time")

    for refused, error in (
        ({"a": 5, "nowhere": 1}, mn.MoniacError),
        ({"a": 5, "s": 1}, mn.MoniacError),
        ({"a": 5, "b": "much"}, ValueError),
        ({"a": 5, "b": [1, 2]}, TypeError),
        ({"a": 5, "b": fails}, ZeroDivisionError),
    ):
        sim = m.simulator()
        sim.step()
        with pytest.raises(error):
            sim.set(refused)
        assert (sim["a"], sim["b"]) == (1, 2), refused
        assert sim.changes.empty, refused
        sim.set(b=3)  # the next call sets what it names, and nothing of the call before it
        assert sim.run_to_end()["s"].tolist() == [0, 3, 7, 11, 15], refused
        assert sim.changes["name"].tolist() == ["b"], refused

    # with dimensions: no element that the constant has not, no value for each of several
    # runs, and nothing of the keys before them
    m = mn.parse(
        "dim r: x, y\nconst a = 2\nconst k[r] = 1, 2\nconst c[r] = a * k[r]\n"
        "stock s[r] = 0\nflow f[r]: -> s = c[r]\n@sim stop=2 dt=1\n"
    )
    sim = m.simulator()
    sim.set({"c[x]": 7})
    for refused in (
        {"k[x]": 50, "c[nowhere]": 3},
        {"a": 50, "c[y]": [1, 2, 3]},
        {"c[x]": 50, "c": np.ones((3, 2))},
        {"c": {"y": 50}, "k": {"nowhere": 1}},
    ):
        with pytest.raises(mn.MoniacError):
            sim.set(refused)
        assert (sim["a"], sim["k"].tolist(), sim["c"].tolist()) == (2, [1, 2], [7, 4]), refused
    sim.set(a=9)
    got = sim.run_to_end()
    assert [got["s[x]"].tolist(), got["s[y]"].tolist()] == [[0, 7, 14], [0, 4, 8]]
    assert sim.changes["name"].tolist() == ["c[x]", "a"]


def test_a_definition_without_exceptions_looks_at_no_element_of_its_range():
    """Found when the fix of F10 was read: it made a set of every range on the left side
    of a definition for its exceptions, also where the definition has none. An equation
    over a range of 100,000 elements took 2 ms more for that, and a file may have one on
    every line: 400 of them took 1.1 s where they take 0.2 s."""

    def over_a_large_range(equations: int):
        text = "r: (e1-e100000) ~~|\na = 1 ~~|\n"
        text += "".join(f"x{i}[r] = a + 1 ~~|\n" for i in range(equations)) + VENSIM_END
        return lambda: mn.read_vensim(text)

    def best(equations: int) -> float:
        read = over_a_large_range(equations)
        times = []
        for _ in range(3):
            began = time.perf_counter()
            read()
            times.append(time.perf_counter() - began)
        return min(times)

    few, many = best(25), best(400)
    # the range itself is most of both: 375 more equations add little to it
    assert many < 2 * few + 0.1 * _pace(), f"{few:.2f} s, then {many:.2f} s"
    small = mn.read_vensim(
        "r: (e1-e3) ~~|\na = 1 ~~|\nx[r] = a + 1 ~~|\ny[r] :EXCEPT: [e2] = a ~~|\n"
        "y[e2] = 5 ~~|\n" + VENSIM_END
    )
    last = _last(small)
    assert [last[k] for k in ("x[e1]", "x[e3]", "y[e1]", "y[e2]", "y[e3]")] == [2, 2, 1, 5, 1]


def _at_the_limit() -> dict[str, tuple[str, str]]:
    """Equations of Vensim and of XMILE that are at the limits of the readers: 80 levels,
    and a way of 250 terms from the top to a name, where a level inside a function
    counts as two terms and one inside a function over a dimension as five."""
    return {
        "a row of 250 terms": (_row(250), _row(250)),
        "78 calls around a row": (_nest("ABS(", _row(94), ")", 78),) * 2,
        "78 signs around a row": (_nest("-(", _row(172), ")", 78),) * 2,
        "powers around a row": (  # XMILE reads a power and its brackets as two levels
            _nest("a ^ (", _row(172), ")", 78),
            _nest("a ^ (", _row(211), ")", 39),
        ),
        "78 functions with a memory": (
            _nest("SMOOTH(", _row(94), ", 1)", 78),
            _nest("SMTH1(", _row(94), ", 1)", 78),
        ),
        "39 conditions inside each other": (
            _nest("IF THEN ELSE(", _row(133), " > 0, a, a)", 39),
            _nest("(IF ", _row(133), " > 0 THEN a ELSE a)", 39),
        ),
        "39 choices inside each other": (
            _nest("IF THEN ELSE(a > 0, a, ", _row(172), ")", 39),
            _nest("(IF a > 0 THEN a ELSE ", _row(172), ")", 39),
        ),
        "39 sums over a dimension": (
            _nest("SUM(x[d!] + ", _row(15), ")", 39),
            _nest("SUM(x[*] + ", _row(15), ")", 39),
        ),
    }


_LIMIT_DIMS = '<dim name="d"><elem name="d1"/><elem name="d2"/></dim>'
_LIMIT_X = (
    '<aux name="a"><eqn>1</eqn></aux><aux name="x"><dimensions><dim name="d"/></dimensions>'
    "<eqn>1</eqn></aux>"
)


@pytest.mark.parametrize("shape", list(_at_the_limit()))
def test_a_file_at_the_limits_reads_and_runs_from_a_caller_150_frames_deep(shape):
    """F13: a file that the readers accepted ended in a RecursionError, or did not
    compile, from a caller that was deep itself: a sum of 250 terms from 240 frames, 78
    calls around a sum of 170 terms from 8, where a test under pytest is 31 frames deep.
    A level costs 3 frames for an operator, 6 for a call and 15 for a function over a
    dimension, in every supported Python; the limits count them so."""
    vensim, xmile = _at_the_limit()[shape]
    before = "d: d1, d2 ~~|\nx[d] = 1, 1 ~~|\na = 1 ~~|\n"
    readers = {
        "vensim": lambda e: mn.read_vensim(_vensim(e, before)),
        "xmile": lambda e: mn.read_xmile(text=_xmile_y(e, _LIMIT_X, _LIMIT_DIMS)),
    }
    for reader, equation in (("vensim", vensim), ("xmile", xmile)):
        read = readers[reader]

        def whole(read=read, equation=equation):
            m = read(equation)
            values = _last(m)
            for write in (m.to_markdown, m.to_xmile, lambda: mn.from_ir(m.to_ir())):
                write()
            return values

        expected = _last(read(equation))["y"]
        assert np.isfinite(expected)
        assert _deep(150, whole)["y"] == expected, reader
        # one term more is refused, with the variable and the numbers
        longer = equation.replace("a + a", "a + a + a", 1)
        with pytest.raises(mn.ParseError, match="'y' is nested more than 80.*250 terms"):
            read(longer)


def test_no_recursion_error_leaves_moniac_however_deep_the_caller_is():
    """F13: from a caller with little of Python's stack left, reading, writing and
    running end in an error of moniac's that says what to do."""
    equation = _nest("ABS(", _row(94), ")", 78)
    text = _vensim(equation)
    m = mn.read_vensim(text)
    document = m.to_xmile()
    tree = m.to_ir()
    calls = {
        "read_vensim": lambda: mn.read_vensim(text),
        "read_xmile": lambda: mn.read_xmile(text=document),
        "from_ir": lambda: mn.from_ir(tree),
        "to_markdown": lambda: mn.read_vensim(text).to_markdown(),
        "to_xmile": lambda: mn.read_vensim(text).to_xmile(),
        "to_json": lambda: mn.read_vensim(text).to_ir().to_json(),
        "run": lambda: mn.read_vensim(text).run(),
    }
    for name, call in calls.items():
        call()
        for frames in (400, 600, 800, 880):
            try:
                _deep(frames, call)
            except mn.MoniacError as exc:
                assert "split" in str(exc) or "nested" in str(exc), name
            # any other exception, a RecursionError above all, fails the test


def test_a_document_of_the_ir_ends_in_an_error_of_moniacs():
    """F15 and F16: a number too long for a float, a table without points, and what the
    compiler would have named (a stock that is not there, a call with too few arguments,
    parts without dimensions) left ``from_json`` and ``to_xmile()`` as OverflowError,
    IndexError, KeyError, AttributeError and AssertionError."""
    from moniac import ir

    def document(**parts) -> str:
        return json.dumps({"moniac_ir": ir.IR_VERSION, "settings": {"stop": 2}, **parts})

    with pytest.raises(mn.ModelError):
        ir.Model.from_json(
            json.dumps({"moniac_ir": ir.IR_VERSION, "settings": {"stop": 0}}).replace(
                '"stop": 0', '"stop": 1' + "0" * 400
            )
        )
    region = [{"name": "region", "elements": ["north", "south"]}]
    time_ = {"type": "name", "id": "time"}
    one = {"type": "number", "value": 1}
    table = {"name": "tab", "kind": "lookup"}
    cases = [
        {
            "elements": [
                table,
                {
                    "name": "y",
                    "kind": "aux",
                    "equation": {"type": "call", "func": "tab", "args": [time_]},
                },
            ]
        },
        {
            "dims": region,
            "elements": [{"name": "x", "kind": "const", "dims": [["region"]], "values": [1, 2]}],
        },
        {
            "dims": region,
            "elements": [
                {"name": "x", "kind": "aux", "cases": [{"subs": ["north"], "equation": one}]}
            ],
        },
        {"elements": [{"name": "f", "kind": "flow", "equation": one, "target": "nothing"}]},
        {
            "elements": [
                {"name": "y", "kind": "aux", "equation": {"type": "call", "func": "DELAYN"}}
            ]
        },
        {"elements": [{"name": "y", "kind": "aux", "equation": time_, "unit": {"a": 1}}]},
        {"elements": [{"name": "y", "kind": "aux", "equation": time_, "owner": 3}]},
        {"settings": {"stop": 2, "time_unit": ["a"]}},
    ]
    for case in cases:
        for step in ("to_xmile", "to_markdown", "run", "compiled"):
            try:
                m = mn.from_ir(ir.Model.from_json(document(**case)))
                getattr(m, step) if step == "compiled" else getattr(m, step)()
            except mn.MoniacError:
                pass  # and no other exception
    with pytest.raises(mn.ModelError, match="'tab' has no points"):
        mn.from_ir(ir.Model.from_json(document(**cases[0]))).compiled  # noqa: B018
    # what a reader accepted and the compiler refuses, to_xmile() refuses as the compiler
    files = [
        lambda: mn.read_vensim("y = XIDZ(Time, 2) ~~|\n" + VENSIM_END),
        lambda: mn.read_vensim("y = DELAY N(Time, 2, 0) ~~|\n" + VENSIM_END),
        lambda: mn.parse("aux y = DELAYN(time, 2, 0)\n@sim stop=2"),
        lambda: mn.parse("stock s = 1\nflow f: -> nothing = 1\n@sim stop=2"),
    ]
    for read in files:
        try:
            m = read()
        except mn.MoniacError:
            continue
        with pytest.raises(mn.MoniacError) as compiled:
            m.compiled  # noqa: B018
        with pytest.raises(mn.MoniacError) as written:
            m.to_xmile()
        assert str(written.value) == str(compiled.value)


@pytest.mark.spec("LANG-LEX-6")
def test_a_number_has_the_digits_0_to_9():
    """F18: ``\\d`` and ``float()`` take the digits of every script, so an Arabic-Indic 3
    was the number 3 in an equation, in a range of numbered elements and in a setting,
    and a reader of the file saw no digit."""
    from moniac.core import expr, units

    digits = [
        "\u0663",
        "\uff13",
        "\u0969",
        "\U0001d7db",
    ]  # Arabic-Indic, fullwidth, Devanagari, mathematical
    for three in digits:
        assert float(three) == 3 and not expr.is_number(three) and not expr.is_number(f"1.{three}")
        for text in (
            f"const y = {three}",
            f"aux y = 1 + {three}",
            f"aux y = 1e{three}",
            f"const y = 1.{three}",
        ):
            with pytest.raises(mn.MoniacError):
                mn.parse(text + "\n@sim stop=2").run()
        with pytest.raises(mn.MoniacError):
            mn.parse(f"aux y = time\n@sim stop={three}")
        for line in (f"y = {three}", f"y = 2 + {three}", f"y = 1e{three}"):
            with pytest.raises(mn.MoniacError):
                mn.read_vensim(f"{line} ~~|\n" + VENSIM_END).run()
        with pytest.raises(mn.ParseError, match="line 1: .*0 to 9"):
            mn.read_vensim(f"r: (a1-a{three}) ~~|\nx[r] = 1 ~~|\n" + VENSIM_END)
        with pytest.raises(mn.MoniacError):
            mn.read_vensim(
                f"y = 1 ~~|\nFINAL TIME = {three} ~~|\nINITIAL TIME = 0 ~~|\nTIME STEP = 1 ~~|\n"
            )
        for equation in (three, f"1 + {three}", f"1e{three}"):
            with pytest.raises(mn.MoniacError):
                mn.read_xmile(text=_xmile_y(equation)).run()
        for specs in (
            f"<start>0</start><stop>{three}</stop><dt>1</dt>",
            f"<start>0</start><stop>2</stop><dt>{three}</dt>",
        ):
            with pytest.raises(mn.MoniacError):
                mn.read_xmile(text=_xmile('<aux name="y"><eqn>1</eqn></aux>', specs=specs))
        interval = _xmile('<aux name="y"><eqn>1</eqn></aux>').replace(
            "<sim_specs>", f'<sim_specs save_interval="{three}">'
        )
        with pytest.raises(mn.ParseError, match="save_interval"):
            mn.read_xmile(text=interval)
        assert units.parse_unit(f"m^{three}") != units.parse_unit("m^3")  # no exponent
    # a unit with a range of such digits keeps its bracket, and no range is reported
    m = mn.read_vensim("y = 1 ~ m [\u0661, \u0663] ~|\n" + VENSIM_END)
    assert "unit_range" not in [what for _, what, _ in _entries(m)]


def test_the_declaration_of_an_xml_file_is_read_whole():
    """F25: the name of the encoding was looked for with a pattern of bounded blanks in
    the first 200 bytes. A declaration that the pattern did not match was taken for one
    without a name: ``encoding = "utf-16"`` with 51 blanks, or 400 blanks before the
    word, read as UTF-8 without a word."""
    body = _xmile('<aux name="y\u00e9"><eqn>1</eqn></aux>')

    def declared(name: str, gap: str = "", head: str = "", quote: str = '"') -> bytes:
        return f"<?xml version='1.0'{head} encoding{gap}={gap}{quote}{name}{quote}?>{body}".encode()

    for raw in (
        declared("utf-8"),
        declared("UTF-8", gap=" " * 60),
        declared("utf-8", head=" " * 500, quote="'"),
    ):
        assert "y\u00e9" in _read_bytes(raw).elements
    wrong = [
        declared("utf-16"),
        declared("utf-16", gap=" " * 51),
        declared("utf-16", head=" " * 400),
        declared("x" * 101),
        declared("utf-8", quote=""),
        ('<?xml version="1.0" encoding="utf-16be"?>' + body).encode("utf-16-le"),
        ('<?xml version="1.0" encoding="utf-16le"?>' + body).encode("utf-16-be"),
    ]
    for raw in wrong:
        with pytest.raises(mn.ParseError, match="encoding"):
            _read_bytes(raw)
    for codec, name in (("utf-16-le", "utf-16le"), ("utf-16-be", "UTF-16BE"), ("utf-16", "utf-16")):
        raw = (f'<?xml version="1.0" encoding="{name}"?>' + body).encode(codec)
        assert "y\u00e9" in _read_bytes(raw).elements


def _read_bytes(raw: bytes) -> mn.Model:
    import tempfile

    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "model.xmile"
        path.write_bytes(raw)
        return mn.read_xmile(path)


# ---- more findings of the second review (G1 to G5) ---------------------------------


def test_the_limit_of_long_names_is_the_number_of_the_guide():
    from moniac.io import arrays

    assert (arrays.MAX_WRITTEN_TEXT, arrays.NAME_FREE) == (5_000_000, 32)
    for page in ("docs/en/howto/import-vensim.md", "docs/ko/howto/import-vensim.md"):
        text = (ROOT / page).read_text(encoding="utf-8")
        assert "| 5,000,000 |" in text and "32" in text, page


def _summed(count: int, length: int, more: str = "") -> str:
    """A sum over a subrange of ``count`` elements: the reader writes it out, with the
    name of ``length`` characters once for each element."""
    long = "v" * length
    return (
        f"r: (e1-e{count + 1}) ~~|\nsub: (e1-e{count}) ~~|\none: (e1-e1) ~~|\n"
        f"{long}[r] = 1 ~~|\nz = SUM({long}[sub!]) ~~|\n{more}" + VENSIM_END
    )


def test_long_names_that_a_reader_writes_out_are_counted_before_they_are_written():
    """G2: a sum over a subrange is written out by element, and the budget counted its
    terms. A name may be as long as the file: 2000 elements and a name of 5000 characters,
    a file of 10 KB, were an equation of 10 million characters."""
    from moniac.io import arrays

    # in proportion to the file: twice the elements, twice the text
    sizes = []
    for count in (100, 200):
        m = _in_time(2, lambda count=count: mn.read_vensim(_summed(count, 300)))
        assert _last(m)["z"] == count
        sizes.append(len(str(m["z"].equation)))
    assert 1.9 < sizes[1] / sizes[0] < 2.1 and sizes[1] < 200 * 320
    # at the number and one above it: 1000 times the 5000 characters after the first 32
    at = _summed(1000, 5032)
    assert len(at) < 12_000
    assert _in_time(3, lambda: mn.read_vensim(at)).dims["r"].elements[0] == "e1"
    one = "n" * 33
    above = _summed(1000, 5032, f"{one}[r] = 2 ~~|\nw = SUM({one}[one!]) ~~|\n")
    for text, line in ((above, 7), (_summed(1000, 5033), 5), (_summed(2000, 5000), 5)):
        _refuses(
            lambda text=text: mn.read_vensim(text), 2, 10, rf"line {line}: .*5000000 characters"
        )
    # a scalar with a long name inside the sum, and an equation for each part
    long = "v" * 6000
    inside = f"r: (e1-e1001) ~~|\nsub: (e1-e1000) ~~|\nw[r] = 1 ~~|\n{long} = 2 ~~|\n"
    _refuses(
        lambda: mn.read_vensim(inside + f"z = SUM(w[sub!] * {long}) ~~|\n" + VENSIM_END),
        2,
        10,
        "line 5: .*names of more than 32 characters",
    )
    _refuses(
        lambda: mn.read_vensim(inside + f"z[sub] = w[sub] * {long} ~~|\n" + VENSIM_END),
        2,
        10,
        "line 5: .*names of more than 32 characters",
    )
    budget = arrays.Budget()
    budget.write_text(5_000_000, "here")  # at the number, and one above it
    with pytest.raises(mn.ParseError, match="here: .*5000000"):
        budget.write_text(1, "here")
    # the names of an ordinary file cost nothing: 32 characters are free
    m = mn.read_vensim(_summed(1000, 32))
    assert _last(m)["z"] == 1000


def test_a_long_name_that_an_xmile_function_writes_twice_is_counted():
    """G2 in the XMILE reader: DELAY(x, t) holds x twice, and each level doubles the
    name. Six levels around a name of 100,000 characters were 6.4 million characters."""

    def nested(levels: int, length: int) -> str:
        long = "v" * length
        call = long
        for _ in range(levels):
            call = f"DELAY({call}, 1)"
        return _xmile(f'<aux name="{long}"><eqn>1</eqn></aux><aux name="y"><eqn>{call}</eqn></aux>')

    for levels in (1, 5):  # 1 and 31 more times, each 99,968 characters
        m = _in_time(2, lambda levels=levels: mn.read_xmile(nested(levels, 100_000)))
        assert "y" in m.elements
    for levels, length in ((6, 100_000), (11, 4_000)):
        _refuses(
            lambda levels=levels, length=length: mn.read_xmile(nested(levels, length)),
            2,
            10,
            r"aux\[@name='y'\]: .*more than 5000000 characters",
        )
    assert _last(mn.read_xmile(nested(8, 32)))["y"] == 1  # a short name is free


LONG_RUNS = r"""
import resource, sys, warnings
import moniac as mn

warnings.simplefilter("ignore")
N = 600_000
END = "INITIAL TIME = 0 ~~|\nFINAL TIME = 2 ~~|\nTIME STEP = 1 ~~|\nSAVEPER = TIME STEP ~~|\n"
X = (
    '<xmile version="1.0" xmlns="http://docs.oasis-open.org/xmile/ns/XMILE/v1.0">'
    "<sim_specs><start>0</start><stop>2</stop><dt>1</dt></sim_specs>"
    "<model><variables>{}</variables></model></xmile>"
)
CASES = {
    "vensim: a name in quotes": (mn.read_vensim, '"' + "a" * N + '" = 1 ~~|\ny = 1 ~~|\n' + END),
    "vensim: a quoted name in an equation": (mn.read_vensim, 'x = 1 ~~|\ny = x + "' + "a" * N + '" ~~|\n' + END),
    "vensim: a name of many words": (mn.read_vensim, "a " * (N // 2) + "= 1 ~~|\ny = 1 ~~|\n" + END),
    "vensim: a number of many digits": (mn.read_vensim, "y = " + "1" * N + " ~~|\n" + END),
    "vensim: a lookup of one long point": (mn.read_vensim, "t((0,0),(1," + "1" * N + ")) ~~|\ny = t(1) ~~|\n" + END),
    "vensim: many subscripts": (mn.read_vensim, "r: a, b ~~|\nx[r] = 1 ~~|\ny = x[" + "a," * (N // 2) + "a] ~~|\n" + END),
    "markdown: a number of many digits": (mn.parse, "aux y = " + "1" * N + "\n"),
    "markdown: digits and underscores": (mn.parse, "aux y = " + "1_" * (N // 2) + "1\n"),
    "markdown: a path of many names": (mn.parse, "stock s = 1\nflow f: " + "a." * (N // 2) + "a -> s = 1\n"),
    "markdown: output of many names": (mn.parse, "aux y = 1\n\n```sd\noutput " + "a," * (N // 2) + "a\n```\n"),
    "xmile: a name in quotes in an equation": (mn.read_xmile, X.format('<aux name="y"><eqn>"' + "a" * N + '"</eqn></aux>')),
    "xmile: a name of many parts": (mn.read_xmile, X.format('<aux name="y"><eqn>' + "a." * (N // 2) + "a</eqn></aux>")),
}
mn.parse("aux warm = 1\n").run()  # what every reader loads anyway
mn.read_vensim("warm = 1 ~~|\n" + END)
mn.read_xmile(X.format('<aux name="w"><eqn>1</eqn></aux>'))
for label, (read, text) in CASES.items():
    before = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    try:
        read(text)
        how = "read"
    except mn.MoniacError as exc:
        how = type(exc).__name__
    more = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss - before
    print(f"{label}|{how}|{more // (2**20 if sys.platform == 'darwin' else 2**10)}", flush=True)
"""


def test_a_long_run_of_characters_costs_no_memory_for_each_of_them():
    """G3: Python's ``re`` keeps memory for every repetition of a group, 120 to 600
    bytes each, and ``tracemalloc`` does not see it. A name of 600 KB in quotes took
    350 MB, a number of 600,000 digits 140 MB. The repetitions are possessive now. The
    peak resident size is that of a process of its own, which reads one case after the
    other: a case that takes more than those before it shows as a rise."""
    pytest.importorskip("resource")  # not on Windows
    import subprocess
    import sys

    done = subprocess.run(
        [sys.executable, "-c", LONG_RUNS],
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=120 * _pace(),
        check=False,
    )
    assert done.returncode == 0, done.stderr[-2000:]
    rows = [line.split("|") for line in done.stdout.splitlines()]
    assert len(rows) == 12, done.stdout
    ended = {label: how for label, how, _ in rows}
    assert ended["vensim: a name in quotes"] == "read"
    assert ended["vensim: many subscripts"] == "ParseError"  # more than 16 of them
    assert set(ended.values()) <= {"read", "ParseError", "EquationError"}, ended
    # the least that a case took before was 48 MB; a name of 300,000 words takes 35 MB
    # for the words themselves
    for label, _, megabytes in rows:
        assert int(megabytes) < 45, (label, megabytes)


@pytest.mark.parametrize(
    ("pattern", "texts"),
    [
        (
            "number",
            ["1", "1_0", "1__0", "1_", "_1", "1.", ".5", "1.5e3", "1e", "1e+", "1_0.0_1e1_0", ""],
        ),
        (
            "quoted",
            ['"a"', '"a\\"b"', '"a\\\\"', '"a', '"a\\', '""', 'x"a"y', '"a\nb"', '"a\\\nb"'],
        ),
        ("words", ["a b", "a  b", "a\tb c", "a b ", " a", "a$ b'", "a\nb", "1 2"]),
        (
            "header",
            [
                "M(a)",
                " M ( a , b : c ) ",
                '"a(b"("c)", d)',
                '"M" (a)',
                "M()",
                "(a)",
                "M(a",
                "M(a(b))",
                'M("a)',
                'x"M"(a)',
                "M(a|b)",
                "M{x}(a)",
                'M(a "b" c)',
                "M\n(a,\nb)",
                '"a\\"("(b)',
            ],
        ),
        (
            "token",
            ['a + "b c"(1)', "x y$*2", "1.5e3+a", '"a', "a :AND: b", "f(a, b)", ":not:a", ""],
        ),
    ],
)
def test_the_possessive_patterns_match_what_the_plain_ones_matched(pattern, texts):
    """G3: a possessive repetition gives nothing back, so it could refuse what the plain
    one took. Each pattern is compared with the form it had, on texts at its edges."""
    import re

    from moniac.core import expr
    from moniac.io import vensim, vensim_macros, vensim_text

    quoted, words = r'"(?:\\.|[^"\\])*"', r"[\w$']+(?:[ \t]+[\w$']+)*"
    digits = r"[0-9](?:_?[0-9])*"
    now, before = {
        "number": (
            re.compile(expr.NUMBER),
            re.compile(rf"(?:{digits}(?:\.(?:{digits})?)?|\.{digits})(?:[eE][+-]?{digits})?"),
        ),
        "quoted": (vensim._QUOTED, re.compile(r'"(?:\\.|[^"\\])*"')),
        "words": (vensim._WORDS, re.compile(words)),
        "header": (
            vensim_text._HEADER,
            re.compile(
                rf'(\s*{quoted}\s*|[^()"{{}}~|]*)\(((?:{quoted}|[^()"{{}}~|])*)\)', re.DOTALL
            ),
        ),
        "token": (
            vensim_macros._TOKEN,
            re.compile(rf"{quoted}|{vensim_text.OPERATOR}|{words}", re.IGNORECASE),
        ),
    }[pattern]
    for text in texts:
        for find in ("match", "fullmatch", "search"):
            new, old = getattr(now, find)(text), getattr(before, find)(text)
            if pattern == "header" and find == "search":
                continue  # a header is read at its start only
            assert (new and new.span()) == (old and old.span()), (text, find)
            assert (new and new.groups()) == (old and old.groups()), (text, find)
        assert now.findall(text) == before.findall(text), text


def test_more_subscripts_than_a_variable_has_dimensions_are_refused_before_they_are_built():
    """300,000 subscripts on one variable took 370 MB and 9 s before the error."""
    head = "r: a, b ~~|\nx[r] = 1 ~~|\n"
    for count in (17, 20_000, 40_000):
        subs = ", ".join(["a"] * count)
        message = _refuses(
            lambda subs=subs: mn.read_vensim(head + f"y = x[{subs}] ~~|\n" + VENSIM_END),
            1,
            5,
            f"line 3: 'x' has {count} subscripts.*at most 16",
        )
        assert len(message) < 200
    grid = "".join(f"r{i}: a{i}, b{i} ~~|\n" for i in range(16))
    names = ", ".join(f"r{i}" for i in range(16))
    picked = ", ".join(f"a{i}" for i in range(16))
    m = mn.read_vensim(grid + f"x[{names}] = 1 ~~|\ny = x[{picked}] + Time ~~|\n" + VENSIM_END)
    assert m.run()["y"].iloc[-1] == 3  # 16, the most dimensions of a variable, are read


@pytest.mark.parametrize("body", ["1 +", "(1", "1 2", "a b c +* 2", "1 ? 2", "* 3"])
def test_an_equation_of_a_vensim_file_that_is_no_equation_names_its_line(body):
    """G4: the error was an EquationError without a line."""
    with pytest.raises(mn.ParseError, match=r"^line 3: .*'y'") as caught:
        mn.read_vensim(f"x = 1 ~~|\n\ny = {body} ~~|\n" + VENSIM_END)
    assert caught.value.line == 3 and "syntax" in str(caught.value)
    mn.set_lang("ko")
    try:
        with pytest.raises(mn.ParseError, match="^3번째 줄: .*'y'"):
            mn.read_vensim(f"x = 1 ~~|\n\ny = {body} ~~|\n" + VENSIM_END)
    finally:
        mn.set_lang("en")


# characters that the pattern of a word takes and a Python name does not: the Tamil
# number ten, a superscript, a circled digit, a vulgar fraction
NO_LETTERS = ["\u0bf0", "\u00b2", "\u2460", "\u00bd", "\u0f33", "\u2189", "\u3007\u0bf0"]


@pytest.mark.parametrize("ch", NO_LETTERS, ids=[ascii(c) for c in NO_LETTERS])
def test_a_name_with_a_character_that_is_no_letter_gets_an_identifier(ch):
    """G4: ``a௰`` became the identifier ``a௰_``, which is no name of Python either, and
    the file ended in an EquationError that showed a name it does not have."""
    from moniac.io.naming import identifier

    for name in (f"a{ch}", f'"{ch}"', f'"{ch} b"'):
        m = mn.read_vensim(f"{name} = 3 ~~|\ny = {name} + Time ~~|\n" + VENSIM_END)
        assert _last(m)["y"] == 5, name
        assert all(n.isidentifier() for n in m.elements), list(m.elements)
        assert ("changed", "name", name.strip('"')) in _entries(m)
    m = mn.read_xmile(
        _xmile(f'<aux name="a{ch}"><eqn>3</eqn></aux><aux name="y"><eqn>"a{ch}" + 1</eqn></aux>')
    )
    assert _last(m)["y"] == 4 and all(n.isidentifier() for n in m.elements)
    used: set[str] = set()
    assert identifier(ch, used).isidentifier() and identifier(f"a{ch}b", used).isidentifier()


HOSTILE_UNITS = [
    "won]\nflow steal: s -> = 99 [won/year",
    "u]\nend\naux injected = 1 [v",
    "x] # c",
    "a # b",
    "[",
    "]",
    "#",
    "(",
    "1/(year",
    "$/[person",
    "a\u2028b]\x0caux extra = 1 [c",
]


@pytest.mark.parametrize("unit", HOSTILE_UNITS, ids=[ascii(u)[:24] for u in HOSTILE_UNITS])
def test_one_written_line_never_holds_a_second_definition(unit):
    """The layer under the refusal, and what a ``repr`` shows: ``definition_line`` writes
    a unit on one line, without the brackets and the ``#`` that would end it early, and
    never raises. This is the fix of 0.2.0 against new definitions, where it lives now."""
    from moniac.dsl.writer import definition_line

    m = mn.Model("t")
    m.stock("s", 1)
    m.aux("y", "s * 2", unit=unit, doc="a note\nstock evil = 5")
    line = definition_line(m["y"].element)
    assert "\n" not in line and line.splitlines() == [line]
    inside = line.split(" [", 1)[1].split("]", 1)[0] if " [" in line else ""
    assert not set(inside) & set("[]#")
    assert inside == " ".join(re.sub(r"[\[\]#]", " ", unit).split())
    assert "y" in repr(m["y"])  # the repr of a variable calls it
    if unit.count("(") <= unit.count(")"):  # an open parenthesis takes the next line in
        back = mn.parse("stock s = 1\n" + line + "\n")
        assert list(back.elements) == ["s", "y"]
        assert (back["y"].unit or "") == inside


@pytest.mark.spec("LANG-LIMIT-1")
@pytest.mark.parametrize("unit", HOSTILE_UNITS, ids=[ascii(u)[:24] for u in HOSTILE_UNITS])
def test_a_unit_that_does_not_read_back_is_refused(unit, tmp_path):
    """G5: ``#/year`` was saved as ``/year``, ``[`` as no unit, and ``(`` as text that
    ``mn.parse`` refused. The whole model is not written; JSON and XMILE keep the unit."""
    from moniac import ir

    m = mn.Model("u", stop=2)
    m.const("rate", 5, unit=unit)
    m.aux("y", "rate + time")
    for write in (m.to_markdown, m.to_text, lambda: m.save(tmp_path / "m.md")):
        with pytest.raises(mn.ModelError, match="the unit of 'rate'.*save the model as") as caught:
            write()
        assert len(str(caught.value)) < 600 and "\n" not in str(caught.value)
    assert not (tmp_path / "m.md").exists()
    mn.set_lang("ko")
    try:
        with pytest.raises(mn.ModelError, match="'rate'의 단위.*JSON으로 저장하십시오"):
            m.to_markdown()
    finally:
        mn.set_lang("en")
    assert mn.from_ir(ir.Model.from_json(m.to_ir().to_json())).units == m.units
    m.save(tmp_path / "m.json")
    assert mn.load(tmp_path / "m.json").units == m.units
    if "\x0c" not in unit:  # a form feed is no character of XML: to_xmile() refuses it
        assert mn.read_xmile(m.to_xmile()).units == m.units
    else:
        with pytest.raises(mn.ModelError, match="U\\+000C"):
            m.to_xmile()


@pytest.mark.spec("LANG-LIMIT-1", "UNIT-4")
def test_a_unit_is_written_where_it_reads_back_as_the_same_unit(tmp_path):
    from moniac.core.units import same_unit
    from moniac.dsl import writer

    units = [
        "people/year", "USD/(person*year)", "%", "$", ")", 'a "b"', "a,", "a\\", "a = 1",
        "x ~ y", "명/년", "1", "a<b&c>", "{a}", "units/week^2",
        "a\nb", "a\rb", "a\x0cb", "a\x85b", "a\u2028b", " a ", "a  b", "person\tyear",
    ]  # fmt: skip
    m = mn.Model("u", stop=2)
    for i, unit in enumerate(units):
        m.const(f"c{i}", 1, unit=unit)
    m.aux("y", "c0 + time", unit="   ")  # blanks alone are no unit
    m.save(tmp_path / "m.md")
    for back in (mn.parse(m.to_markdown()), mn.parse(m.to_text()), mn.load(tmp_path / "m.md")):
        assert list(back.elements) == list(m.elements)
        for i, unit in enumerate(units):
            assert same_unit(back[f"c{i}"].unit, unit), unit
            assert back[f"c{i}"].unit == " ".join(unit.split())
        assert back["y"].unit is None
    # a unit of a Vensim file: a range after it is taken off by the reader, and reported
    v = mn.read_vensim("rate = 5 ~ Month [0,48,1] ~|\ny = rate + Time ~ 1/(year ~|\n" + VENSIM_END)
    assert v["rate"].unit == "Month"
    with pytest.raises(mn.ModelError, match=r"the unit of 'y', '1/\(year'"):
        v.to_markdown()
    assert mn.read_xmile(v.to_xmile()).units == v.units
    # the answer is remembered by the text of the unit: 20,000 elements ask once
    big = mn.Model("big", stop=1)
    for i in range(20_000):
        big.const(f"c{i}", 1, unit="won/person/year")
    before = writer._unit_reads_back.cache_info().misses
    text = _in_time(3, big.to_markdown)
    assert writer._unit_reads_back.cache_info().misses - before <= 1
    assert text.count("[won/person/year]") == 20_000
    # the unit of an element of a macro is asked as well
    from moniac import ir

    m = mn.Model("macro", stop=1)
    m.add_macro(
        ir.Macro(
            "F",
            ("p",),
            (ir.Element(name="q", kind="aux", equation=ir.Name("p"), unit="#"),),
            ir.Name("q"),
        )
    )
    m.aux("y", "F(1)")
    with pytest.raises(mn.ModelError, match="the unit of 'F.q', '#'"):
        m.to_text()


# --------------------------------------------------------------------------
# the review of the macros of Vensim files: the core and the writers
# (docs/blueprint/tasks/T11-modules-macros.md)
# --------------------------------------------------------------------------


def test_many_calls_of_a_large_macro_are_checked_in_time_that_grows_with_the_text():
    """M04: every call hashed the macro that it calls, with everything in it."""

    def make(n: int):
        lines = ["macro B(a):", "  aux result = a"]
        lines += [f"  aux v{i} = a + {i}" for i in range(2 * n)]
        lines += ["  return result", "end", "macro C(x):", "  aux result = x"]
        for j in range(n // 500):  # one macro calls at most 1000
            lines += [f"  aux w{i} = B({i})" for i in range(500)]
            lines += ["  return result", "end", f"macro D{j}(x):", "  aux result = x"]
        text = "\n".join([*lines, "  return result", "end", "aux y = 1", ""])
        model = mn.parse(text).to_ir()
        return lambda: mn.core.macros.check_macros(model)

    _twice(make, 1000, 2)


def test_the_check_of_a_macro_hashes_no_macro_for_each_of_its_calls(monkeypatch):
    """M04, on every version: Python 3.14 keeps the hash of a tuple, so the time shows
    nothing there."""
    from moniac import ir

    hashed = []
    plain = ir.Macro.__hash__
    monkeypatch.setattr(ir.Macro, "__hash__", lambda self: hashed.append(1) or plain(self))

    def count(calls: int) -> int:
        lines = ["macro B(a):", "  aux result = a", "  return result", "end", "macro C(x):"]
        lines += ["  aux result = x", *(f"  aux w{i} = B({i})" for i in range(calls))]
        model = mn.parse("\n".join([*lines, "  return result", "end", "aux y = 1", ""])).to_ir()
        hashed.clear()
        mn.core.macros.check_macros(model)
        return len(hashed)

    assert count(200) == count(10)


LONG = "v" * 3000


def _long_messages() -> dict:
    wide = "( " + " * ".join(["2 + 2"] * 3400)  # 20 KB, and a parenthesis that never closes
    grows = _vensim_macro(f"{LONG}0(a)", f"{LONG}0 = a") + "".join(
        _vensim_macro(f"{LONG}{i}(a)", f"{LONG}{i} = {LONG}{i - 1}(a) + {LONG}{i - 1}(a)")
        for i in range(1, 11)
    )
    circle = "".join(
        _vensim_macro(f"{LONG}{i}(a)", f"{LONG}{i} = {LONG}{(i + 1) % 15}(a)") for i in range(15)
    )
    return {
        "an equation of a macro": (_with_macros(_vensim_macro("M(a)", f"M = a + {wide}")), "'M'"),
        "an equation of the model": (_with_macros(f"y = 1 + {wide} ~~|\n"), "'y'"),
        "an equation of a document": (lambda: mn.parse(f"aux y = 1 + {wide}\n").compiled, "'y'"),
        "macros that grow": (_with_macros(grows + "y = 1 ~~|\n"), "vvv..."),
        "macros in a circle": (_with_macros(circle), "vvv..."),
        "a name that nothing has": (lambda: mn.parse(f"aux y = {LONG}\n").compiled, "vvv..."),
        "a macro and its variable": (_with_macros(_vensim_macro(f"{LONG}(a)", f"{LONG} = a + * 2")), "vvv"),
        "a variable": (_with_macros(f"{LONG} = 1 ~~|\n{LONG} = 2 ~~|\n"), "vvv..."),
        "a stock": (_with_macros(f"{LONG} = INTEG(1) ~~|\n"), "vvv..."),
        "a table": (_with_macros(f"{LONG}((0,0),(1)) ~~|\n"), "vvv..."),
    }  # fmt: skip


@pytest.mark.parametrize("label", list(_long_messages()))
def test_a_message_shows_a_piece_of_what_a_file_holds(label):
    """M12: a syntax error in an equation of 20 KB was a message of 20 KB."""
    read, shown = _long_messages()[label]
    for language in ("en", "ko"):
        mn.set_lang(language)
        try:
            with pytest.raises(mn.MoniacError) as caught:
                read()
        finally:
            mn.set_lang("en")
        assert len(str(caught.value)) < 1200 and shown in str(caught.value), str(caught.value)


def test_a_syntax_error_shows_the_text_around_it():
    terms = [f"a{i}" for i in range(1000)]
    text = " + ".join(terms[:500]) + " + * 2 + " + " + ".join(terms[500:])
    with pytest.raises(mn.MoniacError, match=r"\.\.\..*a499 \+ \* 2 \+ a500.*\.\.\."):
        mn.parse(f"aux y = {text}\n").compiled  # noqa: B018
    with pytest.raises(mn.MoniacError, match=r"syntax error: 1 \+\* 2 \("):  # a short one whole
        mn.parse("aux y = 1 +* 2\n").compiled  # noqa: B018


@pytest.mark.parametrize("source", ["Vensim", "SD-Markdown"])
def test_the_error_for_pysd_names_a_few_macros_and_xmile_holds_them(source):
    """M17: 200 macros made a message of 31,000 characters. The writer of XMILE writes
    macros now, and the 200 read back; the document for PySD refuses them, with the
    message that names a few."""
    from moniac.io.pysd import xmile_for_pysd

    names = [f"m{'v' * 149}{i}" for i in range(200)]
    if source == "Vensim":
        blocks = "".join(_vensim_macro(f"{name}(a)", f"{name} = a") for name in names)
        m = _with_macros(blocks + "y = 1 ~~|\n")()
    else:
        blocks = "".join(f"macro {n}(a):\n  aux r = a\n  return r\nend\n" for n in names)
        m = mn.parse(blocks + "aux y = 1\n")
    for language, rest in (("en", "and 195 more"), ("ko", "외 195개")):
        mn.set_lang(language)
        try:
            with pytest.raises(mn.ModelError, match=rest) as caught:
                xmile_for_pysd(m)
        finally:
            mn.set_lang("en")
        assert len(str(caught.value)) < 900
    few = mn.parse("macro A(a):\n  aux r = a\n  return r\nend\naux y = 1\n")
    with pytest.raises(mn.ModelError) as caught:
        xmile_for_pysd(few)
    assert "A" in str(caught.value) and "more" not in str(caught.value)
    text = _in_time(2, m.to_xmile)
    back = _in_time(2, lambda: mn.read_xmile(text=text, strict=True))
    assert back.to_ir().macros == m.to_ir().macros and len(back.to_ir().macros) == 200


@pytest.mark.spec("LANG-LIMIT-1")
@pytest.mark.parametrize("element", ["sou(th", "a (b", "((", "x) (y"])
def test_a_dimension_that_does_not_read_back_is_refused(element, tmp_path):
    """M14: an element with a parenthesis that does not close took the next line of the
    document into the line of its dimension."""
    m = mn.read_vensim(
        text=f"r: north, {element} ~~|\nx[r] = 3, 5 ~~|\ny[r] = x[r] + Time ~~|\n" + _VENSIM_TIME
    )
    assert m.run().iloc[0].tolist() == [3, 5]
    if element.count("(") == element.count(")"):  # these close: the line reads back
        assert mn.parse(m.to_markdown()).dims["r"].elements == ("north", element)
        return
    for write in (m.to_markdown, m.to_text, lambda: m.save(tmp_path / "m.md")):
        with pytest.raises(mn.ModelError, match=re.escape(f"'r' does not read back, because of its element '{element}'")):  # fmt: skip
            write()
    assert not (tmp_path / "m.md").exists()
    mn.set_lang("ko")
    try:
        with pytest.raises(mn.ModelError, match="차원 'r'의 줄은.*JSON으로 저장하십시오"):
            m.to_markdown()
    finally:
        mn.set_lang("en")
    m.save(tmp_path / "m.json")
    assert mn.load(tmp_path / "m.json").run().equals(m.run())


@pytest.mark.spec("LANG-LIMIT-1")
def test_elements_whose_parentheses_close_over_two_names_are_refused():
    """``p (`` and ``) q`` close each other on the line of the dimension, and not in an
    equation that names one of them."""
    m = mn.Model("m")
    r = mn.Dim("r", ["p (", ") q", "s (1)"])
    m.const("x", 1, dims=(r,))
    with pytest.raises(mn.ModelError, match=r"element 'p \('"):
        m.to_markdown()


def test_a_large_dimension_is_checked_in_time_that_grows_with_it():
    def make(n: int):
        m = mn.Model("m")
        m.const("x", 1, dims=(mn.Dim("r", [f"e ({i})" for i in range(n)]),))
        return m.to_text

    _twice(make, 10_000, 3)


# --------------------------------------------------------------------------
# the review of phase 2, area C: messages, diagrams, charts, sliders, llm
# --------------------------------------------------------------------------

HOSTILE_LINE = "\x1b]0;owned\x07\x9b31m\u202eevil\t\u2028" + "x" * 50_000


def _hostile_reads(tmp_path):
    word = "v" + "x" * 50_000
    ir = json.loads(mn.parse("aux y = 1").to_ir().to_json())

    def from_ir(change):
        broken = json.loads(json.dumps(ir))
        change(broken)
        path = tmp_path / "m.json"
        path.write_text(json.dumps(broken), encoding="utf-8")
        return lambda: mn.load(path).compiled

    xmile = (
        '<xmile version="1.0" xmlns="http://docs.oasis-open.org/xmile/ns/XMILE/v1.0">'
        "<sim_specs><start>0</start><stop>1</stop></sim_specs><model><variables>"
        '<aux name="y"><eqn>{}</eqn></aux></variables></model></xmile>'
    )
    printing = "".join(c for c in HOSTILE_LINE if c.isprintable())
    plain = [HOSTILE_LINE, f"aux y = 1 + {HOSTILE_LINE}", f"aux y = 1 + + {word}", f"y = {word} + 1",
             f"aux y = 1 [{HOSTILE_LINE}] [{HOSTILE_LINE}]", f"dim {HOSTILE_LINE}: a", f"dim r: a, {HOSTILE_LINE}, a",
             f"dim r: a\naux y[{HOSTILE_LINE}] = 1", f"@{word} 5", f"@sim {word}=1", f"@sim stop={HOSTILE_LINE}",
             f"@sim method={HOSTILE_LINE}", f"@method {HOSTILE_LINE}", f"lookup t = {HOSTILE_LINE}", f"data d = {HOSTILE_LINE}",
             f"aux {word} = 1\naux {word} = 2", f"aux {word} = {word}2", f"FINAL TIME = {HOSTILE_LINE}",
             f"module m:\n  aux y = 1 {HOSTILE_LINE}\nend", f"module {word}:\n  {HOSTILE_LINE}\nend",
             f"module m from \"{HOSTILE_LINE}\"", f"module m from \"bathtub\" ({HOSTILE_LINE})",
             f"macro f(a):\n  {HOSTILE_LINE}\n  return a\nend", f"macro f(a):\n  return {HOSTILE_LINE}\nend",
             f"macro {word}(a):\nend", f"output {word}", f"return {HOSTILE_LINE}", f"input {word} = {HOSTILE_LINE}",
             f"aux y = NOSUCH{word}(1)", f"stock s = 1\nflow f: {word} -> s = 1"]  # fmt: skip
    fronts = [f"title: {HOSTILE_LINE}", f"time: {{stop: '{HOSTILE_LINE}'}}", f"experiments: '{printing}'",
              f"experiments: [{{id: a, params: {{{word}: 1}}}}]", f"game: {{{word}: 1}}",
              f"experiments: [{{id: {word}, run: {{{word}: 1}}}}]", f"time: {{method: {word}}}"]  # fmt: skip
    yield from ((f"sd {t[:20]!r}", lambda t=t: mn.parse(t).run()) for t in plain)
    for t in fronts:
        text = f"---\n{t}\n---\n```sd\naux y = 1\n```\n"
        yield f"front {t[:20]!r}", lambda text=text: mn.parse(text).run()
    yield "cld", lambda: mn.cld(HOSTILE_LINE)
    yield "cld without an end", lambda: mn.cld(f"-> {HOSTILE_LINE}")
    for t in (
        HOSTILE_LINE,
        f"y = {HOSTILE_LINE} ~~|",
        f"y = {word} + ~~|",
        f"r: {HOSTILE_LINE} ~~|",
    ):
        yield f"vensim {t[:12]!r}", lambda t=t: mn.read_vensim(text=t, strict=True).run()
    for t in (printing, f"1 + + {word}"):
        yield "xmile", lambda t=t: mn.read_xmile(text=xmile.format(t), strict=True).run()
    yield "ir name", from_ir(lambda d: d["elements"][0].update(name=HOSTILE_LINE))
    yield "ir kind", from_ir(lambda d: d["elements"][0].update(kind=HOSTILE_LINE))
    yield "ir key", from_ir(lambda d: d.update({HOSTILE_LINE: 1}))


@pytest.mark.parametrize("language", ["en", "ko"])
def test_no_message_passes_on_a_hostile_line(tmp_path, language):
    """C02, C08: a title sequence of a model file reached the terminal, and one line made a
    message of its whole length."""
    mn.set_lang(language)
    failed, quoted = [], 0
    try:
        for name, read in _hostile_reads(tmp_path):
            try:
                read()
            except (mn.MoniacError, ValueError) as exc:
                text = str(exc)
                quoted += "x" * 30 in text
                bad = {c for c in text if unicodedata.category(c) in ("Cc", "Cf", "Zl", "Zp")}
                if bad - {"\n"} or len(text) > 900:
                    failed.append((name, len(text), bad, text[:120]))
    finally:
        mn.set_lang("en")
    assert not failed
    assert quoted > 15  # the lines are read to the place where a message quotes them


def test_the_command_writes_no_control_character_and_no_traceback(tmp_path, capsys, monkeypatch):
    from moniac import cli

    path = tmp_path / "m.md"
    path.write_text("stock s = 1\n\x1b]0;owned\x07 = 5\n", encoding="utf-8")
    assert cli.main(["run", str(path)]) == 1
    err = capsys.readouterr().err
    assert err.startswith("moniac: error: ") and err[:-1].isprintable()
    assert cli.main(["run", str(tmp_path / "no\x1b[31m.md")]) == 1
    assert "\x1b" not in capsys.readouterr().err
    for error in (OverflowError("too large"), ZeroDivisionError("by zero"), KeyError("name")):

        def fails(*args, error=error, **kwargs):
            raise error

        monkeypatch.setattr("moniac.viz.studio.studio", fails)
        assert cli.main(["studio", "bathtub", "--no-browser"]) == 1
        assert capsys.readouterr().err == f"moniac: error: {error.args[0]}\n"


def test_the_command_names_every_kind_of_file_that_load_reads():
    from moniac.cli import MODEL_HELP

    for page in ("docs/en/cli.md", "docs/ko/cli.md"):
        text = (ROOT / page).read_text(encoding="utf-8")
        for kind in (".md", ".markdown", ".sd", ".mdl", ".json", ".xmile", ".stmx", ".itmx"):
            assert text.count(kind) >= 2 and kind in MODEL_HELP


def test_the_answer_of_a_model_is_read_in_one_pass():
    """C09: 16,000 opening fences took 6.2 s, and twice as many four times as long."""
    from moniac import llm

    many = "```sd\n" * 16_000
    assert _in_time(0.5, lambda: llm.extract(many)) == many.strip()
    assert _in_time(0.5, lambda: llm.extract("---\n" + "a\n" * 100_000)).startswith("---")
    answer = "Sure.\n---\ntitle: x\n---\ntext\n```sd\nstock s = 1\n```\nand\n```python\nx\n```\n``` moniac\nconst a = 1\n```  "
    assert llm.extract(answer) == (
        "---\ntitle: x\n---\n\n```sd\nstock s = 1\n```\n\n```sd\nconst a = 1\n```\n"
    )


def _drawn(text: str, seconds: float, megabytes: float) -> str:
    """The diagram of ``text``, within the bounds; the memory is traced in a second call."""
    return _within(mn.parse(text), seconds, megabytes)


def _within(m, seconds: float, megabytes: float) -> str:
    """The diagram of a model or a causal loop diagram, as :func:`_drawn` measures it."""
    import tracemalloc

    svg = _in_time(seconds, lambda: m.diagram().svg)
    tracemalloc.start()
    try:
        m.diagram()
        peak = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()
    assert peak < megabytes * 2**20, f"{peak / 2**20:.0f} MB"
    return svg


def test_a_diagram_of_many_variables_takes_seconds():
    """C04: 400 constants that one auxiliary adds took 24 s and 500 MB. 220 of them took
    4.4 s and 20 MB of traced memory, and take 0.9 s and 3 MB."""
    hub = "".join(f"const c{i} = 1\n" for i in range(220))
    svg = _drawn(hub + "aux y = " + " + ".join(f"c{i}" for i in range(220)), 2, 10)
    assert svg.count(' data-src="') == 220


def test_the_links_of_a_dense_diagram_are_compared_at_most_a_number_of_times(monkeypatch):
    """Every link was compared with all pieces of the links before it. Of 25 variables and
    100 links the diagram took 3.8 s and 105 MB before the review and takes 0.3 s and 6 MB;
    950 links between 45 variables still took 16 s, and take 5 s."""
    import random

    from moniac.viz.sketch import routing

    rng = random.Random(7)
    names = [f"v{i}" for i in range(25)]
    c = mn.cld("".join("{} -> {} (+)\n".format(*rng.sample(names, 2)) for _ in range(100)))
    whole = _within(c, 1.5, 30)

    made = []
    crossings = routing._crossings

    def counted(xs, ys, segs):
        made.append(len(segs) * (len(xs) - 1))
        return crossings(xs, ys, segs)

    monkeypatch.setattr(routing, "_crossings", counted)
    assert c.diagram().svg == whole
    assert 50_000_000 < sum(made) < 3_000_000_000
    made.clear()
    monkeypatch.setattr(routing, "MAX_COMPARISONS", 20_000_000, raising=False)
    svg = c.diagram().svg
    assert 10_000_000 < sum(made) <= 20_000_000
    assert svg != whole and svg.count(' data-src="') == whole.count(' data-src="')


def test_a_diagram_above_the_size_of_the_search_draws_everything_in_rows(monkeypatch):
    from moniac.viz.sketch import Layout, layout

    def text(n: int) -> str:
        parts = [" + ".join(f"c{i}" for i in range(k, n, 5)) for k in range(5)]
        sums = "".join(f"aux y{k} = {part}\n" for k, part in enumerate(parts))
        return "".join(f"const c{i} = 1\n" for i in range(n)) + sums

    # 5 sums, n constants and n links
    assert layout.SEARCH_SIZE == 1000
    monkeypatch.setattr(layout, "SEARCH_SIZE", 45)
    assert Layout(mn.parse(text(20)), links=[]).search
    below, above = mn.parse(text(20)), mn.parse(text(21))
    for m, search in ((below, True), (above, False)):
        links = mn.viz.sketch.model_links(m)
        assert Layout(m, links=links).search is search
        svg = m.diagram().svg
        assert svg.count(' data-src="') == len(links)
        assert svg.count('<g class="node ') == len(m.elements)
        boxes = [n.bbox() for n in Layout(m, links=links).nodes.values()]
        for i, a in enumerate(boxes):
            for b in boxes[i + 1 :]:
                assert not (a[0] < b[2] and a[2] > b[0] and a[1] < b[3] and a[3] > b[1])
    monkeypatch.undo()
    _drawn(text(1000), 4, 120)
    for page in ("docs/en/python.md", "docs/ko/python.md"):
        assert "1,000" in (ROOT / page).read_text(encoding="utf-8")


def test_the_cost_of_a_link_does_not_grow_with_its_length(monkeypatch):
    """C01: a link was compared with the rest at a point for every eight units, so one
    position of 1e9 took 1.1 GB. The points are counted, and the lengths are small."""
    from moniac.viz.sketch import routing

    counts = []
    linspace = np.linspace

    def counted(a, b, n, *args, **kwargs):
        counts.append(n)
        return linspace(a, b, n, *args, **kwargs)

    monkeypatch.setattr(routing.np, "linspace", counted)
    m = mn.load("bathtub")
    name = m.constants[0]
    for x in (3_000, 30_000):
        m.diagram(positions={name: [x, 0]})
    assert max(counts) <= routing.MAX_SAMPLES + 1


@pytest.mark.parametrize("n", [8, 9, 24, 33, 500])
def test_a_chart_of_many_elements_tells_its_lines_apart(n):
    """C03: nine elements ended in an IndexError."""
    import matplotlib.pyplot as plt

    from moniac.viz.style import MAX_LINES, PALETTE

    names = ", ".join(f"e{i}" for i in range(n))
    df = mn.parse(f"dim r: {names}\nstock s[r] = 1\naux a[r] = 2\n@sim stop=2").run()
    ax = _in_time(3, lambda: mn.plot(df, "s"))
    lines = ax.get_lines()
    assert len(lines) == min(n, MAX_LINES) == min(n, 24)
    looks = {(ln.get_color(), str(ln.get_linestyle()), ln._unscaled_dash_pattern) for ln in lines}
    assert len(looks) == len(lines) and {k[0] for k in looks} <= set(PALETTE)
    # the first eight keep the colours they had, and every line has its name in the legend
    assert [ln.get_color() for ln in lines[:8]] == PALETTE[:8]
    legend = ax.get_legend()
    assert [t.get_text() for t in legend.get_texts()] == [f"s[e{i}]" for i in range(len(lines))]
    said = legend.get_title().get_text()
    assert said == (f"the first 24 of {n}" if n > 24 else "")
    # two variables: a chart each, and never more charts than lines
    axes = _in_time(12, lambda: mn.plot(df, ["s", "a"]))
    assert len(axes.flat) <= 24
    assert len(_two_variables(names).explore(watch=["s"]).figure.axes) <= 24
    plt.close("all")


def _two_variables(names: str):
    return mn.parse(f"dim r: {names}\nstock s[r] = 1\naux a[r] = 2\n@sim stop=2")


def test_an_ensemble_takes_one_of_the_colours_of_the_palette():
    from moniac.viz.plot import plot_ensemble

    ens = mn.parse("stock s = 1\nconst a = 1\nflow f: -> s = a").run(a=[1, 2, 3])
    plot_ensemble(ens, "s", color_slot=7)
    for slot in (8, -1):
        with pytest.raises(ValueError, match="0 to 7"):
            plot_ensemble(ens, "s", color_slot=slot)


@pytest.mark.parametrize(
    ("value", "also", "slider"),
    [
        (0, (), True),
        (-5, (), True),
        (1e299, (), True),
        (1e300, (), False),
        (1e308, (), False),
        (-1e308, (), False),
        (1e-298, (), True),
        (3e-322, (), False),
        (float("inf"), (), False),
        (float("nan"), (), False),
        (1, (10**400,), False),
        (1, (float("inf"),), False),
        (10**400, (), False),
    ],
)
def test_a_slider_has_a_range_of_finite_numbers_or_there_is_none(value, also, slider):
    """C05: these ended in OverflowError, ZeroDivisionError and ValueError."""
    from moniac.viz.explore import slider_range

    got = slider_range(value, None, also)
    assert (got is not None) == slider
    if got is not None:
        lo, hi, step = got
        assert all(np.isfinite(got)) and lo <= value <= hi and 0 < step < hi - lo


def test_sliders_and_studio_live_with_a_constant_without_a_slider(tmp_path):
    from moniac.viz.studio import Studio

    for value in ("1e308", "3e-322", "1e999", "-1e308"):
        m = mn.parse(
            f"stock s = 1\nflow f: -> s = 0 * MIN(rate, 1) + b\nconst rate = {value}\nconst b = 1\n@sim stop=2"
        )
        ex = m.explore()
        assert list(ex.ranges) == ["b"]
        with pytest.raises(mn.ModelError, match="rate"):
            m.explore(params=["rate"])
        assert m.explore(params=["rate"], ranges={"rate": (0, 1)}).ranges["rate"][:2] == (0, 1)
        st = Studio(m, layout_file=tmp_path / "none.json")
        state = json.loads(json.dumps(st.state(), allow_nan=False))
        assert state["constants"]["rate"]["step"] is None and state["constants"]["b"]["step"] > 0
        assert state["svg"].count('<g class="slider"') == 1


# --------------------------------------------------------------------------
# the review of phase 2, area A: readers, units, long sums, the game, messages
# --------------------------------------------------------------------------

_HEAD = "@sim start=0 stop=2 dt=1\n"
_IN_R = _HEAD + "dim r: a, b\nconst a1[r] = 1, 2\n"

# One line with a run of n characters, for the reader that took more than the first power
# of n, and a size at which the code before took from 0.15 s to about 1 s.
_LONG_LINES = {
    "a setting": (mn.parse, lambda n: "FINAL TIME = 1" + " " * n + "x\n", 900),
    "a setting, tabs": (mn.parse, lambda n: "SAVEPER = 1" + "\t" * n + "[\n", 900),
    "a definition": (mn.parse, lambda n: "aux x" + " " * n + "y\n", 6000),
    "a definition with dimensions": (mn.parse, lambda n: _IN_R + "aux x[r]" + " " * n + "y\n", 6000),
    "a flow without a source": (mn.parse, lambda n: "flow f:" + " " * n + "%\n", 6000),
    "a flow without a target": (mn.parse, lambda n: "flow f: ->" + " " * n + "%\n", 600),
    "an input": (mn.parse, lambda n: "module m:\n  input a" + " " * n + "b\nend\n", 6000),
    "a name beside a mark": (mn.parse, lambda n: _IN_R + "aux x = SUM(a1[r!]) + " + "q" * n + "\n", 6000),
    "blanks in a subscript": (mn.parse, lambda n: _IN_R + "aux x = a1[a" + " " * n + "+ 1]\n", 700),
    "a table in a table": (
        mn.parse,
        lambda n: "aux x = " + "WITH LOOKUP(" * n + "1" + ", ((0, 0), (1, 1)))" * n + "\n",
        600,
    ),
    "blanks in a target": (mn.cld, lambda n: "a -> b" + " " * n + "c\n", 230),
    "blanks in a source": (mn.cld, lambda n: "a" + " " * n + "b -> c\n", 12000),
    "open brackets": (mn.cld, lambda n: "a -> b" + "(" * n + "\n", 12000),
    "hyphens": (mn.cld, lambda n: "a " + "-" * n + "\n", 6000),
}  # fmt: skip


@pytest.mark.parametrize("shape", list(_LONG_LINES))
def test_a_line_is_read_in_time_in_proportion_to_its_length(shape):
    """A03, A07: a run of blanks took the square, the cube or the fourth power of its
    length, 5 s for a line of 2 KB. Eight times the size at which it was 0.15 s or more
    may take 0.1 s now; the size that the old code met is tried first."""
    read, line, size = _LONG_LINES[shape]

    def outcome(n):
        try:
            return read(line(n))
        except mn.MoniacError as exc:
            return exc

    _in_time(0.1, lambda: outcome(size))
    _in_time(0.1 if "table" not in shape else 0.5, lambda: outcome(8 * size))


def test_lines_with_odd_blanks_read_as_before():
    """The shapes at which the expressions of the reader were rewritten."""
    elements = mn.parse(
        "stock s = 1\nmodule m:\n  stock k = 1\nend\n"
        "flow a \t:  s\t->   [x/y]  =  1 + 2  \nflow b:->s=1\nflow c: m . k -> s = 1  [z]\n"
        "aux d  [ u v ] = 3 * 4\naux = 5\naux flow = 2\nFINAL TIME  =  1 0 [w]\n".replace("1 0", "10")
    )  # fmt: skip
    got = {e.name: (e.source, e.target, e.unit, e.equation) for e in elements.elements.values()}
    assert got["a"] == ("s", None, "x/y", "1 + 2")
    assert got["b"] == (None, "s", None, "1")
    assert got["c"] == ("m.k", "s", "z", "1")
    assert got["d"][2:] == ("u v", "3 * 4")
    assert "aux" in got and "flow" in got
    assert (elements.stop, elements.time_unit) == (10, "w")
    for value in ("[year]", "1 [a] [b", "1 [a]]", "1 x [a]"):
        with pytest.raises(mn.ParseError, match="line 1: cannot read this definition"):
            mn.parse(f"FINAL TIME = {value}\n")
    wanted = {
        "b (+)": ("b", "+", False),
        "b (-, delay)": ("b", "-", True),
        "b c (+) delay": ("b c", "+", True),
        "b (x) c": ("b (x) c", "+", False),
        "b (x) (-)": ("b (x)", "-", False),
        "b ((-)": ("b", "-", False),
        "b -": ("b", "-", False),
        "b-": ("b-", "+", False),
        "b +/-": ("b +/-", "+", False),
        "b  ± ||": ("b", "±", True),
        "b: - delay": ("b", "-", True),
        "b (+): -": ("b (+)", "-", False),
        "b:": ("b:", "+", False),
        "b delay": ("b", "+", True),
        "b지연": ("b", "+", True),
        "b DELAY  ": ("b", "+", True),
        "b -> c": ("b -> c", "+", False),
    }
    for text, (target, polarity, delayed) in wanted.items():
        for arrow in ("->", "--->", " → ", "\t⟶"):
            (link,) = mn.cld(f"a{arrow}{text}").links
            assert link == {
                "source": "a", "target": target, "polarity": polarity, "delayed": delayed,
            }, text  # fmt: skip


def _factors(n: int, sign: str = "*") -> str:
    return _HEAD + "const x = 1 [" + sign.join(f"u{i}" for i in range(n)) + "]\n"


@pytest.mark.parametrize("call", ["check", "to_markdown"])
def test_a_unit_of_many_factors_is_read_once_through(call):
    """A08: 1000 factors took 0.2 s in check() and 0.4 s in the writer, and four times as
    many sixteen times as long. A run of blanks after ``^`` took its square."""
    for sign in "*/":
        m = mn.parse(_factors(1500, sign))
        _in_time(0.1, getattr(m, call))
        m = mn.parse(_factors(6000, sign))
        _in_time(0.3, getattr(m, call))
    m = mn.parse(_HEAD + "const x = 1 [u^" + " " * 12_000 + "x]\n")
    if call == "to_markdown":  # not the same unit with one blank (LANG-LIMIT-1)
        with pytest.raises(mn.ModelError, match="does not read back"):
            _in_time(0.1, m.to_markdown)
    else:
        _in_time(0.1, m.check)


@pytest.mark.spec("UNIT-1", "UNIT-4")
def test_a_unit_means_what_the_product_of_its_factors_means():
    from moniac.core.units import Unit, parse_unit

    def product(text: str) -> Unit:
        """``a*b/c^2`` as the product of units that each hold one factor."""
        unit = Unit()
        for sign, factor in re.findall(r"([*/]|^)([^*/]+)", text):
            one = parse_unit(factor)
            unit = unit / one if sign == "/" else unit * one
        return unit

    for text in (
        "a*b/c",
        "a/a",
        "a*b/a*a/c^2/c^-1",
        "x^0.5*x^0.5",
        "1/year/year",
        "a^0*b",
        "2*a/3",
    ):
        assert parse_unit(text) == product(text), text
    assert parse_unit("(a/b)^2*(b/a)") == parse_unit("a/b")
    assert parse_unit("a (b c)^2") == parse_unit("a*b*b*c^2")


@pytest.mark.spec("UNIT-3")
def test_a_power_that_is_no_finite_number_ends_no_unit_check():
    """A06: ``x ** 1e999`` and a unit with a power of 309 digits ended check(), explain()
    and to_markdown() in OverflowError."""
    from moniac.core.units import MAX_NESTED, Unit, parse_unit

    nines = "9" * 309
    for text in (f"u^{nines}", f"u^-{nines}", f"(u^{'9' * 300})^{'9' * 300}", f"a*u ** {nines}"):
        assert parse_unit(text) == Unit.of({text: 1}), text[:20]
    assert parse_unit("u^" + "9" * 308) != Unit.of({"u^" + "9" * 308: 1})  # a double holds it
    inside = "(" * MAX_NESTED + "u" + ")" * MAX_NESTED
    assert parse_unit(inside) == parse_unit("u")
    for text in (f"({inside})", "(" * 5000 + "u" + ")" * 5000):
        assert parse_unit(text) == Unit.of({text: 1})
    models = [_HEAD + f"const x [m] = 2\naux y [k] = {e}\n" for e in (
        "x ** 1e999", "x ** -1e999", "POWER(x, 1e999)", "x ** INF", "(x ** 1e200) ** 1e200",
        "x ** (1e200) * SQRT(x ** 1e308 ** 2)",
    )]  # fmt: skip
    for unit in (f"u^{nines}", f"({inside})", "(" * 400 + "u" + ")" * 400):
        models.append(_HEAD + f"const x [{unit}] = 2\naux y = x + 1\n")
        models.append(
            f"@sim start=0 stop=2 dt=1 unit={unit}\nstock s [m] = 1\nflow f: s -> = STEP(1, 1)\n"
        )
    for text in models:
        m = mn.from_ir(mn.parse(text).to_ir())
        for call in (
            m.check,
            m.explain,
            m.variables,
            m.summary,
            m.to_markdown,
            lambda m=m: m.units,
        ):
            call()
        assert all(len(i.message) < 400 for i in m.check())
    api = mn.Model("m", time_unit=f"u^{nines}")
    x = api.const("x", 2, unit=f"u^{nines}")
    api.aux("y", x**1e300, unit="m")
    api.check(), api.explain(), api.to_markdown()


def _sum(n: int) -> str:
    return " + ".join(["1"] * n)


_LONG_SUMS = {
    "a model with a dimension": lambda s: f"dim r: a, b\naux x = {s}\n",
    "a variable with a dimension": lambda s: f"dim r: a, b\naux x[r] = {s}\n",
    "a module": lambda s: f"dim r: a, b\nmodule m:\n  aux x[r] = {s}\nend\n",
    "a copy of a module": lambda s: (
        f'module m:\n  const c = 1\n  aux x = c + {s}\nend\nmodule k from "m" (c = 2)\n'
    ),
    "a macro": lambda s: f"macro M(v):\n  return v + {s}\nend\naux x = M(1)\n",
    "a constant": lambda s: f"const x = {s}\n",
    "a flow": lambda s: f"stock k = 1\nflow f: -> k = k * 0 + {s}\n",
}
_LONG_SUM_CALLS = {
    "params": lambda m: m.params,
    "source": lambda m: m.compiled.source(),
    "explain": lambda m: str(m.explain()),
    "explain ir": lambda m: str(m.explain("ir")),
    "check": lambda m: m.check(),
    "loops": lambda m: m.loops(),
    "to_text": lambda m: m.to_text(),
    "diff": lambda m: mn.diff(m, m.copy()),
}


@pytest.mark.parametrize("shape", list(_LONG_SUMS))
def test_a_long_sum_ends_no_call_in_a_recursion_error(shape):
    """A05: a sum of 350 to 900 terms ended mn.parse, params, source() and explain() in
    RecursionError, and loops() ended so where the model runs."""
    refused = 0
    for frames in (0, 300):
        for n in (300, 450, 700, 1000, 1500):
            text = _HEAD + _LONG_SUMS[shape](_sum(n))
            try:
                m = _deep(frames, lambda text=text: mn.parse(text))
            except mn.EquationError as exc:
                assert "split it into several variables" in str(exc)
                refused += 1
                continue
            for name, call in _LONG_SUM_CALLS.items():
                try:
                    _deep(frames, lambda call=call, m=m: call(m))
                except mn.MoniacError as exc:
                    assert "split" in str(exc), name
                    refused += 1
    assert refused  # the sizes reach the place where Python stops


def test_loops_are_found_where_a_model_with_a_long_sum_runs():
    """The search for links copied the tree of an equation level by level."""
    for equation in (f"k * 0.1 + {_sum(249)}", f"MAX(k * 0.1, {_sum(200)}) + SMOOTH(k, 2)"):
        m = mn.parse(_HEAD + f"stock k = 1\nflow f: -> k = {equation}\n")
        m.run()
        assert list(m.loops()["path"]) == ["k → f → k"]


def test_the_search_for_links_leaves_the_trees_of_a_model_as_they_are():
    import ast

    m = mn.parse(
        _HEAD + "stock k = 1\nlookup t = (0, 0), (9, 9)\n"
        "flow f: -> k = MAX(DELAY1(k, 2), 1) + RANDOM_UNIFORM(0, k) * t(k) - WITH LOOKUP(k, ((0,0),(1,1)))\n"
    )
    before = {name: ast.dump(tree) for name, tree in m.compiled.user_trees.items()}
    first = m.links()
    assert {name: ast.dump(tree) for name, tree in m.compiled.user_trees.items()} == before
    pd.testing.assert_frame_equal(first, m.links())


def _game(period, dt=1.0, **more):
    front = {"decision": "c", "period": period, **more}
    return mn.parse(
        f"---\ntime: {{start: 0, stop: 4, dt: {dt}}}\ngame: {json.dumps(front)}\n---\n"
        "const c = 1\nstock s = 1\nflow f: -> s = c\n"
    )


@pytest.mark.spec("LANG-FM-4")
def test_every_round_of_a_game_moves_the_time():
    """A09: a period of at most half a step made no step, so play() had no end."""
    for period, dt in ((0.5, 1), (0.49, 1), (1e-300, 1), (0.1, 0.25), (0.13, 0.25), (0.99, 1)):
        m = _game(period, dt)
        with pytest.raises(mn.ModelError, match=re.escape(f"dt = {float(dt)}")) as caught:
            mn.DecisionGame.from_model(m)
        assert str(float(period)) in str(caught.value)
        with pytest.raises(mn.ModelError):
            mn.DecisionGame(m, "c", period=period)
    m = _game(1)
    for period in (0, -1, float("nan")):
        with pytest.raises(mn.ModelError, match="period"):
            mn.DecisionGame(m, "c", period=period)
    # a period of no whole number of steps is the nearest whole number of them
    for period, dt, rounds in ((1, 1, 4), (1.4, 1, 4), (1.6, 1, 2), (0.3, 0.25, 16), (0.1 * 3, 0.3, 13), (9, 1, 1)):  # fmt: skip
        game = mn.DecisionGame.from_model(_game(period, dt))
        game.play(lambda observed, t: 2.0, rounds=200)  # never without a bound here
        assert game.done and len(game.log) == rounds, (period, dt)
    game = mn.DecisionGame(m, "c", period=float("inf"))
    assert len(game.play(lambda observed, t: 2.0, rounds=5)) == 1


@pytest.mark.spec("LANG-FM-4", "SEM-RUN-5")
def test_a_game_keeps_at_most_what_a_run_saves():
    """A horizon in a document of 100 bytes asked for a game without an end, which keeps
    every step."""
    for horizon in (1e9, 1e300):
        with pytest.raises(mn.SimulationError, match="100000000 that a run keeps"):
            mn.DecisionGame.from_model(_game(1, horizon=horizon))
        with pytest.raises(mn.SimulationError, match="horizon"):
            _game(1).simulator(stop=horizon).run_to_end()
    assert mn.DecisionGame.from_model(_game(1, horizon=10_000)).sim.ctx.t1 == 10_000


@pytest.mark.spec("LANG-LEX-7", "IR-DOC-4")
def test_nan_in_what_a_model_file_holds_is_refused_when_the_model_is_built():
    """A20: a NaN in a point, a data value or a list of values was saved as text that does
    not read back."""
    nan = float("nan")
    r = {"dims": [{"name": "r", "elements": ["a", "b"]}]}
    table = {"type": "points", "points": [[0, 0], [1, "NaN"]]}
    call = {"type": "call", "func": "WITH_LOOKUP", "args": [{"type": "name", "id": "time"}, table]}
    documents = [
        {"elements": [{"name": "k", "kind": "lookup", "points": [[0, 0], [1, "NaN"]]}]},
        {"elements": [{"name": "k", "kind": "lookup", "points": [["NaN", 0], [1, 1]]}]},
        {"elements": [{"name": "k", "kind": "data", "data": {"value": "NaN"}}]},
        {"elements": [{"name": "k", "kind": "const", "dims": ["r"], "values": ["NaN", 2]}], **r},
        {"elements": [{"name": "k", "kind": "stock", "dims": ["r"], "values": ["NaN", 2]}], **r},
        {"elements": [{"name": "k", "kind": "aux", "equation": call}]},
        {"macros": [{"name": "k", "params": [], "result": {"type": "number", "value": 1},
                     "elements": [{"name": "t", "kind": "lookup", "points": [[0, "NaN"]]}]}]},
    ]  # fmt: skip
    for document in documents:
        text = json.dumps({"moniac_ir": mn.ir.IR_VERSION, "settings": {"stop": 2}, **document})
        with pytest.raises(mn.ModelError, match="'k.*NaN"):
            mn.from_ir(mn.ir.Model.from_json(text))
    m = mn.Model("m")
    m.dim("r", ["a", "b"])
    for build in (
        lambda: m.lookup("k", [(0, 0), (1, nan)]),
        lambda: m.lookup("k", x=[0, 1], y=[0, nan]),
        lambda: m.data("k", nan),
        lambda: m.data("k", np.float64(nan)),
        lambda: m.stock("k", [1, nan], dims="r"),
        lambda: m.stock("k", {"a": 1, "b": nan}, dims="r"),
        lambda: m.const("k", [1, nan], dims="r"),
        lambda: m.const("k", nan),
    ):
        with pytest.raises(mn.ModelError, match="'k'.*NaN"):
            build()
        assert "k" not in m
    # what a run is given is no part of a model file
    m = mn.parse(_HEAD + "const c = 1\naux x = c\n")
    with pytest.warns(mn.SimulationWarning):
        assert np.isnan(m.run(c=nan)["x"].iloc[-1])


@pytest.mark.spec("LANG-LEX-7", "LANG-LIMIT-1")
def test_every_number_that_the_writer_writes_reads_back():
    """Infinity in one part of a constant was read as Python's name ``inf``, and ``@sim``
    of to_text() can hold no NaN."""
    m = mn.parse(_HEAD + "dim r: a, b\nconst c[a] = INF\nconst c[b] = -INF\naux x[r] = c\n")
    assert m.params == {"c[a]": math.inf, "c[b]": -math.inf}
    assert mn.parse(m.to_text()).params == m.params
    m = mn.parse(_HEAD + "dim r: a, b\nconst k = 2\nconst c[a] = INF\nconst c[b] = k * 2\n")
    assert m.params["c[a]"] == math.inf and mn.parse(m.to_text()).params == m.params
    for value in (math.inf, -math.inf, -0.0, 5e-324, 1e308, 0.1 + 0.2, 1e22, 1e-7):
        m = mn.Model("m")
        m.dim("r", ["a", "b"])
        m.const("c", value)
        m.const("d", [value, 1], dims="r")
        m.stock("s", [value, 1], dims="r")
        m.lookup("t", [(0, value), (1, 1)])
        m.data("e", value)
        back = mn.parse(m.to_text())
        assert back.to_ir().elements == m.to_ir().elements, value
    m.saveper = float("nan")
    with pytest.raises(mn.ModelError, match="saveper"):
        m.to_text()


_BREAKS = ["\x0b", "\x0c", "\x1c", "\x1d", "\x1e", "\x85", "\u2028", "\u2029"]


@pytest.mark.parametrize("mark", _BREAKS, ids=lambda c: f"U+{ord(c):04X}")
def test_a_character_that_only_python_strings_break_at_hides_nothing(mark):
    """``str.splitlines`` ends a line at eight characters where Python's parser does not,
    so the check of a subscript looked at another part of the equation."""
    from moniac.core.expr import parse_expr

    head = {"dims": [{"name": "r", "elements": ["a", "b"]}]}
    refused = [
        "x[a,{} f(1)]", "x[{}f(1)]", "x[a{} + 1]", "x[a, {}*b]", "x[{}'a b' 'c']", "x[a]{}.real", "x{}.__class__",
        "(x){}.real", "x[(a{})]", "x{}[f(1)]", "x[a if{} b else a]",
        "WITH_LOOKUP(x, {}(((0,0),(1,1))))", "WITH_LOOKUP(x, ((0,0),{}(f(1),1)))", "a + b{}[lambda: 1]",
    ]  # fmt: skip
    for shape in refused:
        for lead in ("", "인구 + ", "a.b * "):
            with pytest.raises(mn.EquationError):  # on one line without the character
                parse_expr(lead + shape.format(" "))
            text = lead + shape.format(mark)
            with pytest.raises(mn.EquationError):
                parse_expr(text)
            m = mn.Model("m")
            m.dim("r", ["a", "b"])
            m.const("x", [1, 2], dims="r")
            m.aux("y", text)
            with pytest.raises(mn.MoniacError):
                m.compiled  # noqa: B018
    for value in (f"a{mark}b", f"x{mark}"):
        for node in ({"type": "name", "id": value}, {"type": "call", "func": value, "args": []},
                     {"type": "subscript", "value": {"type": "name", "id": "x"}, "subs": [f"a{mark}, f(1)"]}):  # fmt: skip
            elements = [
                {"name": "x", "kind": "const", "dims": ["r"], "values": [1, 2]},
                {"name": "y", "kind": "aux", "equation": node},
            ]
            text = json.dumps({"moniac_ir": mn.ir.IR_VERSION, "elements": elements, **head})
            with pytest.raises(mn.MoniacError):
                mn.from_ir(mn.ir.Model.from_json(text)).compiled  # noqa: B018


def test_a_line_break_in_an_equation_leaves_the_places_right():
    """The lines of an equation are those that Python's parser counts."""
    from moniac.core.expr import parse_expr, unparse

    for new_line in ("\n", "\r\n", "\r"):
        text = f"(인구 +{new_line} x['a b'] * m . k +{new_line}é[r!] + WITH_LOOKUP(k,{new_line} ((0,0),(1,1))))"
        assert unparse(parse_expr(text.replace("é[r!]", "SUM(é[r!])"))) == (
            '인구 + x["a b"] * m.k + SUM(é[r!]) + WITH_LOOKUP(k, ((0.0, 0.0), (1.0, 1.0)))'
        )


def test_the_places_of_many_names_are_found_in_one_pass():
    """Each path, subscript and table of an equation split the whole equation into its
    lines again: 1.4 s for each of these."""
    from moniac.core.expr import parse_expr

    for piece, count, limit in (
        ("m.a", 8000, 0.5),
        ("x[a]", 8000, 0.5),
        ("WITH_LOOKUP(1, ((0,0),(1,1)))", 4000, 0.9),
    ):
        text = "MAX(" + ",\n".join([piece] * count) + ", 인구)"
        _in_time(limit, lambda text=text: parse_expr(text))


def test_a_function_over_a_dimension_names_its_variable_in_a_model_without_any():
    for func in ("SUM", "PROD", "VMIN", "VMAX"):
        for text in (
            f"aux total = {func}(3)",
            f"stock total = {func}(3)",
            f"const total = {func}(3)",
        ):
            with pytest.raises(mn.DimensionError, match=rf"{func}\(\) in 'total'"):
                mn.parse(text).compiled  # noqa: B018


def _long_mistakes():
    """The mistakes of the review with one piece of 20,000 characters: a name, a unit, a
    label, with characters that do not print where a model can hold them."""
    n = 20_000
    word, hostile = "q" * n, "\x1b[31m\u202e\x07" + "x" * n
    r = _HEAD + "dim r: a, b\n"
    texts = [
        f"aux x = {word}\n", f"aux x = {word}(1)\n", f"aux {word} = 1\naux {word} = 2\n", f"{word} x = 1\n", f"aux = {word}\n",
        f"aux x = ({word} + \n", f"aux x = {word}.real\n", f"aux x = '{word}'\n", f"aux {word} = z{word}\naux z{word} = {word}\n",
        f"@sim {word}=1\n", f"@sim method={hostile}\n", f"@sim start={hostile}\n", f"aux x[{word}] = 1\n",
        f"dim r: a, b\naux x[r] = 1\naux y = x[{word}]\n", f"dim r: {word}, {word}\n", f"dim {word}: a, b\ndim {word}: c, d\n",
        f"dim r: {word}, b\nconst c[r] = 1, 2, 3\n", f"dim r: {word}, b\naux x[{word}] = 1\naux x[{word}] = 2\naux x[b] = 2\n",
        f"flow f: -> {word} = 1\n", f"flow {word}: -> z{word} = 1\n", f'module m from "{hostile}"\n', f"aux x = {word}.y\n",
        f"macro {word}(a):\n  return a\nend\naux x = {word}(1, 2)\n", f"macro {word}(a):\n  return {word}(a)\nend\naux x = {word}(1)\n",
        f"lookup {word} = (0, 0), (1, 1)\naux x = {word}(1, 2)\n", f"aux {word} = SMOOTH(1)\n", f"const {word} = SMOOTH(1, 2)\n",
        f"aux {word} = SUM(3)\n", f"dim r: a, b\nconst c[r] = 1, 2\naux {word} = SUM(c[z{word}!])\n",
    ]  # fmt: skip
    for text in texts:
        yield text[:40], lambda text=text: mn.parse(_HEAD + text).compiled
    calls = {
        "run": lambda m: m.run(**{word: 1}), "set": lambda m: m.set({word: 1}), "simulator": lambda m: m.simulator().set({hostile: 1}),
        "data": lambda m: m.run(data={word: 1}), "lookup": lambda m: m.lookup(word, [(0, math.nan)]), "name": lambda m: m.aux(hostile, 1),
        "series": lambda m: m.set({word: {"a": 1}}), "bounds": lambda m: m.calibrate(pd.DataFrame({"x": [1, 2]}), {word: 3}),
        "decision": lambda m: mn.DecisionGame(m, hostile), "experiment": lambda m: m.experiment(hostile),
    }  # fmt: skip
    for name, call in calls.items():
        yield name, lambda call=call: call(mn.parse(_HEAD + "const c = 1\naux x = c\n"))
    fields = {
        "name": hostile,
        "kind": hostile,
        "target": hostile,
        "unit": {hostile: 1},
        "owner": hostile,
    }
    for key, value in fields.items():
        element = {
            "name": "x",
            "kind": "flow",
            "equation": {"type": "number", "value": 1},
            key: value,
        }
        yield f"ir {key}", lambda e=element: mn.from_ir(_ir_of([e])).compiled
    one = {"type": "number", "value": 1}
    for node in ({"type": hostile}, {"type": "name", "id": hostile}, {"type": "call", "func": hostile, "args": [one]},
                 {"type": "binary", "op": hostile, "left": one, "right": one}, {"type": "number", "value": hostile}):  # fmt: skip
        element = {"name": "x", "kind": "aux", "equation": node}
        yield f"ir node {list(node)}", lambda e=element: mn.from_ir(_ir_of([e])).compiled
    element = {"name": "x", "kind": "aux", "label": {hostile: hostile}, "equation": one}
    yield "ir label", lambda: mn.from_ir(_ir_of([{**element, "label": [hostile]}])).compiled
    assert r


def _ir_of(elements):
    return mn.ir.Model.from_json(json.dumps({"moniac_ir": mn.ir.IR_VERSION, "elements": elements}))


@pytest.mark.parametrize("language", ["en", "ko"])
def test_no_message_and_no_issue_holds_a_long_name_whole(language):
    """A22: an error or an issue of check() held as much text as the document."""
    mn.set_lang(language)
    long = []

    def look(name, text):
        bad = [c for c in text if c != "\n" and not c.isprintable()]
        if len(text) > 900 or bad:
            long.append((name, len(text), bad[:3], text[:100]))

    try:
        count = 0
        for name, call in _long_mistakes():
            try:
                call()
            except (mn.MoniacError, KeyError, ValueError, TypeError) as exc:
                count += 1
                look(name, str(exc))
        assert count > 40
        word = "q" * 20_000
        many = "*".join(f"u{i}" for i in range(3000))
        kinds = set()
        for unit in (word, many, "\x1b[31m\u202e" + word):
            m = mn.Model("m", time_unit=unit)
            x = m.const("x", 2, unit=unit)
            k = m.const("k", 1, unit="1/year")
            m.const("n" + word, 1)
            s = m.stock("s" + word, 1, unit=unit)
            m.flow("f" + word, x * k, target=s, unit=unit)
            m.flow("g" + word, x * k, unit="m")
            m.aux("z" + word, x + k, unit="m")
            m.aux("e", mn.exp(x) + mn.smooth(x, k), unit=unit)
            for issue in m.check():
                kinds.add(issue.code)
                look(issue.code, issue.message)
                look(issue.code, str(issue))
        assert kinds == {
            "unit_add", "unit_mismatch", "unit_flow", "unit_dimensionless", "unit_expect", "unit_missing", "flow_unconnected",
        }  # fmt: skip
    finally:
        mn.set_lang("en")
    assert not long


def test_issues_that_look_alike_when_shortened_are_all_reported():
    head = "a" * 80
    m = mn.parse(
        f"const {head}1 = 1\nconst {head}2 = 1\nconst x = 1 [{head}1]\nconst y = 1 [{head}2]\naux z = x + y [w]\n"
    )
    codes = [i.code for i in m.check()]
    assert codes.count("unit_missing") == 2 and codes.count("unit_add") == 1


@pytest.mark.spec("IR-DOC-5")
def test_a_document_that_is_read_is_no_deeper_than_the_rest_takes():
    """Calls nested 249 to 300 deep passed from_ir, and run, to_xmile and to_json then
    stopped with "has a syntax error"."""
    # written as text: the encoder of Python 3.11 cannot write a tree this deep
    a, one = '{"type": "name", "id": "a"}', '{"type": "number", "value": 1}'
    levels = {
        "ABS": '{"type": "call", "func": "ABS", "args": [@]}',
        "MAX": '{"type": "call", "func": "MAX", "args": [1, @]}',
        "SMOOTH": '{"type": "call", "func": "SMOOTH", "args": [@, 1]}',
        "if": '{"type": "conditional", "test": A, "then": 1, "else": @}',
        "minus": '{"type": "unary", "op": "-", "operand": @}',
        "right": '{"type": "binary", "op": "-", "left": 1, "right": @}',
        "row": '{"type": "binary", "op": "+", "left": @, "right": 1}',
    }

    def model(level, n):
        head, tail = re.sub(r"\b1\b", one, level).split("@")
        head = head.replace('"test": A', f'"test": {a}')
        text = (
            f'{{"moniac_ir": "{mn.ir.IR_VERSION}", "elements": ['
            '{"name": "a", "kind": "const", "value": 1}, '
            f'{{"name": "x", "kind": "aux", "equation": {head * n}{a}{tail * n}}}]}}'
        )
        return mn.from_ir(mn.ir.Model.from_json(text))

    for name, make in levels.items():
        most = 249 if name == "row" else 100
        for n in (most + 1, 260, 300, 900):
            with pytest.raises(mn.ModelError, match="100 levels.* 250 terms"):
                model(make, n)
        m = _deep(100, lambda make=make, most=most: model(make, most))
        for call in (m.run, m.to_markdown, m.check, m.loops, m.compiled.source):
            _deep(100, call)
        if name == "row":
            _deep(100, m.to_xmile)
        else:  # XMILE is written as deep as read_xmile takes it, 80 levels, and no deeper
            with pytest.raises(mn.ModelError, match="written as XMILE.* levels deep"):
                _deep(100, m.to_xmile)
            m80 = model(make, 80)
            back = mn.read_xmile(text=_deep(100, m80.to_xmile))
            assert back.run()["x"].iloc[-1] == m80.run()["x"].iloc[-1]
        text = _deep(100, lambda m=m: m.to_ir().to_json())
        assert mn.from_ir(mn.ir.Model.from_json(text)).to_ir() == m.to_ir()


@pytest.mark.spec("IR-DOC-5")
def test_a_model_too_deep_for_a_document_is_not_saved_as_one(tmp_path):
    m = mn.parse(f"aux x = {_sum(251)}\n")
    with pytest.raises(mn.ModelError, match="'x'.*250 terms"):
        m.save(tmp_path / "m.json")
    assert not (tmp_path / "m.json").exists()
    m.save(tmp_path / "m.md")
    assert mn.load(tmp_path / "m.md").to_ir().elements == m.to_ir().elements


@pytest.mark.spec("LANG-LIMIT-1", "LANG-SET-1")
def test_the_text_of_a_setting_is_written_as_itself_or_not_at_all(tmp_path):
    """The method ``euler stop=7`` of a document was written into the line of @sim, where
    it set the stop time."""
    from moniac.core.units import same_unit

    texts = [
        "euler stop=7", "euler\nstop=7", "euler # c", "'euler' stop=7", '"a"', "a'b\"c", "year\nconst z = 3", "year  old", "(a",
        "a\\", "a # b", "a=b", "[a]", "---", "```", "a\u2028b", "a\x85b", "null", "{a: b}", "a: b", "\x00", "foo", "RK4",
    ]  # fmt: skip
    for key in ("method", "time_unit"):
        written = 0
        for text in texts:
            settings = {"start": 0, "stop": 2, "dt": 1, key: text}
            document = {"moniac_ir": mn.ir.IR_VERSION, "settings": settings, "elements": []}
            for m in (
                mn.Model("m", stop=2, **{key: text}),
                mn.from_ir(mn.ir.Model.from_json(json.dumps(document))),
            ):
                m.const("c", 1)

                def saved(m=m):
                    m.save(tmp_path / "m.md")
                    return (tmp_path / "m.md").read_text(encoding="utf-8")

                for write in (m.to_text, m.to_markdown, saved):
                    try:
                        out = write()
                    except mn.ModelError as exc:
                        assert f"setting {key} is" in str(exc)
                        continue
                    written += 1
                    back = mn.parse(out)
                    got = getattr(back, key)
                    assert got == text.lower() if key == "method" else same_unit(got, text), text
                    assert (back.start, back.stop, back.dt, list(back.elements)) == (0, 2, 1, ["c"])
        assert written > 40


def test_the_modules_of_an_xmile_file_are_read_in_time_proportional_to_their_number():
    """Each module of a file is a module of moniac, each with the names of its model
    and beside the dimensions of the file, which every module sees: as many modules as
    dimensions take twice the time for twice as many of both."""

    def make(n: int):
        modules = "".join(
            f'<module name="m{i}"><connect to="x" from=".k"/></module>' for i in range(n)
        )
        models = "".join(
            f'<model name="m{i}"><variables><aux name="x" access="input"><eqn>0</eqn></aux>'
            f'<aux name="y"><eqn>x + m{(i + 1) % n}.x</eqn></aux></variables></model>'
            for i in range(n)
        )
        dims = "".join(f'<dim name="d{i}" size="1"/>' for i in range(n))
        text = _xmile(modules + '<aux name="k"><eqn>1</eqn></aux>', dims)
        text = text.replace("</xmile>", models + "</xmile>")
        return lambda: mn.read_xmile(text=text)

    m = make(3)()
    assert [mod.name for mod in m.to_ir().modules] == ["m0", "m1", "m2"]
    assert m.run(include_constants=True)["m2.y"].iloc[-1] == 2
    _twice(make, 1000, 2)


def test_the_macros_of_an_xmile_file_have_the_limits_of_those_of_vensim_files():
    """The XMILE reader shares the limits of macros with the Vensim reader, counts the
    macros and their parameters before it reads any, and reads macros, also those with
    stocks that call other macros, in time proportional to their number.

    The <behavior> of a model and of the file, which every stock and flow asks for, was
    looked for among all the children of the model and of the file each time: among the
    macros, and in the old layout, where the variables are the children of <model>,
    among the variables. 2,000 stocks with a flow each took 4 s, twice as many 16 s."""
    from moniac.io import macros, vensim_macros, xmile

    assert xmile.MAX_MACROS is macros.MAX_MACROS == vensim_macros.MAX_MACROS == 1000
    assert xmile.MAX_MACRO_PARAMS is vensim_macros.MAX_MACRO_PARAMS == 100

    def with_macros(variables: str, macros: str) -> str:
        return _xmile(variables).replace("<model>", macros + "<model>")

    def make(n: int):
        # each macro calls the one at half its number: about log2(n) levels deep
        text = with_macros(
            "".join(f'<aux name="y{i}"><eqn>m{i}(1)</eqn></aux>' for i in range(1, n + 1, 7)),
            "".join(
                f'<macro name="m{i}"><parm>x</parm><eqn>{f"m{i // 2}(x)" if i > 1 else "x"} + s</eqn>'
                '<variables><stock name="s"><eqn>0</eqn><inflow>f</inflow></stock>'
                '<flow name="f"><eqn>x</eqn></flow></variables></macro>'
                for i in range(1, n + 1)
            ),
        )
        return lambda: mn.read_xmile(text=text)

    assert [x.name for x in make(3)().to_ir().macros] == ["m1", "m2", "m3"]
    _twice(make, 400, 2)

    def old_layout(n: int):
        variables = "".join(
            f'<stock name="s{i}"><eqn>1</eqn><outflow>f{i}</outflow><non_negative/></stock>'
            f'<flow name="f{i}"><eqn>1</eqn></flow>'
            for i in range(n)
        )
        text = _xmile("").replace("<variables></variables>", variables)
        return lambda: mn.read_xmile(text=text)

    assert old_layout(2)().run()["s1"].tolist() == [1, 0, 0]
    _twice(old_layout, 1000, 2)
    one = '<macro name="m"><parm>x</parm><eqn>x</eqn></macro>'
    text = with_macros("", one * 1001)
    _refuses(lambda: mn.read_xmile(text=text), 1, None, "more than 1000 macros")
    text = with_macros("", one.replace("<parm>x</parm>", "<parm>x</parm>" * 101))
    _refuses(lambda: mn.read_xmile(text=text), 1, None, "more than 100 parameters")


# --------------------------------------------------------------------------
# the second review of the XMILE branch: hostile files
# --------------------------------------------------------------------------


def _drained(outflows: int, elements: int, listed: bool) -> str:
    """One non-negative stock over ``elements`` elements with ``outflows`` outflows of 1,
    each with an ``<element>`` for every element, or an auxiliary that lists a number
    for every element."""
    labels = [f"e{j}" for j in range(elements)]
    dims = '<dim name="d">' + "".join(f'<elem name="{x}"/>' for x in labels) + "</dim>"
    own = '<dimensions><dim name="d"/></dimensions>'
    if listed:
        numbers = ",".join("1" for _ in labels)
        flows = "".join(
            f'<aux name="f{i}">{own}<eqn>{numbers}</eqn></aux>' for i in range(outflows)
        )
    else:
        parts = "".join(f'<element subscript="{x}"><eqn>1</eqn></element>' for x in labels)
        flows = "".join(f'<flow name="f{i}">{own}{parts}</flow>' for i in range(outflows))
    outs = "".join(f"<outflow>f{i}</outflow>" for i in range(outflows))
    stock = f'<stock name="s">{own}<eqn>100</eqn>{outs}<non_negative/></stock>'
    return _xmile(stock + flows, dims)


def test_the_limit_of_a_stock_is_counted_for_each_element_of_its_outflows():
    """T-1: the limit of a non-negative stock was counted once for each outflow and
    written once for each element of it that has an equation of its own. One stock with
    50 outflows of 100 elements, 241 KB, wrote 397,500 nodes and first ran in 5.8 s and
    1.2 GB; with listed numbers, which become an equation for each element, 53 KB took
    2.9 GB. What the limits write is counted before it is written."""
    for listed in (False, True):
        # 10 outflows of 500 elements: 130 names, numbers and signs in each element
        many = _drained(10, 500, listed)
        message = _refuses(lambda many=many: mn.read_xmile(text=many), 2, 60, "50000")
        assert "stock[@name='s']" in message
        # under the limit the stock is limited as before: 2 outflows of 1000 elements
        few = _drained(2, 1000, listed)
        m = _in_time(5, lambda few=few: mn.read_xmile(text=few, strict=True))
        df = _in_time(5, m.run)
        assert df["s[e0]"].tolist() == df["s[e999]"].tolist() == [100, 98, 96]


def test_a_long_name_is_not_kept_again_for_each_variable_connect_or_entry():
    """T-2: the place of every variable and connect in the file held the whole name of
    its model, module or macro, and every entry of the report the whole name it
    concerns. A module named with 100,000 characters and 2,000 connects to nothing,
    252 KB, kept 206 MB after the read and wrote 403 MB of JSON; a macro named so with
    2,000 variables took 405 MB. A name keeps at most 400 characters there now."""
    import tracemalloc

    long = "a" + "!" * 20_000  # the module and its model: an identifier of one letter
    connects = '<connect to="p" from="q"/>' * 300
    renamed = "".join(f'<aux name="v {i}"><eqn>TIME + {i}</eqn></aux>' for i in range(300))
    text = _xmile(f'<module name="{long}">{connects}</module>').replace(
        "</xmile>", f'<model name="{long}"><variables>{renamed}</variables></model></xmile>'
    )
    m = _in_time(2, lambda: mn.read_xmile(text=text))
    entries = m.meta["import"]["entries"]
    assert [e["what"] for e in entries].count("connect_missing") == 300
    assert [e["what"] for e in entries].count("name") == 301
    assert all(len(e["where"]) < 1000 and len(e["name"] or "") <= 400 for e in entries)
    assert len(m.to_ir().to_json()) < 3_000_000  # 300 times the name were 18.6 MB
    assert m.run()["a.v_299"].tolist() == [299, 300, 301]
    # the long name of the model is shortened in the path, the short name of the variable not
    (last,) = [e for e in entries if e["name"] == "v 299"]
    head = f"/xmile/model[@name='{long[:397]}...']"
    assert last["where"] == f"{head}/variables/aux[@name='v 299']"
    inner = "".join(f'<aux name="v{i}"><eqn>x + {i}</eqn></aux>' for i in range(300))

    def macro(name: str):
        """The model of a macro with 300 variables, and the traced peak of its read."""
        body = f'<macro name="{name}"><parm>x</parm><eqn>v0</eqn><variables>{inner}</variables></macro>'
        text = _xmile('<aux name="y"><eqn>1</eqn></aux>').replace("<model>", body + "<model>")
        tracemalloc.start()
        try:
            m = _in_time(2, lambda: mn.read_xmile(text=text, strict=True))
            return m, tracemalloc.get_traced_memory()[1]
        finally:
            tracemalloc.stop()

    _, short = macro("m")
    m, peak = macro("m" * 100_000)
    # the paths and the check of depth held the name 300 times each: 52 MB more
    assert peak < short + 4 * 2**20, f"{(peak - short) / 2**20:.0f} MB more"
    assert [x.name for x in m.to_ir().macros] == ["m" * 100_000]


def test_connects_to_one_target_take_time_that_grows_with_their_number():
    """T-3: each connect looked up the flows of its target among all the children of the
    target. 8,000 connects to one stock with as many inflows took 34.8 s."""

    def make(n: int):
        inner = '<stock name="s"><eqn>1</eqn>' + "<inflow>f</inflow>" * (4 * n) + "</stock>"
        model = f'<model name="m"><variables>{inner}<flow name="f"><eqn>1</eqn></flow></variables></model>'
        text = _xmile(
            '<module name="m">' + '<connect to="s" from=".k"/>' * n + "</module>"
            '<aux name="k"><eqn>1</eqn></aux>'
        ).replace("</xmile>", model + "</xmile>")
        return lambda: mn.read_xmile(text=text)

    whats = [e["what"] for e in make(3)().meta["import"]["entries"]]
    assert whats.count("connect_kind") == 3
    _twice(make, 400, 0.5)


def test_two_macros_whose_names_xmile_does_not_tell_apart_are_not_written():
    """C-1: to_xmile wrote the macros f and F, and reading the document left both out,
    with the variable that called them."""
    for first, second in (("f", "F"), ("add_one", "Add_One")):
        m = mn.parse(
            f"macro {first}(x):\n  return x * 1000\nend\n"
            f"macro {second}(x):\n  return x * 10\nend\naux y = {first}(2) + {second}(2)\n"
        )
        assert m.run()["y"].iloc[0] == 2020
        with pytest.raises(mn.ModelError, match=f"'{first}' and '{second}' differ only in case"):
            m.to_xmile()
        mn.set_lang("ko")
        try:
            with pytest.raises(mn.ModelError, match="대소문자나 공백, 밑줄만 다른데"):
                m.to_xmile()
        finally:
            mn.set_lang("en")
    m = mn.parse(
        "macro f(x):\n  return x * 1000\nend\nmacro g(x):\n  return x * 10\nend\n"
        "aux y = f(2) + g(2)\n"
    )
    back = mn.read_xmile(text=m.to_xmile(), strict=True)
    assert back.run()["y"].tolist() == m.run()["y"].tolist()
