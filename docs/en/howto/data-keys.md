# Get API keys for the data services

moniac contains its own code and nothing that belongs to a data service: no key and no
account. The World Bank answers without a key. FRED, the Bank of Korea (ECOS) and
Statistics Korea (KOSIS) identify every caller by an API key, so each person gets their
own key from the service, free of charge, and hands it to moniac. This guide covers where
the keys come from, how to set them, the errors a service can give and what moniac does
with a key.

## Which service needs a key

| Service | Function | Environment variable | Where the key comes from |
|---|---|---|---|
| FRED, Federal Reserve Bank of St. Louis | `mn.data.fred` | `FRED_API_KEY` | [fredaccount.stlouisfed.org/apikeys](https://fredaccount.stlouisfed.org/apikeys) |
| World Bank Open Data | `mn.data.worldbank` | none | no key |
| Bank of Korea ECOS | `mn.data.ecos` | `ECOS_API_KEY` | [ecos.bok.or.kr/api](https://ecos.bok.or.kr/api/) |
| Statistics Korea KOSIS | `mn.data.kosis` | `KOSIS_API_KEY` | [kosis.kr/openapi](https://kosis.kr/openapi/) |

A key belongs to the person who registered for it. Do not share one, and do not use
someone else's: a course gives every student the few minutes it takes to get their own.

## Get a key

### FRED

1. Open [fredaccount.stlouisfed.org/apikeys](https://fredaccount.stlouisfed.org/apikeys)
   and sign in. An account is free.
2. Choose **Request API Key**, say in a line what you use it for and accept the terms.
3. The page shows the key: 32 characters, lower-case letters and digits.

### Bank of Korea ECOS

1. Open [ecos.bok.or.kr/api](https://ecos.bok.or.kr/api/). The site is in Korean.
2. Choose **인증키 신청** (request a key), agree to the terms and fill in the form.
3. The site shows the key when the request is done, and your page there (마이페이지) lists
   it afterwards.

To try `mn.data.ecos` before you register, pass `api_key="sample"`. ECOS publishes this
test key, and it returns at most ten rows.

### Statistics Korea KOSIS

1. Open [kosis.kr/openapi](https://kosis.kr/openapi/) and log in. A KOSIS account is free.
2. Choose **활용신청** in the menu and fill in the application for a key (인증키 신청).
3. The site lists the key when the request is done. The same menu asks for a new key in
   place of an old one (인증키 재발급 요청).

## Give moniac the key

Set the key as an environment variable. The key then stays out of your code and your
notebooks, and every later session finds it.

On macOS and Linux, in the terminal that starts Python or Jupyter:

```bash
export FRED_API_KEY="your key"
jupyter lab
```

To keep the variable for later sessions, add the `export` line to `~/.zshrc` or
`~/.bashrc`.

On Windows, in PowerShell:

```powershell
$env:FRED_API_KEY = "your key"                                             # this window only
[Environment]::SetEnvironmentVariable("FRED_API_KEY", "your key", "User")  # kept for new windows
```

A program reads its environment when it starts. After you set a variable, start Python,
Jupyter or your editor again.

In a notebook that is already running, type the key into a prompt. `getpass` does not show
what you type and the notebook does not save it:

```python
import os
from getpass import getpass

import moniac as mn

os.environ["FRED_API_KEY"] = getpass("FRED API key: ")
gdp = mn.data.fred("GDPC1", start="2015")
```

On Google Colab, store the key under **Secrets** (the key icon in the left bar), give the
notebook access and read it from there:

```python
import os

from google.colab import userdata

import moniac as mn

os.environ["FRED_API_KEY"] = userdata.get("FRED_API_KEY")
gdp = mn.data.fred("GDPC1", start="2015")
```

Every function also takes the key as `api_key=`, which wins over the environment variable:
`mn.data.fred("GDPC1", api_key=my_key)`. Pass a variable, not the key itself. A key written
into a call is saved with the notebook or the script, goes wherever the file goes, and
appears in every traceback that shows the line.

moniac reads no `.env` file. If you keep keys in one, load it yourself before the call, for
example with `load_dotenv()` of the python-dotenv package, and list the file in
`.gitignore`.

## Check that it works

```python
import moniac as mn

mn.data.worldbank("SP.POP.TOTL", "KOR", 2020, 2023)                          # no key
mn.data.fred("GDPC1", start="2024")                                          # FRED_API_KEY
mn.data.ecos("722Y001", "M", "202401", "202412", "0101000")                  # ECOS_API_KEY
mn.data.kosis("101", "DT_1B040A3", itm_id="T20", start="2023", end="2024")   # KOSIS_API_KEY
```

Each call returns a pandas object or raises one of the errors below.
[Load statistics and calibrate a model](calibrate.md) goes on from here.

## Errors and what to do

The messages name the service. After `mn.set_lang("ko")`, or with `MONIAC_LANG=ko` in the
environment, they are in Korean; the words of a service in parentheses stay as the service
wrote them.

| Message | Class | What happened | What to do |
|---|---|---|---|
| `FRED needs an API key, and each person uses their own: set FRED_API_KEY or pass api_key= ...` | `ValueError` | moniac found no key. Nothing was sent. | Set the variable and start Python again. `"FRED_API_KEY" in os.environ` tells whether this session has it. |
| `The FRED API key holds a blank, a line break or a letter that no key has ...` | `ValueError` | The key was copied with a line break or with other text around it. Nothing was sent. | Copy the key again from the service's page. |
| `FRED did not accept the API key (...): check FRED_API_KEY or api_key=, or get a key at ...` | `mn.data.DataSourceError` | The service does not know this key: a typing mistake, the key of another service, or a key that was replaced. | Compare the key with the one on the service's page, or ask for a new one. |
| `FRED did not accept the request (...): 400 Bad Request for https://...` | `mn.data.DataSourceError` | The key is fine and the request is not, for example a series that does not exist. | Read the service's words in the parentheses and correct the code of the series. |
| `FRED answered that too many requests came in a short time (...): wait a minute and ask again` | `mn.data.DataSourceError` | Every service limits the requests of one key. | Wait, and download once and keep the result where the terms allow it. |
| `api.worldbank.org did not respond after 3 attempts (...)` | `mn.data.DataSourceError` | The service is down or slow, or this computer has no way to it. moniac waits up to 30 seconds for each attempt, so this error can take a minute and a half. | Try again later. If no service answers, check the connection, the proxy and the firewall. |
| `ECOS error: INFO-200 ...`, `KOSIS error: ...`, `World Bank returned no data for ...` | `ValueError` | The service answered that it has no such data: a wrong code, item or period. | Look the table up on the service's site and correct the arguments. |
| `KOSIS did not answer with data, perhaps because it is under maintenance: ...` | `mn.data.DataSourceError` | The service sent a page in place of data. | Try again later. |
| `FRED sent the request on to another address (...), and moniac does not follow it there ...` | `mn.data.DataSourceError` | The answer pointed to another host, and moniac does not send a key there. A service that moved answers like this, and so does a filter of your network. | Look at the host in the message. For a service that moved, upgrade moniac. For a page of your network, ask whoever runs the network. |
| `FRED sent more than 256 MB, and moniac stopped reading ...` | `mn.data.DataSourceError` | The answer is larger than any table of these services. | Ask for a shorter period or fewer rows. |

`DataSourceError` has the HTTP status of the answer in `error.status`: `400` when FRED
turns a key down, `200` when ECOS or KOSIS do, because they answer in the body, `429` for
too many requests and `None` when no answer came. A missing key and missing data are a
`ValueError`, and everything that comes from the network is a `DataSourceError`:

```python
import moniac as mn

try:
    gdp = mn.data.fred("GDPC1", start="2015")
except ValueError as error:                  # no key, or the service has no such data
    print(error)
except mn.data.DataSourceError as error:     # no answer, a refusal, a key the service does not know
    print(error.status, error)
```

KOSIS limits one request to 40,000 cells. When it says a result is too large, narrow the
period or name the items you need.

## What moniac does with a key

- It sends the key to the service that gave it and to no other address: the FRED key to
  `api.stlouisfed.org`, the ECOS key to `ecos.bok.or.kr` and the KOSIS key to `kosis.kr`,
  always over HTTPS. An answer that points to another host, or to an address without
  encryption, is refused and the key does not go there.
- It stores the key nowhere. There is no configuration file, no cache and no log; every
  call reads the environment variable or the argument again.
- It keeps the key out of what an error shows. Messages write `***` where a service
  repeats the key, in whatever form it repeats it. An error of `fred`, `ecos` or `kosis`
  carries no error of the standard library with the address of the request, and it leaves
  with a single frame of moniac. So a detailed traceback (IPython's `%xmode Verbose`,
  `pytest -l`, an error tracker) finds no variable of moniac that holds the key or the
  answer of the service.
- It collects nothing about its use. The Python code reaches the network only when you
  call a function of `mn.data` or `mn.llm`. One page makes your browser fetch a script:
  a Mermaid diagram shown as HTML (`diagram.show()`, `diagram.save("d.html")`) loads
  mermaid.js, in one exact release, from the jsDelivr CDN.

What stays with you:

- The services put the key in the address of a request. The service sees it, and so does
  a proxy that opens encrypted traffic, as some workplaces run.
- Your own code is yours to watch. A key that you write into a notebook is in the file,
  and the line appears in tracebacks, in a shared screen and in the history of a
  repository. A key passed as `api_key=` is a variable of your code, which a detailed
  traceback prints; a key in an environment variable is in no variable at all.
- If a key got out, ask the service for a new one and stop using the old one. A key
  that was pushed to a public repository stays in its history after you delete the line.

## Coming from moniac 0.1.0

- `mn.data.fred` asked for no key in 0.1.0. It read the download address of the FRED
  website, which is made for browsers and turned programs away on some days. From 0.2.0
  it reads FRED's API with your key, and without one it raises a `ValueError` that names
  the page that gives a key.
- Without a key, download the series as a CSV file from its page on the FRED site with a
  browser and read it with pandas:
  `pd.read_csv("GDPC1.csv", index_col=0, parse_dates=True)["GDPC1"]` is a Series indexed
  by date, as `mn.data.fred` returns.
- A key that ECOS or KOSIS do not accept raised a `ValueError` in 0.1.0 and raises a
  `DataSourceError` now, as it does for FRED. Code that caught `ValueError` for this case
  catches `mn.data.DataSourceError` as well.
- `DataSourceError` has `status`, and its messages exist in Korean.
- moniac no longer follows a service to another host, and it refuses a key that cannot
  be a key before it sends anything.

## Terms of the services

You accept the terms of a service when you ask for its key, and they bind you, not
moniac. Read them before you keep, publish or pass on what you downloaded.

This product uses the FRED® API but is not endorsed or certified by the Federal Reserve
Bank of St. Louis. Whoever calls `mn.data.fred` uses that API and is bound by the
[FRED® API Terms of Use](https://fred.stlouisfed.org/docs/api/terms_of_use.html), which
restrict storing and passing on what the API returns.

## The language-model functions

The functions of `mn.llm` follow the same rule: moniac ships no credentials, and each
person uses their own account with Anthropic. Install the extra with
`pip install "moniac[llm]"`, then sign in with `ant auth login` or set
`ANTHROPIC_API_KEY`. The [Python guide](../python.md) describes the functions.
