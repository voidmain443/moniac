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

import numpy as np
import pandas as pd

from ..core.symbolic import plain
from ..errors import ModelError
from ..i18n import pick


class ExperimentResult:
    """The runs of an experiment, one result table per scenario.

    ``result["policy"]`` is one table; iterating gives the scenario names.
    """

    def __init__(self, results: dict, question: str | None = None, watch=None, model=None):
        self.results = results
        self.question = question
        self.watch = list(watch or [])
        self.model = model

    def __getitem__(self, name: str) -> pd.DataFrame:
        return self.results[name]

    def __iter__(self):
        return iter(self.results)

    def table(self, columns=None, at="final") -> pd.DataFrame:
        """Scenario × variable table of final values (or values at a time)."""
        columns = plain(columns)
        first = next(iter(self.results.values()))
        cols = (
            list(columns)
            if columns is not None
            else (
                self.watch
                or [c for c in first.columns if (first.attrs.get("kinds") or {}).get(c) == "stock"]
            )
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
        return pd.DataFrame(rows).T

    def plot(self, column: str | None = None, **kwargs):
        """One variable across the scenarios (default: the first watched one)."""
        column = plain(column)
        from ..viz.plot import plot_compare

        column = column or (
            self.watch[0] if self.watch else next(iter(self.results.values())).columns[0]
        )
        if "title" not in kwargs and self.question:
            kwargs["title"] = self.question
        return plot_compare(self.results, column, **kwargs)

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

    def __init__(self, model, **run_kwargs):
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
            name: self.model.run(params or None, **kwargs)
            for name, params in self.scenarios.items()
        }
        return ExperimentResult(results, model=self.model)


def run_thought_experiment(model, id: str | None = None, **run_kwargs) -> ExperimentResult:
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
        raise ModelError(f"model '{model.name}' has no experiments in its front matter")
    if id is None:
        spec = exps[0]
    else:
        spec = next((e for e in exps if e.get("id") == id), None)
        if spec is None:
            raise ModelError(
                f"no experiment '{id}'; available: {', '.join(str(e.get('id')) for e in exps)}"
            )
    kwargs = {**(spec.get("run") or {}), **run_kwargs}
    exp = Experiment(model, **kwargs)
    exp.add("baseline", spec.get("baseline") or {})
    exp.add(str(spec.get("id", "scenario")), spec.get("params") or {})
    res = exp.run()
    res.question = pick(spec.get("question"))
    res.watch = list(spec.get("watch") or [])
    return res
