"""The data connectors without the network: recorded responses of FRED, the World Bank,
ECOS and KOSIS stand in for the services (see tests/data/responses/README.md), so period
parsing, missing values and error payloads are tested on every run. The tests at the end
call the live services, one per service, and run only with MONIAC_NETWORK_TESTS=1."""

import io
import json
import os
import urllib.error
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from moniac.data import sources

RESPONSES = Path(__file__).parent / "data" / "responses"


def recorded(name: str) -> bytes:
    return (RESPONSES / name).read_bytes()


class FakeWeb:
    """Stands in for ``urllib.request.urlopen``: answers each request from the first
    route whose text is in the URL, and records the requests. A route can hold several
    answers, given one per request; an exception as an answer is raised."""

    def __init__(self):
        self.routes: list[tuple[str, list]] = []
        self.requests: list = []
        self.sleeps: list[float] = []

    def answer(self, part: str, *answers) -> None:
        self.routes.append((part, list(answers)))

    @property
    def urls(self) -> list[str]:
        return [req.full_url for req in self.requests]

    def __call__(self, req, timeout=None):
        self.requests.append(req)
        for part, answers in self.routes:
            if part in req.full_url:
                body = answers.pop(0) if len(answers) > 1 else answers[0]
                if isinstance(body, BaseException):
                    raise body
                return io.BytesIO(body)
        raise AssertionError(f"no recorded response for {req.full_url}")


@pytest.fixture
def web(monkeypatch):
    fake = FakeWeb()
    monkeypatch.setattr(sources.urllib.request, "urlopen", fake)
    monkeypatch.setattr(sources.time, "sleep", fake.sleeps.append)
    for variable in ("FRED_API_KEY", "ECOS_API_KEY", "KOSIS_API_KEY"):
        monkeypatch.delenv(variable, raising=False)
    return fake


def http_error(code: int, body: bytes | None = None) -> urllib.error.HTTPError:
    answer = io.BytesIO(body) if body is not None else None
    return urllib.error.HTTPError("https://example.org/", code, "Reason", {}, answer)


FRED_KEY = "abcdefghijklmnopqrstuvwxyz123456"  # the key of FRED's documentation; not registered
FRED_URL = "https://api.stlouisfed.org/fred/series/observations"


# FRED


def test_fred_reads_the_observations_and_drops_missing_days(web):
    web.answer("api.stlouisfed.org", recorded("fred_DGS10.json"))
    s = sources.fred("DGS10", api_key=FRED_KEY)
    assert web.urls == [f"{FRED_URL}?series_id=DGS10&api_key={FRED_KEY}&file_type=json"]
    assert web.requests[0].get_header("User-agent").startswith("moniac/")
    assert s.name == "DGS10" and s.index.name == "date" and s.dtype == float
    assert isinstance(s.index, pd.DatetimeIndex)
    assert pd.Timestamp("2020-01-01") not in s.index  # New Year's Day has "." for a value
    assert s.to_dict() == {
        pd.Timestamp("2019-12-31"): 1.92,
        pd.Timestamp("2020-01-02"): 1.88,
        pd.Timestamp("2020-01-03"): 1.80,
        pd.Timestamp("2020-01-06"): 1.81,
        pd.Timestamp("2020-01-07"): 1.83,
    }


def test_fred_takes_the_key_from_the_environment(web, monkeypatch):
    monkeypatch.setenv("FRED_API_KEY", "mine")
    web.answer("api.stlouisfed.org", recorded("fred_DGS10.json"))
    assert len(sources.fred("DGS 10")) == 5
    assert web.urls == [f"{FRED_URL}?series_id=DGS+10&api_key=mine&file_type=json"]
    sources.fred("DGS10", api_key="given")  # the argument comes before the variable
    assert "api_key=given" in web.urls[1]


