# Responses of the data services

`tests/test_data_sources.py` answers the requests of `moniac.data` with these files,
so the connectors are tested on every run without the network. The weekly network
tests (`MONIAC_NETWORK_TESTS=1`) still call the live services.

Recorded on 16 December 2026, byte for byte:

| File | Request |
|---|---|
| `ecos_722Y001_M.json` | ECOS `StatisticSearch/sample/json/kr/1/10/722Y001/M/202001/202012/0101000` (base rate, monthly) |
| `ecos_200Y102_Q.json` | ECOS `…/200Y102/Q/2020Q1/2022Q4/10111` (real GDP growth, quarterly) |
| `ecos_731Y001_D.json` | ECOS `…/731Y001/D/20200101/20200115/0000001` (won per dollar, daily) |
| `ecos_200Y101_A.json` | ECOS `…/200Y101/A/2015/2024/10101` (nominal GDP, annual) |
| `ecos_no_data.json` | ECOS `…/722Y001/M/190001/190012/0101000` (`INFO-200`, no data) |
| `ecos_invalid_key.json` | ECOS with an invalid key (`INFO-100`) |
| `kosis_invalid_key.json` | KOSIS `statisticsParameterData.do` with an invalid key (`err` 11) |
| `kosis_missing_key.json` | KOSIS `statisticsParameterData.do` without a key (`err` 10) |
| `worldbank_KOR_NY.GDP.MKTP.KD.json` | World Bank `country/KOR/indicator/NY.GDP.MKTP.KD?format=json&per_page=20000&date=2019:2025` |
| `worldbank_invalid.json` | World Bank `country/KOR/indicator/NO.SUCH.INDICATOR?format=json&per_page=20000` |

The ECOS requests used ECOS's public test key `sample`, which returns at most ten rows.

Recorded on 22 December 2026, byte for byte:

| File | Request |
|---|---|
| `fred_no_key.json` | FRED `series/observations?series_id=DGS10&file_type=json` without a key (status 400) |
| `fred_invalid_key.json` | The same request with the key of FRED's documentation, which is not registered (status 400) |

Written by hand in the service's format, because the service needs a key or did not
answer when the files were recorded; the values are illustrative:

| File | Format |
|---|---|
| `fred_DGS10.json` | FRED `series/observations?series_id=DGS10&file_type=json`, as FRED's documentation shows it: one object per day, `.` for the value on a holiday |
| `kosis_DT_1B040A3.json` | KOSIS `statisticsParameterData.do` with `jsonVD=Y`: one object per cell, `-` for a missing value |

The tests change copies of these responses to cover the other cases (a missing value,
a FRED series that comes in two requests, an empty World Bank answer); the changes are in
the tests.
