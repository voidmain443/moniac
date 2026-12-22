# 통계 자료를 불러와 모형 보정하기

관측 시계열에 맞춰 모형의 상수를 추정하고(보정), 그 결과가 자료에 얼마나 맞는지 두 기간에서 판정한다.
보정에 쓴 기간에서 한 번, 보정에서 떼어 둔 기간에서 한 번이다. 예제는 한국 인구의 로지스틱 모형이다.
세계은행 인구 자료 가운데 1960~1999년으로 보정하고, 2000~2024년으로 결과를 시험한다.

```python
import pandas as pd

import moniac as mn

mn.set_lang("ko")   # 메시지와 차트의 이름표를 한국어로
```

## 자료 받기

데이터 커넥터는 pandas 객체를 돌려준다. 세계은행은 키 없이 쓸 수 있다. FRED, 한국은행 ECOS, 통계청
KOSIS의 키는 각자 무료로 발급받는데, moniac에는 키가 들어 있지 않다.

| 출처 | 함수 | 돌려주는 값 | 키 |
|---|---|---|---|
| FRED | `mn.data.fred(series_id, start, end)` | 날짜를 인덱스로 하는 Series | `FRED_API_KEY` |
| 세계은행 | `mn.data.worldbank(indicator, country, start, end)` | 연도를 인덱스로 하는 Series | 없음 |
| 한국은행 ECOS | `mn.data.ecos(stat_code, cycle, start, end, *items)` | 기간을 인덱스로 하는 Series | `ECOS_API_KEY` |
| 통계청 KOSIS | `mn.data.kosis(org_id, tbl_id, ...)` | 통계표의 행을 담은 DataFrame | `KOSIS_API_KEY` |

```python
population = mn.data.worldbank("SP.POP.TOTL", "KOR", 1960, 2024)   # 인구(명), 연도별
gdp = mn.data.fred("GDPC1", start="1990-01-01")                      # 미국 실질 GDP, 분기별
```