@pytest.mark.parametrize(
    ("language", "words"),
    [
        ("en", "FRED needs an API key, and each person uses their own"),
        ("ko", "FRED API 키가 없습니다"),
    ],
)
def test_fred_needs_a_key_of_ones_own(web, language, words):
    from moniac import i18n

    before = i18n.get_lang()
    i18n.set_lang(language)
    try:
        with pytest.raises(ValueError, match=words) as info:
            sources.fred("GDPC1")
    finally:
        i18n.set_lang(before)
    assert "FRED_API_KEY" in str(info.value) and "fredaccount.stlouisfed.org" in str(info.value)
    assert web.requests == []


@pytest.mark.parametrize(
    ("start", "end", "asked", "days"),
    [
        # a full date goes to FRED as it is
        ("2020-01-02", "2020-01-06", "observation_start=2020-01-02&observation_end=2020-01-06", 3),
        # a year or a month stands for the whole period, as it does in pandas
        ("2020", "2020", "observation_start=2020-01-01&observation_end=2020-12-31", 4),
        ("2020-01", None, "observation_start=2020-01-01", 4),
        (None, "2019-12", "observation_end=2019-12-31", 1),
        (pd.Timestamp("2020-01-03"), None, "observation_start=2020-01-03", 3),
        ("1700", None, "", 5),  # before the earliest day FRED accepts: not sent
        # any other form: FRED sends the whole series and pandas selects the rows
        ("January 3, 2020", "20200106", "", 2),
    ],
)
def test_fred_start_and_end_select_dates(web, start, end, asked, days):
    web.answer("api.stlouisfed.org", recorded("fred_DGS10.json"))
    s = sources.fred("DGS10", start=start, end=end, api_key=FRED_KEY)
    base = f"{FRED_URL}?series_id=DGS10&api_key={FRED_KEY}&file_type=json"
    assert web.urls == [base + ("&" + asked if asked else "")]
    assert len(s) == days
    if start == "2020-01-02":
        assert list(s.index.strftime("%Y-%m-%d")) == ["2020-01-02", "2020-01-03", "2020-01-06"]


def test_fred_reads_a_long_series_in_several_requests(web):
    whole = json.loads(recorded("fred_DGS10.json"))
    first = dict(whole, observations=whole["observations"][:4])
    second = dict(whole, offset=4, observations=whole["observations"][4:])
    web.answer("api.stlouisfed.org", json.dumps(first).encode(), json.dumps(second).encode())
    s = sources.fred("DGS10", api_key=FRED_KEY)
    assert len(web.urls) == 2 and web.urls[1].endswith("&file_type=json&offset=4")
    assert "offset" not in web.urls[0]
    assert len(s) == 5 and s.index.is_monotonic_increasing and s.iloc[-1] == 1.83


def test_fred_without_observations_gives_an_empty_series(web):
    nothing = dict(json.loads(recorded("fred_DGS10.json")), count=0, observations=[])
    web.answer("api.stlouisfed.org", json.dumps(nothing).encode())
    s = sources.fred("DGS10", start="2030", api_key=FRED_KEY)
    assert s.empty and s.dtype == float and isinstance(s.index, pd.DatetimeIndex)
    assert len(web.requests) == 1


@pytest.mark.parametrize(
    ("name", "said"),
    [
        ("fred_invalid_key.json", "api_key is not registered"),
        ("fred_no_key.json", "api_key is not set"),
    ],
)
def test_fred_errors_say_what_the_service_says_without_the_key(web, name, said):
    web.answer("api.stlouisfed.org", http_error(400, recorded(name)))
    with pytest.raises(sources.DataSourceError) as info:
        sources.fred("DGS10", api_key=FRED_KEY)
    message = str(info.value)
    assert message.startswith(f"400 Reason: {FRED_URL} (Bad Request. ") and said in message
    assert FRED_KEY not in message and info.value.status == 400
    assert len(web.requests) == 1  # a refused request is not repeated


