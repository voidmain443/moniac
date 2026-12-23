"""Policy experiments: run named scenarios and compare them.

exp = mn.Experiment(model, stop=50)
exp.add("baseline")
exp.add("high savings", s=0.35)
res = exp.run()
res.plot("k")
res.table(["k", "y"])
"""

from __future__ import annotations

import html
from collections.abc import Iterable, Sequence
from typing import TYPE_CHECKING, cast

import numpy as np
import pandas as pd

from ..core.frames import expand_families, output
from ..core.symbolic import plain
from ..errors import ModelError, shown_text
from ..i18n import pick
from ._facade import ExperimentResultFacade

if TYPE_CHECKING:
    from ..core.model import Model


class ExperimentResult(ExperimentResultFacade):
    """The runs of an experiment, one result table per scenario.

    ``result["policy"]`` is one table; iterating gives the scenario names.
    """

    def __init__(
        self,
        results: dict[str, pd.DataFrame],
        question: str | None = None,
        watch: Iterable[str] | None = None,
        model: Model | None = None,
    ):
        self.results = results
        self.question = question
        self.watch = list(watch or [])
        self.model = model

    def __getitem__(self, name: str) -> pd.DataFrame:
        return self.results[name]

    def __iter__(self):
        return iter(self.results)

    def table(
        self, columns: Sequence[str] | None = None, at: str | float = "final"
    ) -> pd.DataFrame:
        """Scenario × variable table of final values (or values at a time)."""
        columns = plain(columns)
        first = next(iter(self.results.values()))
        cols = expand_families(
            first,
            list(columns)
            if columns is not None
            else (
                self.watch
                or [c for c in first.columns if (first.attrs.get("kinds") or {}).get(c) == "stock"]
            ),
        )
        rows = {}
        for name, df in self.results.items():
            if at == "final":
                rows[name] = df[cols].iloc[-1]
            else:
                t = df.index.to_numpy(dtype=float)
                rows[name] = pd.Series(
                    {c: float(np.interp(float(at), t, df[c].to_numpy(dtype=float))) for c in cols}
                )
        return output(pd.DataFrame(rows).T)

    def __repr__(self) -> str:
        return f"<ExperimentResult: {', '.join(self.results)}>"

    def _repr_html_(self) -> str:
        q = f"<p><b>{html.escape(self.question)}</b></p>" if self.question else ""
        return f"<div>{q}{self.table()._repr_html_()}</div>"


class Experiment:
    """A set of named scenarios run on the same model.

    ::

        ex = mn.Experiment(model, stop=50)
        ex.add("baseline").add("policy", tax_rate=0.3)
        ex.run().table()

    Keywords given here go to every :meth:`Model.run`.
    """

    def __init__(self, model: Model, **run_kwargs):
        self.model = model
        self.run_kwargs = run_kwargs
        self.scenarios: dict[str, dict] = {}

    def add(self, name: str, params: dict | None = None, **kw_params) -> Experiment:
        """Add a scenario: constants to change, as a dict or as keywords."""
        params = plain(params)
        kw_params = plain(kw_params)
        self.scenarios[name] = {**(params or {}), **kw_params}
        return self

    def run(self, **run_kwargs) -> ExperimentResult:
        """Run every scenario and return an :class:`ExperimentResult`."""
        kwargs = {**self.run_kwargs, **run_kwargs}
        results = {
            name: cast(pd.DataFrame, self.model.run(params or None, **kwargs))
            for name, params in self.scenarios.items()
        }
        return ExperimentResult(results, model=self.model)


def experiment_settings(spec: dict, run_kwargs: dict) -> dict:
    """The keywords of the runs of the thought experiment ``spec`` (as
    :attr:`Model.experiments` gives it): its settings under ``run``, with ``seed`` as
    ``rng``, and ``run_kwargs`` over them. The studio runs an experiment with them too."""
    settings = dict(spec.get("run") or {})
    if "seed" in settings:
        settings["rng"] = settings.pop("seed")
    if "seed" in run_kwargs:  # the deprecated argument of a run wins as "rng" does
        settings.pop("rng", None)
    return {**settings, **run_kwargs}


def run_thought_experiment(model: Model, id: str | None = None, **run_kwargs) -> ExperimentResult:
    """Run a thought experiment declared in the model's front matter.

    Front matter format::

        experiments:
          - id: high_savings
            params: {s: 0.35}
            watch: [k, y]
            question:
              ko: 저축률을 높이면 장기 성장률도 오를까?
              en: Does a higher saving rate raise long-run growth?
    """
    exps = model.experiments
    if not exps:
        raise ModelError(f"model '{shown_text(model.name)}' has no experiments in its front matter")
    if id is None:
        spec = exps[0]
    else:
        spec = next((e for e in exps if e.get("id") == id), None)
        if spec is None:
            names = shown_text(", ".join(e["id"] for e in exps), 200)
            raise ModelError(f"no experiment '{shown_text(id)}'; available: {names}")
    exp = Experiment(model, **experiment_settings(spec, run_kwargs))
    exp.add("baseline", spec.get("baseline") or {})
    exp.add(str(spec.get("id", "scenario")), spec.get("params") or {})
    res = exp.run()
    res.question = pick(spec.get("question"))
    res.watch = list(spec.get("watch") or [])
    return res
