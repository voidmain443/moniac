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
moniac sends a key to the service it belongs to and nowhere else, over HTTPS, stores it
nowhere, and keeps it out of error messages and tracebacks. Network access happens only
when you call these functions.
"""

from __future__ import annotations

import functools
import http.client
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import NamedTuple

import pandas as pd

from .._runtime import in_browser
from .._version import __version__
from ..errors import MoniacError
from ..i18n import msg

_UA = {"User-Agent": f"moniac/{__version__} (+https://pypi.org/project/moniac/)"}
_LIMIT_MB = 256  # one answer; the largest real ones are a few dozen megabytes
_DEFAULT_PORTS = {"https": 443, "http": 80}


class DataSourceError(MoniacError, ConnectionError):
    """A data service did not answer, turned the request down or did not accept the key.

    ``status`` is the HTTP status of the service's answer, and None when it did not answer.
    The message never holds an API key.
    """

    def __init__(self, message: str, status: int | None = None):
        super().__init__(message)
        self.status = status


class _Service(NamedTuple):
    """A data service as messages name it, and where a person gets its key."""

    name: str
    variable: str = ""  # the environment variable of the key
    where: str = ""  # the page that gives a key
    translated: bool = False  # ``name`` is a key of the message table

    def shown(self) -> str:
        return msg(self.name) if self.translated else self.name


_FRED = _Service("FRED", "FRED_API_KEY", "fredaccount.stlouisfed.org/apikeys")
_WORLD_BANK = _Service("data_world_bank", translated=True)
_ECOS = _Service("ECOS", "ECOS_API_KEY", "ecos.bok.or.kr/api")
_KOSIS = _Service("KOSIS", "KOSIS_API_KEY", "kosis.kr/openapi")


def _needs_network(service: _Service) -> None:
    """A browser kernel has no sockets: say so, and name the snapshots, before anything else."""
    if in_browser():
        raise DataSourceError(msg("browser_data", service=service.shown()))


_FRED_OBSERVATIONS = "https://api.stlouisfed.org/fred/series/observations"
_FRED_PAGES = 100  # of 100,000 observations each: far more than any series has
_WORLD_BANK_API = "https://api.worldbank.org/v2"
_ECOS_SEARCH = "https://ecos.bok.or.kr/api/StatisticSearch"
_KOSIS_DATA = "https://kosis.kr/openapi/Param/statisticsParameterData.do"


# API keys


class _Key:
    """An API key that does not show itself.

    ``repr`` and ``str`` give ``***``, and the value sits in no attribute, so a traceback
    that prints local variables (IPython's verbose mode, ``pytest -l``, an error tracker)
    shows no key. ``reveal()`` gives the value; only :func:`_address`, :func:`_request`,
    :func:`_masked` and the check for ECOS's test key call it. ``problem`` names the message
    for a key that is missing or cannot be a key, and is empty for a key to send.
    """

    __slots__ = ("reveal", "problem")

    def __init__(self, value: str, problem: str = ""):
        self.reveal = lambda: value
        self.problem = problem

    def __repr__(self) -> str:
        return "***"

    __str__ = __repr__


def _key(service: _Service, given) -> _Key:
    """The caller's own API key: the argument, or else the environment variable.

    This function raises nothing. A caller first puts the returned object in the place of
    the text it was given and then calls :func:`_usable`, so that an error about the key
    is raised where no variable of moniac holds the key as text.
    """
    value = str(given or os.environ.get(service.variable) or "").strip()
    if not value:
        return _Key("", "data_key_missing")
    if not (value.isascii() and value.isprintable()) or " " in value:
        # pasted with a line break, with other text around it, or not a key at all
        return _Key("", "data_key_malformed")
    return _Key(value)


def _own_key(function):
    """A function that sends the caller's API key: its errors leave from here.

    A traceback can print the local variables of every frame (IPython's verbose mode,
    ``pytest -l``, an error tracker). The frames of a request hold what the service
    answered, and an answer may repeat the address of the request, which carries the key.
    So an error that these functions raise leaves with this one frame of moniac and with
    no other error chained to it, and this frame has dropped the arguments, which hold
    the key as text. Any other exception keeps its frames: in them the key is a
    :class:`_Key`, which shows ``***``.
    """

    @functools.wraps(function)
    def call(*args, **kwargs):
        try:
            return function(*args, **kwargs)
        except BaseException as exc:
            del args, kwargs
            if not isinstance(exc, (DataSourceError, ValueError)):
                raise
            error = exc.with_traceback(None)
            error.__cause__ = error.__context__ = None
        raise error

    return call


def _usable(service: _Service, key: _Key) -> None:
    """Raises the error that says what to do about a key that is missing or malformed."""
    if key.problem:
        names = {"service": service.shown(), "variable": service.variable}
        raise ValueError(msg(key.problem, where=service.where, **names))


_ENTITY = {"&": "amp", "<": "lt", ">": "gt", '"': "quot", "'": "apos"}
_WRITTEN = 6  # characters that the longest way of writing one character of a key takes


def _written(char: str) -> str:
    """A pattern for one character of a key in the ways a service may write it back:
    as it is, in the other case, and in the escapes of an address, of JSON and of HTML."""
    code = ord(char)
    ways = [re.escape(char), f"%{code:02x}", rf"\\u00{code:02x}", f"&#{code};", f"&#x{code:x};"]
    if char in _ENTITY:
        ways.append(f"&{_ENTITY[char]};")
    if char in '/"\\':
        ways.append(re.escape("\\" + char))
    return "(?:" + "|".join(ways) + ")"


def _masked(text, key: _Key | None, limit: int = 300) -> str:
    """``text`` on one line with the API key replaced by ``***``, at most ``limit`` long."""
    text = " ".join(str(text).split())
    if key is not None and key.reveal():
        pattern = "".join(_written(char) for char in key.reveal())
        text = re.sub(pattern, "***", text, flags=re.IGNORECASE)
    return text if len(text) <= limit else text[: limit - 1] + "…"


def _start(body: bytes, key: _Key | None, limit: int = 200) -> str:
    """The start of an answer on one line, with the API key masked.

    Only the start of a long answer is read, and the cut may fall inside a key that the
    answer repeats. A part of a key is not masked, so the end of the last word that was
    read is dropped first, by as many characters as a whole key can take.
    """
    read = 8192
    text = body[:read].decode("utf-8", errors="replace")
    if key is not None and len(body) > read and text and not text[-1].isspace():
        last = len(text.split()[-1])
        text = text[: len(text) - min(last, _WRITTEN * len(key.reveal()))]
    return _masked(text, key, limit)


# The errors that the functions raise


def _aside(said: str) -> str:
    """The service's own words as a remark in parentheses, or nothing."""
    said = said.rstrip(". ")
    return msg("data_said", said=said) if said else ""


def _rejected(service: _Service, said, key: _Key, status: int | None) -> DataSourceError:
    """A key that the service does not accept, with the service's own words."""
    words = msg(
        "data_key_rejected",
        service=service.shown(),
        variable=service.variable,
        where=service.where,
        said=_aside(_masked(said or "", key)),
    )
    return DataSourceError(words, status)


def _words(answer, *names: str):
    """The values of an answer under ``names``, as one text; the answer itself without them."""
    if not isinstance(answer, dict):
        return answer
    found = [str(answer[name]) for name in names if isinstance(answer.get(name), str | int)]
    return " ".join(found) or answer


def _service_error(service: _Service, said, key: _Key | None = None) -> ValueError:
    """An answer that says the request was wrong, or that the service has no such data."""
    return ValueError(msg("data_service_error", service=service.shown(), said=_masked(said, key)))


def _unreadable(service: _Service, answer, key: _Key | None = None) -> DataSourceError:
    """An answer that is not in the form the service documents."""
    start = _start(answer, key) if isinstance(answer, bytes) else _masked(answer, key, 200)
    return DataSourceError(msg("data_unreadable", service=service.shown(), excerpt=start), 200)


# One request


class _Failure(NamedTuple):
    """Why a request gave no data, in words that hold no key."""

    kind: str  # "answer" (an HTTP error status), "moved", "large" or "silent"
    status: int | None = None  # the HTTP status, None without an answer
    reason: str = ""  # the status text, the other host, or what the connection said
    said: str = ""  # the service's own explanation, when it gives one

    @property
    def final(self) -> bool:
        """Asking again cannot help: the service answered, and the answer was no."""
        if self.kind == "answer":
            return self.status is not None and self.status < 500
        return self.kind in ("moved", "large")


class _Elsewhere(Exception):
    """A redirect that leaves the service; ``args`` are the status and the other host."""


class _SameOrigin(urllib.request.HTTPRedirectHandler):
    """Follows a redirect only to the same scheme, host and port.

    A key travels in the address of a request. An answer must not be able to send the next
    request to another host, or from https to http, and take the key along.
    """

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        try:
            new = urllib.parse.urlsplit(newurl)
            host = new.hostname or ""
            same = _origin(new) == _origin(urllib.parse.urlsplit(req.full_url))
        except ValueError:  # a port that is no number, a broken address
            host, same = "", False
        if not same:
            fp.close()
            raise _Elsewhere(code, host)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _origin(parts: urllib.parse.SplitResult) -> tuple:
    return parts.scheme, parts.hostname, parts.port or _DEFAULT_PORTS.get(parts.scheme)


def _address(base: str, path: tuple, *, shown: bool) -> str:
    """``base`` and the parts of ``path``; with ``shown``, a key appears as ``***``."""

    def text(part) -> str:
        if isinstance(part, _Key):
            return "***" if shown else urllib.parse.quote(part.reveal(), safe="")
        return urllib.parse.quote(str(part), safe="")

    return base + "".join("/" + text(part) for part in path)


def _request(base: str, path: tuple = (), query: dict | None = None) -> urllib.request.Request:
    """The request for ``base`` with path parts and a query.

    A part or a value that is a :class:`_Key` gives its value here. The address is built
    in this function and handed on inside the request object, so that no other function
    of this module holds it in a variable.
    """
    url = _address(base, path, shown=False)
    if query:
        plain = {k: v.reveal() if isinstance(v, _Key) else str(v) for k, v in query.items()}
        url += "?" + urllib.parse.urlencode(plain)
    return urllib.request.Request(url, headers=_UA)  # noqa: S310 - the fixed https addresses above


def _open(request: urllib.request.Request, timeout: float):
    """The answer to one request. The tests replace this function."""
    opener = urllib.request.build_opener(_SameOrigin)
    return opener.open(request, timeout=timeout)


def _said(exc: urllib.error.HTTPError, key: _Key | None) -> str:
    """What the service says about an error; FRED explains it in JSON."""
    try:
        text = json.loads(exc.read(4096))["error_message"]
    except (AttributeError, KeyError, OSError, TypeError, ValueError):
        return ""  # no body, or not in this form: the status line has to do
    return _masked(text, key)


def _why(exc: BaseException) -> str:
    """What a failed connection says, with the kind of error when it has one."""
    reason = exc.reason if isinstance(exc, urllib.error.URLError) else exc
    return reason if isinstance(reason, str) else f"{type(reason).__name__}: {reason}"


def _fetch(
    request: urllib.request.Request, timeout: float, key: _Key | None
) -> tuple[bytes, _Failure | None]:
    """One request: its body, or what went wrong.

    The exceptions of urllib and http.client hold the address of the request, and their
    tracebacks hold it in local variables. None of them leaves this function: it returns
    a description without the key, and the caller raises an error of its own.
    """
    limit = _LIMIT_MB * 1024 * 1024
    try:
        with _open(request, timeout) as answer:
            body = answer.read(limit + 1)
            missing = getattr(answer, "length", None)  # announced by the service and not sent
        if len(body) > limit:
            return b"", _Failure("large", 200)
        if missing:
            return b"", _Failure("silent", None, "the answer was cut short")
        return body, None
    except urllib.error.HTTPError as exc:
        failure = _Failure("answer", exc.code, _masked(exc.reason, key, 100), _said(exc, key))
        exc.close()
        return b"", failure
    except _Elsewhere as exc:
        return b"", _Failure("moved", exc.args[0], _masked(exc.args[1], key, 100))
    except (OSError, http.client.HTTPException, ValueError) as exc:
        # no connection, no such host, a timeout, a certificate that fails, an answer cut short
        return b"", _Failure("silent", None, _masked(_why(exc), key))
    except KeyboardInterrupt:
        pass  # raised again below, without the frames that hold the address
    raise KeyboardInterrupt


def _get(
    service: _Service,
    base: str,
    path: tuple = (),
    query: dict | None = None,
    *,
    key: _Key | None = None,
    key_rejected=None,
    timeout: float = 30.0,
    attempts: int = 3,
) -> bytes:
    """GET with a few retries: public statistics APIs time out now and then.

    ``key`` is the API key that the request carries, for masking. ``key_rejected`` tells
    from a failure whether the service turned the key down.
    """
    request = _request(base, path, query)
    failure = _Failure("silent")
    for attempt in range(attempts):
        if attempt:
            time.sleep(1.5 * attempt)
        body, failed = _fetch(request, timeout, key)
        if failed is None:
            return body
        failure = failed
        if failure.final:
            break
    name, status = service.shown(), failure.status
    if key is not None and key_rejected is not None and key_rejected(failure):
        raise _rejected(service, failure.said, key, status)
    if failure.kind == "large":
        raise DataSourceError(msg("data_too_large", service=name, limit=_LIMIT_MB), status)
    if failure.kind == "moved":
        raise DataSourceError(msg("data_moved", service=name, host=failure.reason or "?"), status)
    if status == 429:
        raise DataSourceError(msg("data_too_many", service=name, said=_aside(failure.said)), status)
    if failure.final:
        words = msg(
            "data_refused",
            service=name,
            status=status,
            reason=failure.reason,
            url=_address(base, path, shown=True),
            said=_aside(failure.said),
        )
        raise DataSourceError(words, status)
    host = urllib.parse.urlsplit(base).netloc
    reason = failure.reason if status is None else f"{status} {failure.reason}"
    raise DataSourceError(
        msg("data_no_answer", host=host, attempts=attempts, reason=reason), status
    )


def _json(service: _Service, body: bytes, key: _Key | None = None):
    """The answer as JSON; a page that is no JSON (a notice of maintenance) is an error."""
    try:
        return json.loads(body)
    except (ValueError, RecursionError):
        pass
    raise _unreadable(service, body, key)


# FRED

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


def _fred_rejects_key(failure: _Failure) -> bool:
    """FRED answers 400 and names ``api_key`` when a key is missing, malformed or unknown."""
    return failure.status == 400 and "api_key" in failure.said


@_own_key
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

    Without a key the call raises ``ValueError`` and names the page that gives one. A key
    that FRED does not accept raises :class:`DataSourceError`.

    This product uses the FRED® API but is not endorsed or certified by the Federal
    Reserve Bank of St. Louis. Whoever calls this function uses that API and is bound by
    its terms of use: https://fred.stlouisfed.org/docs/api/terms_of_use.html
    """
    _needs_network(_FRED)
    api_key = _key(_FRED, api_key)  # from here on this name holds no readable key
    _usable(_FRED, api_key)
    query = {"series_id": series_id, "api_key": api_key, "file_type": "json"}
    first_day, last_day = _day(start, last=False), _day(end, last=True)
    if first_day and first_day > "1776-07-04":  # the earliest day FRED accepts
        query["observation_start"] = first_day
    if last_day:
        query["observation_end"] = last_day
    rows: list = []
    for _ in range(_FRED_PAGES):  # FRED returns at most 100,000 observations per request
        page = dict(query, offset=str(len(rows))) if rows else query
        body = _get(
            _FRED, _FRED_OBSERVATIONS, query=page, key=api_key, key_rejected=_fred_rejects_key
        )
        payload = _json(_FRED, body, api_key)
        found = payload.get("observations") if isinstance(payload, dict) else None
        if not isinstance(found, list):
            raise _service_error(_FRED, _words(payload, "error_message"), api_key)
        rows += found
        count = payload.get("count")
        if not found or not isinstance(count, int) or len(rows) >= count:
            break
    values, index = [], None
    try:
        values = [row.get("value") for row in rows]
        index = pd.DatetimeIndex(pd.to_datetime([row["date"] for row in rows]))
    except (AttributeError, KeyError, TypeError, ValueError):
        pass
    if index is None:
        raise _unreadable(_FRED, rows[:3], api_key)
    numbers = pd.to_numeric(pd.Series(values, dtype=object), errors="coerce")
    s = pd.Series(numbers.to_numpy(dtype=float), index=index, name=series_id)
    s.index.name = "date"
    return s.sort_index().loc[start:end].dropna()  # FRED writes "." for a missing value


# World Bank


def _world_bank_says(payload) -> str:
    """Why the World Bank has no rows: its note, or the answer itself in another form."""
    try:
        note = payload[0]["message"][0]
        return f"{note['key']}: {note['value']}"
    except (IndexError, KeyError, TypeError):
        pass
    if isinstance(payload, list) and len(payload) == 2 and payload[1] is None:
        return ""  # a well-formed answer without rows
    return _masked(payload, None, 200)


def worldbank(
    indicator: str, country: str = "KOR", start: int | None = None, end: int | None = None
) -> pd.Series:
    """A World Bank indicator by year, e.g. ``worldbank("NY.GDP.MKTP.KD", "KOR")``.

    The World Bank asks for no key.
    """
    _needs_network(_WORLD_BANK)
    query = {"format": "json", "per_page": "20000"}
    if start or end:
        query["date"] = f"{start or 1960}:{end or 2100}"
    path = ("country", country, "indicator", indicator)
    payload = _json(_WORLD_BANK, _get(_WORLD_BANK, _WORLD_BANK_API, path, query))
    if not isinstance(payload, list) or len(payload) < 2 or payload[1] is None:
        said = _aside(_masked(_world_bank_says(payload), None, 200))
        raise ValueError(msg("data_no_data", indicator=indicator, country=country, said=said))
    rows = None
    try:
        rows = {int(r["date"]): r["value"] for r in payload[1] if r.get("value") is not None}
    except (AttributeError, KeyError, TypeError, ValueError):
        pass
    if rows is None:
        raise _unreadable(_WORLD_BANK, payload[1])
    s = pd.Series(rows, name=indicator, dtype=float).sort_index()
    s.index.name = "year"
    return s


# ECOS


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


@_own_key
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
    ``"20200101"``). The key is each person's own, free at ecos.bok.or.kr/api: pass it
    as ``api_key`` or set ``ECOS_API_KEY``. ``api_key="sample"``, the test key that ECOS
    publishes, returns at most 10 rows.

    Without a key the call raises ``ValueError`` and names the page that gives one. A key
    that ECOS does not accept raises :class:`DataSourceError`.
    """
    _needs_network(_ECOS)
    api_key = _key(_ECOS, api_key)  # from here on this name holds no readable key
    _usable(_ECOS, api_key)
    sample = api_key.reveal() == "sample"
    count = max_rows or (10 if sample else 100000)  # the public "sample" key allows 10 rows
    path = (api_key, "json", lang, 1, count, stat_code, cycle, start, end, *items)
    payload = _json(_ECOS, _get(_ECOS, _ECOS_SEARCH, path, key=api_key), api_key)
    table = payload.get("StatisticSearch") if isinstance(payload, dict) else None
    rows = table.get("row") if isinstance(table, dict) else None
    if not isinstance(rows, list) or not rows:
        result = payload.get("RESULT", payload) if isinstance(payload, dict) else payload
        if isinstance(result, dict) and result.get("CODE") == "INFO-100":  # the key is not valid
            raise _rejected(_ECOS, result.get("MESSAGE"), api_key, 200)
        raise _service_error(_ECOS, _words(result, "CODE", "MESSAGE"), api_key)
    values, index, name = [], None, stat_code
    try:
        values = pd.to_numeric(
            pd.Series([row.get("DATA_VALUE") for row in rows]), errors="coerce"
        ).to_numpy()
        index = _period_index([row["TIME"] for row in rows], cycle)
        name = rows[0].get("ITEM_NAME1") or stat_code
    except (AttributeError, KeyError, TypeError, ValueError):
        index = None
    if index is None:
        raise _unreadable(_ECOS, rows[:3], api_key)
    return pd.Series(values, index=index, name=name).dropna()


# KOSIS

_KOSIS_KEY_ERRORS = ("10", "11")  # the key is missing; the key is not valid


@_own_key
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
    you need and index it by period. The key is each person's own, free at
    kosis.kr/openapi: pass it as ``api_key`` or set ``KOSIS_API_KEY``.

    Without a key the call raises ``ValueError`` and names the page that gives one. A key
    that KOSIS does not accept raises :class:`DataSourceError`.
    """
    _needs_network(_KOSIS)
    # KOSIS calls the key apiKey: taken under that name as well, and out of the other
    # parameters. From here on no name of this function holds a readable key.
    api_key = _key(_KOSIS, api_key or extra.pop("apiKey", None))
    extra.pop("apiKey", None)
    _usable(_KOSIS, api_key)
    query = {
        "method": "getList",
        "apiKey": api_key,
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
    query["apiKey"] = api_key  # the key travels only as the object that hides it
    payload = _json(_KOSIS, _get(_KOSIS, _KOSIS_DATA, query=query, key=api_key), api_key)
    if isinstance(payload, dict):
        if str(payload.get("err")) in _KOSIS_KEY_ERRORS:
            raise _rejected(_KOSIS, payload.get("errMsg"), api_key, 200)
        raise _service_error(_KOSIS, _words(payload, "err", "errMsg"), api_key)
    if not isinstance(payload, list):
        raise _unreadable(_KOSIS, payload, api_key)
    frame = pd.DataFrame(payload)
    if "DT" in frame.columns:
        frame["DT"] = pd.to_numeric(frame["DT"], errors="coerce")
    return frame