def test_fred_answers_in_another_form_raise_without_the_key(web):
    web.answer("api.stlouisfed.org", json.dumps({"echo": f"key {FRED_KEY}"}).encode())
    with pytest.raises(ValueError, match="FRED error") as info:
        sources.fred("DGS10", api_key=FRED_KEY)
    assert FRED_KEY not in str(info.value) and "***" in str(info.value)


# World Bank


def test_worldbank_gives_a_series_by_year(web):
    web.answer("api.worldbank.org", recorded("worldbank_KOR_NY.GDP.MKTP.KD.json"))
    s = sources.worldbank("NY.GDP.MKTP.KD", "KOR", 2019, 2025)
    assert web.urls == [
        "https://api.worldbank.org/v2/country/KOR/indicator/NY.GDP.MKTP.KD"
        "?format=json&per_page=20000&date=2019%3A2025"
    ]
    assert list(s.index) == list(range(2019, 2026))  # the service answers newest first
    assert s.index.name == "year" and s.name == "NY.GDP.MKTP.KD" and s.dtype == float
    assert s[2020] == pytest.approx(1721788880530.99)
    assert s[2020] < s[2019]  # the 2020 recession


def test_worldbank_drops_missing_years_and_reads_open_ranges(web):
    payload = json.loads(recorded("worldbank_KOR_NY.GDP.MKTP.KD.json"))
    payload[1][0]["value"] = None  # the newest year is often not published yet
    web.answer("api.worldbank.org", json.dumps(payload).encode())
    s = sources.worldbank("NY.GDP.MKTP.KD", "KOR", start=2019)
    assert "date=2019%3A2100" in web.urls[0]
    assert list(s.index) == list(range(2019, 2025))
    sources.worldbank("NY.GDP.MKTP.KD")
    assert "date=" not in web.urls[1] and "/country/KOR/" in web.urls[1]


def test_worldbank_error_payloads_raise(web):
    web.answer("NO.SUCH", recorded("worldbank_invalid.json"))
    with pytest.raises(ValueError, match="no data for NO.SUCH / KOR.*Invalid value"):
        sources.worldbank("NO.SUCH")
    empty = [{"page": 0, "pages": 0, "per_page": 0, "total": 0}, None]
    web.answer("XKX", json.dumps(empty).encode())
    with pytest.raises(ValueError, match="no data for NY.GDP.MKTP.KD / XKX"):
        sources.worldbank("NY.GDP.MKTP.KD", "XKX")


# ECOS


def test_ecos_monthly_series_with_the_sample_key(web):
    web.answer("ecos.bok.or.kr", recorded("ecos_722Y001_M.json"))
    s = sources.ecos("722Y001", "M", "202001", "202012", "0101000", api_key="sample")
    assert web.urls == [
        "https://ecos.bok.or.kr/api/StatisticSearch/sample/json/kr/1/10/"
        "722Y001/M/202001/202012/0101000"
    ]
    assert s.name == "한국은행 기준금리"
    assert s.index[0] == pd.Timestamp("2020-01-01") and s.index[-1] == pd.Timestamp("2020-10-01")
    assert s["2020-03-01"] == 0.75 and s.iloc[0] == 1.25


@pytest.mark.parametrize(
    ("name", "cycle", "first", "last"),
    [
        ("ecos_200Y102_Q.json", "Q", pd.Timestamp("2020-01-01"), pd.Timestamp("2022-04-01")),
        ("ecos_731Y001_D.json", "D", pd.Timestamp("2020-01-02"), pd.Timestamp("2020-01-15")),
        ("ecos_200Y101_A.json", "A", 2015, 2024),
    ],
)
def test_ecos_reads_each_period_format(web, name, cycle, first, last):
    web.answer("ecos", recorded(name))
    s = sources.ecos("X", cycle.lower(), "a", "b", api_key="sample")
    assert len(s) == 10 and s.index[0] == first and s.index[-1] == last
    if cycle == "A":
        assert s.index.name == "year" and s.index.dtype == np.int64
    else:
        assert isinstance(s.index, pd.DatetimeIndex)


