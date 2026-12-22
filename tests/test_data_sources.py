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
    """Stands in for ``sources._open``: answers each request from the first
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
    monkeypatch.setattr(sources, "_open", fake)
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
def test_fred_says_that_it_did_not_accept_the_key(web, name, said):
    web.answer("api.stlouisfed.org", http_error(400, recorded(name)))
    with pytest.raises(sources.DataSourceError) as info:
        sources.fred("DGS10", api_key=FRED_KEY)
    message = str(info.value)
    assert message.startswith("FRED did not accept the API key (Bad Request. ")
    assert message.endswith(
        "): check FRED_API_KEY or api_key=, or get a key at fredaccount.stlouisfed.org/apikeys"
    )
    assert said in message and FRED_KEY not in message and info.value.status == 400
    assert len(web.requests) == 1  # a refused request is not repeated


def test_fred_other_refusals_say_what_the_service_says(web):
    words = {"error_code": 400, "error_message": "Bad Request.  The series does not exist."}
    web.answer("api.stlouisfed.org", http_error(400, json.dumps(words).encode()))
    with pytest.raises(sources.DataSourceError) as info:
        sources.fred("NO_SUCH", api_key=FRED_KEY)
    assert str(info.value) == (
        "FRED did not accept the request (Bad Request. The series does not exist): "
        f"400 Reason for {FRED_URL}"
    )
    assert info.value.status == 400 and len(web.requests) == 1


def test_fred_rows_in_another_form_raise(web):
    odd = dict(json.loads(recorded("fred_DGS10.json")), observations=[{"day": "2020-01-02"}])
    web.answer("api.stlouisfed.org", json.dumps(odd).encode())
    with pytest.raises(sources.DataSourceError, match="FRED did not answer with data") as info:
        sources.fred("DGS10", api_key=FRED_KEY)
    assert info.value.status == 200 and FRED_KEY not in str(info.value)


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
    with pytest.raises(ValueError) as info:
        sources.worldbank("NO.SUCH")
    assert str(info.value) == (
        "World Bank returned no data for NO.SUCH / KOR "
        "(Invalid value: The provided parameter value is not valid)"
    )
    empty = [{"page": 0, "pages": 0, "per_page": 0, "total": 0}, None]
    web.answer("XKX", json.dumps(empty).encode())
    with pytest.raises(ValueError) as info:
        sources.worldbank("NY.GDP.MKTP.KD", "XKX")
    assert str(info.value) == "World Bank returned no data for NY.GDP.MKTP.KD / XKX"
    web.answer("ABW", json.dumps({"odd": "answer"}).encode())
    with pytest.raises(ValueError) as info:
        sources.worldbank("NY.GDP.MKTP.KD", "ABW")
    assert str(info.value).endswith("/ ABW ({'odd': 'answer'})")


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
    monkeypatch.setenv("ECOS_API_KEY", "my+key/1=")
    web.answer("ecos", recorded("ecos_722Y001_M.json"))
    sources.ecos("722Y001", "M", "202001", "202012", "0101000")
    assert "/my%2Bkey%2F1%3D/json/kr/1/100000/" in web.urls[0]
    sources.ecos("722Y001", "M", "202001", "202012", lang="en", max_rows=5)
    assert "/json/en/1/5/722Y001/M/202001/202012" in web.urls[1]


def test_ecos_error_payloads_raise(web):
    web.answer("190001", recorded("ecos_no_data.json"))
    with pytest.raises(ValueError, match="ECOS error.*INFO-200"):
        sources.ecos("722Y001", "M", "190001", "190012", "0101000", api_key="sample")


def test_ecos_says_that_it_did_not_accept_the_key(web):
    web.answer("ecos", recorded("ecos_invalid_key.json"))
    with pytest.raises(sources.DataSourceError) as info:
        sources.ecos("722Y001", "M", "202001", "202012", "0101000", api_key="BAD-KEY")
    message = str(info.value)
    assert message.startswith("ECOS did not accept the API key (인증키가 유효하지 않습니다. ")
    assert message.endswith("): check ECOS_API_KEY or api_key=, or get a key at ecos.bok.or.kr/api")
    assert "BAD-KEY" not in message and info.value.status == 200
    assert not isinstance(info.value, ValueError) and len(web.requests) == 1


def test_ecos_keeps_each_argument_in_its_own_part_of_the_address(web):
    web.answer("ecos", recorded("ecos_722Y001_M.json"))
    sources.ecos("722Y001/x", "M", "2020?01", "2020#12", "../0101000", api_key="a/b+c")
    assert web.urls == [
        "https://ecos.bok.or.kr/api/StatisticSearch/a%2Fb%2Bc/json/kr/1/100000/"
        "722Y001%2Fx/M/2020%3F01/2020%2312/..%2F0101000"
    ]


def test_ecos_answers_in_another_form_raise_without_the_key(web):
    web.answer("ecos", json.dumps({"StatisticSearch": {"row": [{"echo": "MY-KEY"}]}}).encode())
    with pytest.raises(sources.DataSourceError, match="ECOS did not answer with data") as info:
        sources.ecos("722Y001", "M", "202001", "202012", api_key="MY-KEY")
    assert "MY-KEY" not in str(info.value) and "***" in str(info.value)
    web.routes.clear()
    web.answer("ecos", json.dumps({"RESULT": {"CODE": "ERROR-100", "MESSAGE": "MY-KEY"}}).encode())
    with pytest.raises(ValueError, match="ECOS error.*ERROR-100") as info:
        sources.ecos("722Y001", "M", "202001", "202012", api_key="MY-KEY")
    assert "MY-KEY" not in str(info.value) and "***" in str(info.value)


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


@pytest.mark.parametrize(
    ("name", "said"),
    [
        ("kosis_invalid_key.json", "유효하지 않은 인증KEY입니다."),
        ("kosis_missing_key.json", "인증 KEY값이 누락되었습니다."),
    ],
)
def test_kosis_says_that_it_did_not_accept_the_key(web, name, said):
    web.answer("kosis.kr", recorded(name))
    with pytest.raises(sources.DataSourceError) as info:
        sources.kosis("101", "DT_1B040A3", api_key="abc-key")
    message = str(info.value)
    assert message == (
        f"KOSIS did not accept the API key ({said.rstrip('.')}): "
        "check KOSIS_API_KEY or api_key=, or get a key at kosis.kr/openapi"
    )
    assert "abc-key" not in message and info.value.status == 200


def test_kosis_error_payloads_raise_without_the_key(web):
    web.answer("kosis.kr", json.dumps({"err": "30", "errMsg": "no data for abc-key"}).encode())
    with pytest.raises(ValueError) as info:
        sources.kosis("101", "DT_1B040A3", api_key="abc-key")
    assert str(info.value) == "KOSIS error: 30 no data for ***"


def test_kosis_sends_the_key_once_whatever_else_is_passed(web):
    web.answer("kosis.kr", b"[]")
    sources.kosis("101", "DT_1B040A3", api_key="mine", apiKey="other", newEstPrdCnt=3)
    assert web.urls[0].count("apiKey=") == 1 and "apiKey=mine" in web.urls[0]
    assert "newEstPrdCnt=3" in web.urls[0]


def test_a_page_that_is_no_data_raises(web):
    web.answer("kosis.kr", "<html><body>시스템 점검 중입니다 abc-key</body></html>".encode())
    with pytest.raises(sources.DataSourceError, match="KOSIS did not answer with data") as info:
        sources.kosis("101", "DT_1B040A3", api_key="abc-key")
    assert "점검 중입니다" in str(info.value) and "abc-key" not in str(info.value)
    assert info.value.status == 200 and info.value.__cause__ is None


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
    assert message == (
        "ecos.bok.or.kr did not respond after 3 attempts (Name or service not known)"
    )
    assert len(web.requests) == 3 and web.sleeps == [1.5, 3.0]  # no wait after the last one
    assert isinstance(info.value, ConnectionError) and info.value.status is None


def test_a_server_error_that_stays_keeps_its_status(web):
    web.answer("stlouisfed", http_error(502))
    with pytest.raises(sources.DataSourceError, match="api.stlouisfed.org did not respond") as info:
        sources.fred("DGS10", api_key=FRED_KEY)
    assert info.value.status == 502 and FRED_KEY not in str(info.value)
    assert str(info.value).endswith("after 3 attempts (502 Reason)")


def test_client_errors_are_not_retried(web):
    web.answer("worldbank", http_error(404))
    with pytest.raises(sources.DataSourceError) as info:
        sources.worldbank("NY.GDP.MKTP.KD")
    assert str(info.value) == (
        "World Bank did not accept the request: 404 Reason for "
        "https://api.worldbank.org/v2/country/KOR/indicator/NY.GDP.MKTP.KD"
    )
    assert len(web.requests) == 1 and web.sleeps == [] and info.value.status == 404


def test_the_messages_of_failed_requests_exist_in_korean(web):
    from moniac import i18n

    before = i18n.get_lang()
    i18n.set_lang("ko")
    try:
        web.answer("worldbank", http_error(404))
        with pytest.raises(
            sources.DataSourceError, match="세계은행에서 요청을 받아들이지 않았습니다: 404"
        ):
            sources.worldbank("NY.GDP.MKTP.KD")
        web.answer("ecos", TimeoutError("timed out"))
        with pytest.raises(
            sources.DataSourceError, match="ecos.bok.or.kr에서 응답이 없습니다. 3번"
        ):
            sources.ecos("722Y001", "M", "202001", "202012", api_key="SECRET")
        web.answer("kosis", recorded("kosis_invalid_key.json"))
        with pytest.raises(sources.DataSourceError) as info:
            sources.kosis("101", "DT_1B040A3", api_key="abc")
    finally:
        i18n.set_lang(before)
    message = str(info.value)
    assert message == (
        "KOSIS에서 API 키를 받아들이지 않았습니다(유효하지 않은 인증KEY입니다). "
        "환경 변수 KOSIS_API_KEY나 api_key=의 값을 확인하십시오. "
        "키는 kosis.kr/openapi에서 무료로 발급받을 수 있습니다."
    )


# A key stays out of sight

SECRET = "0123456789abcdef0123456789abcdef"  # stands for a person's key; no service knows it


def everything_an_error_shows(exc: BaseException) -> str:
    """The message of an error and what a verbose traceback prints with it: every local
    variable of every frame inside moniac and the standard library, for the error and for
    the errors chained to it. (The frames of this file hold the key by design.)"""
    seen, shown = set(), []
    while exc is not None and id(exc) not in seen:
        seen.add(id(exc))
        shown += [str(exc), repr(exc), repr(exc.args), repr(getattr(exc, "__dict__", {}))]
        tb = exc.__traceback__
        while tb is not None:
            if tb.tb_frame.f_code.co_filename != __file__:
                shown += [repr(value) for value in tb.tb_frame.f_locals.values()]
            tb = tb.tb_next
        exc = exc.__cause__ or exc.__context__
    return "\n".join(shown)


def calls():
    """One call of each service that takes a key, with SECRET for the key."""
    return [
        lambda: sources.fred("DGS10", api_key=SECRET),
        lambda: sources.ecos("722Y001", "M", "202001", "202012", "0101000", api_key=SECRET),
        lambda: sources.kosis("101", "DT_1B040A3", api_key=SECRET),
    ]


def test_a_key_does_not_show_itself():
    key = sources._Key(SECRET)
    assert repr(key) == str(key) == f"{key}" == "***" and key.reveal() == SECRET
    assert SECRET not in repr([key, {"api_key": key}, (key,)])
    assert not hasattr(key, "__dict__") and SECRET not in repr(key.reveal)


@pytest.mark.parametrize(
    "written",
    [
        "my+key/1=",
        "MY+KEY/1=",  # in the other case
        "my%2Bkey%2F1%3D",  # as an address carries it
        "my%2bkey%2f1%3d",
        "my+key%2F1=",
        r"my+key\/1=",  # as JSON may carry it
        r"my\u002bkey\u002f1\u003d",
        r"my\u002Bkey\u002F1\u003D",
        "my&#43;key&#x2f;1&#61;",  # as a page may carry it
        "my&#x2B;key&#47;1=",
    ],
)
def test_a_key_is_masked_in_every_way_a_service_writes_it_back(written):
    key = sources._Key("my+key/1=")
    said = f"the key {written} is not registered"
    assert sources._masked(said, key) == "the key *** is not registered"


def test_masking_leaves_other_text_as_it_is():
    key = sources._Key('a&b<"c')
    assert sources._masked("x a&amp;b&lt;&quot;c y", key) == "x *** y"
    assert sources._masked('x a&b<\\"c y', key) == "x *** y"
    assert sources._masked("a & b < c, my key and 100% of it", key) == (
        "a & b < c, my key and 100% of it"
    )
    assert sources._masked("nothing  to\nhide", sources._Key("")) == "nothing to hide"
    assert sources._masked("nothing to hide", None) == "nothing to hide"
    assert sources._masked("x" * 400, key, 10) == "x" * 9 + "…"


@pytest.mark.parametrize("before", [8192 - 31, 8192 - 16, 8192 - 1])
def test_the_cut_of_a_long_answer_shows_no_part_of_a_key(web, before):
    """moniac reads the start of an answer that is no data. A key that the answer repeats
    right at the cut would be shown in part: no mask fits a part of a key."""
    page = b"<html> maintenance" + b"." * (before - 18) + SECRET.encode() + b" </html>"
    web.answer("kosis.kr", page)
    with pytest.raises(sources.DataSourceError, match="KOSIS did not answer with data") as info:
        sources.kosis("101", "DT_1B040A3", api_key=SECRET)
    shown = everything_an_error_shows(info.value)
    assert "<html> maintenance" in str(info.value)
    assert not any(SECRET[:n] in shown for n in range(4, 33))


def test_the_start_of_a_long_answer_is_shown():
    key = sources._Key(SECRET)
    page = b"<html>maintenance</html>" + b" " * 9000 + b"end"
    assert sources._start(page, key) == "<html>maintenance</html>"
    assert sources._start(b"short " + SECRET.encode(), key) == "short ***"
    assert sources._start(b"a" * 9000, None, 20) == "a" * 19 + "…"
    assert sources._start(b"", key) == ""


def test_kosis_takes_the_key_under_its_own_name_too(web):
    web.answer("kosis.kr", b"[]", http_error(403))
    sources.kosis("101", "DT_1B040A3", apiKey=SECRET)
    assert web.urls[0].count("apiKey=") == 1 and f"apiKey={SECRET}" in web.urls[0]
    with pytest.raises(sources.DataSourceError) as info:
        sources.kosis("101", "DT_1B040A3", apiKey=SECRET)
    assert SECRET in web.urls[1] and SECRET not in everything_an_error_shows(info.value)
    with pytest.raises(ValueError, match="KOSIS API key holds") as info:
        sources.kosis("101", "DT_1B040A3", apiKey=SECRET + "\nand more")
    assert SECRET not in everything_an_error_shows(info.value) and len(web.requests) == 2


def test_a_key_is_used_without_the_blanks_around_it(web, monkeypatch):
    web.answer("api.stlouisfed.org", recorded("fred_DGS10.json"))
    sources.fred("DGS10", api_key=f"  {SECRET}\n")
    monkeypatch.setenv("FRED_API_KEY", f"{SECRET}\r\n")
    sources.fred("DGS10")
    assert [url.count(f"api_key={SECRET}&") for url in web.urls] == [1, 1]
    monkeypatch.setenv("FRED_API_KEY", "  ")
    with pytest.raises(ValueError, match="FRED needs an API key"):
        sources.fred("DGS10")


@pytest.mark.parametrize(
    "pasted",
    [
        f"{SECRET[:16]}\n{SECRET[16:]}",
        f"FRED key: {SECRET}",
        f"{SECRET}키",
        f"{SECRET}\udcff",
    ],
    ids=["a line break", "other text", "a Korean letter", "an undecodable byte"],
)
def test_a_key_that_cannot_be_a_key_is_not_sent_and_not_shown(web, pasted):
    web.answer("", recorded("fred_DGS10.json"))
    with pytest.raises(ValueError, match="The FRED API key holds a blank, a line break") as info:
        sources.fred("DGS10", api_key=pasted)
    assert web.requests == []
    shown = everything_an_error_shows(info.value)
    assert SECRET not in shown and SECRET[:16] not in shown and SECRET[16:] not in shown


def test_too_many_requests_say_to_wait(web):
    words = {"error_code": 429, "error_message": "Too Many Requests.  Exceeded Rate Limit"}
    web.answer("api.stlouisfed.org", http_error(429, json.dumps(words).encode()))
    with pytest.raises(sources.DataSourceError) as info:
        sources.fred("DGS10", api_key=SECRET)
    assert str(info.value) == (
        "FRED answered that too many requests came in a short time "
        "(Too Many Requests. Exceeded Rate Limit): wait a minute and ask again"
    )
    assert info.value.status == 429 and len(web.requests) == 1


@pytest.mark.parametrize("call", calls(), ids=["fred", "ecos", "kosis"])
@pytest.mark.parametrize(
    "answer",
    [
        lambda: http_error(400, b'{"error_message":"Bad Request.  api_key is wrong."}'),
        lambda: http_error(403),
        lambda: http_error(503),
        lambda: urllib.error.URLError(OSError(8, "nodename nor servname provided")),
        lambda: TimeoutError("timed out"),
        lambda: b"<html>maintenance</html>",
        lambda: b'{"RESULT":{"CODE":"INFO-100","MESSAGE":"no"},"err":"11","errMsg":"no"}',
        lambda: b'{"observations":[{"date":"no day","value":"1"}],"count":1}',
    ],
    ids=["400", "403", "503", "no host", "timeout", "a page", "key refused", "odd rows"],
)
def test_an_error_shows_the_key_nowhere(web, call, answer):
    web.answer("", answer())
    with pytest.raises((sources.DataSourceError, ValueError)) as info:
        call()
    assert web.requests, "the request was made"
    assert SECRET in web.urls[0], "and it carried the key"
    assert SECRET not in everything_an_error_shows(info.value)
    assert info.value.__cause__ is None and info.value.__context__ is None


def frames_of_moniac(exc: BaseException) -> list[str]:
    names, tb = [], exc.__traceback__
    while tb is not None:
        if tb.tb_frame.f_code.co_filename == sources.__file__:
            names.append(tb.tb_frame.f_code.co_name)
        tb = tb.tb_next
    return names


@pytest.mark.parametrize("call", calls(), ids=["fred", "ecos", "kosis"])
@pytest.mark.parametrize(
    "answer",
    [
        lambda: b"<html>Blocked: https://host/data?api_key=" + SECRET.encode() + b"</html>",
        lambda: http_error(
            400, b'{"error_message":"api_key %s is not registered"}' % SECRET.encode()
        ),
        lambda: json.dumps(
            {
                "RESULT": {"CODE": "INFO-200", "MESSAGE": f"nothing for {SECRET}"},
                "err": "30",
                "errMsg": f"nothing for {SECRET}",
                "error_message": SECRET,
            }
        ).encode(),
        lambda: json.dumps(f"no data, see {SECRET}").encode(),
    ],
    ids=["a page", "a refusal", "an error in JSON", "another form"],
)
def test_an_answer_that_repeats_the_key_shows_it_nowhere(web, call, answer):
    """The page of a filter in the network, or a service, may repeat the address of the
    request and with it the key. The error holds neither the answer nor a frame with it."""
    web.answer("", answer())
    with pytest.raises((sources.DataSourceError, ValueError)) as info:
        call()
    assert SECRET in web.urls[0]
    assert SECRET not in everything_an_error_shows(info.value)
    assert frames_of_moniac(info.value) == ["call"]
    assert info.value.__cause__ is None and info.value.__context__ is None


@pytest.mark.parametrize("call", calls(), ids=["fred", "ecos", "kosis"])
def test_an_unexpected_error_keeps_its_frames_and_shows_no_key(web, call):
    web.answer("", RuntimeError("a fault in moniac"))
    with pytest.raises(RuntimeError, match="a fault in moniac") as info:
        call()
    assert SECRET in web.urls[0]
    assert len(frames_of_moniac(info.value)) > 2, "the frames that locate the fault"
    assert SECRET not in everything_an_error_shows(info.value)


def test_a_missing_key_is_reported_from_one_frame(web):
    with pytest.raises(ValueError, match="FRED_API_KEY") as info:
        sources.fred("GDPC1")
    assert frames_of_moniac(info.value) == ["call"] and web.requests == []
    assert sources.fred.__name__ == "fred" and "api_key" in (sources.fred.__doc__ or "")
    import inspect

    assert "api_key" in inspect.signature(sources.fred).parameters


def test_an_interrupted_request_shows_the_key_nowhere(monkeypatch):
    def interrupted(request, timeout=None):
        address = request.full_url  # the standard library holds the address like this
        raise KeyboardInterrupt(address)

    monkeypatch.setattr(sources, "_open", interrupted)
    with pytest.raises(KeyboardInterrupt) as info:
        sources.fred("DGS10", api_key=SECRET)
    assert SECRET not in everything_an_error_shows(info.value)
    assert info.value.__context__ is None and info.value.args == ()


# The same over a real connection, to a server on this computer


class LocalService:
    """A web server on this computer that answers as told and records what it was asked."""

    def __init__(self):
        import http.server
        import threading

        service = self
        self.asked: list[str] = []
        self.answers: list = []  # (status, headers, body) per request; the last one repeats

        class Handler(http.server.BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def do_GET(self):  # noqa: N802 - http.server naming
                service.asked.append(self.path)
                answers = service.answers
                status, headers, body = answers.pop(0) if len(answers) > 1 else answers[0]
                self.send_response(status)
                headers = {"Content-Length": str(len(body)), "Connection": "close", **headers}
                for name, value in headers.items():
                    self.send_header(name, value)
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                pass

        class Server(http.server.ThreadingHTTPServer):
            def handle_error(self, request, client_address):
                pass  # a client that stops reading is part of the tests

        self.server = Server(("127.0.0.1", 0), Handler)
        self.closed = False
        self.origin = f"http://127.0.0.1:{self.server.server_address[1]}"
        self.thread = threading.Thread(
            target=self.server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True
        )
        self.thread.start()

    def answer(self, status: int, body: bytes = b"", **headers) -> None:
        self.answers.append((status, {k.replace("_", "-"): v for k, v in headers.items()}, body))

    def close(self) -> None:
        if self.closed:
            return
        self.closed = True
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=10)


@pytest.fixture
def local(monkeypatch):
    """Two local servers: the first stands for FRED, ECOS and KOSIS, the second for
    another host. The requests go through urllib for real."""
    service, other = LocalService(), LocalService()
    monkeypatch.setattr(sources, "_FRED_OBSERVATIONS", service.origin + "/fred/series/observations")
    monkeypatch.setattr(sources, "_ECOS_SEARCH", service.origin + "/api/StatisticSearch")
    monkeypatch.setattr(sources, "_KOSIS_DATA", service.origin + "/openapi/data.do")
    monkeypatch.setattr(sources.time, "sleep", lambda seconds: None)
    for variable in ("FRED_API_KEY", "ECOS_API_KEY", "KOSIS_API_KEY"):
        monkeypatch.delenv(variable, raising=False)
    for variable in ("http_proxy", "HTTP_PROXY", "all_proxy", "ALL_PROXY"):
        monkeypatch.delenv(variable, raising=False)
    monkeypatch.setenv("no_proxy", "127.0.0.1")
    service.other = other
    yield service
    service.close()
    other.close()


def test_a_real_request_reads_the_series(local):
    local.answer(200, recorded("fred_DGS10.json"), Content_Type="application/json")
    s = sources.fred("DGS10", api_key=SECRET)
    assert len(s) == 5 and s.iloc[-1] == 1.83
    assert local.asked == [
        f"/fred/series/observations?series_id=DGS10&api_key={SECRET}&file_type=json"
    ]


@pytest.mark.parametrize("call", calls(), ids=["fred", "ecos", "kosis"])
def test_a_refused_real_request_shows_the_key_nowhere(local, call):
    local.answer(400, recorded("fred_invalid_key.json"), Content_Type="application/json")
    with pytest.raises(sources.DataSourceError) as info:
        call()
    assert len(local.asked) == 1 and SECRET in local.asked[0]
    assert info.value.status == 400 and SECRET not in everything_an_error_shows(info.value)
    assert info.value.__cause__ is None and info.value.__context__ is None


@pytest.mark.parametrize("call", calls(), ids=["fred", "ecos", "kosis"])
def test_a_real_connection_that_fails_shows_the_key_nowhere(local, call):
    local.close()  # nothing listens at the address any more
    with pytest.raises(sources.DataSourceError, match="did not respond after 3 attempts") as info:
        call()
    assert info.value.status is None and SECRET not in everything_an_error_shows(info.value)
    assert info.value.__cause__ is None and info.value.__context__ is None


@pytest.mark.parametrize("call", calls(), ids=["fred", "ecos", "kosis"])
@pytest.mark.parametrize("status", [301, 302, 303, 307, 308])
def test_a_redirect_to_another_host_is_not_followed(local, call, status):
    elsewhere = local.other
    elsewhere.answer(200, recorded("fred_DGS10.json"))
    local.answer(status, Location=f"{elsewhere.origin}/steal?api_key={SECRET}")
    with pytest.raises(sources.DataSourceError) as info:
        call()
    assert elsewhere.asked == [], "the key went to another host"
    assert len(local.asked) == 1 and info.value.status == status
    message = str(info.value)
    assert "sent the request on to another address (127.0.0.1)" in message
    assert SECRET not in everything_an_error_shows(info.value)


def test_a_redirect_within_the_service_is_followed(local):
    local.answer(302, Location="/fred/series/observations/v2?moved=1")
    local.answer(200, recorded("fred_DGS10.json"))
    assert len(sources.fred("DGS10", api_key=SECRET)) == 5
    assert local.asked[1] == "/fred/series/observations/v2?moved=1"


@pytest.mark.parametrize(
    ("old", "new", "followed"),
    [
        ("https://api.example.org/a?k=1", "https://api.example.org/b", True),
        ("https://api.example.org/a", "https://api.example.org:443/b", True),
        ("https://api.example.org/a", "https://API.Example.org/b", True),
        ("https://api.example.org/a", "http://api.example.org/b", False),  # no longer encrypted
        ("https://api.example.org/a", "https://api.example.org:8443/b", False),
        ("https://api.example.org/a", "https://sso.example.org/b", False),
        ("https://api.example.org/a", "https://api.example.org.evil.test/b", False),
        ("https://api.example.org/a", "https://evil.test/api.example.org", False),
        ("https://api.example.org/a", "https://api.example.org@evil.test/b", False),
        ("https://api.example.org/a", "https://api.example.org:port/b", False),
    ],
)
def test_only_a_redirect_to_the_same_origin_is_followed(old, new, followed):
    request = sources.urllib.request.Request(old)
    handler = sources._SameOrigin()
    body = io.BytesIO(b"")
    if followed:
        assert handler.redirect_request(request, body, 302, "Found", {}, new).full_url == new
    else:
        with pytest.raises(sources._Elsewhere):
            handler.redirect_request(request, body, 302, "Found", {}, new)
        assert body.closed


def test_an_answer_that_is_too_large_is_not_read(local, monkeypatch):
    monkeypatch.setattr(sources, "_LIMIT_MB", 1)
    local.answer(200, b"[" + b" " * (1024 * 1024) + b"]")
    with pytest.raises(sources.DataSourceError, match="KOSIS sent more than 1 MB") as info:
        sources.kosis("101", "DT_1B040A3", api_key=SECRET)
    assert len(local.asked) == 1 and info.value.status == 200


def test_an_answer_that_is_cut_short_is_asked_for_again(local):
    local.answer(200, b'{"observations": [', Content_Length="5000")
    local.answer(200, recorded("fred_DGS10.json"))
    assert len(sources.fred("DGS10", api_key=SECRET)) == 5
    assert len(local.asked) == 2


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
