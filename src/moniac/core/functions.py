"""Built-in functions for equations.

Every function works on plain floats *and* on NumPy arrays, so one compiled
model can run a single simulation or a whole ensemble (Monte Carlo, sweeps,
calibration populations) in one pass.

Kinds of built-ins:

``pure``      ordinary math (``MIN``, ``EXP``, ``IF_THEN_ELSE`` ...)
``array``     over the elements of dimensions (``SUM``, ``PROD``, ``VMIN``, ``VMAX``,
              ``ELMCOUNT``, ``VECTOR_SELECT``, ``VECTOR_SORT_ORDER``, ``VECTOR_RANK``,
              ``ALLOCATE_BY_PRIORITY``)
``table``     read a lookup that their first argument names (``LOOKUP_INVERT``)
``data``      read a data variable that their first argument names (``GET_DATA_AT_TIME``)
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

from ..errors import shown_text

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
        return functools.reduce(np.logical_and, args, True)
    return all(bool(a) for a in args)


def OR(*args):
    if _isarr(*args):
        return functools.reduce(np.logical_or, args, False)
    return any(bool(a) for a in args)


def NOT(a):
    if isinstance(a, _ARR):
        return np.logical_not(a)
    return not a


def _minus_zero(x) -> bool:
    return x == 0 and math.copysign(1.0, x) < 0


def _one_zero(args) -> bool:
    """At most one of ``args`` can be a zero, so no two zeros of them meet."""
    zeros = 0
    for x in args:
        if isinstance(x, _ARR) or x == 0:
            zeros += 1
    return zeros < 2


def _with_zeros(out, minus):
    """``out``, the least or the greatest of some values, where each zero is a minus zero
    if ``minus()`` says so. Of a zero and a minus zero NumPy gives whichever the
    processor's instruction does, so the sign is asked for here (FN-MATH-6)."""
    if out.size > 500 and out.min() > 0:  # the cheaper test where there are many values
        return out
    if np.count_nonzero(out) == out.size or out.dtype.kind != "f":
        return out
    return np.where(out == 0, np.where(minus(), -0.0, 0.0), out)[()]  # [()]: 0-d to a double


def MIN(*args):
    """The smallest argument; NaN if one is, and -0 is below 0 (FN-MATH-6)."""
    if len(args) == 1:
        return args[0]
    if _isarr(*args):
        out = functools.reduce(np.minimum, args)
        if _one_zero(args):
            return out
        # where the least is a zero no argument is below it: a sign bit is a minus zero
        return _with_zeros(out, lambda: functools.reduce(np.logical_or, map(np.signbit, args)))
    low = args[0]
    for x in args[1:]:
        if x < low or x != x or (low == 0 and _minus_zero(x)):
            low = x
            if low != low:
                break
    return low


def MAX(*args):
    """The largest argument; NaN if one is, and 0 is above -0 (FN-MATH-6)."""
    if len(args) == 1:
        return args[0]
    if _isarr(*args):
        out = functools.reduce(np.maximum, args)
        if _one_zero(args):
            return out
        # where the greatest is a zero no argument is above it: one without a sign bit is 0
        return _with_zeros(out, lambda: functools.reduce(np.logical_and, map(np.signbit, args)))
    high = args[0]
    for x in args[1:]:
        if x > high or x != x or (x == 0 and _minus_zero(high)):
            high = x
            if high != high:
                break
    return high


def _least(x, axes):
    """:func:`MIN` of the values of ``x`` over the dimensions at ``axes``."""
    return _with_zeros(np.min(x, axis=axes), lambda: np.any(np.signbit(x), axis=axes))


def _greatest(x, axes):
    """:func:`MAX` of the values of ``x`` over the dimensions at ``axes``."""
    return _with_zeros(np.max(x, axis=axes), lambda: np.all(np.signbit(x), axis=axes))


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
    return _least(x, axes)


def VMAX(x, axes):
    """The largest value over the dimensions at ``axes``."""
    return _greatest(x, axes)


