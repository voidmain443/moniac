# The command line

The `moniac` command opens, lists and runs models without writing Python. It comes with the package, and `uvx moniac ...` runs it without installing anything. Every command also takes `--help`; the [Python guide](python.md#the-command-line) has examples.

```text
moniac [--version] {studio,list,run} ...
```

Open, list and run moniac system dynamics models.

| Argument | Description |
|---|---|
| `--version` | Show program's version number and exit. |

## `moniac studio` { #studio }

Open a model in the browser, with sliders and a time player.

```text
moniac studio [--port PORT] [--no-browser] [--lang {en,ko}] model
```

| Argument | Description |
|---|---|
| `model` | Model file (.md, .markdown, .sd, .mdl, .json, .xmile, .stmx, .itmx) or the name of a library model. |
| `--port PORT` | Port on 127.0.0.1 (default: 8765 or the next free one). |
| `--no-browser` | Do not open a browser window. |
| `--lang {en,ko}` | Language of the page (default: $MONIAC_LANG or en). |

## `moniac list` { #list }

List the models in the built-in library.

```text
moniac list [--lang {en,ko}]
```

| Argument | Description |
|---|---|
| `--lang {en,ko}` | Language of the list (default: $MONIAC_LANG or en). |

## `moniac run` { #run }

Run a model and print the result as CSV.

```text
moniac run model
```

| Argument | Description |
|---|---|
| `model` | Model file (.md, .markdown, .sd, .mdl, .json, .xmile, .stmx, .itmx) or the name of a library model. |
