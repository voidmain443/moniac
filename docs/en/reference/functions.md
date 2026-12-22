# Functions for equations

Called with variables, these functions build an equation; the math functions called with numbers or arrays compute at once, as NumPy does. NumPy's own functions (`np.exp`, `np.maximum`, `np.where` ...) accept variables too. The [Python guide](../python.md) maps every Vensim function to its name here.

::: moniac.where
    options:
      heading: "mn.where"
      toc_label: "mn.where"
      heading_level: 2

::: moniac.minimum
    options:
      heading: "mn.minimum"
      toc_label: "mn.minimum"
      heading_level: 2

::: moniac.maximum
    options:
      heading: "mn.maximum"
      toc_label: "mn.maximum"
      heading_level: 2

::: moniac.clip
    options:
      heading: "mn.clip"
      toc_label: "mn.clip"
      heading_level: 2

::: moniac.exp
    options:
      heading: "mn.exp"
      toc_label: "mn.exp"
      heading_level: 2

::: moniac.log
    options:
      heading: "mn.log"
      toc_label: "mn.log"
      heading_level: 2

::: moniac.log10
    options:
      heading: "mn.log10"
      toc_label: "mn.log10"
      heading_level: 2

::: moniac.sqrt
    options:
      heading: "mn.sqrt"
      toc_label: "mn.sqrt"
      heading_level: 2

::: moniac.sin
    options:
      heading: "mn.sin"
      toc_label: "mn.sin"
      heading_level: 2

::: moniac.cos
    options:
      heading: "mn.cos"
      toc_label: "mn.cos"
      heading_level: 2

::: moniac.tan
    options:
      heading: "mn.tan"
      toc_label: "mn.tan"
      heading_level: 2

::: moniac.arcsin
    options:
      heading: "mn.arcsin"
      toc_label: "mn.arcsin"
      heading_level: 2

::: moniac.arccos
    options:
      heading: "mn.arccos"
      toc_label: "mn.arccos"
      heading_level: 2

::: moniac.arctan
    options:
      heading: "mn.arctan"
      toc_label: "mn.arctan"
      heading_level: 2

::: moniac.tanh
    options:
      heading: "mn.tanh"
      toc_label: "mn.tanh"
      heading_level: 2

::: moniac.sign
    options:
      heading: "mn.sign"
      toc_label: "mn.sign"
      heading_level: 2

::: moniac.trunc
    options:
      heading: "mn.trunc"
      toc_label: "mn.trunc"
      heading_level: 2

::: moniac.round
    options:
      heading: "mn.round"
      toc_label: "mn.round"
      heading_level: 2

::: moniac.abs
    options:
      heading: "mn.abs"
      toc_label: "mn.abs"
      heading_level: 2

::: moniac.quantum
    options:
      heading: "mn.quantum"
      toc_label: "mn.quantum"
      heading_level: 2

::: moniac.xidz
    options:
      heading: "mn.xidz"
      toc_label: "mn.xidz"
      heading_level: 2

::: moniac.zidz
    options:
      heading: "mn.zidz"
      toc_label: "mn.zidz"
      heading_level: 2

::: moniac.interp
    options:
      heading: "mn.interp"
      toc_label: "mn.interp"
      heading_level: 2

## `mn.time` { #moniac.time }

```python
mn.time  # Expr
```

The simulation time (Vensim `Time`), for use in equations: `mn.where(mn.time > 10, a, b)`.

## `mn.time_step` { #moniac.time_step }

```python
mn.time_step  # Expr
```

The time step of the run (Vensim `TIME STEP`), for use in equations.

::: moniac.step
    options:
      heading: "mn.step"
      toc_label: "mn.step"
      heading_level: 2

::: moniac.pulse
    options:
      heading: "mn.pulse"
      toc_label: "mn.pulse"
      heading_level: 2

::: moniac.ramp
    options:
      heading: "mn.ramp"
      toc_label: "mn.ramp"
      heading_level: 2

::: moniac.pulse_train
    options:
      heading: "mn.pulse_train"
      toc_label: "mn.pulse_train"
      heading_level: 2

::: moniac.random_uniform
    options:
      heading: "mn.random_uniform"
      toc_label: "mn.random_uniform"
      heading_level: 2