def ELMCOUNT(n):
    """The number of elements of a dimension (the compiler puts the number in)."""
    return n


#: What ``VECTOR_SELECT`` does with the selected values, by the number of its action.
SELECT_ACTIONS = ("sum", "product", "min", "max", "mean")


def VECTOR_SELECT(selection, x, axes, missing, action):
    """The selected values of ``x`` over the dimensions at ``axes``, combined as
    ``action`` says (an index of :data:`SELECT_ACTIONS`); ``missing`` where none is
    selected. A value is selected where ``selection`` is not 0."""
    on = np.asarray(selection) != 0
    x = np.asarray(x, dtype=float)
    n = np.sum(on, axis=axes)
    if action == 1:
        out = np.prod(np.where(on, x, 1.0), axis=axes)
    elif action == 2:
        out = _least(np.where(on, x, np.inf), axes)
    elif action == 3:
        out = _greatest(np.where(on, x, -np.inf), axes)
    else:
        out = np.sum(np.where(on, x, 0.0), axis=axes)
        if action == 4:
            out = out / np.where(n == 0, 1, n)
    return np.where(n == 0, missing, out)


def _sorted_positions(x, direction, axis):
    """For every place in the sorted order along ``axis``, the position of the element
    that stands there: ascending where ``direction`` is above 0, else descending. Equal
    values keep the order of the elements, and NaN comes last either way."""
    x = np.asarray(x, dtype=float)
    up = np.argsort(x, axis=axis, kind="stable")
    down = np.argsort(-x, axis=axis, kind="stable")
    return np.where(np.asarray(direction) > 0, up, down)


def VECTOR_SORT_ORDER(x, direction, axis):
    """The positions of the elements of ``x`` in sorted order along ``axis``, counted
    from 0; NaN where ``direction`` is NaN."""
    order = _sorted_positions(x, direction, axis)
    return np.where(np.isnan(direction), np.nan, order.astype(float))


def VECTOR_RANK(x, direction, axis):
    """The rank of every element of ``x`` in sorted order along ``axis``, counted from 1;
    NaN where ``direction`` is NaN."""
    order = _sorted_positions(x, direction, axis)
    rank = np.argsort(order, axis=axis, kind="stable") + 1.0  # the inverse permutation
    return np.where(np.isnan(direction), np.nan, rank)


def _along(value, axis):
    """``value`` with the dimension at ``axis`` last (a plain number as it is)."""
    value = np.asarray(value, dtype=float)
    return np.moveaxis(value, axis, -1) if value.ndim else value[None]


def ALLOCATE_BY_PRIORITY(request, priority, width, supply, axis):
    """``supply`` split over the requesters along ``axis`` (FN-ALLOC-1).

    Requester ``i`` asks for ``request[i] * clip((priority[i] + width / 2 - v) / width,
    0, 1)`` at the level ``v``, and ``v`` is where the requests add up to the supply. A
    width of 0 serves the priorities strictly in order.
    """
    r, p = np.broadcast_arrays(_along(request, axis), _along(priority, axis))
    w, s = _along(width, axis), _along(supply, axis)
    n = r.shape[-1]
    total = np.sum(r, axis=-1, keepdims=True)
    s = MIN(MAX(s, 0.0), total)
    # a width above 0: the requests fall in straight lines between the levels where one
    # of them starts or is complete, so the level that clears the supply is exact
    ws = np.where(w > 0, w, 1.0)
    top = p + ws / 2.0
    levels = np.sort(np.concatenate([top - ws, top], axis=-1), axis=-1)
    share = np.clip((top[..., None, :] - levels[..., :, None]) / ws[..., None], 0.0, 1.0)
    asked = np.sum(r[..., None, :] * share, axis=-1)  # falls along the levels
    asked, s2 = np.broadcast_arrays(asked, s)
    k = np.maximum(np.sum(asked >= s2, axis=-1, keepdims=True) - 1, 0)
    k1 = np.minimum(k + 1, 2 * n - 1)
    levels = np.broadcast_to(levels, asked.shape)
    a0, a1 = np.take_along_axis(asked, k, -1), np.take_along_axis(asked, k1, -1)
    v0, v1 = np.take_along_axis(levels, k, -1), np.take_along_axis(levels, k1, -1)
    v = v0 + (a0 - s) / np.where(a0 == a1, 1.0, a0 - a1) * (v1 - v0)
    soft = r * MIN(MAX((top - v) / ws, 0.0), 1.0)
    # a width of 0: a requester is served after all those of a higher priority, and
    # requesters of one priority share in proportion to what they ask for
    higher = np.sum(r[..., None, :] * (p[..., None, :] > p[..., :, None]), axis=-1)
    same = np.sum(r[..., None, :] * (p[..., None, :] == p[..., :, None]), axis=-1)
    part = (s - higher) / np.where(same == 0, 1.0, same)
    strict = r * MIN(MAX(np.where(same == 0, 0.0, part), 0.0), 1.0)
    out = np.where(w > 0, soft, np.where(w == 0, strict, np.nan))
    bad = np.any(~np.isfinite(r) | (r < 0) | ~np.isfinite(p), axis=-1, keepdims=True)
    out = np.where(bad | np.isnan(s) | np.isinf(w), np.nan, out)
    return np.moveaxis(out, -1, axis)


