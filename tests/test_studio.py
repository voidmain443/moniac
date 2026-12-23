"""The local studio server (moniac.viz.studio) and the moniac command."""

import http.client
import json
import os
import re
import shutil
import subprocess
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
import pytest

import moniac as mn
from moniac.viz.studio import SCRIPTS, Studio

DEBT = """
---
labels:
  ko: {debt: 부채, new_loans: 신규 대출, interest: 이자, repayment: 상환, loan_size: 대출 규모, interest_rate: 금리, maturity: 만기}
---
stock debt = 100 [만원]
flow new_loans: -> debt = loan_size [만원/년]
flow interest: -> debt = debt * interest_rate [만원/년]
flow repayment: debt -> = debt / maturity [만원/년]
const loan_size = 20 [만원/년]
const interest_rate = 0.05 [1/년]
const maturity = 10 [년]
@sim stop=50 dt=0.25
"""

STATIC = Path(mn.__file__).parent / "viz" / "studio_static"
JS_TESTS = Path(__file__).parent / "js" / "studio.test.mjs"


def _chrome() -> str | None:
    """Google Chrome or Chromium on this computer (``CHROME`` names another one)."""
    candidates = [
        os.environ.get("CHROME"),
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Chromium.app/Contents/MacOS/Chromium",
        shutil.which("google-chrome"),
        shutil.which("chromium"),
        shutil.which("chromium-browser"),
    ]
    return next((c for c in candidates if c and Path(c).exists()), None)


@pytest.fixture
def studio(tmp_path):
    st = Studio(mn.parse(DEBT), lang="en", layout_file=tmp_path / "debt.layout.json")
    st.start(port=0, open_browser=False)
    yield st
    st.stop()


