# Use the studio

The studio shows a model as a stock-and-flow diagram in your browser, with a slider under
every constant and a small graph of every variable. Moving a slider runs the model again at
once. This guide covers opening the studio, trying values and thought experiments, keeping
runs to compare, saving the layout and stopping it.

## Open it

From Python, `m.studio()` starts the studio and opens it in the browser:

```python
import moniac as mn

m = mn.load("stock_management")
st = m.studio()
st.url                   # 'http://127.0.0.1:8765/', or the next free port
```

In a notebook on the same computer, `st.show()` puts the page in the notebook. Options:
`lang="ko"` for a Korean page, `open_browser=False` to only start the server, and
`port=8800` for a fixed port; by default the studio takes 8765 or the next free port. Other
keywords go to every run, for example `m.studio(method="rk4", stop=80)`.

From a terminal, `moniac` opens a model file or a library model:

```bash
moniac studio stock_management
moniac studio my_model.md --lang ko --port 8800 --no-browser
uvx moniac studio bathtub            # try it without installing
```

## What the page shows

![The studio with the stock management model](../assets/studio.png)

The diagram uses system dynamics notation: boxes for stocks, pipes with a valve for flows,
a cloud where a flow crosses the model boundary, and curved arrows marked + or − for the
information links. R and B markers show the feedback loops. Every variable carries a small
graph of its behaviour over the run. The bar at the bottom plays the run in time, and
the panel on the right shows the variable you click.

## Try values

Drag a slider and the model runs again; every small graph shows the new run in colour over
the default run in grey. The status line at the bottom shows how long the run took.

A slider runs from a tenth of the default value to three times it. Shares, dimensionless
constants between 0 and 1, stop at 1, and a constant whose default is 0 gets a range from 0
to 1. The range widens to include every value that the model's thought experiments use, so
the way to give a constant a wider range is to add a thought experiment that uses the value.
A constant that is infinite, or whose range would pass 1e300 or come closer to 0 than
1e-300, has no slider: the diagram shows its value.

Click a slider's knob to use the keyboard: the arrow keys move it one step, Page Up and Page
Down ten steps, Home and End to the ends, and Escape puts it back to the default.
Double-clicking a slider also puts it back, and the Reset button resets every constant.

## Run a thought experiment

The menu at the top lists the thought experiments in the model file. Choosing one sets its
constants, shows its question above the diagram and selects the first variable it watches.
For `stock_management`, `full_pipeline` asks what happens when the supply line counts as
much as inventory. Reset returns to the default run. The studio changes whole constants
only. An experiment that changes a lookup, a data variable, one element of a constant, the
baseline or the settings of the run is shown in full by `m.experiment(id)`.

## Keep runs to compare

"Keep this run" keeps the current run in a colour of its own. Up to four runs are kept;
keeping a fifth drops the oldest. Each kept run appears as a chip that names the constants
it changed, with × to remove it, and "Clear kept runs" removes them all. The kept runs stay
in the small graphs and in the panel's chart while you move the sliders on, so three or four
policies can be compared side by side.

## Look at one variable and the loops

Click a variable to see, in the panel, its chart over the run, its equation, unit and
description, and the variables that drive it. For a stock the panel lists its inflows and
outflows; for a constant, the variables it affects. The panel also lists the model's
feedback loops: point at a loop to see it in the diagram, click it to keep it highlighted,
and press Escape to clear it.

## Play the run in time

The play button, or the space bar, runs time forward: stocks fill and empty and the flows
move. The time slider and the left and right arrow keys step through the run, and the speed
menu runs it from half to four times the normal speed.

## Arrange and save the layout

Drag variables to move them. The + and − buttons, or Ctrl (Cmd on a Mac) with the mouse
wheel, zoom, and the wheel alone moves the view; Fit, or the F key, shows the whole diagram.
"Save layout" writes the positions to `<model>.layout.json`: next to the model file, or in
the working folder for a library model. The next studio and `m.diagram()` read it. The model file itself does not change, so
moving boxes never shows up as a change of the model.

## Link to a state

The address can open the page in a given state, which helps when you prepare a class:

```text
http://127.0.0.1:8765/?exp=full_pipeline&sel=net_inventory&t=0.5&loop=B1&lang=ko
```

`exp` chooses a thought experiment, `sel` a variable, `t` a point in the run from 0 (start)
to 1 (end), `loop` a loop to highlight and `lang` the language.

## Stop it

```python
st.stop()
```

In a terminal, Ctrl+C stops the studio. Closing the browser tab does not stop the server.

The studio listens on 127.0.0.1 only, so other computers cannot reach it, and it answers
only requests that carry the token in its own page, so other web pages cannot drive it. The
token does not keep out other users of the same computer: a program of theirs can load the
page and read the token in it. To show the studio to a class, share your screen rather than
the address.
