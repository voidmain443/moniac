"""Download economic time series.

Functions return a :class:`pandas.Series` indexed by date (or year) that can
be passed straight to ``model.run(data=...)`` or :func:`moniac.calibrate`.

========================  ========================================  ==================
function                  source                                    API key
========================  ========================================  ==================
:func:`fred`              FRED, Federal Reserve Bank of St. Louis   ``FRED_API_KEY``
:func:`worldbank`         World Bank Open Data                      no
:func:`ecos`              Bank of Korea ECOS (한국은행)               ``ECOS_API_KEY``
:func:`kosis`             KOSIS (통계청 국가통계포털)                  ``KOSIS_API_KEY``
========================  ========================================  ==================

A key belongs to one person: each service gives it free of charge to whoever registers,
and moniac ships none. Pass yours as ``api_key=`` or set the environment variable.
Network access happens only when you call these functions.
"""

from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request

import pandas as pd

from .._runtime import in_browser
from .._version import __version__
from ..errors import MoniacError
from ..i18n import msg

_UA = {"User-Agent": f"moniac/{__version__} (+https://pypi.org/project/moniac/)"}


class DataSourceError(MoniacError, ConnectionError):
    """A data service could not be reached or returned an error.

    ``status`` is the HTTP status of the service's answer, and None when it did not answer.
    """

    def __init__(self, message: str, status: int | None = None):
        super().__init__(message)
        self.status = status


def _needs_network(service: str) -> None:
    """A browser kernel has no sockets: say so, and name the snapshots, before anything else."""
    if in_browser():
        raise DataSourceError(msg("browser_data", service=service))


def _masked(text: str, secret: str | None) -> str:
    """``text`` with the API key replaced by ``***``, in each form a URL can carry it."""
    if secret:
        for form in {secret, urllib.parse.quote(secret), urllib.parse.quote_plus(secret)}:
            text = text.replace(form, "***")
    return text


def _shown(url: str, secret: str | None) -> str:
    """The URL for an error message: no query string, and the API key masked."""
    return _masked(url.split("?")[0], secret)


def _said(exc: urllib.error.HTTPError, secret: str | None) -> str:
    """What the service says about an error, for the message; FRED explains it in JSON."""
    try:
        text = json.loads(exc.read(4096))["error_message"]
    except (AttributeError, KeyError, OSError, TypeError, ValueError):
        return ""  # no body, or not in this form: the status line has to do
    return f" ({_masked(' '.join(str(text).split()), secret)})"


def _key(service: str, variable: str, given: str | None, where: str) -> str:
    """The caller's own API key: the argument, or else the environment variable."""
    key = given or os.environ.get(variable)
    if not key:
        raise ValueError(msg("data_key_missing", service=service, variable=variable, where=where))
    return key


def _get(url: str, timeout: float = 30.0, attempts: int = 3, secret: str | None = None) -> bytes:
    """GET with a few retries: public statistics APIs time out now and then.

    ``secret`` is an API key that the URL carries; error messages show ``***`` instead.
    """
    req = urllib.request.Request(url, headers=_UA)
    last: Exception | None = None
    for attempt in range(attempts):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310 - fixed https endpoints
                return resp.read()
        except urllib.error.HTTPError as exc:
            if exc.code < 500:
                shown = f"{exc.code} {exc.reason}: {_shown(url, secret)}{_said(exc, secret)}"
                raise DataSourceError(shown, status=exc.code) from exc
            last = exc
        except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
            last = exc
        time.sleep(1.5 * (attempt + 1))
    host = urllib.parse.urlsplit(url).netloc
    status = last.code if isinstance(last, urllib.error.HTTPError) else None
    raise DataSourceError(
        f"{host} did not respond after {attempts} attempts ({last})", status=status
    ) from last


_FRED_OBSERVATIONS = "https://api.stlouisfed.org/fred/series/observations"
_YEAR_MONTH_OR_DAY = re.compile(r"\d{4}(-\d{2}(-\d{2})?)?")


