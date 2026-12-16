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
``model``); ``--run`` also runs it and plots the stocks, ``--diagram`` shows
the stock-and-flow diagram. ``%%cld NAME`` stores a causal loop diagram and
shows it with its loops.
"""

from __future__ import annotations

import argparse
import shlex


def _parse(line: str, flags: tuple[str, ...]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(add_help=False, prog="%%sd")
    parser.add_argument("name", nargs="?", default=None)
    for flag in flags:
        parser.add_argument(f"--{flag}", action="store_true")
    parser.add_argument("--plot", default=None)
    return parser.parse_args(shlex.split(line))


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
                cols = [c.strip() for c in args.plot.split(",")] if args.plot else None
                plot(df, cols, title=model.title)
                plt.show()
            elif not args.quiet and not args.diagram:
                display(model)

        @cell_magic
        def cld(self, line, cell):
            from .dsl.cld import CLD

            args = _parse(line, ("quiet",))
            name = args.name or "cld"
            diagram = CLD.from_text(cell, title=name)
            self.shell.user_ns[name] = diagram
            if not args.quiet:
                display(diagram)

    ipython.register_magics(MoniacMagics)


def unload_ipython_extension(ipython) -> None:  # pragma: no cover - nothing to clean up
    """Nothing to undo: the magics stay registered until the kernel restarts."""
