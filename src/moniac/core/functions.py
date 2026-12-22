"""Built-in functions for equations.

Every function works on plain floats *and* on NumPy arrays, so one compiled
model can run a single simulation or a whole ensemble (Monte Carlo, sweeps,
calibration populations) in one pass.

Kinds of built-ins:

``pure``      ordinary math (``MIN``, ``EXP``, ``IF_THEN_ELSE`` ...)
``array``     over the elements of dimensions (``SUM``, ``PROD``, ``VMIN``, ``VMAX``,
              ``ELMCOUNT``)
``time``      depend on the simulation clock (``STEP``, ``PULSE``, ``RAMP``)
``random``    draw a new number once per time step (``RANDOM_NORMAL``)
``stateful``  keep their own hidden stocks (``SMOOTH``, ``DELAY3``, ``TREND``);
              the compiler expands them before code generation
``special``   handled by the compiler (``WITH_LOOKUP``, ``INTEG``)
"""

from __future__ import annotations

import functools
import math
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np

_ARR = np.ndarray


def _isarr(*xs) -> bool:
    return any(isinstance(x, _ARR) for x in xs)


def _scalar(x):
    """Turn 0-d arrays into floats; leave everything else alone."""
    if isinstance(x, _ARR) and x.ndim == 0:
        return float(x)
    return x


# --------------------------------------------------------------------------
# pure functions
# --------------------------------------------------------------------------


def IF_THEN_ELSE(cond, a, b):
    if isinstance(cond, _ARR):
        return np.where(cond, a, b)
    return a if cond else b


def AND(*args):
    if _isarr(*args):
        return functools.reduce(np.logical_and, args)
    return all(bool(a) for a in args)


def OR(*args):
    if _isarr(*args):
        return functools.reduce(np.logical_or, args)
    return any(bool(a) for a in args)


def NOT(a):
    if isinstance(a, _ARR):
        return np.logical_not(a)
    return not a


def MIN(*args):
    if len(args) == 1:
        return args[0]
    if _isarr(*args):
        return functools.reduce(np.minimum, args)
    return min(args)


def MAX(*args):
    if len(args) == 1:
        return args[0]
    if _isarr(*args):
        return functools.reduce(np.maximum, args)
    return max(args)


def XIDZ(a, b, x):
    """a / b, or x when b is zero."""
    if _isarr(a, b, x):
        b = np.asarray(b, dtype=float)
        zero = b == 0
        return np.where(zero, x, np.asarray(a, dtype=float) / np.where(zero, 1.0, b))
    return x if b == 0 else a / b


def ZIDZ(a, b):
    """a / b, or 0 when b is zero."""
    return XIDZ(a, b, 0.0)


def LOG(x, base):
    return np.log(x) / np.log(base)


def QUANTUM(x, q):
    if _isarr(x, q):
        q = np.asarray(q, dtype=float)
        return np.where(q > 0, q * np.trunc(np.asarray(x) / np.where(q > 0, q, 1.0)), x)
    # np.trunc: an infinity or NaN stays one, where math.trunc raises (SEM-VAL-1)
    return q * np.trunc(x / q) if q > 0 else x


def MODULO(a, b):
    return np.mod(a, b)


def POWER(a, b):
    # float_power: whole-number literals such as POWER(2, -1) are not integer powers
    return np.float_power(a, b)


# --------------------------------------------------------------------------
# functions over dimensions: called as f(x, axes), the axes counted from the end
# --------------------------------------------------------------------------


def SUM(x, axes):
    """The sum over the dimensions at ``axes``."""
    return np.sum(x, axis=axes)


def PROD(x, axes):
    """The product over the dimensions at ``axes``."""
    return np.prod(x, axis=axes)


def VMIN(x, axes):
    """The smallest value over the dimensions at ``axes``."""
    return np.min(x, axis=axes)


def VMAX(x, axes):
    """The largest value over the dimensions at ``axes``."""
    return np.max(x, axis=axes)