_ARRAY = {
    "SUM": (SUM, 1, 1),
    "PROD": (PROD, 1, 1),
    "VMIN": (VMIN, 1, 1),
    "VMAX": (VMAX, 1, 1),
    "ELMCOUNT": (ELMCOUNT, 1, 1),
    "VECTOR_SELECT": (VECTOR_SELECT, 4, 5),
    "VECTOR_SORT_ORDER": (VECTOR_SORT_ORDER, 2, 2),
    "VECTOR_RANK": (VECTOR_RANK, 2, 2),
    "ALLOCATE_BY_PRIORITY": (ALLOCATE_BY_PRIORITY, 4, 5),
}

#: Array functions that work along one dimension and keep it: the one marked with ``!``
#: in their first argument, or the only one it has.
ALONG = ("VECTOR_SORT_ORDER", "VECTOR_RANK", "ALLOCATE_BY_PRIORITY")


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
        return np.where(t > start, slope * (MIN(t, end) - start), 0.0)
    return slope * (MIN(t, end) - start) if t > start else 0.0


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
    """A draw from ``[lo, hi)``; NaN where the bounds are no such range (FN-RAND-8)."""

    def sampler(rng, size):
        ok = np.asarray(np.less_equal(lo, hi) & np.isfinite(np.subtract(hi, lo)))
        if ok.all():
            return rng.uniform(lo, hi, size)
        # the stream gives every run and element its number, whatever its bounds
        return np.where(ok, rng.uniform(np.where(ok, lo, 0.0), np.where(ok, hi, 1.0), size), np.nan)

    return ctx.draw(site, seed, sampler)


def RANDOM_NORMAL(t, ctx, site, lo, hi, mean, sd, seed=0):
    """Normal draw clipped to [lo, hi] (Vensim argument order); NaN where ``sd`` is
    below 0 or NaN (FN-RAND-8)."""

    def sampler(rng, size):
        ok = np.asarray(np.greater_equal(sd, 0))
        if ok.all():  # abs: NumPy refuses a standard deviation of -0.0
            return MIN(MAX(rng.normal(mean, np.abs(sd), size), lo), hi)
        x = rng.normal(mean, np.where(ok, np.abs(sd), 0.0), size)
        return MIN(MAX(np.where(ok, x, np.nan), lo), hi)

    return ctx.draw(site, seed, sampler)


def _PINK_WHITE(t, ctx, site, mean, sd, corr_time, seed=0):
    """White noise scaled so that first-order smoothing gives ``sd`` (Euler-exact)."""
    a = np.float64(ctx.dt) / corr_time
    scale = sd * np.sqrt((2.0 - a) / a)
    return ctx.draw(site, seed, lambda rng, size: mean + scale * rng.standard_normal(size))