def test_ecos_drops_missing_values_and_keeps_other_periods_as_text(web):
    payload = json.loads(recorded("ecos_200Y102_Q.json"))
    rows = payload["StatisticSearch"]["row"]
    rows[1]["DATA_VALUE"] = ""
    rows[2]["DATA_VALUE"] = "-"
    for i, row in enumerate(rows):
        row["TIME"] = f"{2020 + i // 2}S{i % 2 + 1}"  # half years: no pandas period for them
    web.answer("ecos", json.dumps(payload).encode())
    s = sources.ecos("200Y102", "S", "2020S1", "2024S2", "10111", api_key="sample")
    assert list(s.index[:3]) == ["2020S1", "2021S2", "2022S1"]
    assert len(s) == 8 and not s.isna().any()


def test_ecos_takes_the_key_from_the_environment(web, monkeypatch):
    monkeypatch.setenv("ECOS_API_KEY", "my key")
    web.answer("ecos", recorded("ecos_722Y001_M.json"))
    sources.ecos("722Y001", "M", "202001", "202012", "0101000")
    assert "/my%20key/json/kr/1/100000/" in web.urls[0]
    sources.ecos("722Y001", "M", "202001", "202012", lang="en", max_rows=5)
    assert "/json/en/1/5/722Y001/M/202001/202012" in web.urls[1]


def test_ecos_error_payloads_raise(web):
    web.answer("190001", recorded("ecos_no_data.json"))
    web.answer("/BAD/", recorded("ecos_invalid_key.json"))
    with pytest.raises(ValueError, match="ECOS error.*INFO-200"):
        sources.ecos("722Y001", "M", "190001", "190012", "0101000", api_key="sample")
    with pytest.raises(ValueError, match="ECOS error.*INFO-100"):
        sources.ecos("722Y001", "M", "202001", "202012", "0101000", api_key="BAD")


def test_ecos_needs_a_key(web):
    with pytest.raises(ValueError, match="ECOS_API_KEY"):
        sources.ecos("722Y001", "M", "202001", "202012")
    assert web.requests == []


# KOSIS


def test_kosis_returns_the_rows_with_numeric_values(web, monkeypatch):
    monkeypatch.setenv("KOSIS_API_KEY", "abc")
    web.answer("kosis.kr", recorded("kosis_DT_1B040A3.json"))
    frame = sources.kosis("101", "DT_1B040A3", itm_id="T20", start="2020", end="2022", objL2="ALL")
    url = web.urls[0]
    assert url.startswith("https://kosis.kr/openapi/Param/statisticsParameterData.do?")
    query = "method=getList apiKey=abc orgId=101 tblId=DT_1B040A3 itmId=T20 objL1=ALL prdSe=Y"
    for part in [*query.split(), "startPrdDe=2020", "endPrdDe=2022", "objL2=ALL"]:
        assert part in url
    assert len(frame) == 6 and frame["DT"].dtype == float
    seoul = frame[frame["C1_NM"] == "서울특별시"].set_index("PRD_DE")["DT"]
    assert seoul["2021"] == 9509458 and np.isnan(seoul["2022"])  # "-" is a missing value


def test_kosis_without_a_period_asks_for_the_whole_table(web):
    web.answer("kosis.kr", b"[]")
    frame = sources.kosis("101", "DT_1B040A3", api_key="abc")
    assert frame.empty and "PrdDe" not in web.urls[0]


@pytest.mark.parametrize("name", ["kosis_invalid_key.json", "kosis_missing_key.json"])
def test_kosis_error_payloads_raise(web, name):
    web.answer("kosis.kr", recorded(name))
    with pytest.raises(ValueError, match="KOSIS error.*err"):
        sources.kosis("101", "DT_1B040A3", api_key="abc")


def test_kosis_needs_a_key(web):
    with pytest.raises(ValueError, match="KOSIS_API_KEY"):
        sources.kosis("101", "DT_1B040A3")
    assert web.requests == []