def ELMCOUNT(n):
    """The number of elements of a dimension (the compiler puts the number in)."""
    return n


_ARRAY = {
    "SUM": (SUM, 1, 1),
    "PROD": (PROD, 1, 1),
    "VMIN": (VMIN, 1, 1),
    "VMAX": (VMAX, 1, 1),
    "ELMCOUNT": (ELMCOUNT, 1, 1),
}


@functools.cache
def _align_plan(spec: tuple[int, ...]):
    source = [s for s in spec if s >= 0]
    perm = None if source == sorted(source) else tuple(source)
    index = (Ellipsis, *(slice(None) if s >= 0 else None for s in spec))
    return len(source), perm, index


def _AL(x, spec):
    """``x`` with its dimensions laid out as an operation needs them.

    ``spec`` has one entry for each dimension of the result: the position of that
    dimension among those of ``x``, or -1 for a dimension ``x`` does not have, which
    becomes an axis of length 1. Axes in front of the dimensions (the runs of an
    ensemble) stay where they are; a plain number is returned as it is.
    """
    if not isinstance(x, _ARR) or x.ndim == 0:
        return x
    rank, perm, index = _align_plan(spec)
    if perm is not None:
        lead = x.ndim - rank
        x = x.transpose(*range(lead), *(lead + p for p in perm))
    return x[index]


def _FILL(x, shape):
    """``x`` with one value for every element: an array of doubles of ``shape``, after
    the axis of the runs if ``x`` has one (SEM-VAL-1)."""
    x = _as_float(x)  # a truth value or a whole number becomes a double here
    if isinstance(x, _ARR):
        extra = x.ndim - len(shape)
        if extra > 0:
            target = (*x.shape[:extra], *shape)
            return x if x.shape == target else np.broadcast_to(x, target)
        if x.shape == shape:
            return x
    return np.broadcast_to(np.asarray(x, dtype=float), shape)


def _UNPACK(state, start, stop, shape):
    """The values of one stock with dimensions from the state: ``shape``, after the axis
    of the runs in an ensemble (the state then has one column for each run)."""
    part = state[start:stop]
    if part.ndim == 1:
        return part.reshape(shape)
    return part.T.reshape(-1, *shape)


def _PACK(ctx, layout, values):
    """One array for the values of several variables: a row for every element of every
    variable, and in an ensemble a column for every run.

    ``layout`` gives ``(start, stop, shape)`` for each of ``values``.
    """
    size = ctx.size
    n = layout[-1][1] if layout else 0
    out = np.empty(n if size is None else (n, size))
    for (start, stop, shape), v in zip(layout, values):
        if not shape:
            out[start] = v
        elif size is None:
            out[start:stop] = np.broadcast_to(v, shape).reshape(-1)
        elif np.ndim(v) > len(shape):
            out[start:stop] = np.broadcast_to(v, (size, *shape)).reshape(size, -1).T
        else:
            out[start:stop] = np.broadcast_to(v, shape).reshape(-1)[:, None]
    return out


def _CASES(shape, parts):
    """The value of a variable defined part by part.

    ``parts`` gives ``(index, value, shape of the part)`` for each part, the index with
    None for a dimension that the part keeps; the values
    have one number for every element of their part, after the axis of the runs if any.
    """
    lead: tuple[int, ...] = ()
    for _, value, part in parts:
        if np.ndim(value) > len(part):
            lead = np.shape(value)[: np.ndim(value) - len(part)]
            break
    out = np.empty((*lead, *shape))
    for index, value, _ in parts:
        out[(Ellipsis, *(slice(None) if i is None else i for i in index))] = value
    return out


_HELPERS = {"_AL": _AL, "_FILL": _FILL, "_UNPACK": _UNPACK, "_PACK": _PACK, "_CASES": _CASES}

