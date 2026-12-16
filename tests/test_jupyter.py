"""The ``%%sd`` and ``%%cld`` cell magics, run through a fake IPython shell."""

import pandas as pd
import pytest

import moniac as mn

pytest.importorskip("IPython")

BATHTUB = """stock water = 50 [L]
flow inflow: -> water = 5 [L/min]
flow drain: water -> = water / 10 [L/min]
@sim stop=60 dt=0.25
"""

RATES = """interest_rate -> investment (-)
investment -> income (+)
income -> interest_rate (+, delay)
"""


class FakeShell:
    """Stands in for IPython's shell: keeps the magics registered with it and the
    notebook namespace they write to."""

    def __init__(self):
        self.user_ns: dict = {}
        self.cell_magics: dict = {}

    def register_magics(self, *classes):
        for cls in classes:
            magics = cls(shell=self)
            self.cell_magics.update(magics.magics["cell"])
            assert magics.magics["line"] == {}

    def run_cell_magic(self, name, line, cell):
        return self.cell_magics[name](line, cell)


@pytest.fixture
def shell(monkeypatch, tmp_path):
    """A shell with ``%load_ext moniac`` done; ``shell.shown`` lists what the magics
    displayed and ``shell.figures`` the figures they showed."""
    import IPython.display
    import matplotlib.pyplot as plt

    monkeypatch.chdir(tmp_path)  # a diagram looks for a saved layout in the folder
    fake = FakeShell()
    fake.shown, fake.figures = [], []
    monkeypatch.setattr(IPython.display, "display", lambda *objs, **kw: fake.shown.extend(objs))
    monkeypatch.setattr(plt, "show", lambda *a, **kw: fake.figures.append(plt.gcf()))
    mn.load_ipython_extension(fake)
    return fake


def test_load_ext_registers_the_sd_and_cld_cell_magics(shell):
    assert sorted(shell.cell_magics) == ["cld", "sd"]


def test_sd_stores_the_model_under_its_name_and_shows_it(shell):
    shell.run_cell_magic("sd", "bathtub", BATHTUB)
    model = shell.user_ns["bathtub"]
    assert isinstance(model, mn.Model) and model.name == "bathtub"
    assert list(model.stocks) == ["water"]
    assert shell.shown == [model] and shell.figures == []
    assert "bathtub_result" not in shell.user_ns


def test_sd_without_a_name_uses_model(shell):
    shell.run_cell_magic("sd", "", BATHTUB)
    assert list(shell.user_ns) == ["model"]


def test_sd_run_stores_the_result_and_plots_the_stocks(shell):
    shell.run_cell_magic("sd", "bathtub --run", BATHTUB)
    result = shell.user_ns["bathtub_result"]
    assert isinstance(result, pd.DataFrame)
    assert result["water"].iloc[-1] == pytest.approx(50, abs=0.5)  # inflow = drain at 50 L
    assert shell.shown == [] and len(shell.figures) == 1
    labels = [line.get_label() for line in shell.figures[0].axes[0].get_lines()]
    assert "water" in " ".join(labels)


def test_sd_plot_runs_the_model_and_plots_the_chosen_columns(shell):
    shell.run_cell_magic("sd", "bathtub --plot 'inflow, drain'", BATHTUB)
    assert "bathtub_result" in shell.user_ns
    labels = " ".join(line.get_label() for line in shell.figures[0].axes[0].get_lines())
    assert "inflow" in labels and "drain" in labels and "water" not in labels


@pytest.mark.parametrize(
    "line",
    [
        "bathtub --plot inflow, drain",
        "--plot inflow,drain bathtub",
        "bathtub --plot inflow , drain",
    ],
)
def test_sd_plot_takes_a_list_with_spaces(shell, line):
    shell.run_cell_magic("sd", line, BATHTUB)
    assert "bathtub" in shell.user_ns
    labels = " ".join(curve.get_label() for curve in shell.figures[0].axes[0].get_lines())
    assert "inflow" in labels and "drain" in labels and "water" not in labels