#: The largest mean of ``RANDOM_POISSON`` and the largest number of trials of
#: ``RANDOM_BINOMIAL``: a draw is a whole number of 64 bits (FN-RAND-7).
RANDOM_COUNT_LIMIT = 1e18


def _draw(ctx, site, seed, bounds, shift, stretch, params, valid, sample):
    """One draw per step of ``shift + stretch * X``, held inside ``bounds`` (FN-RAND-6).

    ``X`` is ``sample(rng, size, *params)`` where ``valid(*params)`` holds and NaN
    elsewhere (FN-RAND-7). The stream is asked with parameters inside the range for
    every run and element, so NumPy raises nothing for the ones outside.
    """
    lo, hi = bounds

    def sampler(rng, size):
        ok = np.asarray(valid(*params))
        safe = [np.where(ok, np.asarray(p, dtype=float), 1.0) for p in params]
        x = np.where(ok, sample(rng, size, *safe), np.nan)
        return MIN(MAX(shift + stretch * x, lo), hi)

    return ctx.draw(site, seed, sampler)


def _finite_above_zero(*xs):
    out = True
    for x in xs:
        out = out & (np.asarray(x) > 0) & np.isfinite(x)
    return out


def RANDOM_EXPONENTIAL(t, ctx, site, lo, hi, shift, stretch, seed=0):
    """``shift + stretch * E``, with ``E`` from the exponential distribution of mean 1."""
    return _draw(
        ctx, site, seed, (lo, hi), shift, stretch, (),
        lambda: True, lambda rng, size: rng.standard_exponential(size),
    )  # fmt: skip


def RANDOM_POISSON(t, ctx, site, lo, hi, mean, shift, stretch, seed=0):
    """``shift + stretch * K``, with ``K`` from the Poisson distribution of ``mean``."""
    return _draw(
        ctx, site, seed, (lo, hi), shift, stretch, (mean,),
        lambda m: (np.asarray(m) >= 0) & (np.asarray(m) <= RANDOM_COUNT_LIMIT),
        lambda rng, size, m: np.asarray(rng.poisson(m, size), dtype=float),
    )  # fmt: skip


def RANDOM_GAMMA(t, ctx, site, lo, hi, order, shift, stretch, seed=0):
    """``shift + stretch * G``, with ``G`` from the gamma distribution of shape ``order``."""
    return _draw(
        ctx, site, seed, (lo, hi), shift, stretch, (order,),
        _finite_above_zero, lambda rng, size, a: rng.standard_gamma(a, size),
    )  # fmt: skip


def RANDOM_BETA(t, ctx, site, lo, hi, alpha, beta, shift, stretch, seed=0):
    """``shift + stretch * B``, with ``B`` from the beta distribution."""
    return _draw(
        ctx, site, seed, (lo, hi), shift, stretch, (alpha, beta),
        _finite_above_zero, lambda rng, size, a, b: rng.beta(a, b, size),
    )  # fmt: skip


def RANDOM_BINOMIAL(t, ctx, site, lo, hi, prob, n, shift, stretch, seed=0):
    """``shift + stretch * K``, with ``K`` the successes among ``n`` trials of ``prob``."""

    def valid(p, trials):
        p, trials = np.asarray(p), np.rint(trials)
        return (p >= 0) & (p <= 1) & (trials >= 0) & (trials <= RANDOM_COUNT_LIMIT)

    def sample(rng, size, p, trials):
        return np.asarray(rng.binomial(np.rint(trials).astype(np.int64), p, size), dtype=float)

    return _draw(ctx, site, seed, (lo, hi), shift, stretch, (prob, n), valid, sample)


def RANDOM_WEIBULL(t, ctx, site, lo, hi, shape, shift, stretch, seed=0):
    """``shift + stretch * W``, with ``W`` from the Weibull distribution of ``shape``."""
    return _draw(
        ctx, site, seed, (lo, hi), shift, stretch, (shape,),
        _finite_above_zero, lambda rng, size, k: rng.weibull(k, size),
    )  # fmt: skip