_PURE = {
    "IF_THEN_ELSE": (IF_THEN_ELSE, 3, 3),
    "AND": (AND, 1, None),
    "OR": (OR, 1, None),
    "NOT": (NOT, 1, 1),
    "MIN": (MIN, 2, None),
    "MAX": (MAX, 2, None),
    "ABS": (np.abs, 1, 1),
    "EXP": (np.exp, 1, 1),
    "LN": (np.log, 1, 1),
    "LOG": (LOG, 2, 2),
    "LOG10": (np.log10, 1, 1),
    "SQRT": (np.sqrt, 1, 1),
    "SIN": (np.sin, 1, 1),
    "COS": (np.cos, 1, 1),
    "TAN": (np.tan, 1, 1),
    "ARCSIN": (np.arcsin, 1, 1),
    "ARCCOS": (np.arccos, 1, 1),
    "ARCTAN": (np.arctan, 1, 1),
    "TANH": (np.tanh, 1, 1),
    "SIGN": (np.sign, 1, 1),
    "INTEGER": (np.trunc, 1, 1),
    "ROUND": (np.round, 1, 1),
    "MODULO": (MODULO, 2, 2),
    "POWER": (POWER, 2, 2),
    "QUANTUM": (QUANTUM, 2, 2),
    "XIDZ": (XIDZ, 3, 3),
    "ZIDZ": (ZIDZ, 2, 2),
}

# --------------------------------------------------------------------------
# time functions: called as f(t, ctx, *args)
# --------------------------------------------------------------------------


def STEP(t, ctx, height, step_time):
    """0 before ``step_time``, ``height`` from then on."""
    return IF_THEN_ELSE(t + ctx.half_dt > step_time, height, 0.0)


def PULSE(t, ctx, start, width):
    """1 for ``width`` time units starting at ``start`` (at least one step)."""
    w = np.maximum(width, ctx.dt) if _isarr(width) else max(width, ctx.dt)
    tt = t + ctx.half_dt
    return IF_THEN_ELSE(AND(tt > start, tt < start + w), 1.0, 0.0)


def RAMP(t, ctx, slope, start, end=np.inf):
    """0 before ``start``, then rises with ``slope`` until ``end``."""
    if _isarr(slope, start, end):
        return np.where(t > start, slope * (np.minimum(t, end) - start), 0.0)
    return slope * (min(t, end) - start) if t > start else 0.0


def PULSE_TRAIN(t, ctx, start, width, interval, end):
    """Pulses of ``width`` every ``interval`` from ``start`` until ``end``.

    An interval of zero or less gives one pulse, the same as ``PULSE(start, width)``.
    """
    tt = t + ctx.half_dt
    w = np.maximum(width, ctx.dt)
    repeat = np.asarray(interval) > 0
    phase = np.where(repeat, np.mod(tt - start, np.where(repeat, interval, 1.0)), tt - start)
    last = np.where(repeat, np.asarray(end) + ctx.half_dt, np.inf)
    on = (tt > start) & (tt < last) & (phase < w)
    return _scalar(np.where(on, 1.0, 0.0))


_TIME = {
    "STEP": (STEP, 2, 2),
    "PULSE": (PULSE, 2, 2),
    "RAMP": (RAMP, 2, 3),
    "PULSE_TRAIN": (PULSE_TRAIN, 4, 4),
}

# --------------------------------------------------------------------------
# random functions: called as f(t, ctx, site, *args); one draw per time step
# --------------------------------------------------------------------------


def RANDOM_UNIFORM(t, ctx, site, lo, hi, seed=0):
    return ctx.draw(site, seed, lambda rng, size: rng.uniform(lo, hi, size))


def RANDOM_NORMAL(t, ctx, site, lo, hi, mean, sd, seed=0):
    """Normal draw clipped to [lo, hi] (Vensim argument order)."""
    return ctx.draw(site, seed, lambda rng, size: np.clip(rng.normal(mean, sd, size), lo, hi))