def _day(value, *, last: bool) -> str | None:
    """The first or the last day that ``value`` names, written as FRED writes dates.

    ``"2019"`` and ``"2019-06"`` name a whole year and a whole month, as they do when
    pandas selects rows by them. Any other form gives None: the request then asks for
    the whole series, and pandas selects the rows.
    """
    if value is None:
        return None
    try:
        if not isinstance(value, str):
            return pd.Timestamp(value).strftime("%Y-%m-%d")
        if not _YEAR_MONTH_OR_DAY.fullmatch(value.strip()):
            return None
        period = pd.Period(value.strip())
        return (period.end_time if last else period.start_time).strftime("%Y-%m-%d")
    except (TypeError, ValueError):
        return None


def fred(
    series_id: str,
    start: str | None = None,
    end: str | None = None,
    *,
    api_key: str | None = None,
) -> pd.Series:
    """A FRED series, e.g. ``fred("GDPC1")`` (US real GDP) or ``fred("UNRATE")``.

    FRED identifies every request by an API key, and each person uses their own: it is
    free at fredaccount.stlouisfed.org/apikeys. Pass it as ``api_key`` or set
    ``FRED_API_KEY``. ``start`` and ``end`` are dates such as ``"1990-01-01"``; a year or
    a month, ``"1990"`` or ``"1990-06"``, stands for the whole period.

    This product uses the FRED® API but is not endorsed or certified by the Federal
    Reserve Bank of St. Louis. Whoever calls this function uses that API and is bound by
    its terms of use: https://fred.stlouisfed.org/docs/api/terms_of_use.html
    """
    _needs_network("FRED")
    key = _key("FRED", "FRED_API_KEY", api_key, "fredaccount.stlouisfed.org/apikeys")
    query = {"series_id": series_id, "api_key": key, "file_type": "json"}
    first_day, last_day = _day(start, last=False), _day(end, last=True)
    if first_day and first_day > "1776-07-04":  # the earliest day FRED accepts
        query["observation_start"] = first_day
    if last_day:
        query["observation_end"] = last_day
    rows: list[dict] = []
    while True:  # FRED returns at most 100,000 observations per request
        page = dict(query, offset=str(len(rows))) if rows else query
        url = f"{_FRED_OBSERVATIONS}?{urllib.parse.urlencode(page)}"
        payload = json.loads(_get(url, secret=key))
        if not isinstance(payload, dict) or "observations" not in payload:
            raise ValueError(f"FRED error: {_masked(repr(payload), key):.200}")
        rows += payload["observations"]
        if not payload["observations"] or len(rows) >= int(payload.get("count", 0)):
            break
    values = pd.to_numeric(pd.Series([r.get("value") for r in rows], dtype=object), errors="coerce")
    s = pd.Series(
        values.to_numpy(dtype=float),
        index=pd.DatetimeIndex(pd.to_datetime([r["date"] for r in rows])),
        name=series_id,
    )
    s.index.name = "date"
    return s.sort_index().loc[start:end].dropna()  # FRED writes "." for a missing value


def worldbank(
    indicator: str, country: str = "KOR", start: int | None = None, end: int | None = None
) -> pd.Series:
    """A World Bank indicator by year, e.g. ``worldbank("NY.GDP.MKTP.KD", "KOR")``."""
    _needs_network("World Bank")
    query = {"format": "json", "per_page": "20000"}
    if start or end:
        query["date"] = f"{start or 1960}:{end or 2100}"
    url = (
        f"https://api.worldbank.org/v2/country/{urllib.parse.quote(country)}/indicator/"
        f"{urllib.parse.quote(indicator)}?{urllib.parse.urlencode(query)}"
    )
    payload = json.loads(_get(url))
    if not isinstance(payload, list) or len(payload) < 2 or payload[1] is None:
        raise ValueError(
            f"World Bank returned no data for {indicator} / {country}: {payload!r:.200}"
        )
    rows = {int(r["date"]): r["value"] for r in payload[1] if r.get("value") is not None}
    s = pd.Series(rows, name=indicator, dtype=float).sort_index()
    s.index.name = "year"
    return s