# Retries and errors of the requests themselves


def test_server_errors_and_timeouts_are_retried(web):
    web.answer(
        "stlouisfed", http_error(503), TimeoutError("timed out"), recorded("fred_DGS10.json")
    )
    assert len(sources.fred("DGS10", api_key=FRED_KEY)) == 5
    assert len(web.requests) == 3 and web.sleeps == [1.5, 3.0]


def test_a_service_that_never_answers_raises_after_three_attempts(web):
    web.answer("ecos", urllib.error.URLError("Name or service not known"))
    with pytest.raises(sources.DataSourceError) as info:
        sources.ecos("722Y001", "M", "202001", "202012", api_key="SECRET")
    message = str(info.value)
    assert "ecos.bok.or.kr did not respond after 3 attempts" in message
    assert "Name or service not known" in message and "SECRET" not in message
    assert len(web.requests) == 3 and web.sleeps == [1.5, 3.0, 4.5]
    assert isinstance(info.value, ConnectionError) and info.value.status is None


def test_a_server_error_that_stays_keeps_its_status(web):
    web.answer("stlouisfed", http_error(502))
    with pytest.raises(sources.DataSourceError, match="api.stlouisfed.org did not respond") as info:
        sources.fred("DGS10", api_key=FRED_KEY)
    assert info.value.status == 502 and FRED_KEY not in str(info.value)


def test_client_errors_are_not_retried(web):
    web.answer("worldbank", http_error(404))
    with pytest.raises(
        sources.DataSourceError, match="404 Reason: https://api.worldbank.org"
    ) as info:
        sources.worldbank("NY.GDP.MKTP.KD")
    assert len(web.requests) == 1 and web.sleeps == []
    assert info.value.status == 404 and str(info.value).endswith("/NY.GDP.MKTP.KD")


# The live services, one test each (MONIAC_NETWORK_TESTS=1; weekly in CI)


def live(request):
    """The answer of a live service. A service that is down, slow or turns programs away
    is not a fault of moniac: the test then warns and is skipped. An answer that says the
    request was wrong (400, 404) fails the test."""
    try:
        return request()
    except sources.DataSourceError as exc:
        if exc.status is None or exc.status >= 500 or exc.status in (401, 403, 429):
            warnings.warn(f"a data service did not answer: {exc}", stacklevel=2)
            pytest.skip(f"the service did not answer: {exc}")
        raise


def own_key(variable: str) -> str:
    """The key of whoever runs the tests; without one there is nothing to call."""
    key = os.environ.get(variable)
    if not key:
        pytest.skip(f"{variable} is not set: this service gives each person a key of their own")
    return key


@pytest.mark.network
def test_worldbank_live():
    s = live(lambda: sources.worldbank("NY.GDP.MKTP.KD", "KOR", 2000, 2010))
    assert list(s.index) == list(range(2000, 2011)) and (s > 0).all()


@pytest.mark.network
def test_ecos_live_with_the_public_sample_key():
    s = live(lambda: sources.ecos("722Y001", "M", "202001", "202012", "0101000", api_key="sample"))
    assert len(s) == 10 and s.index[0] == pd.Timestamp("2020-01-01") and s.iloc[0] == 1.25


@pytest.mark.network
def test_fred_live():
    key = own_key("FRED_API_KEY")
    s = live(lambda: sources.fred("GDPC1", start="1990", end="2019", api_key=key))
    assert len(s) == 120 and s.index.is_monotonic_increasing
    assert s.index[0] == pd.Timestamp("1990-01-01") and s.index[-1] == pd.Timestamp("2019-10-01")


@pytest.mark.network
def test_kosis_live():
    key = own_key("KOSIS_API_KEY")
    frame = live(
        lambda: sources.kosis(
            "101", "DT_1B040A3", itm_id="T20", start="2020", end="2021", api_key=key
        )
    )
    assert {"PRD_DE", "DT"} <= set(frame.columns) and frame["DT"].dtype == float
