"""Jupyter cell magics.

    %load_ext moniac

    %%sd bathtub --run
    stock water = 50 [L]
    flow inflow: -> water = 5 [L/min]
    flow drain: water -> = water / 10 [L/min]
    @sim stop=60 dt=0.25

    %%cld rates
    interest_rate -> investment (-)
    investment -> income (+)
    income -> interest_rate (+, delay)

``%%sd NAME`` stores the model in the notebook variable ``NAME`` (default
``model``); ``--run`` also runs it and plots the stocks, ``--plot a, b`` plots
the variables ``a`` and ``b`` instead, ``--diagram`` shows the stock-and-flow
diagram. ``%%cld NAME`` stores a causal loop diagram and
shows it with its loops.
"""

from __future__ import annotations

import argparse
import shlex

from .i18n import msg


class _Parser(argparse.ArgumentParser):
    """An argument parser that raises instead of exiting: ``SystemExit`` from a cell
    magic stops the cell with no useful message."""

    def error(self, message: str):  # type: ignore[override]
        raise ValueError(message)


def _join_lists(tokens: list[str]) -> list[str]:
    """``--plot a, b`` as ``--plot a,b``: a comma ends a word but not the list."""
    out: list[str] = []
    value = False  # out[-1] is the value of --plot
    for token in tokens:
        if value and (out[-1].endswith(",") or token.startswith(",")):
            out[-1] += token
            continue
        value = (bool(out) and out[-1] == "--plot") or token.startswith("--plot=")
        out.append(token)
    return out


def _parse(line: str, flags: tuple[str, ...], prog: str = "%%sd") -> argparse.Namespace:
    """The arguments of a cell magic; a bad one raises IPython's ``UsageError``."""
    parser = _Parser(add_help=False, prog=prog)
    parser.add_argument("name", nargs="?", default=None)
    for flag in flags:
        parser.add_argument(f"--{flag}", action="store_true")
    if prog == "%%sd":
        parser.add_argument("--plot", default=None)
    try:
        return parser.parse_args(_join_lists(shlex.split(line)))
    except ValueError as exc:  # argparse's errors and shlex's unclosed quotes
        from IPython.core.error import UsageError

        usage = parser.format_usage().strip().removeprefix("usage: ")
        raise UsageError(msg("magic_args", magic=prog, error=exc, usage=usage)) from None


def load_ipython_extension(ipython) -> None:
    """Register the ``%%sd`` and ``%%cld`` cell magics (``%load_ext moniac``)."""
    from IPython.core.magic import Magics, cell_magic, magics_class
    from IPython.display import display

    @magics_class
    class MoniacMagics(Magics):
        @cell_magic
        def sd(self, line, cell):
            from .core.model import Model

            args = _parse(line, ("run", "diagram", "quiet"))
            name = args.name or "model"
            model = Model.from_text(cell, name=name)
            self.shell.user_ns[name] = model
            if args.diagram:
                display(model.diagram())
            if args.run or args.plot:
                import matplotlib.pyplot as plt

                from .core.frames import as_output
                from .viz.plot import plot

                df = model.run()
                self.shell.user_ns[f"{name}_result"] = as_output(df)
                cols = [c.strip() for c in args.plot.split(",") if c.strip()] if args.plot else None
                plot(df, cols, title=model.title)
                plt.show()
            elif not args.quiet and not args.diagram:
                display(model)

        @cell_magic
        def cld(self, line, cell):
            from .dsl.cld import CLD

            args = _parse(line, ("quiet",), "%%cld")
            name = args.name or "cld"
            diagram = CLD.from_text(cell, title=name)
            self.shell.user_ns[name] = diagram
            if not args.quiet:
                display(diagram)

    ipython.register_magics(MoniacMagics)


def unload_ipython_extension(ipython) -> None:  # pragma: no cover - nothing to clean up
    """Nothing to undo: the magics stay registered until the kernel restarts."""
