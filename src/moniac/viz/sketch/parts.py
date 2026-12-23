"""The parts of a drawn diagram (variables, pipes and links) and their sizes."""

from __future__ import annotations

from dataclasses import dataclass, field

LINE = 15.0  # label line height
PORT_LINE = 14.0  # line height of the ports of a module
SPARK_W, SPARK_H = 68.0, 20.0
STOCK_SPARK = 30.0
SLIDER_W = 96.0
STUB = 16.0
VALVE_OFF = 88.0  # distance from a stock edge to the valve of a flow to or from a cloud
CLOUD_OFF = 58.0  # distance from a valve to its cloud
MAX_ROW = 1150.0  # width at which stock chains wrap to a new shelf
SIDES = {"l": (-1, 0), "r": (1, 0), "t": (0, -1), "b": (0, 1)}


@dataclass
class Node:
    """One drawn variable. ``x, y`` is the anchor: the box centre, or the valve of a flow."""

    name: str
    kind: str
    lines: list[str]
    x: float = 0.0
    y: float = 0.0
    w: float = 0.0  # stock box, or the label block of every other kind
    h: float = 0.0
    orient: str = "h"  # flows: direction of the pipe at the valve
    placed: bool = False
    value: str | None = None  # constants: the value shown in a static diagram
    slider: bool = False  # constants: a slider in the place of the value
    changed: bool = False  # constants: the value differs from the model's own
    #: a module drawn as one box: its input and its output ports (None for a variable)
    ports: tuple[tuple[str, ...], tuple[str, ...]] | None = None

    @property
    def size(self) -> float:
        return 13.0 if self.kind == "stock" else 12.0

    def block(self) -> tuple[float, float, float, float]:
        """Rectangle of the label block (the whole box for a stock)."""
        if self.kind == "flow":
            if self.orient == "h":
                x0 = self.x - self.w / 2
                y0 = self.y + 14
            else:
                x0 = self.x + 15
                y0 = self.y - self.h / 2
            return x0, y0, x0 + self.w, y0 + self.h
        return self.x - self.w / 2, self.y - self.h / 2, self.x + self.w / 2, self.y + self.h / 2

    def bbox(self) -> tuple[float, float, float, float]:
        x0, y0, x1, y1 = self.block()
        if self.kind == "flow":
            return (
                min(x0, self.x - 12),
                min(y0, self.y - 12),
                max(x1, self.x + 12),
                max(y1, self.y + 12),
            )
        return x0, y0, x1, y1

    def target(self) -> tuple[float, float, float, float]:
        """Where links start and end: the valve of a flow, the box of a stock, else the label."""
        if self.kind == "flow":
            return self.x - 12, self.y - 12, self.x + 12, self.y + 12
        return self.block()


@dataclass
class Pipe:
    flow: str
    points: list[tuple[float, float]]
    clouds: list[tuple[float, float]] = field(default_factory=list)


@dataclass
class Link:
    source: str
    target: str
    polarity: str | None
    delayed: bool
    kind: str  # "info" or "init" (initial value of a stock)
    d: str = ""
    head: str = ""
    sign_at: tuple[float, float] | None = None
    mid: tuple[float, float, float, float] | None = None  # point and tangent for a delay mark
    curve: tuple | None = None  # (start, control, end) of the quadratic curve