def RANDOM_TRIANGULAR(t, ctx, site, lo, hi, start, peak, end, seed=0):
    """A draw from the triangular distribution over ``[start, end]`` with its mode at
    ``peak``; ``start`` itself where ``start`` equals ``end``."""

    def valid(a, c, b):
        a, c, b = np.asarray(a), np.asarray(c), np.asarray(b)
        return (a <= c) & (c <= b) & np.isfinite(a) & np.isfinite(b)

    def sample(rng, size, a, c, b):
        flat = a == b  # NumPy refuses a triangle without width
        x = rng.triangular(
            np.where(flat, 0.0, a), np.where(flat, 0.5, c), np.where(flat, 1.0, b), size
        )
        return np.where(flat, a, x)

    return _draw(ctx, site, seed, (lo, hi), 0.0, 1.0, (start, peak, end), valid, sample)


_RANDOM = {
    "RANDOM_UNIFORM": (RANDOM_UNIFORM, 2, 3),
    "RANDOM_NORMAL": (RANDOM_NORMAL, 4, 5),
    "RANDOM_EXPONENTIAL": (RANDOM_EXPONENTIAL, 4, 5),
    "RANDOM_POISSON": (RANDOM_POISSON, 5, 6),
    "RANDOM_GAMMA": (RANDOM_GAMMA, 5, 6),
    "RANDOM_BETA": (RANDOM_BETA, 6, 7),
    "RANDOM_BINOMIAL": (RANDOM_BINOMIAL, 6, 7),
    "RANDOM_WEIBULL": (RANDOM_WEIBULL, 5, 6),
    "RANDOM_TRIANGULAR": (RANDOM_TRIANGULAR, 5, 6),
    "_PINK_WHITE": (_PINK_WHITE, 3, 4),
}

# --------------------------------------------------------------------------
# functions of a lookup or a data variable: called as f(table, *args)
# --------------------------------------------------------------------------


def LOOKUP_FORWARD(table, x):
    """The ``y`` of the first point of ``table`` at or after ``x``."""
    return table.forward(x)


def LOOKUP_BACKWARD(table, x):
    """The ``y`` of the last point of ``table`` at or before ``x``."""
    return table.backward(x)


def LOOKUP_INVERT(table, y):
    """The smallest ``x`` at which ``table`` gives ``y``."""
    return table.invert(y)


def LOOKUP_AREA(table, a, b):
    """The area under ``table`` from ``a`` to ``b``."""
    return table.area(a, b)


def GET_DATA_AT_TIME(series, t):
    """The value of a data variable at the time ``t``."""
    at = getattr(series, "at", None)
    if at is not None:
        return at(t)
    if isinstance(t, _ARR) and t.ndim:  # a function of time that the run was given
        return np.vectorize(series, otypes=[float])(t)
    return series(t)


_TABLE = {
    "LOOKUP_FORWARD": (LOOKUP_FORWARD, 2, 2),
    "LOOKUP_BACKWARD": (LOOKUP_BACKWARD, 2, 2),
    "LOOKUP_INVERT": (LOOKUP_INVERT, 2, 2),
    "LOOKUP_AREA": (LOOKUP_AREA, 3, 3),
}
_DATA = {"GET_DATA_AT_TIME": (GET_DATA_AT_TIME, 2, 2)}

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
    "ACTIVE_INITIAL": (2, 2),
    "DELAY_CONVEYOR": (3, 4),
    "QUEUE_FIFO": (2, 3),
}

#: The most steps a ``DELAY_CONVEYOR`` may take from end to end (FN-CONVEYOR-2).
CONVEYOR_LIMIT = 10**7

SPECIAL: dict[str, tuple[int, int]] = {"WITH_LOOKUP": (2, 2), "INTEG": (2, 2)}


@dataclass(frozen=True)
class Builtin:
    name: str
    fn: Callable | None
    kind: str
    min_args: int
    max_args: int | None


