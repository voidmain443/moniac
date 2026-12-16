"""The data connectors without the network: recorded responses of FRED, the World Bank,
ECOS and KOSIS stand in for the services (see tests/data/responses/README.md), so period
parsing, missing values and error payloads are tested on every run."""

import io
import json
import urllib.error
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
    monkeypatch.delenv("ECOS_API_KEY", raising=False)
    monkeypatch.delenv("KOSIS_API_KEY", raising=False)
    return fake


def http_error(code: int) -> urllib.error.HTTPError:
    return urllib.error.HTTPError("https://example.org/", code, "Reason", {}, None)


# FRED


def test_fred_reads_the_csv_and_drops_missing_days(web):
    web.answer("fred.stlouisfed.org", recorded("fred_DGS10.csv"))
    s = sources.fred("DGS10")
    assert web.urls == ["https://fred.stlouisfed.org/graph/fredgraph.csv?id=DGS10"]
    assert web.requests[0].get_header("User-agent").startswith("moniac/")
    assert s.name == "DGS10" and s.index.name == "date"
    assert isinstance(s.index, pd.DatetimeIndex)
    assert pd.Timestamp("2020-01-01") not in s.index  # New Year's Day has no value
    assert s.to_dict() == {
        pd.Timestamp("2019-12-31"): 1.92,
        pd.Timestamp("2020-01-02"): 1.88,
        pd.Timestamp("2020-01-03"): 1.80,
        pd.Timestamp("2020-01-06"): 1.81,
        pd.Timestamp("2020-01-07"): 1.83,
    }


def test_fred_start_and_end_select_dates(web):
    web.answer("fred", recorded("fred_DGS10.csv"))
    s = sources.fred("DGS10", start="2020-01-02", end="2020-01-06")
    assert list(s.index.strftime("%Y-%m-%d")) == ["2020-01-02", "2020-01-03", "2020-01-06"]


def test_fred_reads_the_older_format_with_dots(web):
    # FRED used to write DATE and VALUE as the headers and "." for a missing value
    web.answer("fred", b"DATE,VALUE\n2020-01-01,.\n2020-01-02,1.88\n")
    s = sources.fred("DGS 10")
    assert web.urls[0].endswith("id=DGS%2010")
    assert s.name == "DGS 10" and s.tolist() == [1.88]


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
    web.answer("fred", http_error(503), TimeoutError("timed out"), recorded("fred_DGS10.csv"))
    assert len(sources.fred("DGS10")) == 5
    assert len(web.requests) == 3 and web.sleeps == [1.5, 3.0]


def test_a_service_that_never_answers_raises_after_three_attempts(web):
    web.answer("ecos", urllib.error.URLError("Name or service not known"))
    with pytest.raises(sources.DataSourceError) as info:
        sources.ecos("722Y001", "M", "202001", "202012", api_key="SECRET")
    message = str(info.value)
    assert "ecos.bok.or.kr did not respond after 3 attempts" in message
    assert "Name or service not known" in message and "SECRET" not in message
    assert len(web.requests) == 3 and web.sleeps == [1.5, 3.0, 4.5]
    assert isinstance(info.value, ConnectionError)


def test_client_errors_are_not_retried(web):
    web.answer("worldbank", http_error(404))
    with pytest.raises(sources.DataSourceError, match="404 Reason: https://api.worldbank.org"):
        sources.worldbank("NY.GDP.MKTP.KD")
    assert len(web.requests) == 1 and web.sleeps == []
