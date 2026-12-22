# 자료 서비스의 API 키 발급받기

moniac에는 moniac의 코드만 들어 있고, 자료 서비스의 키나 계정은 들어 있지 않다. 세계은행은 키 없이
응답한다. FRED, 한국은행 ECOS, 통계청 KOSIS는 요청마다 API 키로 이용자를 확인한다. 그래서 이용자가
각자 서비스에서 키를 무료로 발급받아 moniac에 넘겨야 한다. 이 문서는 키를 발급받는 곳, 키를 설정하는
방법, 서비스가 내는 오류, moniac이 키를 다루는 방식을 설명한다.

## 키가 필요한 서비스

| 서비스 | 함수 | 환경 변수 | 키를 발급받는 곳 |
|---|---|---|---|
| FRED(세인트루이스 연방준비은행) | `mn.data.fred` | `FRED_API_KEY` | [fredaccount.stlouisfed.org/apikeys](https://fredaccount.stlouisfed.org/apikeys) |
| 세계은행 공개 자료 | `mn.data.worldbank` | 없음 | 키 없음 |
| 한국은행 ECOS | `mn.data.ecos` | `ECOS_API_KEY` | [ecos.bok.or.kr/api](https://ecos.bok.or.kr/api/) |
| 통계청 KOSIS | `mn.data.kosis` | `KOSIS_API_KEY` | [kosis.kr/openapi](https://kosis.kr/openapi/) |

키는 발급받은 사람에게만 속한다. 남에게 주지 않고 남의 키를 빌리지도 않는다. 발급에는 몇 분이면
충분하므로 수업에서도 학생마다 자기 키를 발급받는다.

## 키 발급받기

### FRED

1. [fredaccount.stlouisfed.org/apikeys](https://fredaccount.stlouisfed.org/apikeys)를 열고
   로그인한다. 계정은 무료다.
2. **Request API Key**를 누르고, 용도를 한 줄 적은 뒤 약관에 동의한다.
3. 페이지에 키가 나온다. 영어 소문자와 숫자로 된 32자다.

### 한국은행 ECOS

1. [ecos.bok.or.kr/api](https://ecos.bok.or.kr/api/)를 연다.
2. **인증키 신청**을 누르고, 약관에 동의한 뒤 신청서를 작성한다.
3. 신청을 마치면 사이트에 키가 나오고, 그 뒤에는 마이페이지에서 확인할 수 있다.

가입하기 전에 `mn.data.ecos`를 시험해 보려면 `api_key="sample"`을 넘긴다. ECOS가 공개한 시험용
키이며 최대 10행을 돌려준다.

### 통계청 KOSIS

1. [kosis.kr/openapi](https://kosis.kr/openapi/)를 열고 로그인한다. KOSIS 회원 가입은 무료다.
2. 메뉴에서 **활용신청**을 골라 인증키 신청서를 작성한다.
3. 신청을 마치면 사이트에서 키를 확인할 수 있다. 키를 바꾸려면 같은 메뉴의 인증키 재발급 요청을
   이용한다.

## moniac에 키 넘기기

키는 환경 변수로 설정한다. 그러면 코드와 노트북에 키를 적지 않아도 되고, 다음 세션에서 다시 입력할
필요도 없다.

macOS와 Linux에서는 파이썬이나 Jupyter를 시작할 터미널에서 다음을 실행한다.

```bash
export FRED_API_KEY="발급받은 키"
jupyter lab
```

다음 세션에도 변수를 유지하려면 `export` 줄을 `~/.zshrc`나 `~/.bashrc`에 추가한다.

Windows에서는 PowerShell에서 다음을 실행한다.

```powershell
$env:FRED_API_KEY = "발급받은 키"                                             # 이 창에서만
[Environment]::SetEnvironmentVariable("FRED_API_KEY", "발급받은 키", "User")  # 새 창부터 계속
```

프로그램은 시작할 때 환경 변수를 읽는다. 변수를 설정한 뒤에는 파이썬, Jupyter, 편집기를 다시
시작한다.

이미 실행 중인 노트북에서는 입력 창에 키를 입력한다. `getpass`는 입력한 글자를 화면에 보여 주지 않고,
노트북에도 저장하지 않는다.

```python
import os
from getpass import getpass

import moniac as mn

os.environ["FRED_API_KEY"] = getpass("FRED API 키: ")
gdp = mn.data.fred("GDPC1", start="2015")
```

Google Colab에서는 왼쪽 막대의 열쇠 아이콘을 눌러 **보안 비밀**(Secrets)에 키를 저장하고, 노트북에
접근 권한을 준 뒤 거기서 읽는다.

```python
import os

from google.colab import userdata

import moniac as mn

os.environ["FRED_API_KEY"] = userdata.get("FRED_API_KEY")
gdp = mn.data.fred("GDPC1", start="2015")
```

모든 함수는 키를 `api_key=`로도 받고, 이 값은 환경 변수보다 우선한다.
`mn.data.fred("GDPC1", api_key=my_key)`처럼 변수를 넘기고, 키 자체를 호출문에 적지 않는다. 호출문에
적은 키는 노트북이나 스크립트와 함께 저장되어 파일이 가는 곳마다 따라간다. 그 줄을 보여 주는
트레이스백(traceback)에도 키가 나온다.

moniac은 `.env` 파일을 읽지 않는다. 키를 `.env`에 보관한다면 호출하기 전에 직접 불러온다.
python-dotenv 패키지의 `load_dotenv()`가 그런 함수다. 이 파일은 `.gitignore`에 적어 둔다.

## 동작 확인

```python
import moniac as mn

mn.data.worldbank("SP.POP.TOTL", "KOR", 2020, 2023)                          # 키 없음
mn.data.fred("GDPC1", start="2024")                                          # FRED_API_KEY
mn.data.ecos("722Y001", "M", "202401", "202412", "0101000")                  # ECOS_API_KEY
mn.data.kosis("101", "DT_1B040A3", itm_id="T20", start="2023", end="2024")   # KOSIS_API_KEY
```

호출마다 pandas 객체가 나오거나 아래 오류 가운데 하나가 난다. 이어지는 작업은
[통계 자료를 불러와 모형 보정하기](calibrate.md)에서 다룬다.

## 오류와 대처

메시지에는 서비스 이름이 들어 있다. `mn.set_lang("ko")`를 호출하거나 환경 변수 `MONIAC_LANG=ko`를
설정하면 메시지가 한국어로 나온다. 괄호 안에 든 서비스의 설명은 서비스가 보낸 그대로다.

| 메시지 | 클래스 | 일어난 일 | 대처 |
|---|---|---|---|
| `FRED API 키가 없습니다. 키는 사람마다 따로 발급받습니다. ...` | `ValueError` | moniac이 키를 찾지 못했다. 요청은 보내지 않았다. | 환경 변수를 설정하고 파이썬을 다시 시작한다. 이 세션에 변수가 있는지는 `"FRED_API_KEY" in os.environ`으로 확인한다. |
| `FRED API 키에 키가 될 수 없는 문자가 있습니다(빈칸, 줄바꿈, 한글 등). ...` | `ValueError` | 키를 복사할 때 줄바꿈이나 다른 글자가 함께 들어갔다. 요청은 보내지 않았다. | 서비스 페이지에서 키를 다시 복사한다. |
| `FRED에서 API 키를 받아들이지 않았습니다(...). 환경 변수 FRED_API_KEY나 api_key=의 값을 확인하십시오. ...` | `mn.data.DataSourceError` | 서비스에 등록되지 않은 키다. 오타가 있거나, 다른 서비스의 키이거나, 재발급으로 바뀐 옛 키다. | 서비스 페이지의 키와 비교하거나 키를 새로 발급받는다. |
| `FRED에서 요청을 받아들이지 않았습니다(...): 400 Bad Request, https://...` | `mn.data.DataSourceError` | 키는 맞고 요청이 틀렸다. 없는 시계열 코드를 요청하면 이 오류가 난다. | 괄호 안에 든 서비스의 설명을 읽고 시계열 코드를 고친다. |
| `FRED에서 짧은 시간에 요청이 너무 많았다고 응답했습니다(...). 1분쯤 기다린 뒤 다시 요청하십시오.` | `mn.data.DataSourceError` | 서비스마다 키 하나가 보낼 수 있는 요청 수를 제한한다. | 기다린다. 약관이 허용하면 한 번 받은 자료를 파일로 저장해 둔다. |
| `api.worldbank.org에서 응답이 없습니다. 3번 요청했습니다(...).` | `mn.data.DataSourceError` | 서비스가 멈췄거나 느리다. 이 컴퓨터에서 서비스로 가는 연결이 막혔을 수도 있다. moniac은 요청마다 최대 30초를 기다리므로 이 오류는 1분 30초 뒤에 날 수 있다. | 나중에 다시 시도한다. 어느 서비스도 응답하지 않으면 인터넷 연결, 프록시, 방화벽을 확인한다. |
| `ECOS 오류: INFO-200 ...`, `KOSIS 오류: ...`, `세계은행에 ... 자료가 없습니다` | `ValueError` | 서비스가 그런 자료가 없다고 응답했다. 통계표 코드, 항목, 기간 가운데 하나가 틀렸다. | 서비스 사이트에서 통계표를 찾아 인자를 고친다. |
| `KOSIS의 응답이 자료가 아닙니다. 서비스가 점검 중일 수 있습니다: ...` | `mn.data.DataSourceError` | 서비스가 자료 대신 웹 페이지를 보냈다. | 나중에 다시 시도한다. |
| `FRED에서 요청을 다른 주소(...)로 넘겼습니다. ...` | `mn.data.DataSourceError` | 응답이 다른 호스트를 가리켰고, moniac은 그곳으로 키를 보내지 않는다. 서비스가 주소를 옮겼거나 네트워크의 차단 장치가 끼어들면 이런 응답이 온다. | 메시지에 나온 호스트를 본다. 서비스가 주소를 옮겼다면 moniac을 최신 버전으로 올린다. 네트워크의 페이지라면 네트워크 관리자에게 문의한다. |
| `FRED의 응답이 256MB를 넘어 읽기를 멈췄습니다. ...` | `mn.data.DataSourceError` | 응답이 이 서비스들의 어느 통계표보다 크다. | 기간이나 행 수를 줄여 요청한다. |

`DataSourceError`의 `error.status`에는 응답의 HTTP 상태 코드가 들어 있다. FRED가 키를 거절하면
`400`이다. ECOS와 KOSIS는 거절을 본문에 적어 보내므로 `200`이다. 요청이 너무 많으면 `429`, 응답이
없으면 `None`이다. 키가 없거나 자료가 없으면 `ValueError`가 나고, 네트워크에서 생긴 문제는 모두
`DataSourceError`로 나온다.

```python
import moniac as mn

try:
    gdp = mn.data.fred("GDPC1", start="2015")
except ValueError as error:                  # 키가 없거나, 서비스에 그런 자료가 없다
    print(error)
except mn.data.DataSourceError as error:     # 응답 없음, 거절, 서비스에 등록되지 않은 키
    print(error.status, error)
```

KOSIS는 요청 한 번에 4만 셀까지만 돌려준다. 결과가 너무 크다는 오류가 나오면 기간을 줄이거나 필요한
항목만 지정한다.

## moniac이 키를 다루는 방식

- 키는 발급한 서비스에만 보낸다. FRED 키는 `api.stlouisfed.org`로, ECOS 키는 `ecos.bok.or.kr`로,
  KOSIS 키는 `kosis.kr`로 가고, 언제나 HTTPS로 보낸다. 응답이 다른 호스트나 암호화되지 않은 주소를
  가리키면 요청을 거절하고 키를 보내지 않는다.
- 키를 어디에도 저장하지 않는다. 설정 파일, 캐시, 로그가 없고, 호출할 때마다 환경 변수나 인자를 다시
  읽는다.
- 오류에 키가 드러나지 않게 한다. 서비스가 응답에 키를 되풀이하면 어떤 형태로 적혀 있든 메시지에는
  `***`로 적는다. `fred`, `ecos`, `kosis`의 오류에는 요청 주소가 든 표준 라이브러리의 오류가 붙지 않고,
  트레이스백에는 moniac의 프레임이 하나만 남는다. 그래서 지역 변수까지 출력하는 트레이스백에도 키나
  서비스의 응답이 든 moniac 변수가 없다. IPython의 `%xmode Verbose`, `pytest -l`, 오류 수집 도구가
  그런 트레이스백을 만든다.
- 사용 기록을 수집하지 않는다. 파이썬 코드는 `mn.data`나 `mn.llm`의 함수를 호출할 때만 네트워크에
  접속한다. 브라우저가 스크립트를 내려받는 화면이 하나 있다. Mermaid 다이어그램을 HTML로 볼
  때(`diagram.show()`, `diagram.save("d.html")`) jsDelivr CDN에서 버전이 고정된 mermaid.js를 불러온다.

이용자가 챙길 일은 다음과 같다.

- 세 서비스는 모두 키를 요청 주소에 넣어 보내도록 정해 두었다. 그래서 서비스가 키를 보고, 일부
  직장처럼 암호화된 통신을 열어 보는 프록시가 있으면 그 프록시도 키를 본다.
- 자기 코드는 스스로 살핀다. 노트북에 적은 키는 파일에 남고, 그 줄은 트레이스백, 공유한 화면, 저장소의
  기록에 나온다. `api_key=`로 넘긴 키는 자기 코드의 변수여서 지역 변수를 출력하는 트레이스백에 나온다.
  환경 변수에 둔 키는 어떤 변수에도 들어 있지 않다.
- 키가 새어 나갔다면 서비스에서 키를 새로 발급받고 옛 키는 더 사용하지 않는다. 공개 저장소에 올라간
  키는 그 줄을 지워도 기록에 남는다.

## moniac 0.1.0에서 올라올 때

- 0.1.0의 `mn.data.fred`는 키 없이 동작했다. 브라우저용인 FRED 웹사이트의 내려받기 주소를 읽었는데,
  이 주소가 프로그램의 요청을 거절하는 날이 있었다. 0.2.0부터는 각자의 키로 FRED의 API를 읽고, 키가
  없으면 발급 페이지를 알려 주는 `ValueError`를 낸다.
- 키가 없다면 브라우저로 FRED의 해당 자료 페이지에서 CSV 파일을 내려받아 pandas로 읽는다.
  `pd.read_csv("GDPC1.csv", index_col=0, parse_dates=True)["GDPC1"]`로 읽으면 `mn.data.fred`의
  결과처럼 날짜를 인덱스로 하는 Series가 나온다.
- ECOS나 KOSIS가 키를 받아들이지 않으면 0.1.0에서는 `ValueError`가 났다. 지금은 FRED와 마찬가지로
  `DataSourceError`가 난다. 이 경우를 `ValueError`로 잡던 코드는 `mn.data.DataSourceError`도 함께
  잡아야 한다.
- `DataSourceError`에 `status`가 생겼고, 메시지가 한국어로도 나온다.
- moniac은 서비스가 다른 호스트로 넘긴 요청을 따라가지 않는다. 키가 될 수 없는 문자열은 보내기 전에
  거절한다.

## 서비스의 이용 약관

키를 신청할 때 그 서비스의 약관에 동의한다. 약관을 지킬 사람은 키를 발급받은 이용자다. 받은 자료를
보관하거나 공개하거나 남에게 넘기기 전에 약관을 읽는다.

이 제품은 FRED® API를 사용하지만, 세인트루이스 연방준비은행은 이 제품을 보증하거나 인증하지
않았다(원문: "This product uses the FRED® API but is not endorsed or certified by the Federal Reserve Bank of St. Louis.").
`mn.data.fred`를 호출하면 [FRED® API 이용 약관](https://fred.stlouisfed.org/docs/api/terms_of_use.html)을
따라야 하고, 이 약관은 API로 받은 자료를 저장하거나 남에게 넘기는 일을 제한한다.

## 언어 모형 함수

`mn.llm`의 함수에도 같은 원칙이 적용된다. moniac에는 인증 정보가 들어 있지 않고, 각자 자기 Anthropic
계정으로 호출한다. `pip install "moniac[llm]"`으로 설치한 뒤 `ant auth login`으로 로그인하거나
`ANTHROPIC_API_KEY`를 설정한다. 함수 설명은 [파이썬 가이드](../python.md)에 있다.