BUILTINS: dict[str, Builtin] = {}
for _table, _kind in (
    (_PURE, "pure"),
    (_ARRAY, "array"),
    (_TIME, "time"),
    (_RANDOM, "random"),
    (_TABLE, "table"),
    (_DATA, "data"),
):
    for _name, (_fn, _lo, _hi) in _table.items():
        BUILTINS[_name] = Builtin(_name, _fn, _kind, _lo, _hi)
for _name, (_lo, _hi) in STATEFUL.items():
    BUILTINS[_name] = Builtin(_name, None, "stateful", _lo, _hi)
for _name, (_lo, _hi) in SPECIAL.items():
    BUILTINS[_name] = Builtin(_name, None, "special", _lo, _hi)


def canonical(name: str, hidden: bool = False) -> str | None:
    """Canonical (upper-case) built-in name for ``name``, or None.

    A name that starts with an underscore belongs to a function that the expansion of
    another one writes (``_PINK_WHITE``). It is none that a model can call; ``hidden``
    asks for these too, for a call that the expansion gave a site.
    """
    up = name.upper()
    return up if up in BUILTINS and (hidden or not up.startswith("_")) else None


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

    def forward(self, value):
        """The ``y`` of the first point at or after ``value`` (FN-LOOKUP-5)."""
        v = np.asarray(value, dtype=float)
        i = np.minimum(np.searchsorted(self.x, v, side="left"), len(self.x) - 1)
        return _scalar(np.where(np.isnan(v), np.nan, self.y[i]))

    def backward(self, value):
        """The ``y`` of the last point at or before ``value`` (FN-LOOKUP-5)."""
        v = np.asarray(value, dtype=float)
        i = np.maximum(np.searchsorted(self.x, v, side="right") - 1, 0)
        return _scalar(np.where(np.isnan(v), np.nan, self.y[i]))

    def invert(self, value):
        """The smallest ``x`` at which the points and the lines between them give
        ``value``; the ``x`` of the lowest or highest point outside them (FN-LOOKUP-6)."""
        v = np.asarray(value, dtype=float)
        x, y = self.x, self.y
        out = np.where(v > y.max(), x[np.argmax(y)], x[np.argmin(y)])
        if len(x) > 1:
            y0, y1 = y[:-1], y[1:]
            vv = v[..., None]
            hit = (vv >= np.minimum(y0, y1)) & (vv <= np.maximum(y0, y1))
            j = np.argmax(hit, axis=-1)  # the first segment that reaches the value
            rise = y1[j] - y0[j]
            at = x[j] + (v - y0[j]) * (x[j + 1] - x[j]) / np.where(rise == 0, 1.0, rise)
            out = np.where(hit.any(axis=-1), at, out)
        return _scalar(np.where(np.isnan(v), np.nan, out))

    def _integral(self, v):
        """The area under the lookup from its first point to ``v``."""
        x, y = self.x, self.y
        cum = np.concatenate(([0.0], np.cumsum(np.diff(x) * (y[1:] + y[:-1]) / 2.0)))
        i = np.clip(np.searchsorted(x, v, side="right") - 1, 0, len(x) - 1)
        height = y[i] + np.asarray(self(v))  # the lookup is a straight line from x[i] to v
        # no height, no area, however far v is: the area under a table that ends at 0
        # is finite up to infinity
        return cum[i] + np.where(height == 0, 0.0, (v - x[i]) * height / 2.0)

    def area(self, a, b):
        """The area under the lookup from ``a`` to ``b`` (FN-LOOKUP-7)."""
        a, b = np.asarray(a, dtype=float), np.asarray(b, dtype=float)
        # no width, no area: also from infinity to the same infinity, where the two
        # integrals are infinite and their difference is no number
        out = np.where(a == b, 0.0, self._integral(b) - self._integral(a))
        return _scalar(np.where(np.isnan(a) | np.isnan(b), np.nan, out))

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
            raise ValueError(f"time series for '{shown_text(name)}' has no values")

    def __call__(self, t):
        return float(np.interp(t, self.t, self.v))

    def at(self, t):
        """The value at ``t``, which may be an array of times (``GET_DATA_AT_TIME``)."""
        return _scalar(np.interp(t, self.t, self.v))