키는 파이썬을 시작하기 전에 환경 변수로 설정한다. 셸에서 `export FRED_API_KEY=...`를 실행하는
식이다. 함수에 `api_key=`로 넘겨도 된다. FRED 키는
[fredaccount.stlouisfed.org/apikeys](https://fredaccount.stlouisfed.org/apikeys)에서, ECOS 키는
[ecos.bok.or.kr](https://ecos.bok.or.kr)에서, KOSIS 키는
[kosis.kr/openapi](https://kosis.kr/openapi/)에서 받는다. 처음 시험할 때는 ECOS에
`api_key="sample"`을 줘도 되는데, 이 키로는 최대 10행만 받는다.

```python
base_rate = mn.data.ecos("722Y001", "M", "202001", "202412", "0101000")  # 한국은행 기준금리, 월별

rows = mn.data.kosis("101", "DT_1B040A3", itm_id="T20", start="2015", end="2024")
national = rows[rows["C1_NM"] == "전국"].set_index("PRD_DE")["DT"]       # 주민등록 인구
national.index = national.index.astype(int)
```

KOSIS 통계표는 표마다 구성이 많이 달라서 `kosis`는 받은 행을 그대로 돌려준다. `PRD_DE`는 기간,
`DT`는 값이고, `C1_NM`, `C2_NM` 같은 열에 분류 이름이 들어 있다. 위 예처럼 필요한 행을 골라 기간을
인덱스로 삼으면 된다. 서비스가 응답하지 않으면 세 번 시도한 뒤 `mn.data.DataSourceError`를 낸다.
등록되지 않은 키를 보냈을 때처럼 서비스가 요청을 거절하면 다시 시도하지 않고 바로 이 오류를 낸다.
이때 메시지에는 서비스의 설명이 들어가고, HTTP 상태 코드는 `error.status`에 있다.

FRED 키가 없으면 브라우저로 FRED의 해당 자료 페이지에서 CSV 파일을 내려받아 pandas로 읽는다.
`pd.read_csv("GDPC1.csv", index_col=0, parse_dates=True)["GDPC1"]`로 읽으면 `mn.data.fred`의 결과처럼
날짜를 인덱스로 하는 Series가 나온다.

이 제품은 FRED® API를 사용하지만, 세인트루이스 연방준비은행은 이 제품을 보증하거나 인증하지
않았다(원문: "This product uses the FRED® API but is not endorsed or certified by the Federal Reserve Bank of St. Louis."). `mn.data.fred`를 호출하면
[FRED® API 이용 약관](https://fred.stlouisfed.org/docs/api/terms_of_use.html)을 따라야 한다. 자료 서비스마다 이용 약관이 있고, FRED의 약관은
API로 받은 자료를 저장하거나 남에게 넘기는 일을 제한한다. 받은 자료를 보관하거나 공유하기 전에 그
서비스의 약관을 읽는다.

받은 자료는 약관이 허용하는 범위에서 파일로 저장해 둔다. 그러면 인터넷 없이도 분석을 다시 실행할
수 있고, 다음에 실행해도 같은 숫자가 나온다.
`population.rename("population").to_csv("korea_population.csv")`처럼 저장하면 된다. 저장소의
`examples/data/`에 세계은행 자료를 이렇게 저장한 파일이 있고, 아래 예제는 모두 이 파일을 읽는다.

## 자료를 모형의 시간에 맞추기

`calibrate`는 시간을 인덱스로 하는 DataFrame을 받는다. 모형 변수와 이름이 같은 열이 보정 대상이
되고, 이름이 다르면 `targets={"population": "pop_total"}`처럼 변수와 열을 짝지어 준다. 인덱스는 모형
시간의 숫자이거나 날짜다. 날짜는 소수 연도로 바뀌므로(2020년 7월 1일은 약 2020.5) 날짜가 붙은 자료에
맞출 모형은 연 단위로 실행한다.

```python
data = pd.read_csv("examples/data/korea_population.csv", index_col="year")
fit_years = data.loc[:1999]      # 1960~1999년으로 보정
test_years = data.loc[2000:]     # 2000~2024년은 시험용으로 남겨 둔다
```

실행 기간은 자료의 기간을 모두 덮도록 잡는다. `calibrate`는 자료의 각 시점을 같은 시점의 실행 값과 비교하는데,
실행 시작 전이나 종료 뒤의 자료는 추정에서 빼고 뺀 자료의 개수를 경고로 알린다.

## 모형 만들기

```python
korea = mn.Model("korea", start=1960, stop=2024, dt=0.25, time_unit="year")
initial = korea.const("initial_population", 25e6, unit="people")
rate = korea.const("growth_rate", 0.03, unit="1/year")
capacity = korea.const("capacity", 55e6, unit="people")
people = korea.stock("population", initial, unit="people")
korea.flow(
    "net_growth", rate * people * (1 - people / capacity), target=people, unit="people/year"
)
korea.check()                    # 보정 전에 []인지 확인한다: 단위와 구조에 문제가 없다
```

저량의 이름이 자료의 열 이름과 같은 `population`이므로 이 저량이 보정 대상이다.

## 보정하기

추정할 상수마다 범위 `(하한, 상한)`을 준다. 탐색을 시작할 값까지 정하려면 `(하한, 상한, 출발점)`으로 쓴다.

```python
fit = mn.calibrate(
    korea, fit_years, {rate: (0.005, 0.1), capacity: (30e6, 100e6), initial: (20e6, 30e6)}
)
fit                  # <Calibration ok (least_squares, 41 runs): growth_rate=0.0516571, ...>
fit.success          # 최적화가 수렴했으면 True
fit.params           # 추정값
fit.plot()           # 보정한 실행과 자료
```

기본 방법인 `least_squares`는 모형에 적힌 값에서 출발하는 빠른 국소 탐색이다. 그 값이 답에서
멀다면 `method="differential_evolution"`으로 범위 전체를 탐색한다. 이 방법은 한 세대의 후보를 앙상블
하나로 실행하고, 가장 좋은 후보를 국소 탐색으로 다듬는다. 이 예에서는 실행 횟수가 41번에서 약
4,000번으로 늘지만 추정값은 같다. 보정 대상이 여럿이면 대상마다 오차를 자료의 표준편차로 나눠, 크기가
다른 시계열을 같은 비중으로 다룬다. 비중은 `weights={"population": 2}`로 바꾸고, 이 조정은
`normalize=False`로 끈다.

## 적합도 통계량 읽기

`fit.stats`에는 보정 대상마다 행이 하나 있다.

```python
fit.stats.round(4)
```

| 열 | 뜻 |
|---|---|
| `n` | 비교한 자료의 개수 |
| `rmse`, `mae` | 평균 제곱근 오차와 평균 절대 오차. 단위는 변수의 단위 |
| `mape` | 평균 절대 백분율 오차(%) |
| `bias` | 실행의 평균에서 자료의 평균을 뺀 값 |
| `r`, `R2` | 상관계수, 그리고 자료의 분산 가운데 실행이 설명하는 비율 |
| `theil_u` | 타일 불일치 계수. 0이면 완전히 일치 |
| `UM`, `US`, `UC` | 평균 제곱 오차 가운데 평균의 차이, 분산의 차이, 공분산의 차이에서 생긴 비율. 셋을 더하면 1 |

마지막 세 열은 타일 통계량의 분해다. Sterman(1984)은 시스템 다이내믹스 모형이 과거 자료를 얼마나
재현하는지 판정할 때 이 분해를 쓰자고 제안했다. `UM`이 크면 실행이 평균적으로 어긋나 있으므로, 수준을
옮기는 매개변수나 구조를 먼저 의심한다. `US`가 크면 실행의 변동이 자료보다 크거나 작다. 추세가 너무
가파르거나 순환의 진폭이 틀린 경우다. 오차가 작고 대부분이 `UC`에 있으면 실행은 자료를 따라가고
있고, 남은 오차는 모형이 재현하려 하지 않는 시점별 잡음이다.

1960~1999년에서는 잘 맞는다. 평균 절대 백분율 오차는 약 0.3%이고 R²는 0.999를 넘는다. 오차를
나눠 보면 거의 전부가 `UC`이므로 체계적인 어긋남은 없다.

## 떼어 둔 기간으로 시험하기

`fit.model`은 추정값을 넣은 모형의 사본이다. 이 모형을 전체 기간으로 실행해 보정에 쓰지 않은 연도와
비교한다.

```python
run = fit.model.run()
run.sd.fit(test_years).round(4)            # 2000~2024년의 같은 통계량
```

보정 기간 밖에서도 백분율 오차는 약 1.3%로 작지만, 오차의 구성은 달라졌다. 약 80%가 평균의
차이(`UM`)다. 보정한 실행은 2000년부터 2024년까지 해마다 자료보다 낮고, 차이는 최대 120만 명이다.
1960~1999년에 맞춘 로지스틱 곡선이 실제 인구보다 일찍 평평해지기 때문이다. 보정 기간 안에서는 잘
맞는데 밖에서 한쪽으로 치우친다면 최적화가 아니라 구조를 다시 봐야 한다. 이 모형은 성장률과 수용
한계를 상수로 두었지만, 그사이 출산율과 기대수명은 크게 바뀌었다.

`mn.fit_table(run, data)`는 어떤 실행과 자료로든 같은 표를 만든다. 보정한 모형은
`fit.model.save("korea_population.md")`로 모형 파일에 남긴다.

## 날짜가 붙은 자료

FRED처럼 날짜를 인덱스로 하는 자료는 따로 바꾸지 않아도 된다. 아래 미국 실질 GDP 모형은 1990년부터
연 단위로 실행하고, 분기 날짜는 1990.0, 1990.25 같은 값이 된다.

```python
gdp = mn.data.fred("GDPC1", start="1990-01-01", end="2019-12-31")  # 2017년 불변 달러, 10억 달러

us = mn.Model("us_gdp", start=1990, stop=2020, dt=0.25, time_unit="year")
growth = us.const("growth_rate", 0.02, unit="1/year")
start_level = us.const("initial_gdp", 9000, unit="billion_dollars")
output = us.stock("gdp", start_level, unit="billion_dollars")
us.flow("gdp_growth", growth * output, target=output, unit="billion_dollars/year")

us_fit = mn.calibrate(
    us, gdp.rename("gdp").to_frame(), {growth: (0, 0.1), start_level: (5000, 15000)}
)
us_fit.stats
```

실행이 2019년 마지막 분기 뒤인 2020년에 끝나므로 모든 자료가 실행 기간 안에 들어간다.

## 참고문헌

Sterman, J. D. (1984). Appropriate summary statistics for evaluating the historical fit of
system dynamics models. *Dynamica*, 10(2), 51–66.

[파이썬 가이드](../python.md)는 `calibrate`를 `optimize`, `backcast`와 함께 다루고,
[실습 가이드](../guides.md)의 실습 3은 보정한 모형으로 정책을 비교한다.
