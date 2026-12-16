"""Decision games: people (or programs) make a decision every period.

This is the experimental-economics side of moniac. A :class:`DecisionGame`
wraps a model, exposes a few observed variables, and asks for one decision
per period — the protocol of classic SD experiments such as Sterman (1989)
on stock management. The log is a DataFrame ready for analysis, so the same
game can be played by students, by decision rules, or by LLM agents and the
results compared.

    game = mn.DecisionGame(model, decision="manual_orders", switch="use_manual_orders",
                           observe=["inventory", "supply_line", "demand"], period=1)
    game.decide(8)              # one round
    game.play(lambda obs, t: obs["demand"])   # a rule plays the rest
    game.log                    # decisions and observations
    game.widget()               # play in Jupyter (needs ipywidgets)
"""

from __future__ import annotations

from collections.abc import Callable

import pandas as pd

from ..errors import SimulationError
from .simulator import Simulator


class DecisionGame:
    """A model in which one constant is decided every ``period`` by a person or a program.

    :meth:`from_model` reads the parameters below from a model file's ``game:`` section.

    Parameters
    ----------
    decision:
        The constant that each round sets.
    observe:
        Variables shown to the player (default: the stocks).
    period, horizon:
        Time between decisions, and the stop time (default: the model's).
    switch:
        A constant set to 1 for the game, to turn the model's own rule off.
    score:
        A function of the history that scores the game.
    params, seed, title:
        Constants for the game, the seed for random functions, a title.
    """

    def __init__(
        self,
        model,
        decision: str,
        observe=None,
        *,
        period: float = 1.0,
        horizon: float | None = None,
        params: dict | None = None,
        switch: str | None = None,
        score: Callable[[pd.DataFrame], float] | None = None,
        seed: int | None = 0,
        title: str | None = None,
    ):
        e = model.elements.get(decision)
        if e is None or e.kind != "const":
            raise SimulationError(f"decision '{decision}' must be a constant of the model")
        params = dict(params or {})
        if switch:
            params[switch] = 1.0
        self.model = model
        self.decision = decision
        self.observe = list(observe or model.stocks)
        self.period = float(period)
        self.score_fn = score
        self.title = title or model.title
        self.sim = Simulator(model, params=params, stop=horizon, seed=seed)
        self.minimize = True
        self._log: list[dict] = []

    @classmethod
    def from_model(cls, model, **overrides) -> DecisionGame:
        """Build the game described in the model's front matter (``game:``).

        ``game: {decision, switch, observe, period, horizon, score, minimize}``;
        ``score`` names a variable whose final value is the score.
        """
        spec = dict(model.meta.get("game") or {})
        if not spec and "decision" not in overrides:
            raise SimulationError(f"model '{model.name}' has no 'game' section in its front matter")
        score_var = spec.pop("score", None)
        minimize = bool(spec.pop("minimize", True))
        if score_var and "score" not in overrides:
            overrides["score"] = lambda history, v=score_var: float(history[v].iloc[-1])
        game = cls(model, **{**spec, **overrides})
        game.minimize = minimize
        return game

    @property
    def time(self) -> float:
        """The current time."""
        return self.sim.time

    @property
    def done(self) -> bool:
        """True once the game has reached its horizon."""
        return self.sim.done

    def observation(self) -> dict:
        """The observed variables now: ``{name: value}``."""
        state = self.sim.state
        return {name: state[name] for name in self.observe}

    def decide(self, value: float) -> dict:
        """Apply a decision for the next period and return the new observation."""
        if self.done:
            raise SimulationError("the game is over")
        obs = self.observation()
        self.sim.set(**{self.decision: float(value)})
        self._log.append(
            {"round": len(self._log) + 1, "time": self.time, **obs, self.decision: float(value)}
        )
        self.sim.advance(duration=self.period)
        return self.observation()

    def play(
        self, policy: Callable[[dict, float], float], rounds: int | None = None
    ) -> pd.DataFrame:
        """Let ``policy(observation, time) -> decision`` play until the end (or ``rounds``)."""
        n = 0
        while not self.done and (rounds is None or n < rounds):
            self.decide(policy(self.observation(), self.time))
            n += 1
        return self.log

    @property
    def log(self) -> pd.DataFrame:
        """One row per round: time, what was observed, and the decision."""
        return pd.DataFrame(self._log)

    @property
    def history(self) -> pd.DataFrame:
        """Full simulated trajectory (every dt)."""
        return self.sim.history

    @property
    def score(self) -> float | None:
        """The score so far (None when the game has no score)."""
        return None if self.score_fn is None else float(self.score_fn(self.history))

    # ------------------------------------------------------------------
    def widget(self, chart: list[str] | None = None):
        """Play the game in Jupyter (requires ``ipywidgets``)."""
        try:
            import ipywidgets as W
            from IPython.display import clear_output, display
        except ImportError as exc:  # pragma: no cover - optional dependency
            raise ImportError(
                "DecisionGame.widget() needs ipywidgets: pip install 'moniac[jupyter]'"
            ) from exc
        import matplotlib.pyplot as plt

        from ..i18n import get_lang
        from ..viz.plot import plot

        ko = get_lang() == "ko"
        chart = chart or self.observe
        box = W.FloatText(
            value=float(self.model.params.get(self.decision, 0.0)),
            description=self.decision,
            layout=W.Layout(width="260px"),
        )
        button = W.Button(description="결정" if ko else "Decide", button_style="primary")
        out = W.Output()

        def refresh():
            with out:
                clear_output(wait=True)
                obs = pd.Series(self.observation(), name=f"t = {self.time:g}").to_frame()
                display(obs)
                fig, ax = plt.subplots(figsize=(7, 3.2))
                plot(self.history, chart, ax=ax, title=self.title)
                plt.show()
                if self.done:
                    msg = "게임이 끝났습니다." if ko else "Game over."
                    if self.score is not None:
                        msg += f" score = {self.score:.4g}"
                    display(W.HTML(f"<b>{msg}</b>"))

        def on_click(_):
            if not self.done:
                self.decide(box.value)
            button.disabled = self.done
            refresh()

        button.on_click(on_click)
        refresh()
        return W.VBox([W.HBox([box, button]), out])