def call(st, path, body=None, token=True, host=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["X-Moniac-Token"] = st.token if token is True else token
    if host:
        headers["Host"] = host
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(
        st.url + path, data=data, headers=headers, method="POST" if data else "GET"
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            raw = r.read()
            return r.status, (
                json.loads(raw) if "json" in r.headers.get("Content-Type", "") else raw
            )
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def test_page_assets_and_state(studio):
    code, page = call(studio, "", token=False)
    assert code == 200 and studio.token.encode() in page and b"{{TOKEN}}" not in page
    for asset in ("studio.css", *SCRIPTS):
        assert call(studio, asset, token=False)[0] == 200
    code, state = call(studio, "api/state?lang=ko")
    assert code == 200 and state["lang"] == "ko"
    assert ET.fromstring(state["svg"]).get("class") == "moniac-sketch"
    assert state["elements"]["debt"]["label"] == "부채"
    assert state["elements"]["debt"]["equation"] == "INTEG(new_loans + interest - repayment, 100)"
    rate = state["constants"]["interest_rate"]
    assert rate["min"] <= rate["value"] <= rate["max"] and rate["step"] > 0
    assert {lp["id"] for lp in state["loops"]} == {"R1", "B1"}
    assert state["baseline"]["v"]["debt"][-1] == pytest.approx(
        studio.model.run()["debt"].iloc[-1], rel=1e-5
    )
    assert state["ui"]["play"] == "재생"


def test_runs_match_the_model(studio):
    code, out = call(studio, "api/run", {"params": {"interest_rate": 0.08, "maturity": 5}})
    assert code == 200 and out["ms"] >= 0
    expect = studio.model.run({"interest_rate": 0.08, "maturity": 5})
    np.testing.assert_allclose(out["v"]["debt"], expect["debt"].to_numpy(), rtol=1e-5)
    assert out["t"][-1] == 50


def test_bad_requests_are_refused(studio):
    assert call(studio, "api/state", token=False)[0] == 403
    assert call(studio, "api/state", token="guess")[0] == 403
    assert call(studio, "api/state", host="evil.example:8765")[0] == 403
    assert call(studio, "", token=False, host="evil.example")[0] == 403
    port = studio.server.server_address[1]
    assert call(studio, "api/state", host=f"127.0.0.1:{port}")[0] == 200
    assert call(studio, "api/state", host="localhost")[0] == 200
    for host in ("127.0.0.1:evil.example", "localhost:80:evil.example", "127.0.0.1:\u00b2"):
        assert call(studio, "api/state", host=host.encode().decode("latin-1"))[0] == 403
    # a token outside ASCII is a wrong token like any other
    assert call(studio, "api/state", token="t\u00f6ken".encode().decode("latin-1"))[0] == 403
    assert call(studio, "api/run", {"params": {"debt": 5}})[0] == 400
    assert call(studio, "api/run", {"params": {"maturity": "soon"}})[0] == 400
    assert call(studio, "api/run", {"params": {"maturity": float("inf")}})[0] == 400
    assert call(studio, "api/layout", {"positions": {"nobody": [0, 0]}})[0] == 400
    assert call(studio, "api/nothing")[0] == 404


def test_a_request_that_writes_needs_the_token_and_this_computer(studio, tmp_path):
    """C11: a studio that served every POST passed these tests."""
    runs = []
    model_run = studio.model.run
    studio.model.run = lambda *args, **kwargs: runs.append(args) or model_run(*args, **kwargs)
    refused = (
        {"token": False},
        {"token": "guess"},
        {"token": studio.token[:-1]},
        {"host": "evil.example:8765"},
        {"token": False, "host": "evil.example"},
    )
    before = dict(studio.positions)
    for how in refused:
        assert call(studio, "api/run", {"params": {"maturity": 5}}, **how)[0] == 403, how
        body = {"positions": {"debt": [1, 2]}, "save": True}
        assert call(studio, "api/layout", body, **how)[0] == 403, how
    assert runs == [] and studio.positions == before
    assert list(tmp_path.iterdir()) == []
    assert call(studio, "api/run", {"params": {"maturity": 5}})[0] == 200 and len(runs) == 1


def test_a_body_that_is_no_object_is_a_bad_request(studio):
    for path in ("api/run", "api/layout"):
        for body in ([], None, [1], "text", 5):
            port = studio.server.server_address[1]
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
            headers = {"X-Moniac-Token": studio.token, "Host": f"127.0.0.1:{port}"}
            conn.request("POST", f"/{path}", json.dumps(body), headers)
            got = conn.getresponse()
            assert got.status == 400
            assert json.loads(got.read()) == {"error": "the body must be a JSON object"}
            conn.close()
        for key in ("params", "positions"):
            code = call(studio, path, {key: [1]})[0]
            assert code == (400 if (path, key) in _PARTS else 200)


_PARTS = {("api/run", "params"), ("api/layout", "positions")}


def test_the_studio_keeps_only_positions(studio, tmp_path):
    """C01, C07: a position was kept before it was used, so every later request failed."""
    for bad in (5, "12", {"a": 1}, [1], [1, 2, 3], ["a", 1], None, [None, 1], [True, 1],
                [500_001, 0], [1e308, 0], [float("inf"), 0], [10**400, 0]):  # fmt: skip
        code, error = call(studio, "api/layout", {"positions": {"debt": bad}, "save": True})
        assert code == 400 and b"debt" in error and len(error) < 400, bad
        assert studio.positions == {} and list(tmp_path.iterdir()) == []
    assert call(studio, "api/state")[0] == 200
    code, _ = call(studio, "api/layout", {"positions": {"debt": [500_000, -500_000]}, "save": True})
    assert code == 200
    from moniac.viz.sketch import MAX_POSITION, saved_positions

    saved = json.loads((tmp_path / "debt.layout.json").read_text(encoding="utf-8"))["positions"]
    assert saved["debt"] == [500_000, -500_000]
    assert all(abs(v) <= MAX_POSITION for xy in saved.values() for v in xy)
    assert set(saved_positions(studio.model, tmp_path / "debt.layout.json")) == set(saved)
    # a place that the diagram gave a variable outside the range is not written
    studio.layout = lambda lang=None, closed=(): (
        "<svg/>",
        {"debt": [600_000.0, 0.0], "maturity": [1.0, 2.0]},
    )
    studio.move({}, save=True)
    saved = json.loads((tmp_path / "debt.layout.json").read_text(encoding="utf-8"))
    assert saved == {"positions": {"maturity": [1.0, 2.0]}}


def test_moving_a_variable_keeps_the_rest_and_saves(studio, tmp_path):
    _, state = call(studio, "api/state")
    before = state["positions"]
    x, y = before["maturity"]
    code, out = call(studio, "api/layout", {"positions": {"maturity": [x + 60, y - 40]}})
    assert code == 200
    assert out["positions"]["maturity"] == pytest.approx([x + 60, y - 40])
    assert out["positions"]["debt"] == pytest.approx(before["debt"])
    assert out["positions"]["loan_size"] == pytest.approx(before["loan_size"])
    code, out = call(studio, "api/layout", {"positions": {}, "save": True})
    saved = json.loads((tmp_path / "debt.layout.json").read_text(encoding="utf-8"))
    assert saved["positions"]["maturity"] == pytest.approx([x + 60, y - 40])
    # the file holds positions and nothing else, and saving again replaces it whole
    assert list(saved) == ["positions"] and set(saved["positions"]) == set(before)
    assert call(studio, "api/layout", {"positions": {}, "save": True})[0] == 200
    assert sorted(p.name for p in tmp_path.iterdir()) == ["debt.layout.json"]


def test_saving_the_layout_does_not_write_through_a_link(tmp_path):
    """The folder of a model from someone else can hold a link named like the layout file.
    Saving must leave the file the link points at alone."""
    theirs = tmp_path / "downloaded"
    theirs.mkdir()
    mine = tmp_path / "my_shell_profile"
    mine.write_text("export KEEP=1\n", encoding="utf-8")
    (theirs / "model.md").write_text(DEBT, encoding="utf-8")
    try:
        (theirs / "model.layout.json").symlink_to(mine)
    except (OSError, NotImplementedError):
        pytest.skip("this system does not let the test make a link")
    st = Studio(mn.load(theirs / "model.md"), lang="en").start(port=0, open_browser=False)
    try:
        assert Path(st.layout_file).name == "model.layout.json"
        assert Path(st.layout_file).is_symlink()
        code, out = call(st, "api/layout", {"positions": {}, "save": True})
        korean = call(st, "api/layout", {"positions": {}, "save": True, "lang": "ko"})
    finally:
        st.stop()
    assert code == 400 and b"is a link or not an ordinary file" in out
    assert korean[0] == 400 and "링크이거나 일반 파일이 아닙니다" in korean[1].decode("utf-8")
    assert mine.read_text(encoding="utf-8") == "export KEEP=1\n"
    assert (theirs / "model.layout.json").is_symlink()
    # and no layout is read through a link, whatever the file behind it holds
    from moniac.viz.sketch import saved_positions

    mine.write_text('{"positions": {"debt": [5, 5]}}', encoding="utf-8")
    model = mn.load(theirs / "model.md")
    assert saved_positions(model) == {}
    assert saved_positions(model, mine) == {"debt": (5.0, 5.0)}
    assert sorted(p.name for p in theirs.iterdir()) == ["model.layout.json", "model.md"]


def test_a_folder_in_the_place_of_the_layout_file_is_left_alone(tmp_path):
    from moniac.viz.studio import StudioError, write_layout

    (tmp_path / "x.layout.json").mkdir()
    with pytest.raises(StudioError, match="not an ordinary file"):
        write_layout(tmp_path / "x.layout.json", "{}")
    write_layout(tmp_path / "y.layout.json", '{"positions": {}}')
    assert (tmp_path / "y.layout.json").read_text(encoding="utf-8") == '{"positions": {}}'
    assert sorted(p.name for p in tmp_path.iterdir()) == ["x.layout.json", "y.layout.json"]


def test_a_layout_that_is_no_table_of_positions_is_ignored(tmp_path):
    from moniac.viz.sketch import saved_positions

    m = mn.parse("---\nlayout: [1, 2]\n---\n" + DEBT.split("---")[2])
    assert saved_positions(m, tmp_path / "none.json") == {}
    assert "<svg" in m.diagram()._repr_svg_()
    deep = "[" * 100_000  # json raises a RecursionError
    odd = '{"positions": {"debt": {"a": 1}, "maturity": [1e999, 0], "interest": [1, "2"]}}'
    for content in ('{"positions": [1, 2]}', "[1, 2]", '"text"', "not json", deep, odd):
        (tmp_path / "odd.json").write_text(content, encoding="utf-8")
        assert saved_positions(m, tmp_path / "odd.json") == {}
    # what is no position in the file does not hide the one of the front matter
    m.meta["layout"] = {"debt": [3, 4], "interest": [5, 6]}
    (tmp_path / "odd.json").write_text(
        '{"positions": {"debt": 5, "interest": [7, 8]}}', encoding="utf-8"
    )
    assert saved_positions(m, tmp_path / "odd.json") == {"debt": (3, 4), "interest": (7, 8)}


def test_stop_closes_the_server(studio):
    url = studio.url
    studio.stop()
    with pytest.raises(OSError):
        urllib.request.urlopen(url, timeout=2)


def test_static_files_ship_with_the_package():
    for name in ("index.html", "studio.css", "package.json", *SCRIPTS):
        assert (STATIC / name).is_file()
    assert sorted(p.name for p in STATIC.glob("*.js")) == sorted(SCRIPTS)
    # the page loads main.js, every other module is reached from it, and a module imports
    # only modules listed before it in SCRIPTS: no module depends on one that depends on it
    imports = {
        name: re.findall(
            r"^import \{[^}]*\} from '\./([\w.]+)';$",
            (STATIC / name).read_text(encoding="utf-8"),
            flags=re.M,
        )
        for name in SCRIPTS
    }
    assert SCRIPTS[0] == "main.js" and set(imports["main.js"]) <= set(SCRIPTS[1:])
    assert {name for names in imports.values() for name in names} == set(SCRIPTS[1:])
    for i, name in enumerate(SCRIPTS[1:]):
        assert set(imports[name]) <= set(SCRIPTS[1 : i + 1]), name
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed")
    for name in SCRIPTS:
        subprocess.run([node, "--check", str(STATIC / name)], check=True)


def test_page_functions_pass_their_node_tests():
    """The pure functions of the page (``fmt``, ``snap``, ``lines``, ``isDouble`` and the
    others), tested by ``node --test``."""
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed")
    done = subprocess.run(
        [node, "--test", str(JS_TESTS)], capture_output=True, encoding="utf-8", timeout=120
    )
    assert done.returncode == 0, done.stdout + done.stderr
    assert "pass 14" in done.stdout and "fail 0" in done.stdout


def test_chrome_draws_the_diagram(studio, tmp_path):
    """Headless Chrome loads the modules and draws the diagram, the panel and the time bar."""
    exe = _chrome()
    if exe is None:
        pytest.skip("Google Chrome or Chromium is not installed")
    command = [
        exe,
        "--headless=new",
        "--no-first-run",
        "--no-default-browser-check",
        f"--user-data-dir={tmp_path / 'chrome'}",
        "--window-size=1280,760",
        "--virtual-time-budget=6000",
        "--dump-dom",
    ]
    if os.environ.get("CI"):
        command.append("--no-sandbox")  # CI containers do not let Chrome build its sandbox
    try:
        done = subprocess.run(
            [*command, studio.url + "?sel=debt&t=0.5&loop=R1"],
            capture_output=True,
            encoding="utf-8",
            timeout=120,
        )
    except subprocess.TimeoutExpired:
        pytest.skip("Chrome did not answer")
    if done.returncode != 0 or "<html" not in done.stdout:
        pytest.skip(f"Chrome did not start: {done.stderr[-300:]}")
    dom = done.stdout
    stage = dom[dom.index('<div id="stage"') : dom.index('<div class="runs"')]
    assert 'class="moniac-sketch' in stage and stage.count('<g class="node ') == 7
    # ?sel=debt selects the stock, and ?loop=R1 lights the loop of debt and interest
    assert '<g class="node stock sel hi" data-var="debt">' in stage
    assert '<g class="node flow hi" data-var="interest">' in stage
    assert '<g class="loopmark hi" data-loop="R1">' in stage
    assert re.search(r'<div class="loading" id="loading" hidden="">', dom)
    assert '<h1 id="title">' in dom and '<aside class="panel"' in dom
    # the sliders carry the values of the constants, and the stock shows its value at t = 25
    assert re.search(r'class="knob"[^>]*aria-valuenow="0\.05"', stage)
    half = studio.model.run()["debt"].loc[25.0]
    assert f'<b data-now="debt">{half:.4g}</b>' in dom
    assert re.search(r'<output id="tlabel">[^<]*25 / 50[^<]*</output>', dom)
    assert dom.count('<svg class="ch"') >= 4  # the chart of debt and the small graphs


def test_page_runs_only_its_own_script(studio):
    with urllib.request.urlopen(studio.url, timeout=10) as r:
        policy = r.headers["Content-Security-Policy"]
        page = r.read().decode("utf-8")
    assert "default-src 'self'" in policy and "script-src 'self'" in policy
    assert f'<meta name="moniac-token" content="{studio.token}">' in page
    assert '<meta name="moniac-lang" content="en">' in page
    assert re.findall(r"<script\b[^>]*>", page) == ['<script type="module" src="main.js">']


def test_request_size_is_checked(studio):
    port = studio.server.server_address[1]
    for length, expect in (("-1", 400), ("many", 400), ("2000000", 413)):
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
        conn.putrequest("POST", "/api/run", skip_host=True)
        conn.putheader("Host", f"127.0.0.1:{port}")
        conn.putheader("X-Moniac-Token", studio.token)
        conn.putheader("Content-Length", length)
        conn.endheaders()
        assert conn.getresponse().status == expect
        conn.close()


def test_unknown_page_language_is_refused(tmp_path):
    with pytest.raises(ValueError):
        Studio(mn.parse(DEBT), lang="fr", layout_file=tmp_path / "x.layout.json")


def test_command_line(capsys):
    from moniac.cli import main

    assert main(["list", "--lang", "en"]) == 0
    assert "bathtub" in capsys.readouterr().out
    assert main(["run", "bathtub"]) == 0
    assert capsys.readouterr().out.startswith("time,")
    assert main([]) == 1


def test_start_opens_the_page_in_a_browser(opened_urls, tmp_path):
    st = mn.parse(DEBT).studio(port=0, layout_file=tmp_path / "layout.json")
    try:
        assert opened_urls == [st.url]
    finally:
        st.stop()
    quiet = mn.parse(DEBT).studio(port=0, open_browser=False, layout_file=tmp_path / "layout.json")
    quiet.stop()
    assert opened_urls == [st.url]
