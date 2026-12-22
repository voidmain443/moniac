"""Random built-ins: RANDOM_UNIFORM, RANDOM_NORMAL and PINK_NOISE.

Draws are checked against the distribution's mean and variance within five standard
errors. The seed is fixed, so every check gives the same answer on every run.
"""

import math
import warnings

import numpy as np
import pytest
from fn_helpers import DTS, close, covers, model, run

import moniac as mn

N = 20_000  # replicates


def draws(text, column, *, dt=1.0, stop=2, **kwargs):
    """Values of ``column``: one row per saved time, one column per replicate."""
    ens = model(text, stop=stop, dt=dt).run(replicates=N, rng=11, **kwargs)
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
    a, b, c = m.run(rng=1), m.run(rng=1), m.run(rng=2)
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
    ours, theirs = m.run(rng=9), run(text, stop=20, rng=9)
    for name in ("u", "n", "p"):
        close(ours[name], theirs[name].to_numpy())


# --------------------------------------------------------------------------
# the distributions with a shift and a stretch (FN-RAND-6)
# --------------------------------------------------------------------------

G = math.gamma
# the call without bounds, its mean, its variance and its excess kurtosis
DISTRIBUTIONS = {
    "RANDOM_EXPONENTIAL": ("RANDOM_EXPONENTIAL(-INF, INF, 1, 2)", 3.0, 4.0, 6.0),
    "RANDOM_POISSON": ("RANDOM_POISSON(-INF, INF, 4, 1, 2)", 9.0, 16.0, 0.25),
    "RANDOM_GAMMA": ("RANDOM_GAMMA(-INF, INF, 3, 1, 2)", 7.0, 12.0, 2.0),
    "RANDOM_BETA": ("RANDOM_BETA(-INF, INF, 2, 3, 1, 2)", 1.8, 0.16, -0.36),
    "RANDOM_BINOMIAL": ("RANDOM_BINOMIAL(-INF, INF, 0.3, 10, 1, 2)", 7.0, 8.4, -0.12),
    "RANDOM_WEIBULL": (
        "RANDOM_WEIBULL(-INF, INF, 2, 1, 2)",
        1 + 2 * G(1.5),
        4 * (G(2.0) - G(1.5) ** 2),
        0.25,
    ),
    "RANDOM_TRIANGULAR": ("RANDOM_TRIANGULAR(-INF, INF, 1, 2, 5)", 8 / 3, 13 / 18, -0.6),
}


@covers(*DISTRIBUTIONS)
@pytest.mark.spec("FN-RAND-6")
@pytest.mark.parametrize("dt", DTS)
@pytest.mark.parametrize("name", list(DISTRIBUTIONS))
def test_distributions_have_their_mean_and_variance(name, dt):
    call, mean, var, kurtosis = DISTRIBUTIONS[name]
    x = draws(f"aux x = {call}", "x", dt=dt)
    assert x.shape == (int(2 / dt) + 1, N)
    for row in x:  # every step, the first and the last included
        within(row, mean, var, kurtosis)
    assert abs(np.corrcoef(x[0], x[1])[0, 1]) < 5 / math.sqrt(N)  # a new draw every step
    if name in ("RANDOM_POISSON", "RANDOM_BINOMIAL"):
        counts = (x - 1) / 2
        assert (counts == np.rint(counts)).all() and counts.min() >= 0


@covers(*DISTRIBUTIONS)
@pytest.mark.spec("FN-RAND-5", "FN-RAND-6")
@pytest.mark.parametrize("name", list(DISTRIBUTIONS))
def test_draws_outside_the_bounds_are_clipped(name):
    call, mean, _, _ = DISTRIBUTIONS[name]
    free = draws(f"aux x = {call}", "x")[0]
    lo, hi = mean - 0.5, mean + 0.5
    held = draws(f"aux x = {call.replace('-INF, INF', f'{lo!r}, {hi!r}')}", "x")[0]
    # the same stream, held inside the bounds: the bounds themselves have a probability
    close(held, np.clip(free, lo, hi))
    assert (held == lo).any() and (held == hi).any()


