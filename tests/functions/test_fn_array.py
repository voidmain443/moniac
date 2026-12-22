"""Functions over dimensions: each against NumPy on the same array, at two time steps and
in an ensemble."""

import numpy as np
import pytest
from fn_helpers import DTS, close, covers, grid, model

ARRAY = """
dim r: a, b
dim k: x, y, z
const scale = 1
const base[r, k] = 1, 2, 3; -4, 5, 0.5
aux v[r, k] = base * scale + time
aux y_sum = SUM(v[r!, k!])
aux y_sum_r[k] = SUM(v[r!])
aux y_prod_k[r] = PROD(v[k!])
aux y_min = VMIN(v[r!, k!])
aux y_min_k[r] = VMIN(v[k!])
aux y_max_r[k] = VMAX(v[r!, k])
aux y_count = ELMCOUNT(r) * 10 + elmcount(k)
aux y_mean[r] = sum(v[k!]) / ELMCOUNT(k)
"""
BASE = np.array([[1.0, 2, 3], [-4, 5, 0.5]])


def _v(t, scale=1.0):
    return BASE[None] * scale + t[:, None, None]


def _family(df, name, shape):
    return df.sd.get(name).to_numpy().reshape(len(df), *shape)


@covers("SUM", "PROD", "VMIN", "VMAX", "ELMCOUNT")
@pytest.mark.spec("FN-DIM-1", "FN-DIM-2")
@pytest.mark.parametrize("dt", DTS)
def test_functions_over_dimensions_against_numpy(dt):
    df = model(ARRAY, stop=4, dt=dt).run()
    v = _v(grid(0, 4, dt))
    close(_family(df, "v", (2, 3)), v)
    close(df["y_sum"], v.sum(axis=(1, 2)))
    close(_family(df, "y_sum_r", (3,)), v.sum(axis=1))
    close(_family(df, "y_prod_k", (2,)), v.prod(axis=2))
    close(df["y_min"], v.min(axis=(1, 2)))
    close(_family(df, "y_min_k", (2,)), v.min(axis=2))
    close(_family(df, "y_max_r", (3,)), v.max(axis=1))
    close(df["y_count"], np.full(len(df), 23.0))
    close(_family(df, "y_mean", (2,)), v.mean(axis=2))


@covers("SUM", "PROD", "VMIN", "VMAX")
@pytest.mark.spec("FN-DIM-1", "SEM-DIM-6")
def test_functions_over_dimensions_in_an_ensemble():
    m = model(ARRAY, stop=4, dt=0.5)
    scales = [0.5, 1.0, 3.0]
    ens = m.run({"scale": scales})
    t = grid(0, 4, 0.5)
    for i, scale in enumerate(scales):
        v = _v(t, scale)
        close(ens["y_sum"][i], v.sum(axis=(1, 2)))
        close(ens["y_prod_k[b]"][i], v.prod(axis=2)[:, 1])
        close(ens["y_min"][i], v.min(axis=(1, 2)))
        close(ens["y_max_r[z]"][i], v.max(axis=1)[:, 2])
        alone = m.run({"scale": scale})
        assert np.array_equal(ens.run(i).to_numpy(), alone.to_numpy())