def _PINK_WHITE(t, ctx, site, mean, sd, corr_time, seed=0):
    """White noise scaled so that first-order smoothing gives ``sd`` (Euler-exact)."""
    a = ctx.dt / corr_time
    scale = sd * np.sqrt((2.0 - a) / a)
    return ctx.draw(site, seed, lambda rng, size: mean + scale * rng.standard_normal(size))


_RANDOM = {
    "RANDOM_UNIFORM": (RANDOM_UNIFORM, 2, 3),
    "RANDOM_NORMAL": (RANDOM_NORMAL, 4, 5),
    "_PINK_WHITE": (_PINK_WHITE, 3, 4),
}

# --------------------------------------------------------------------------
# stateful functions (expanded by the compiler into hidden stocks)
# --------------------------------------------------------------------------

STATEFUL: dict[str, tuple[int, int]] = {
    "SMOOTH": (2, 2),
    "SMOOTHI": (3, 3),
    "SMOOTH3": (2, 2),
    "SMOOTH3I": (3, 3),
    "SMOOTHN": (4, 4),
    "DELAY1": (2, 2),
    "DELAY1I": (3, 3),
    "DELAY3": (2, 2),
    "DELAY3I": (3, 3),
    "DELAYN": (4, 4),
    "DELAY_FIXED": (3, 3),
    "TREND": (3, 3),
    "FORECAST": (3, 3),
    "INITIAL": (1, 1),
    "NPV": (4, 4),
    "PINK_NOISE": (3, 4),
    "SAMPLE_IF_TRUE": (3, 3),
}

SPECIAL: dict[str, tuple[int, int]] = {"WITH_LOOKUP": (2, 2), "INTEG": (2, 2)}


@dataclass(frozen=True)
class Builtin:
    name: str
    fn: Callable | None
    kind: str
    min_args: int
    max_args: int | None


BUILTINS: dict[str, Builtin] = {}
for _table, _kind in ((_PURE, "pure"), (_ARRAY, "array"), (_TIME, "time"), (_RANDOM, "random")):
    for _name, (_fn, _lo, _hi) in _table.items():
        BUILTINS[_name] = Builtin(_name, _fn, _kind, _lo, _hi)
for _name, (_lo, _hi) in STATEFUL.items():
    BUILTINS[_name] = Builtin(_name, None, "stateful", _lo, _hi)
for _name, (_lo, _hi) in SPECIAL.items():
    BUILTINS[_name] = Builtin(_name, None, "special", _lo, _hi)


def canonical(name: str) -> str | None:
    """Canonical (upper-case) built-in name for ``name``, or None."""
    up = name.upper()
    return up if up in BUILTINS else None


_DOUBLE = np.float64


def _as_float(x):
    """``x`` as an IEEE double, and an array as an array of doubles (SEM-VAL-1).

    The generated code passes through here whatever may not be a double: a number of
    Python (``1 / 0`` raises, and a whole number has no upper limit, so that a power
    can take for ever), a truth value (``True + True`` is ``True`` in NumPy, and
    ``-True`` an error) and a whole number of NumPy (which wraps around past 2 ** 63
    and takes no negative power).
    """
    if type(x) is _DOUBLE:  # what nearly every value is already
        return x
    if isinstance(x, _ARR) and x.ndim:
        return x if x.dtype == _DOUBLE else x.astype(_DOUBLE)
    try:
        return _DOUBLE(x)
    except OverflowError:  # a whole number of Python too large for a double
        return _DOUBLE(math.inf if x > 0 else -math.inf)


def namespace() -> dict:
    """Globals for generated code: ``_F_<NAME>`` for every callable built-in.

    ``__builtins__`` is empty, so generated code reaches only what is listed here, even if
    a future change to the compiler let an unexpected name through.
    """
    ns = {"__builtins__": {}, "_np": np, "_as_float": _as_float}
    for b in BUILTINS.values():
        if b.fn is not None:
            ns["_F_" + b.name] = b.fn
    for name, fn in _HELPERS.items():
        ns["_F_" + name] = fn
    return ns


