"""The ``moniac`` command.

moniac studio household_debt.md     # open a model file in the studio
moniac studio solow_growth          # or a model from the built-in library
moniac list                         # the library
moniac run solow_growth             # print a run as CSV
"""

from __future__ import annotations

import argparse
import os
import sys
import time

MODEL_HELP = (
    "model file (.md, .markdown, .sd, .mdl, .json, .xmile, .stmx, .itmx) "
    "or the name of a library model"
)


def _load(spec: str):
    from . import load

    return load(spec)


def _studio(args) -> int:
    from .i18n import msg, set_lang
    from .viz.studio import studio

    if args.lang:
        set_lang(args.lang)
    model = _load(args.model)
    st = studio(model, port=args.port, open_browser=not args.no_browser, lang=args.lang)
    print(msg("studio_serving", url=st.url), flush=True)
    try:
        while st.server is not None:
            time.sleep(0.5)
    except KeyboardInterrupt:
        pass
    finally:
        st.stop()
    print(msg("studio_stopped"), flush=True)
    return 0


def _list(args) -> int:
    from .i18n import set_lang
    from .library import catalog

    if args.lang:
        set_lang(args.lang)
    table = catalog(args.lang)
    cols = [c for c in ("title", "pattern") if c in table.columns]
    width = max(len(str(i)) for i in table.index)
    for name, row in table.iterrows():
        print(f"{str(name):<{width}}  " + "  ".join(str(row[c]) for c in cols))
    return 0


def _run(args) -> int:
    model = _load(args.model)
    df = model.run()
    df.to_csv(sys.stdout)
    return 0


def build_parser() -> argparse.ArgumentParser:
    """The parser of the ``moniac`` command (the docs generate the command-line page from it)."""
    from . import __version__

    parser = argparse.ArgumentParser(
        prog="moniac",
        description="Open, list and run moniac system dynamics models.",
    )
    parser.add_argument("--version", action="version", version=f"moniac {__version__}")
    sub = parser.add_subparsers(dest="command")

    p = sub.add_parser("studio", help="open a model in the browser, with sliders and a time player")
    p.add_argument("model", help=MODEL_HELP)
    p.add_argument(
        "--port",
        type=int,
        default=None,
        help="port on 127.0.0.1 (default: 8765 or the next free one)",
    )
    p.add_argument("--no-browser", action="store_true", help="do not open a browser window")
    p.add_argument(
        "--lang", choices=["en", "ko"], help="language of the page (default: $MONIAC_LANG or en)"
    )
    p.set_defaults(func=_studio)

    p = sub.add_parser("list", help="list the models in the built-in library")
    p.add_argument(
        "--lang", choices=["en", "ko"], help="language of the list (default: $MONIAC_LANG or en)"
    )
    p.set_defaults(func=_list)

    p = sub.add_parser("run", help="run a model and print the result as CSV")
    p.add_argument("model", help=MODEL_HELP)
    p.set_defaults(func=_run)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "func", None):
        parser.print_help()
        return 1
    from .errors import MoniacError, printable

    try:
        return args.func(args)
    except BrokenPipeError:  # `moniac run model | head`: stop quietly
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        return 1
    except (MoniacError, OSError, KeyError, ValueError, ArithmeticError) as exc:
        # ArithmeticError: a number too large, a division by zero. A file name that no
        # message quotes in part may hold a character that a terminal obeys too
        text = exc.args[0] if isinstance(exc, KeyError) and exc.args else exc
        print(f"moniac: error: {printable(str(text))}", file=sys.stderr)
        return 1


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