@pytest.mark.parametrize(
    "magic, line, match",
    [
        ("sd", "bathtub --plot", "expected one argument"),
        ("sd", "bathtub extra", "unrecognized arguments: extra"),
        ("sd", "bathtub --plot 'inflow", "No closing quotation"),
        ("cld", "rates --run", r"%%cld.*unrecognized arguments: --run"),
    ],
)
def test_a_bad_argument_is_a_usage_error_not_a_system_exit(shell, magic, line, match):
    from IPython.core.error import UsageError

    with pytest.raises(UsageError, match=match) as info:
        shell.run_cell_magic(magic, line, BATHTUB if magic == "sd" else RATES)
    assert "Usage: " in str(info.value) and shell.user_ns == {}
    mn.set_lang("ko")
    with pytest.raises(UsageError, match="인자를 읽을 수 없습니다"):
        shell.run_cell_magic(magic, line, BATHTUB if magic == "sd" else RATES)


def test_sd_diagram_shows_the_diagram_instead_of_the_model(shell):
    shell.run_cell_magic("sd", "bathtub --diagram", BATHTUB)
    [diagram] = shell.shown
    assert not isinstance(diagram, mn.Model)
    assert "<svg" in diagram._repr_svg_()


def test_sd_quiet_shows_nothing(shell):
    shell.run_cell_magic("sd", "bathtub --quiet", BATHTUB)
    assert "bathtub" in shell.user_ns
    assert shell.shown == [] and shell.figures == []


def test_sd_with_an_error_leaves_the_namespace_alone(shell):
    with pytest.raises(mn.MoniacError):
        shell.run_cell_magic("sd", "broken", "stock s = \n")
    assert shell.user_ns == {} and shell.shown == []


def test_cld_stores_and_shows_the_diagram(shell):
    shell.run_cell_magic("cld", "rates", RATES)
    diagram = shell.user_ns["rates"]
    assert isinstance(diagram, mn.CLD)
    assert shell.shown == [diagram]
    assert len(diagram.loops()) == 1


def test_cld_without_a_name_uses_cld_and_quiet_shows_nothing(shell):
    shell.run_cell_magic("cld", "--quiet", RATES)
    assert list(shell.user_ns) == ["cld"] and shell.shown == []


def test_the_extension_can_be_loaded_from_the_submodule():
    from moniac import jupyter

    fake = FakeShell()
    jupyter.load_ipython_extension(fake)
    assert sorted(fake.cell_magics) == ["cld", "sd"]


# DecisionGame.widget(): a box for the decision, a button and an output area


@pytest.fixture
def widget_output(monkeypatch):
    """What the widget's output area displays: tables, figures and the closing message."""
    import IPython.display
    import matplotlib.pyplot as plt

    pytest.importorskip("ipywidgets")
    shown: list = []
    monkeypatch.setattr(IPython.display, "display", lambda *objs, **kw: shown.extend(objs))
    monkeypatch.setattr(IPython.display, "clear_output", lambda wait=False: shown.clear())

    def show(*args, **kwargs):
        shown.append(plt.gcf())
        plt.close("all")

    monkeypatch.setattr(plt, "show", show)
    return shown


def test_game_widget_plays_one_round_per_click(widget_output):
    game = mn.DecisionGame.from_model(mn.load("stock_management"), horizon=3)
    box = game.widget(chart=["net_inventory"])
    (row, out) = box.children
    entry, button = row.children
    assert entry.description == "manual_orders" and entry.value == 4.0
    assert button.description == "Decide" and not button.disabled
    table, figure = widget_output
    assert list(table.index) == game.observe and table.columns[0] == "t = 0"
    assert figure.axes[0].get_title(loc="left") == game.title

    entry.value = 6.0
    button.click()
    assert game.time == 1 and game.log["manual_orders"].tolist() == [6.0]
    assert widget_output[0].columns[0] == "t = 1"
    for _ in range(2):
        button.click()
    assert game.done and button.disabled
    assert f"Game over. score = {game.score:.4g}" in widget_output[-1].value
    button.click()  # nothing happens once the game is over
    assert len(game.log) == 3


def test_game_widget_in_korean_and_without_a_score(widget_output):
    mn.set_lang("ko")
    game = mn.DecisionGame(mn.load("stock_management"), "manual_orders", horizon=2)
    assert game.score is None
    (row, _out) = game.widget().children
    _entry, button = row.children
    assert button.description == "결정"
    for _ in range(2):
        button.click()
    assert widget_output[-1].value == "<b>게임이 끝났습니다.</b>"