PUBLIC_FUNCTIONS = sorted(n for n in BUILTINS if not n.startswith("_"))


# --------------------------------------------------------------------------
# lookups (graphical functions)
# --------------------------------------------------------------------------


class LookupTable:
    """Piecewise-linear table function ``y = f(x)``.

    Outside the table the end values are held (Vensim default) unless
    ``extrapolate=True``.
    """

    def __init__(self, points, extrapolate: bool = False):
        pts = sorted((float(x), float(y)) for x, y in points)
        if len(pts) < 1:
            raise ValueError("a lookup needs at least one point")
        self.points = tuple(pts)
        self.x = np.array([p[0] for p in pts])
        self.y = np.array([p[1] for p in pts])
        self.extrapolate = extrapolate

    def __call__(self, value):
        out = np.interp(value, self.x, self.y)
        if self.extrapolate and len(self.x) > 1:
            lo_slope = (self.y[1] - self.y[0]) / (self.x[1] - self.x[0])
            hi_slope = (self.y[-1] - self.y[-2]) / (self.x[-1] - self.x[-2])
            out = np.where(value < self.x[0], self.y[0] + lo_slope * (value - self.x[0]), out)
            out = np.where(value > self.x[-1], self.y[-1] + hi_slope * (value - self.x[-1]), out)
        return _scalar(out)

    def __repr__(self) -> str:
        return f"LookupTable({list(self.points)!r})"


class TimeSeriesInput:
    """A time-indexed input (data variable or time-varying parameter)."""

    def __init__(self, times, values, name: str = "?"):
        t = np.asarray(times, dtype=float)
        v = np.asarray(values, dtype=float)
        order = np.argsort(t)
        keep = ~np.isnan(v[order])
        self.t = t[order][keep]
        self.v = v[order][keep]
        self.name = name
        if len(self.t) == 0:
            raise ValueError(f"time series for '{name}' has no values")

    def __call__(self, t):
        return float(np.interp(t, self.t, self.v))


# --------------------------------------------------------------------------
# run context
# --------------------------------------------------------------------------


