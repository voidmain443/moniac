# Results

A single run is a DataFrame with the `df.sd` helpers; many runs are an `Ensemble`. Tables are pandas unless `mn.options.dataframe` says `"polars"`; polars tables have the same `df.sd` helpers. An argument of the type `TableLike` (`moniac.core.frames.TableLike`) takes a pandas DataFrame or Series, a polars DataFrame, LazyFrame or Series, a pyarrow Table, or any object with a `to_pandas()` method; a table without an index takes its `time` column, or else its first column, as the times.

::: moniac.core.options.Options
    options:
      heading: "mn.options"
      toc_label: "mn.options"
      heading_level: 2

::: moniac.core.options.Options.dataframe
    options:
      heading: "options.dataframe"
      toc_label: "options.dataframe"
      heading_level: 2

::: moniac.core.results.SDAccessor.plot
    options:
      heading: "df.sd.plot"
      toc_label: "df.sd.plot"
      heading_level: 2

::: moniac.core.results.SDAccessor.get
    options:
      heading: "df.sd.get"
      toc_label: "df.sd.get"
      heading_level: 2

::: moniac.core.results.SDAccessor.phase
    options:
      heading: "df.sd.phase"
      toc_label: "df.sd.phase"
      heading_level: 2

::: moniac.core.results.SDAccessor.at
    options:
      heading: "df.sd.at"
      toc_label: "df.sd.at"
      heading_level: 2

::: moniac.core.results.SDAccessor.units
    options:
      heading: "df.sd.units"
      toc_label: "df.sd.units"
      heading_level: 2

::: moniac.core.results.SDAccessor.fit
    options:
      heading: "df.sd.fit"
      toc_label: "df.sd.fit"
      heading_level: 2

::: moniac.core.results.SDAccessor.time_label
    options:
      heading: "df.sd.time_label"
      toc_label: "df.sd.time_label"
      heading_level: 2

::: moniac.core.results.SDAccessor.to_long
    options:
      heading: "df.sd.to_long"
      toc_label: "df.sd.to_long"
      heading_level: 2

::: moniac.core.results.SDAccessor.to_polars
    options:
      heading: "df.sd.to_polars"
      toc_label: "df.sd.to_polars"
      heading_level: 2

::: moniac.core.results.SDAccessor.to_xarray
    options:
      heading: "df.sd.to_xarray"
      toc_label: "df.sd.to_xarray"
      heading_level: 2

::: moniac.core.results.SDNamespace
    options:
      heading: "pl.DataFrame.sd"
      toc_label: "pl.DataFrame.sd"
      heading_level: 2

::: moniac.Ensemble
    options:
      heading: "mn.Ensemble"
      toc_label: "mn.Ensemble"
      heading_level: 2

::: moniac.Ensemble.n_runs
    options:
      heading: "Ensemble.n_runs"
      toc_label: "Ensemble.n_runs"
      heading_level: 2

::: moniac.Ensemble.shape
    options:
      heading: "Ensemble.shape"
      toc_label: "Ensemble.shape"
      heading_level: 2

::: moniac.Ensemble.runs
    options:
      heading: "Ensemble.runs"
      toc_label: "Ensemble.runs"
      heading_level: 2

::: moniac.Ensemble.run
    options:
      heading: "Ensemble.run"
      toc_label: "Ensemble.run"
      heading_level: 2

::: moniac.Ensemble.mean
    options:
      heading: "Ensemble.mean"
      toc_label: "Ensemble.mean"
      heading_level: 2

::: moniac.Ensemble.quantiles
    options:
      heading: "Ensemble.quantiles"
      toc_label: "Ensemble.quantiles"
      heading_level: 2

::: moniac.Ensemble.at
    options:
      heading: "Ensemble.at"
      toc_label: "Ensemble.at"
      heading_level: 2

::: moniac.Ensemble.final
    options:
      heading: "Ensemble.final"
      toc_label: "Ensemble.final"
      heading_level: 2

::: moniac.Ensemble.probability
    options:
      heading: "Ensemble.probability"
      toc_label: "Ensemble.probability"
      heading_level: 2

::: moniac.Ensemble.sensitivity
    options:
      heading: "Ensemble.sensitivity"
      toc_label: "Ensemble.sensitivity"
      heading_level: 2

::: moniac.Ensemble.varying
    options:
      heading: "Ensemble.varying"
      toc_label: "Ensemble.varying"
      heading_level: 2

::: moniac.Ensemble.run_labels
    options:
      heading: "Ensemble.run_labels"
      toc_label: "Ensemble.run_labels"
      heading_level: 2

::: moniac.Ensemble.sel
    options:
      heading: "Ensemble.sel"
      toc_label: "Ensemble.sel"
      heading_level: 2

::: moniac.Ensemble.to_long
    options:
      heading: "Ensemble.to_long"
      toc_label: "Ensemble.to_long"
      heading_level: 2

::: moniac.Ensemble.to_polars
    options:
      heading: "Ensemble.to_polars"
      toc_label: "Ensemble.to_polars"
      heading_level: 2

::: moniac.Ensemble.to_xarray
    options:
      heading: "Ensemble.to_xarray"
      toc_label: "Ensemble.to_xarray"
      heading_level: 2

::: moniac.Ensemble.plot
    options:
      heading: "Ensemble.plot"
      toc_label: "Ensemble.plot"
      heading_level: 2
