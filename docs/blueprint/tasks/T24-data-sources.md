# T24 · More data sources and a local cache

Phase 3 · depends on: none · blocks: T23 · size: M

## Goal

Make `mn.data` the easiest way for an economist to get series into a model: more sources,
a cache, and snapshots that keep notebooks reproducible offline.

## What exists

`src/moniac/data/sources.py`: `fred`, `worldbank`, `ecos` (key in `ECOS_API_KEY`; the
public `sample` key returns at most 10 rows), `kosis` (key in `KOSIS_API_KEY`), with retries
and `DataSourceError`. Standard library only (urllib, json). `fred` reads the download
address `fredgraph.csv`, which refused some requests on 19 December 2026; "Small
follow-ups" in [README.md](README.md) says what to do about it.

## Scope

1. SDMX REST (one generic client, then thin wrappers): OECD, IMF, BIS. Parse SDMX-JSON
   with the standard library.
2. Eurostat (JSON-stat), OpenDART financial statements (key `DART_API_KEY`), Korea Real
   Estate Board R-ONE (key `REB_API_KEY`).
3. Cache: responses stored under `MONIAC_CACHE_DIR` (default: the OS cache directory,
   found without new dependencies), keyed by URL without the API key, with
   `refresh=True` and `mn.data.clear_cache()`.
4. `mn.data.snapshot(series, path, source=..., licence=...)` writes a CSV plus an entry in
   a sidecar `README.md` like `examples/data/README.md`.
5. Messages in both languages for missing keys and failed requests.

## Acceptance criteria

- Offline unit tests with small hand-written response fixtures for every parser.
- One `network`-marked test per source (they run weekly in CI).
- API keys never appear in cache file names, logs or error messages (test this).