class RunContext:
    """Clock, random streams, fixed-delay histories and held samples for one simulation run.

    ``seed`` is the run's integer seed, which :func:`moniac.core.seeding.resolve_rng`
    makes from the ``rng`` argument. Every random call site draws from its own stream,
    ``np.random.default_rng([seed, site, function_seed])``.
    """

    def __init__(self, t0: float, t1: float, dt: float, seed: int = 0, size: int | None = None):
        self.t0 = float(t0)
        self.t1 = float(t1)
        self.dt = float(dt)
        self.half_dt = self.dt / 2.0
        self.saveper = self.dt
        self.seed = int(seed)
        self.size = size
        self.step_index = 0
        self.primary = True
        self._rngs: dict[int, np.random.Generator] = {}
        self._draws: dict[int, tuple[int, object]] = {}
        self._hist: dict[int, list] = {}
        self._held: dict[int, list[tuple[int, object]]] = {}

    # random numbers -------------------------------------------------------
    def draw(self, site, seed, sampler):
        """One draw per step at ``site``: a number, or an array with a value for every run.

        For a call in an equation with dimensions, ``site`` is ``(number, shape)`` and
        the draw has a value for every element as well.
        """
        size = self.size
        if type(site) is tuple:
            site, shape = site
            size = shape if size is None else (size, *shape)
        cached = self._draws.get(site)
        if cached is not None and cached[0] == self.step_index:
            return cached[1]
        rng = self._rngs.get(site)
        if rng is None:
            s = 0 if (seed is None or _isarr(seed)) else int(seed)
            rng = np.random.default_rng([abs(self.seed), site, abs(s)])
            self._rngs[site] = rng
        value = sampler(rng, size)
        self._draws[site] = (self.step_index, value)
        return value

    # DELAY FIXED ----------------------------------------------------------
    def df_get(self, site: int, t, delay, init):
        vals = self._hist.get(site)
        if not vals:
            return init
        pos = (t - delay - self.t0) / self.dt
        if isinstance(pos, _ARR) and (pos.ndim > 1 or np.ndim(vals[-1]) > 1):
            return self._df_get_array(vals, pos, init)
        if isinstance(pos, _ARR):
            hist = np.asarray(vals, dtype=float)
            n = hist.shape[0]
            i = np.floor(pos + 1e-9).astype(int)
            frac = np.clip(pos - i, 0.0, 1.0)
            lo = np.clip(i, 0, n - 1)
            hi = np.clip(i + 1, 0, n - 1)
            cols = np.arange(pos.shape[0]) if hist.ndim > 1 else None
            if cols is not None:
                a, b = hist[lo, cols], hist[hi, cols]
            else:
                a, b = hist[lo], hist[hi]
            out = a * (1.0 - frac) + b * frac
            out = np.where(i >= n - 1, hist[-1] if hist.ndim == 1 else hist[-1, cols], out)
            return np.where(pos < -1e-9, init, out)
        if pos < -1e-9:
            return init
        i = int(math.floor(pos + 1e-9))
        frac = pos - i
        if i >= len(vals) - 1:
            return vals[-1]
        if frac < 1e-9:
            return vals[i]
        return vals[i] * (1.0 - frac) + vals[i + 1] * frac

    @staticmethod
    def _df_get_array(vals, pos, init):
        """:meth:`df_get` for values with dimensions and a delay that differs by element
        or by run: the same interpolation, element by element."""
        hist = np.asarray(vals, dtype=float)
        n = hist.shape[0]
        shape = np.broadcast_shapes(hist.shape[1:], pos.shape)
        hist = np.broadcast_to(hist, (n, *shape))
        pos = np.broadcast_to(pos, shape)
        i = np.floor(pos + 1e-9).astype(int)
        frac = np.clip(pos - i, 0.0, 1.0)
        a = np.take_along_axis(hist, np.clip(i, 0, n - 1)[None], axis=0)[0]
        b = np.take_along_axis(hist, np.clip(i + 1, 0, n - 1)[None], axis=0)[0]
        out = np.where(i >= n - 1, hist[-1], a * (1.0 - frac) + b * frac)
        return np.where(pos < -1e-9, init, out)

    def df_put(self, site: int, value) -> None:
        hist = self._hist.setdefault(site, [])
        value = np.copy(value) if isinstance(value, _ARR) else value
        if len(hist) <= self.step_index:
            hist.append(value)
        elif len(hist) == self.step_index + 1:
            hist[-1] = value  # re-evaluated at the same step (Simulator.set): keep the latest input

    # SAMPLE IF TRUE -------------------------------------------------------
    def sample(self, site: int, cond, x, init):
        """``SAMPLE_IF_TRUE``: ``x`` where ``cond`` holds, else the value held at ``site``.

        The held value is the function's value at the last step before this one, and
        ``init`` before the first step. The stages of rk2 and rk4 between two steps see
        the value of the step they start from.
        """
        prev = init
        for step, value in reversed(self._held.get(site, ())):
            if step < self.step_index or (step == self.step_index and not self.primary):
                prev = value
                break
        return IF_THEN_ELSE(cond, x, prev)

    def hold(self, site: int, value) -> None:
        """Keep the value of ``SAMPLE_IF_TRUE`` at ``site`` for this step (once per step)."""
        held = self._held.setdefault(site, [])
        value = np.copy(value) if isinstance(value, _ARR) else value
        if held and held[-1][0] == self.step_index:
            held[-1] = (self.step_index, value)  # re-evaluated at the same step (Simulator.set)
        else:
            held.append((self.step_index, value))
            del held[:-2]