def _period_index(times, cycle: str) -> pd.Index:
    cycle = cycle.upper()
    t = pd.Series(times, dtype=str)
    if cycle == "A":
        return pd.Index(t.astype(int), name="year")
    if cycle == "Q":
        return pd.PeriodIndex(t.str.replace("Q", "-Q", regex=False), freq="Q").to_timestamp()
    if cycle == "M":
        return pd.PeriodIndex(t.str[:4] + "-" + t.str[4:6], freq="M").to_timestamp()
    if cycle == "D":
        return pd.DatetimeIndex(pd.to_datetime(t, format="%Y%m%d"))
    return pd.Index(t)


def ecos(
    stat_code: str,
    cycle: str,
    start: str,
    end: str,
    *items: str,
    api_key: str | None = None,
    lang: str = "kr",
    max_rows: int | None = None,
) -> pd.Series:
    """A Bank of Korea ECOS series (한국은행 경제통계시스템).

    Example — the BOK base rate, monthly::

        ecos("722Y001", "M", "202001", "202412", "0101000")

    ``cycle`` is ``"A"`` (annual), ``"Q"``, ``"M"`` or ``"D"``; ``start``/``end``
    use the matching format (``"2020"``, ``"2020Q1"``, ``"202001"``,
    ``"20200101"``). The key comes from ``api_key`` or ``ECOS_API_KEY``;
    ``api_key="sample"`` (ECOS's public test key) returns at most 10 rows.
    """
    _needs_network("ECOS")
    key = _key("ECOS", "ECOS_API_KEY", api_key, "ecos.bok.or.kr")
    rows = max_rows or (10 if key == "sample" else 100000)  # the public "sample" key allows 10 rows
    path = "/".join(
        urllib.parse.quote(str(p))
        for p in (key, "json", lang, 1, rows, stat_code, cycle, start, end, *items)
    )
    payload = json.loads(_get("https://ecos.bok.or.kr/api/StatisticSearch/" + path, secret=key))
    if "StatisticSearch" not in payload:
        raise ValueError(f"ECOS error: {payload.get('RESULT', payload)}")
    rows = payload["StatisticSearch"]["row"]
    values = pd.to_numeric(
        pd.Series([r.get("DATA_VALUE") for r in rows]), errors="coerce"
    ).to_numpy()
    s = pd.Series(
        values,
        index=_period_index([r["TIME"] for r in rows], cycle),
        name=rows[0].get("ITEM_NAME1") or stat_code,
    )
    return s.dropna()


def kosis(
    org_id: str,
    tbl_id: str,
    *,
    itm_id: str = "ALL",
    obj_l1: str = "ALL",
    prd_se: str = "Y",
    start: str | None = None,
    end: str | None = None,
    api_key: str | None = None,
    **extra,
) -> pd.DataFrame:
    """Rows of a KOSIS statistics table (통계청 KOSIS 통계자료 API), as a DataFrame.

    Experimental: KOSIS tables differ a lot, so this returns the raw rows with
    ``PRD_DE`` (period) and ``DT`` (value, numeric) columns; select the series
    you need and index it by period. The key comes from ``api_key`` or
    ``KOSIS_API_KEY``.
    """
    _needs_network("KOSIS")
    key = _key("KOSIS", "KOSIS_API_KEY", api_key, "kosis.kr/openapi")
    query = {
        "method": "getList",
        "apiKey": key,
        "format": "json",
        "jsonVD": "Y",
        "orgId": org_id,
        "tblId": tbl_id,
        "itmId": itm_id,
        "objL1": obj_l1,
        "prdSe": prd_se,
    }
    if start:
        query["startPrdDe"] = start
    if end:
        query["endPrdDe"] = end
    query.update({k: str(v) for k, v in extra.items()})
    payload = json.loads(
        _get(
            "https://kosis.kr/openapi/Param/statisticsParameterData.do?"
            + urllib.parse.urlencode(query),
            secret=key,
        )
    )
    if isinstance(payload, dict):
        raise ValueError(f"KOSIS error: {payload}")
    frame = pd.DataFrame(payload)
    if "DT" in frame.columns:
        frame["DT"] = pd.to_numeric(frame["DT"], errors="coerce")
    return frame