# --------------------------------------------------------------------------
# run context
# --------------------------------------------------------------------------


class _Waiting:
    """An amount that changes once per step: its value at the start of ``step`` and,
    once the step was computed, at the start of the next one. Computing a step again
    (``Simulator.set``) starts from the same amount."""

    __slots__ = ("after", "now", "step")

    def __init__(self, amount):
        self.step = 0
        self.now = amount
        self.after: np.ndarray | float | None = None

    def at(self, step: int):
        """The amount at the start of ``step``."""
        if step == self.step + 1 and self.after is not None:
            self.step, self.now, self.after = step, self.after, None
        return self.now


class _Conveyor:
    """The belt of one ``DELAY_CONVEYOR``: what it took in at each of the last steps."""

    __slots__ = ("belt", "first", "init", "steps", "taken", "uniform", "waiting")

    def __init__(self, steps, init, dt: float):
        self.steps = steps  # from end to end, for every run and element
        self.uniform = int(steps.flat[0]) if np.all(steps == steps.flat[0]) else None
        self.init = init
        self.taken: list = []  # what was taken in at the steps first, first + 1, ...
        self.first = 0
        self.belt = _Waiting(init * steps * dt)
        self.waiting = _Waiting(np.float64(0.0))

    def leaving(self, step: int):
        """What leaves the belt at ``step``: what was taken in ``steps`` before."""
        if self.uniform is not None:
            k = step - self.uniform
            return self.init if k < 0 else self.taken[k - self.first]
        # belts of several lengths, by run or by element: one read for each length
        out = None
        for steps in np.unique(self.steps):
            k = step - int(steps)
            old = self.init if k < 0 else self.taken[k - self.first]
            if out is None:
                shape = np.broadcast_shapes(self.steps.shape, np.shape(old), np.shape(self.init))
                out = np.empty(shape)
            here = np.broadcast_to(self.steps == steps, shape)
            out[here] = np.broadcast_to(old, shape)[here]
        return out

    def take(self, step: int, amount) -> None:
        index = step - self.first
        if index < len(self.taken):
            self.taken[index] = amount  # the step was computed again
        else:
            self.taken.append(amount)
        extra = len(self.taken) - int(self.steps.max()) - 1
        if extra > 0:  # nothing older than the belt is long is read again
            del self.taken[:extra]
            self.first += extra


def _place(pos, n: int):
    """Where the positions ``pos`` lie among ``n`` stored inputs: the input before each,
    and whether that is the last one. What NumPy makes of NaN or an infinity as a whole
    number differs by processor, so neither is ever made one: NaN is before no input."""
    at = np.floor(pos + 1e-9)
    index = np.where(np.isfinite(at), np.clip(at, 0, n - 1), 0).astype(int)
    return index, at >= n - 1


