# T24 · More data sources and a local cache

Phase 3 · depends on: none · blocks: T23 · size: M

## Goal

Make `mn.data` the easiest way for an economist to get series into a model: more sources,
a cache, and snapshots that keep notebooks reproducible offline.

## What exists

`src/moniac/data/sources.py`: `fred` (key in `FRED_API_KEY`), `worldbank`, `ecos` (key in
`ECOS_API_KEY`; the public `sample` key returns at most 10 rows), `kosis` (key in
`KOSIS_API_KEY`), with retries and `DataSourceError`, which has the HTTP status in
`status`. Standard library only (urllib, json). A key belongs to the person who uses
moniac; the package ships none (decision 23). A missing key raises the message
`data_key_missing` of `i18n.py` in English or Korean. `tests/test_data_sources.py` has
offline tests with recorded answers and one live test per service.

## Scope

1. SDMX REST (one generic client, then thin wrappers): OECD, IMF, BIS. Parse SDMX-JSON
   with the standard library.
2. Eurostat (JSON-stat), OpenDART financial statements (key `DART_API_KEY`), Korea Real
   Estate Board R-ONE (key `REB_API_KEY`).
3. Cache: responses stored under `MONIAC_CACHE_DIR` (default: the OS cache directory,
   found without new dependencies), keyed by URL without the API key, with
   `refresh=True` and `mn.data.clear_cache()`. Read the terms of each service first: the
   terms of FRED's API rule out caching and archiving what the API returns, so answers of
   FRED stay out of the cache, and `snapshot` refuses a FRED series or says why not.
4. `mn.data.snapshot(series, path, source=..., licence=...)` writes a CSV plus an entry in
   a sidecar `README.md` like `examples/data/README.md`.
5. Messages in both languages for failed requests (those for missing keys exist).

## Acceptance criteria

- Offline unit tests with small hand-written response fixtures for every parser.
- One `network`-marked test per source (they run weekly in CI).
- API keys never appear in cache file names, logs or error messages (test this).
