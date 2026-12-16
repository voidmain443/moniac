"""The Jupyter widget for playing a :class:`~moniac.DecisionGame`."""

from __future__ import annotations

import pandas as pd


def game_widget(game, chart: list[str] | None = None):
    """What ``DecisionGame.widget()`` returns: a decision box, a button and a chart.

    Needs ``ipywidgets`` (``pip install 'moniac[jupyter]'``).
    """
    try:
        import ipywidgets as W
        from IPython.display import clear_output, display
    except ImportError as exc:  # pragma: no cover - optional dependency
        raise ImportError(
            "DecisionGame.widget() needs ipywidgets: pip install 'moniac[jupyter]'"
        ) from exc
    import matplotlib.pyplot as plt

    from ..i18n import get_lang
    from .plot import plot

    ko = get_lang() == "ko"
    chart = chart or game.observe
    box = W.FloatText(
        value=float(game.model.params.get(game.decision, 0.0)),
        description=game.decision,
        layout=W.Layout(width="260px"),
    )
    button = W.Button(description="결정" if ko else "Decide", button_style="primary")
    out = W.Output()

    def refresh():
        with out:
            clear_output(wait=True)
            obs = pd.Series(game.observation(), name=f"t = {game.time:g}").to_frame()
            display(obs)
            fig, ax = plt.subplots(figsize=(7, 3.2))
            plot(game.history, chart, ax=ax, title=game.title)
            plt.show()
            if game.done:
                msg = "게임이 끝났습니다." if ko else "Game over."
                if game.score is not None:
                    msg += f" score = {game.score:.4g}"
                display(W.HTML(f"<b>{msg}</b>"))

    def on_click(_):
        if not game.done:
            game.decide(box.value)
        button.disabled = game.done
        refresh()

    button.on_click(on_click)
    refresh()
    return W.VBox([W.HBox([box, button]), out])