def _between(a, b, frac):
    """The value at ``frac`` of the way from ``a`` to ``b``; ``a`` itself at its own place,
    where 0 times an infinite ``b`` is NaN and the sum takes the sign of a zero."""
    return np.where(frac < 1e-9, a, a * (1.0 - frac) + b * frac)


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
        self._conveyors: dict[int, _Conveyor] = {}
        self._queues: dict[int, _Waiting] = {}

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
            # a seed that is no finite number counts as 0, as one that differs by run does
            s = 0 if (seed is None or _isarr(seed) or not math.isfinite(seed)) else int(seed)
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
            i, newest = _place(pos, n)
            frac = np.clip(pos - i, 0.0, 1.0)
            lo, hi = i, np.minimum(i + 1, n - 1)
            cols = np.arange(pos.shape[0]) if hist.ndim > 1 else None
            if cols is not None:
                a, b = hist[lo, cols], hist[hi, cols]
            else:
                a, b = hist[lo], hist[hi]
            out = _between(a, b, frac)
            out = np.where(newest, hist[-1] if hist.ndim == 1 else hist[-1, cols], out)
            return np.where(pos < -1e-9, init, out)
        if pos < -1e-9:
            return init
        if pos != pos:  # a delay of NaN
            return np.float64(np.nan)
        if pos + 1e-9 >= len(vals) - 1:  # also infinity, for a delay of minus infinity
            return vals[-1]
        i = int(math.floor(pos + 1e-9))
        frac = pos - i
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
        i, newest = _place(pos, n)
        frac = np.clip(pos - i, 0.0, 1.0)
        a = np.take_along_axis(hist, i[None], axis=0)[0]
        b = np.take_along_axis(hist, np.minimum(i + 1, n - 1)[None], axis=0)[0]
        out = np.where(newest, hist[-1], _between(a, b, frac))
        return np.where(pos < -1e-9, init, out)

    def df_put(self, site: int, value) -> None:
        hist = self._hist.setdefault(site, [])
        value = np.copy(value) if isinstance(value, _ARR) else value
        if len(hist) <= self.step_index:
            hist.append(value)
        elif len(hist) == self.step_index + 1:
            hist[-1] = value  # re-evaluated at the same step (Simulator.set): keep the latest input

    # DELAY CONVEYOR -------------------------------------------------------
    def conveyor_out(self, site: int, transit, init):
        """The outflow of the conveyor at ``site`` at this step (FN-CONVEYOR-1).

        The first call lays the belt: ``transit`` in whole steps and ``init`` on every
        one of them. Raises ``ValueError`` for a belt of more than
        :data:`CONVEYOR_LIMIT` steps, or one without a length, before it exists.
        """
        c = self._conveyors.get(site)
        if c is None:
            steps = np.rint(np.asarray(transit, dtype=float) / self.dt)
            if not np.all(steps <= CONVEYOR_LIMIT):  # NaN is not below the limit either
                from ..i18n import msg

                raise ValueError(msg("conveyor_limit", limit=CONVEYOR_LIMIT))
            steps = np.maximum(steps, 1.0).astype(np.int64)
            c = self._conveyors[site] = _Conveyor(steps, np.copy(_as_float(init)), self.dt)
        out = c.leaving(self.step_index)
        return out

    def conveyor_in(self, site: int, x, capacity, out) -> None:
        """Take what fits of the input ``x`` and of what waits onto the belt at ``site``."""
        c = self._conveyors[site]
        step, dt = self.step_index, self.dt
        belt, waiting = c.belt.at(step), c.waiting.at(step)
        room = MAX((capacity - belt) / dt + out, 0.0)
        taken = MIN(x + waiting / dt, room)
        c.take(step, np.copy(taken))
        c.belt.after = belt + dt * (taken - out)
        # what waits is never below 0: a number of the size of a rounding error is 0
        c.waiting.after = MAX(waiting + dt * (x - taken), 0.0)

    def conveyor_state(self, site: int) -> tuple:
        """What is on the belt at ``site`` and what waits in front of it, at this step."""
        c = self._conveyors[site]
        return c.belt.at(self.step_index), c.waiting.at(self.step_index)

    # QUEUE FIFO -----------------------------------------------------------
    def queue_out(self, site: int, x, rate, init):
        """The outflow of the queue at ``site``: at most ``rate``, and no more than
        waits and arrives in the step (FN-QUEUE-1)."""
        q = self._queues.get(site)
        if q is None:
            q = self._queues[site] = _Waiting(np.copy(_as_float(init)))
        waiting = q.at(self.step_index)
        return MIN(MAX(rate, 0.0), waiting / self.dt + x)

    def queue_in(self, site: int, x, out) -> None:
        """Let ``out`` pass and keep the rest of ``x`` waiting at ``site``."""
        q = self._queues[site]
        q.after = q.at(self.step_index) + self.dt * (x - out)

    def queue_state(self, site: int):
        """What waits in the queue at ``site`` at this step."""
        return self._queues[site].at(self.step_index)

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