@covers(*DISTRIBUTIONS)
@pytest.mark.spec("FN-RAND-6", "FN-RAND-4")
def test_distributions_take_parameters_that_differ_by_run():
    text = (
        "const m = 1\naux e = RANDOM_EXPONENTIAL(0, INF, 0, m)\naux p = RANDOM_POISSON(0, INF, m, 0, 1)\n"
        "aux g = RANDOM_GAMMA(0, INF, m, 0, 1)\naux w = RANDOM_WEIBULL(0, INF, 1, 0, m)\n"
        "aux n = RANDOM_BINOMIAL(0, INF, m / 10, 20, 0, 1)\naux b = RANDOM_BETA(0, 1, m, m, 0, 1)\n"
        "aux t = RANDOM_TRIANGULAR(0, INF, 0, m, 2 * m)"
    )
    ens = model(text, stop=4000).run({"m": [1.0, 4.0]})
    for column, means in {
        "e": (1, 4), "p": (1, 4), "g": (1, 4), "w": (1, 4), "n": (2, 8), "b": (0.5, 0.5), "t": (1, 4),
    }.items():  # fmt: skip
        x = ens[column].to_numpy()
        for run_, mean in enumerate(means):
            assert abs(x[:, run_].mean() - mean) < 0.12 * max(mean, 1)


OUTSIDE = [
    "RANDOM_POISSON(-INF, INF, bad, 0, 1)",  # a mean below 0
    "RANDOM_POISSON(-INF, INF, 2e18 - bad, 0, 1)",  # ... or too large for a whole number
    "RANDOM_GAMMA(-INF, INF, bad, 0, 1)",
    "RANDOM_GAMMA(-INF, INF, 1 + bad, 0, 1)",  # an order of 0
    "RANDOM_BETA(-INF, INF, bad, 2, 0, 1)",
    "RANDOM_BETA(-INF, INF, 2, 1 + bad, 0, 1)",
    "RANDOM_BINOMIAL(-INF, INF, bad, 10, 0, 1)",
    "RANDOM_BINOMIAL(-INF, INF, 3 + bad, 10, 0, 1)",
    "RANDOM_BINOMIAL(-INF, INF, 0.5, 5 * bad, 0, 1)",
    "RANDOM_WEIBULL(-INF, INF, bad, 0, 1)",
    "RANDOM_TRIANGULAR(-INF, INF, 0, 3 * bad, 2)",  # the peak before the start
    "RANDOM_TRIANGULAR(-INF, INF, 0, 1, bad)",
    "RANDOM_TRIANGULAR(-INF, INF, 0, 1, INF)",
    "RANDOM_POISSON(-INF, INF, INF * -bad, 0, 1)",
    "RANDOM_GAMMA(-INF, INF, INF * -bad, 0, 1)",
    "RANDOM_GAMMA(-INF, INF, 0 / (1 + bad), 0, 1)",  # NaN
    "RANDOM_WEIBULL(-INF, INF, 0 / (1 + bad), 0, 1)",
    "RANDOM_EXPONENTIAL(-INF, INF, 0 / (1 + bad), 1)",
    "RANDOM_EXPONENTIAL(0 / (1 + bad), INF, 0, 1)",
]


@covers(*DISTRIBUTIONS)
@pytest.mark.spec("FN-RAND-7")
@pytest.mark.parametrize("equation", OUTSIDE)
def test_a_parameter_outside_its_range_gives_nan(equation):
    """NaN in one run, and in an ensemble for the runs with such a parameter alone: the
    other runs draw from their distribution, and NumPy raises nothing."""
    m = model(f"const bad = -1\naux x = {equation}\naux ok = RANDOM_GAMMA(0, INF, 2, 0, 1)", stop=3)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", mn.SimulationWarning)
        warnings.simplefilter("error", RuntimeWarning)
        one = m.run(rng=3)
        assert np.isnan(one["x"]).all() and np.isfinite(one["ok"]).all()
        if "INF, bad," in equation:  # 0.5 is inside the range of each of these parameters
            ens = m.run({"bad": [-1.0, 0.5, -1.0, 0.5]}, rng=3)
            x = ens["x"].to_numpy()
            assert np.isnan(x[:, [0, 2]]).all() and np.isfinite(x[:, [1, 3]]).all()
            assert np.isfinite(ens["ok"].to_numpy()).all()


