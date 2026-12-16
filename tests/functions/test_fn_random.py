"""Random built-ins: RANDOM_UNIFORM, RANDOM_NORMAL and PINK_NOISE.

Draws are checked against the distribution's mean and variance within five standard
errors. The seed is fixed, so every check gives the same answer on every run.
"""

import math

import numpy as np
import pytest
from fn_helpers import DTS, close, covers, model, run

import moniac as mn

N = 20_000  # replicates


def draws(text, column, *, dt=1.0, stop=2, **kwargs):
    """Values of ``column``: one row per saved time, one column per replicate."""
    ens = model(text, stop=stop, dt=dt).run(replicates=N, seed=11, **kwargs)
    return ens[column].to_numpy()


def within(sample, mean, var, kurtosis=0.0):
    """Sample mean and variance within five standard errors of the expected values."""
    n = sample.size
    assert abs(sample.mean() - mean) <= 5 * math.sqrt(var / n)
    assert abs(sample.var() - var) <= 5 * var * math.sqrt((kurtosis + 2) / n)


@covers("RANDOM_UNIFORM")
@pytest.mark.parametrize("dt", DTS)
def test_uniform_draws(dt):
    x = draws("const lo = 2\nconst hi = 5\naux u = RANDOM_UNIFORM(lo, hi)", "u", dt=dt)
    assert x.shape == (int(2 / dt) + 1, N)
    assert x.min() >= 2 and x.max() < 5
    for row in x:  # every step, the first and the last included
        within(row, 3.5, 9 / 12, kurtosis=-1.2)
    # a new draw every step: consecutive steps are uncorrelated
    assert abs(np.corrcoef(x[0], x[1])[0, 1]) < 5 / math.sqrt(N)


@covers("RANDOM_NORMAL")
@pytest.mark.parametrize("dt", DTS)
def test_normal_draws(dt):
    x = draws("aux n = RANDOM_NORMAL(-100, 100, 3, 2)", "n", dt=dt)
    for row in x:
        within(row, 3.0, 4.0)


@covers("RANDOM_NORMAL")
def test_normal_draws_outside_the_bounds_are_clipped():
    # moniac clips; Vensim truncates (see the conformance report)
    x = draws("aux n = RANDOM_NORMAL(-0.5, 0.5, 0, 1)", "n")[0]
    assert x.min() == -0.5 and x.max() == 0.5
    on_bounds = np.mean((x == -0.5) | (x == 0.5))
    expected = math.erfc(0.5 / math.sqrt(2))  # P(|Z| > 0.5) = 0.617
    assert abs(on_bounds - expected) <= 5 * math.sqrt(expected * (1 - expected) / N)


@covers("RANDOM_UNIFORM", "RANDOM_NORMAL", "PINK_NOISE")
def test_same_seed_same_numbers_other_seed_other_numbers():
    text = (
        "aux u = RANDOM_UNIFORM(0, 1)\naux n = RANDOM_NORMAL(-9, 9, 0, 1)\n"
        "aux p = PINK_NOISE(0, 1, 2)\naux u7 = RANDOM_UNIFORM(0, 1, 7)\naux u8 = RANDOM_UNIFORM(0, 1, 8)"
    )
    m = model(text, stop=20)
    a, b, c = m.run(seed=1), m.run(seed=1), m.run(seed=2)
    assert a.equals(b)
    for column in ("u", "n", "p"):
        assert not np.allclose(a[column], c[column])
    assert not np.allclose(a["u7"], a["u8"])  # the seed argument picks another stream


@covers("RANDOM_UNIFORM")
@pytest.mark.parametrize("method", ["euler", "rk2", "rk4"])
def test_one_draw_per_step(method):
    df = run(
        "aux u = RANDOM_UNIFORM(0, 1)\naux twice = u + u\nstock s = 0\nflow f: -> s = u",
        stop=5,
        dt=0.5,
        method=method,
    )
    close(df["twice"], 2 * df["u"].to_numpy())
    # every stage of rk2 and rk4 sees the same draw, so the stock moves by dt * u
    close(np.diff(df["s"].to_numpy()), 0.5 * df["u"].to_numpy()[:-1])


@covers("RANDOM_UNIFORM", "RANDOM_NORMAL")
def test_array_parameters_give_one_distribution_per_run():
    text = "const lo = 0\nconst mu = 0\naux u = RANDOM_UNIFORM(lo, 11)\naux n = RANDOM_NORMAL(-1e9, 1e9, mu, 1)"
    ens = model(text, stop=4000).run({"lo": [0.0, 10.0], "mu": [5.0, -5.0]})
    u, n = ens["u"].to_numpy(), ens["n"].to_numpy()
    assert u[:, 0].min() >= 0 and u[:, 0].max() < 11 and u[:, 0].max() > 10
    assert u[:, 1].min() >= 10 and u[:, 1].max() < 11
    within(u[:, 1], 10.5, 1 / 12, kurtosis=-1.2)
    within(n[:, 0], 5.0, 1.0)
    within(n[:, 1], -5.0, 1.0)


@covers("PINK_NOISE")
@pytest.mark.parametrize("dt", DTS)
def test_pink_noise_variance_and_correlation(dt):
    tau, sd = 2.0, 3.0
    x = draws(f"aux p = PINK_NOISE(1, {sd}, {tau})", "p", dt=dt, stop=12)
    a = dt / tau
    assert np.all(x[0] == 1)  # the noise starts at its mean
    for n in (1, 2, int(2 / dt), x.shape[0] - 1):
        # Euler: x[n+1] = (1 - a) x[n] + a w[n] with Var(w) = sd^2 (2 - a) / a
        within(x[n], 1.0, sd**2 * (1 - (1 - a) ** (2 * n)))
    last, k = x.shape[0] - 1, int(1 / dt)
    corr = np.corrcoef(x[last - k], x[last])[0, 1]
    assert abs(corr - (1 - a) ** k) < 5 / math.sqrt(N)


@covers("PINK_NOISE")
def test_pink_noise_with_zero_sd_is_its_mean_and_follows_an_array_mean():
    assert run("aux p = PINK_NOISE(4, 0, 2)", stop=5)["p"].eq(4).all()
    ens = model("const m = 0\naux p = PINK_NOISE(m, 1, 1)", stop=3000).run({"m": [-2.0, 7.0]})
    p = ens["p"].to_numpy()
    assert abs(p[:, 0].mean() + 2) < 0.2 and abs(p[:, 1].mean() - 7) < 0.2


@covers("RANDOM_UNIFORM", "RANDOM_NORMAL", "PINK_NOISE")
def test_python_functions_give_the_same_draws():
    m = mn.Model("random", stop=20)
    m.aux("u", mn.random_uniform(2, 5, seed=3))
    m.aux("n", mn.random_normal(0, 1, low=-2, high=2, seed=4))
    m.aux("p", mn.pink_noise(1, 2, 3, seed=5))
    text = "aux u = RANDOM_UNIFORM(2, 5, 3)\naux n = RANDOM_NORMAL(-2, 2, 0, 1, 4)\naux p = PINK_NOISE(1, 2, 3, 5)"
    ours, theirs = m.run(seed=9), run(text, stop=20, seed=9)
    for name in ("u", "n", "p"):
        close(ours[name], theirs[name].to_numpy())
