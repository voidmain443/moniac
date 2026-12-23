# Use the studio

The studio shows a model as a stock-and-flow diagram in your browser, with a slider under
every constant and a small graph of every variable. Moving a slider runs the model again at
once. This guide covers opening the studio, trying values and thought experiments, keeping
runs to compare, variables with dimensions, modules, saving the layout and stopping it.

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

A constant with dimensions has a slider for each element. In the diagram it shows a row for
each element whose line the charts draw (see below), with the element's colour and name; the
panel lists a slider for every element, 40 at a time, with a box to find an element when there
are many. Moving the slider of `capacity[provinces]` runs the model as
`m.run({"capacity[provinces]": 60})` does. A constant of more than 10,000 elements has no
sliders: change it from Python.

A constant whose value is an equation of other constants (`const cost = wage * hours`) has
no slider, with or without dimensions. Move the sliders of the constants in its equation.

## Run a thought experiment

The menu at the top lists the thought experiments in the model file. Choosing one sets its
constants, shows its question above the diagram and selects the first variable it watches.
For `stock_management`, `full_pipeline` asks what happens when the supply line counts as
much as inventory. Reset returns to the default run.

The studio runs everything an experiment changes, as `m.experiment(id)` does: constants and
their elements, lookups, data variables, the settings of the run (`start`, `stop`, `dt`,
`saveper`, `method`, `seed` and `data`) and its own baseline. The bar under the question
lists the changes. What the page has no slider for is marked "no slider": a lookup, a data
variable, a setting of the run or a change of the baseline holds as long as the experiment is
chosen. An experiment with a baseline or settings of its own is compared with its own
baseline, and the chip of that run says "baseline of the experiment" instead of "default
run".

An experiment may also set a constant that is an equation, or some of its elements. That
constant keeps the values that the experiment leaves it with as long as the experiment is
chosen, also while you move the sliders of the constants in its equation.

## Keep runs to compare

"Keep this run" keeps the current run in a colour of its own. Up to four runs are kept;
keeping a fifth drops the oldest. Each kept run appears as a chip that names the constants
it changed, with × to remove it, and "Clear kept runs" removes them all. The kept runs stay
in the small graphs and in the panel's chart while you move the sliders on, so three or four
policies can be compared side by side.

## Variables with dimensions

A variable with dimensions, such as `population[region]` in `regional_migration`, has one
chart with a line for each element. Each element has a colour of its own, in the order of its
dimension, and keeps it in every chart, small graph and slider of the page. A legend names the
elements under the chart, and a label at the end of each line names it where there is room.
The current run is a solid line, the run it is compared with a dashed line in the same colour,
and kept runs are dotted. The panel lists the value of each element at the time of the player
and how far it is from the baseline.

A chart draws at most eight lines, one for each colour. Below the chart, the chips of the
elements choose which ones the page shows: click a chip to hide an element, or to show one in
the colour that is free. With more than 24 elements a box finds them by name. When the
variable has several dimensions, its lines run along one of them, chosen in the panel, and the
other dimensions stand at the element chosen for each. The page draws only what the model
computes: it adds no sums or averages of the elements.

For a large model, one whose run has more than 200 columns, the server sends the page only the
columns it draws, and sends the others when you choose them.

## Modules

The diagram draws a frame around the variables of each module, with the module's name on it,
at every depth of nesting. The − button on a frame closes the module to one box with its
input ports on the left and its output ports on the right, as `m.diagram(expand=...)` draws
it on paper; the + button on the box opens it again. Enter or the space bar works the button
from the keyboard. Drag the name of an open module, or a closed box, to move the module with
all its variables. Click the name or the box to see, in the panel, the module's ports and the
number of its variables.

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
the working folder for a library model. The next studio and `m.diagram()` read it. The model
file itself does not change, so moving boxes never shows up as a change of the model. The
file holds the positions of variables only: a closed module stands in the middle of its
variables, and a layout saved before modules could close still loads. A model with modules
whose layout was never saved starts with each module laid out as one block.

## Link to a state

The address can open the page in a given state, which helps when you prepare a class:

```text
http://127.0.0.1:8765/?exp=full_pipeline&sel=net_inventory&t=0.5&loop=B1&lang=ko
```

`exp` chooses a thought experiment, `sel` a variable or an element of one
(`sel=population[capital]`), `t` a point in the run from 0 (start) to 1 (end), `loop` a
loop to highlight, `closed` the modules to show closed (`closed=labour`, once for each) and
`lang` the language.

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