@covers("RANDOM_TRIANGULAR", "RANDOM_BINOMIAL", "RANDOM_POISSON", "RANDOM_EXPONENTIAL")
@pytest.mark.spec("FN-RAND-6", "FN-RAND-7")
def test_distributions_at_the_edges_of_their_ranges():
    text = (
        "aux flat = RANDOM_TRIANGULAR(-INF, INF, 3, 3, 3)\naux zero = RANDOM_POISSON(-INF, INF, 0, 0, 1)\n"
        "aux none = RANDOM_BINOMIAL(-INF, INF, 0.5, 0, 0, 1)\naux sure = RANDOM_BINOMIAL(-INF, INF, 1, 7.4, 0, 1)\n"
        "aux back = RANDOM_EXPONENTIAL(-INF, INF, 0, -2)\naux still = RANDOM_EXPONENTIAL(-INF, INF, 5, 0)\n"
        "aux crossed = RANDOM_EXPONENTIAL(9, 4, 0, 1)\naux seeded = RANDOM_POISSON(-INF, INF, 3, 0, 1, INF)\n"
        "aux plain = RANDOM_POISSON(-INF, INF, 3, 0, 1, 0)"
    )
    df = run(text, stop=50)
    assert (df["flat"] == 3).all() and (df["zero"] == 0).all() and (df["none"] == 0).all()
    assert (df["sure"] == 7).all()  # the number of trials is rounded to a whole number
    assert (df["back"] <= 0).all() and (df["back"] < 0).any()  # a stretch below 0 mirrors
    assert (df["still"] == 5).all()
    assert (df["crossed"] == 4).all()  # min(max(x, lo), hi): the upper bound wins
    assert (df["seeded"] >= 0).all()  # a seed that is no finite number counts as 0
    assert not df["seeded"].equals(df["plain"])  # ... but it is a call of its own


@covers(*DISTRIBUTIONS)
@pytest.mark.spec("FN-RAND-2", "FN-RAND-3", "FN-DIM-4")
def test_distributions_follow_the_rules_of_every_random_function():
    text = "dim r: a, b, c\n" + "\n".join(
        f"aux v{i}[r] = {call}\naux one{i} = {call}"
        for i, (call, *_) in enumerate(DISTRIBUTIONS.values())
    )
    m = model(text + "\nstock s = 0\nflow f: -> s = one0", stop=6, dt=0.5)
    a, b, c = m.run(rng=5), m.run(rng=5), m.run(rng=6)
    assert a.equals(b) and not a.equals(c)
    for i in range(len(DISTRIBUTIONS)):
        family = a.sd.get(f"v{i}").to_numpy()
        assert family.shape == (13, 3) and len({tuple(col) for col in family.T}) == 3
    rk = m.run(rng=5, method="rk4")  # every stage sees the draw of its step
    close(np.diff(rk["s"].to_numpy()), 0.5 * rk["one0"].to_numpy()[:-1])
    ens = m.run(replicates=4, rng=5)
    assert ens["v1[a]"].to_numpy().shape == (13, 4)
    with pytest.raises(mn.SimulationError, match="random functions"):
        m.run(method="rk45")


@covers(*DISTRIBUTIONS)
def test_python_functions_of_the_distributions_give_the_same_draws():
    m = mn.Model("random", stop=20)
    m.aux("e", mn.random_exponential(2, high=5, seed=3))
    m.aux("p", mn.random_poisson(4, seed=4))
    m.aux("g", mn.random_gamma(3, 2, low=1))
    m.aux("b", mn.random_beta(2, 3))
    m.aux("t", mn.random_triangular(1, 2, 5, seed=5))
    m.aux("n", mn.random_binomial(10, 0.3))
    m.aux("w", mn.random_weibull(2, 3))
    text = (
        "aux e = RANDOM EXPONENTIAL(-INF, 5, 0, 2, 3)\naux p = RANDOM POISSON(-INF, INF, 4, 0, 1, 4)\n"
        "aux g = RANDOM GAMMA(1, INF, 3, 0, 2)\naux b = RANDOM BETA(-INF, INF, 2, 3, 0, 1)\n"
        "aux t = RANDOM TRIANGULAR(-INF, INF, 1, 2, 5, 5)\n"
        "aux n = RANDOM BINOMIAL(-INF, INF, 0.3, 10, 0, 1)\naux w = RANDOM WEIBULL(-INF, INF, 2, 0, 3)"
    )
    ours, theirs = m.run(rng=9), run(text, stop=20, rng=9)
    for name in "epgbtnw":
        close(ours[name], theirs[name].to_numpy())