::: moniac.random_normal
    options:
      heading: "mn.random_normal"
      toc_label: "mn.random_normal"
      heading_level: 2

::: moniac.random_exponential
    options:
      heading: "mn.random_exponential"
      toc_label: "mn.random_exponential"
      heading_level: 2

::: moniac.random_poisson
    options:
      heading: "mn.random_poisson"
      toc_label: "mn.random_poisson"
      heading_level: 2

::: moniac.random_gamma
    options:
      heading: "mn.random_gamma"
      toc_label: "mn.random_gamma"
      heading_level: 2

::: moniac.random_beta
    options:
      heading: "mn.random_beta"
      toc_label: "mn.random_beta"
      heading_level: 2

::: moniac.random_binomial
    options:
      heading: "mn.random_binomial"
      toc_label: "mn.random_binomial"
      heading_level: 2

::: moniac.random_weibull
    options:
      heading: "mn.random_weibull"
      toc_label: "mn.random_weibull"
      heading_level: 2

::: moniac.random_triangular
    options:
      heading: "mn.random_triangular"
      toc_label: "mn.random_triangular"
      heading_level: 2

::: moniac.pink_noise
    options:
      heading: "mn.pink_noise"
      toc_label: "mn.pink_noise"
      heading_level: 2

::: moniac.smooth
    options:
      heading: "mn.smooth"
      toc_label: "mn.smooth"
      heading_level: 2

::: moniac.delay
    options:
      heading: "mn.delay"
      toc_label: "mn.delay"
      heading_level: 2

::: moniac.delay_fixed
    options:
      heading: "mn.delay_fixed"
      toc_label: "mn.delay_fixed"
      heading_level: 2

::: moniac.delay_conveyor
    options:
      heading: "mn.delay_conveyor"
      toc_label: "mn.delay_conveyor"
      heading_level: 2

::: moniac.queue_fifo
    options:
      heading: "mn.queue_fifo"
      toc_label: "mn.queue_fifo"
      heading_level: 2

::: moniac.trend
    options:
      heading: "mn.trend"
      toc_label: "mn.trend"
      heading_level: 2

::: moniac.forecast
    options:
      heading: "mn.forecast"
      toc_label: "mn.forecast"
      heading_level: 2

::: moniac.initial
    options:
      heading: "mn.initial"
      toc_label: "mn.initial"
      heading_level: 2

::: moniac.npv
    options:
      heading: "mn.npv"
      toc_label: "mn.npv"
      heading_level: 2

::: moniac.sample_if_true
    options:
      heading: "mn.sample_if_true"
      toc_label: "mn.sample_if_true"
      heading_level: 2

::: moniac.active_initial
    options:
      heading: "mn.active_initial"
      toc_label: "mn.active_initial"
      heading_level: 2

::: moniac.lookup_forward
    options:
      heading: "mn.lookup_forward"
      toc_label: "mn.lookup_forward"
      heading_level: 2

::: moniac.lookup_backward
    options:
      heading: "mn.lookup_backward"
      toc_label: "mn.lookup_backward"
      heading_level: 2

::: moniac.lookup_invert
    options:
      heading: "mn.lookup_invert"
      toc_label: "mn.lookup_invert"
      heading_level: 2

::: moniac.lookup_area
    options:
      heading: "mn.lookup_area"
      toc_label: "mn.lookup_area"
      heading_level: 2

::: moniac.get_data_at_time
    options:
      heading: "mn.get_data_at_time"
      toc_label: "mn.get_data_at_time"
      heading_level: 2

::: moniac.vector_select
    options:
      heading: "mn.vector_select"
      toc_label: "mn.vector_select"
      heading_level: 2

::: moniac.vector_sort_order
    options:
      heading: "mn.vector_sort_order"
      toc_label: "mn.vector_sort_order"
      heading_level: 2

::: moniac.vector_rank
    options:
      heading: "mn.vector_rank"
      toc_label: "mn.vector_rank"
      heading_level: 2

::: moniac.allocate_by_priority
    options:
      heading: "mn.allocate_by_priority"
      toc_label: "mn.allocate_by_priority"
      heading_level: 2
