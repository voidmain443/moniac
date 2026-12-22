"""Safety and release checks: where files go, what error messages show, the error
classes, the public names and the version number in every place that carries it."""

import re
import urllib.error
from pathlib import Path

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
