"""Run the SDXorg test models with moniac and report where it agrees.

    python scripts/conformance.py               # run every model; exit 1 on a regression
    python scripts/conformance.py --write       # also rewrite the report pages and the baseline
    python scripts/conformance.py -k delay -v   # only paths that contain "delay", one line each

The models come from https://github.com/SDXorg/test-models (MIT licence) at the commit
``PIN``. They are downloaded once into a cache outside the repository:
``$MONIAC_TEST_MODELS`` if it is set, ``~/.cache/moniac/test-models`` otherwise. No file of
that repository is copied into this one.

Every ``.mdl`` file is read with :func:`moniac.read_vensim` and every XMILE file
(``.xmile``, ``.stmx``, ``.itmx``) with :func:`moniac.read_xmile` and ``strict=True``; each
is run with its own time settings and compared with the folder's canonical output
(``output.csv`` or ``output.tab``) at every time the reference lists. A value agrees when

    |moniac - reference| <= rtol * |reference| + atol

with ``rtol = 1e-6`` (wider for the models in ``TOLERANCES``, each with its reason) and
``atol`` the larger of half a unit in the last digit the reference prints and ``rtol``
times the largest magnitude in that column, so values near zero are judged on the
column's scale. The ``random`` folder holds statistics of random functions; moniac's
draws are compared with them (``RANDOM_SAMPLES`` draws, five standard errors).

``scripts/conformance_baseline.json`` lists the models that passed when the report was
last written. A run exits with status 1 when one of them no longer passes, so the weekly
workflow catches regressions; ``--write`` records the new state after a deliberate change.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import os
import re
import shutil
import sys
import tarfile
import tempfile
import urllib.parse
import urllib.request
import warnings
from dataclasses import asdict, dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import numpy as np  # noqa: E402

import moniac as mn  # noqa: E402
from moniac.core import functions as F  # noqa: E402

REPO = "SDXorg/test-models"
PIN = "21aab02739dc5187bc9564e4d3de14e575905d2f"  # master on 2025-03-14
ARCHIVE = f"https://codeload.github.com/{REPO}/tar.gz/{PIN}"
BROWSE = f"https://github.com/{REPO}/tree/{PIN}/"
BLOB = f"https://github.com/{REPO}/blob/{PIN}/"
BASELINE = ROOT / "scripts" / "conformance_baseline.json"
PAGES = {
    "en": ROOT / "docs" / "en" / "conformance.md",
    "ko": ROOT / "docs" / "ko" / "conformance.md",
}

# The archive at PIN has about 10 MB and 67 MB unpacked: more is not that archive.
MAX_DOWNLOAD = 100_000_000
MAX_UNPACKED = 500_000_000
MAX_MEMBERS = 20_000

RTOL = 1e-6
RANDOM_SAMPLES = 200_000
# Columns that describe the run rather than the model.
CONTROL_COLUMNS = {"time", "initial_time", "final_time", "time_step", "saveper"}
XMILE_SUFFIXES = {".xmile", ".stmx", ".itmx"}

PASSED = "passed"
DIFFERS = "differs"
UNSUPPORTED = "not supported"
NO_REFERENCE = "no reference"
NO_MODEL = "no model"
STATUSES = (PASSED, DIFFERS, UNSUPPORTED, NO_REFERENCE, NO_MODEL)


# --------------------------------------------------------------------------
# what we know about the differences
# --------------------------------------------------------------------------

BUG = "bug"
SEMANTIC = "semantic"
TOOLS = "tools"
KINDS = {
    BUG: {"en": "moniac bug", "ko": "moniac 버그"},
    SEMANTIC: {"en": "semantic choice", "ko": "정의의 차이"},
    TOOLS: {"en": "difference between tools", "ko": "도구 간 차이"},
}


@dataclass(frozen=True)
class Note:
    """Why a model differs (or why it is not supported), in both languages."""

    kind: str
    en: str
    ko: str
    rules: tuple[str, ...] = ()


# Candidate rules for the specification (T51): choices a definition of moniac has to make.
RULES: dict[str, dict[str, str]] = {
    "modulo": {
        "en": "`MODULO(a, b)` with a negative `a`. moniac returns the floored remainder, "
        "which has the sign of `b` (`MODULO(-9.1, 3)` is 2.9), as Python's `%` does. "
        "Vensim keeps the sign of `a` (−0.1), as C's `fmod` does. Both truncate "
        "`INTEGER` toward zero, so in moniac `a = b·INTEGER(a/b) + MODULO(a, b)` fails "
        "for negative `a`.",
        "ko": "`a`가 음수일 때의 `MODULO(a, b)`. moniac은 파이썬의 `%`처럼 내림 나머지를 "
        "돌려주므로 결과의 부호가 `b`를 따른다(`MODULO(-9.1, 3)`은 2.9). Vensim은 C의 "
        "`fmod`처럼 `a`의 부호를 유지한다(−0.1). 두 도구 모두 `INTEGER`는 0 쪽으로 버리므로, "
        "moniac에서는 `a`가 음수일 때 `a = b·INTEGER(a/b) + MODULO(a, b)`가 성립하지 않는다.",
    },
    "delay_fixed": {
        "en": "`DELAY_FIXED` with a delay that is not a whole number of time steps, or that "
        "changes during the run. Vensim reads the delay time once, at the start, and rounds "
        "it to whole time steps (0.5, 1.2, 1.5 and 3.7 become 1, 1, 2 and 4 steps at dt 1). "
        "moniac reads it again at every step and interpolates linearly between the stored "
        "inputs. With a delay of zero both return the input of the previous step.",
        "ko": "지연 시간이 타임스텝의 정수배가 아니거나 실행 중에 바뀌는 `DELAY_FIXED`. "
        "Vensim은 지연 시간을 시작할 때 한 번만 읽고 타임스텝의 정수배로 반올림한다"
        "(dt가 1이면 0.5, 1.2, 1.5, 3.7이 각각 1, 1, 2, 4간격이 된다). moniac은 매 간격마다 "
        "지연 시간을 다시 읽고, 저장한 입력값 사이를 선형 보간한다. 지연 시간이 0이면 두 "
        "도구 모두 한 간격 전의 입력값을 돌려준다.",
    },
    "random_normal": {
        "en": "`RANDOM_NORMAL(lo, hi, mean, sd)`. Vensim draws from the normal distribution "
        "truncated to `[lo, hi]`. moniac clips draws outside the range to `lo` or `hi`, "
        "which puts probability on the bounds and moves the mean: for "
        "`RANDOM NORMAL(-100, 10, 5, 5)` the mean is 3.56 in Vensim and 4.58 in moniac. "
        "The other distributions with bounds, such as `RANDOM_EXPONENTIAL`, clip in the "
        "same way.",
        "ko": "`RANDOM_NORMAL(lo, hi, mean, sd)`. Vensim은 `[lo, hi]`에서 잘린 정규분포에서 "
        "값을 뽑는다. moniac은 범위를 벗어난 값을 `lo`나 `hi`로 바꾸므로 양 끝에 확률이 "
        "몰리고 평균이 달라진다. `RANDOM NORMAL(-100, 10, 5, 5)`의 평균은 Vensim에서 "
        "3.56이고 moniac에서 4.58이다. `RANDOM_EXPONENTIAL`처럼 경계가 있는 다른 분포도 "
        "같은 방식으로 값을 바꾼다.",
    },
    "pulse_train_interval": {
        "en": "`PULSE_TRAIN` with an interval of zero or less. moniac now gives one pulse, the "
        "same as `PULSE(start, width)`, as the `Query_file` reference does; before this check "
        "it gave no pulse at all. For a positive interval moniac cuts the last pulse at `end`. "
        "Whether `end` should only stop new pulses from starting was not checked here.",
        "ko": "반복 간격이 0 이하인 `PULSE_TRAIN`. 이제 moniac은 `Query_file`의 기준 결과처럼 "
        "`PULSE(start, width)`와 같은 펄스를 한 번 낸다. 이 점검 전에는 펄스가 전혀 나오지 "
        "않았다. 반복 간격이 양수이면 moniac은 마지막 펄스를 `end`에서 끊는다. `end`가 새 "
        "펄스의 시작만 막아야 하는지는 여기서 확인하지 않았다.",
    },
    "zero_delay": {
        "en": "Smoothing and material delays (`SMOOTH`, `DELAY1`, `DELAY3`, `DELAYN` and their "
        "forms) with a delay time of zero or less. moniac divides by the delay time, so zero "
        "gives non-finite values with a `SimulationWarning` and a negative time makes the "
        "output run away. A rule could reject these values or define them as no delay.",
        "ko": "지연 시간이 0 이하인 평활과 물질 지연(`SMOOTH`, `DELAY1`, `DELAY3`, `DELAYN`과 그 "
        "변형). moniac은 지연 시간으로 나누므로 0이면 `SimulationWarning`과 함께 유한하지 않은 "
        "값이 나오고, 음수이면 출력이 발산한다. 이런 값을 오류로 거부할지, 지연 없음으로 "
        "정의할지 규칙이 필요하다.",
    },
    "step_timing": {
        "en": "`STEP`, `PULSE` and `PULSE_TRAIN` switch at the first step whose time is past "
        "the start minus half a step (`time + dt/2 > start`), so a start between two steps "
        "goes to the nearer step and a pulse lasts at least one step. `RAMP` starts strictly "
        "after `start`.",
        "ko": "`STEP`, `PULSE`, `PULSE_TRAIN`은 `time + dt/2 > start`가 처음 참이 되는 간격에서 "
        "바뀐다. 그래서 시작 시각이 두 간격 사이에 있으면 가까운 간격에서 바뀌고, 펄스는 "
        "적어도 한 간격 동안 이어진다. `RAMP`는 `start`를 지난 뒤부터 오른다.",
    },
    "round_half": {
        "en": "`ROUND` of a value halfway between two integers. moniac uses NumPy's rule, "
        "round half to even (`ROUND(2.5)` is 2, `ROUND(3.5)` is 4). Other tools were not "
        "compared here.",
        "ko": "두 정수의 한가운데 있는 값의 `ROUND`. moniac은 NumPy 규칙대로 짝수 쪽으로 "
        "반올림한다(`ROUND(2.5)`는 2, `ROUND(3.5)`는 4). 다른 도구와는 비교하지 않았다.",
    },
    "npv": {
        "en": "`NPV(stream, rate, init, factor)` discounts with `df' = -rate·df`, which Euler "
        "turns into `(1 - rate·dt)^n` at step `n`, and adds `stream·df·factor` from the first "
        "step. Tools that compound per step use `(1 + rate·dt)^-n` instead; the two agree as "
        "`dt` goes to zero. Other tools were not compared here.",
        "ko": "`NPV(stream, rate, init, factor)`는 `df' = -rate·df`로 할인한다. 오일러 방법에서는 "
        "`n`번째 간격의 할인 계수가 `(1 - rate·dt)^n`이 되고, 첫 간격부터 `stream·df·factor`를 "
        "더한다. 간격마다 복리로 할인하는 도구는 `(1 + rate·dt)^-n`을 쓰며, 둘은 `dt`가 0에 "
        "가까워지면 같아진다. 다른 도구와는 비교하지 않았다.",
    },
    "random_steps": {
        "en": "Random functions draw once per time step, so a run with a smaller `dt` draws "
        "more numbers, and every call site keeps its draw for the whole step (the stages of "
        "`rk2` and `rk4` reuse it). `PINK_NOISE` scales its white noise so that its standard "
        "deviation is `sd` at any `dt` under Euler.",
        "ko": "확률 함수는 타임스텝마다 값을 한 번 뽑는다. 그래서 `dt`가 작을수록 더 많은 수를 "
        "뽑고, 같은 호출 위치는 그 간격 동안 같은 값을 쓴다(`rk2`, `rk4`의 중간 단계도 같은 값을 "
        "쓴다). `PINK_NOISE`는 오일러 방법에서 어떤 `dt`로 실행해도 표준편차가 `sd`가 되도록 "
        "백색잡음의 크기를 조정한다.",
    },
    "control_expressions": {
        "en": "Time settings given by an expression (`FINAL TIME = IF THEN ELSE(...)`). A "
        "specification has to say whether the start, stop, time step and save period may "
        "change during a run. moniac fixes them before the run.",
        "ko": "식으로 정한 시간 설정(`FINAL TIME = IF THEN ELSE(...)`). 시작 시각, 종료 시각, "
        "타임스텝, 저장 간격이 실행 중에 바뀔 수 있는지 명세가 정해야 한다. moniac은 실행 "
        "전에 이 값들을 고정한다.",
    },
}

NOTES: dict[str, Note] = {
    "tests/rounding/test_rounding.mdl": Note(
        SEMANTIC,
        "`MODULO` of a negative number: Vensim keeps the dividend's sign, moniac the "
        "divisor's. `INTEGER` agrees. The same holds for every `MODULO`, `INTEGER`, "
        "`QUANTUM` and `ZIDZ` column of `tests/subscripted_round` when its subscripts are "
        "written out by hand (Vensim 7.3.4, double precision): only `MODULO` of negative "
        "numbers differs.",
        "음수의 `MODULO`: Vensim은 나뉘는 수의 부호를, moniac은 나누는 수의 부호를 따른다. "
        "`INTEGER`는 일치한다. `tests/subscripted_round`의 첨자를 손으로 풀어 써서 비교해도 "
        "(Vensim 7.3.4, 배정밀도) `MODULO`, `INTEGER`, `QUANTUM`, `ZIDZ` 열 가운데 음수의 "
        "`MODULO`만 다르다.",
        ("modulo",),
    ),
    "tests/delay_fixed/test_delay_fixed.mdl": Note(
        SEMANTIC,
        "Vensim fixes the delay time at its initial value and rounds it to whole time steps; "
        "moniac interpolates and re-reads a delay time that changes (`DT2 = DELAY FIXED(x, "
        "Time/2, 4)`). Delays that are whole numbers of steps agree.",
        "Vensim은 지연 시간을 초기값으로 고정하고 타임스텝의 정수배로 반올림한다. moniac은 보간하며, "
        "바뀌는 지연 시간(`DT2 = DELAY FIXED(x, Time/2, 4)`)을 매번 다시 읽는다. 지연 시간이 "
        "간격의 정수배인 열은 일치한다.",
        ("delay_fixed",),
    ),
    "tests/exp/test_exp.mdl": Note(
        TOOLS,
        "The reference comes from Vensim 6.3 for Mac, which computes in single precision; "
        "moniac computes in double precision. Adding 0.1 ninety-five times in single "
        "precision gives 4.4999957, and `exp` of that is 90.0167, the reference value; in "
        "double precision the result is 90.0171.",
        "기준 결과는 단정밀도로 계산하는 Vensim 6.3 for Mac에서 나왔고, moniac은 배정밀도로 "
        "계산한다. 0.1을 단정밀도로 95번 더하면 4.4999957이 된다. 이 값의 `exp`가 기준 "
        "결과의 90.0167이고, 배정밀도로 계산한 값은 90.0171이다.",
    ),
    "tests/lookups_with_expr/test_lookups_with_expr.mdl": Note(
        TOOLS,
        "The reference comes from Vensim PLE 7.1, which computes in single precision. The "
        "largest difference, 3.7e-6, is the size of single-precision rounding.",
        "기준 결과는 단정밀도로 계산하는 Vensim PLE 7.1에서 나왔다. 가장 큰 차이인 3.7e-6은 "
        "단정밀도 반올림 오차 수준이다.",
    ),
    "samples/SIR/SIR.mdl": Note(
        TOOLS,
        "The reference comes from Vensim 6.3 for Mac, as in `tests/exp`. The largest "
        "difference, 5.8e-6, is the size of single-precision rounding.",
        "기준 결과는 `tests/exp`와 같이 Vensim 6.3 for Mac에서 나왔다. 가장 큰 차이인 5.8e-6은 "
        "단정밀도 반올림 오차 수준이다.",
    ),
    "samples/Roessler_Chaos/roessler_chaos.mdl": Note(
        TOOLS,
        "The reference was computed in single precision: an Euler run of the same equations "
        "in 32-bit floats reproduces every printed digit up to time 100. The system is "
        "chaotic, so the double-precision run drifts away from it after about time 30.",
        "기준 결과는 단정밀도로 계산됐다. 같은 방정식을 32비트 부동소수점으로 오일러 방법으로 "
        "풀면 시각 100까지 출력된 자릿수가 모두 일치한다. 이 계는 혼돈계여서 배정밀도 실행은 "
        "시각 30 무렵부터 기준 결과에서 멀어진다.",
    ),
    "samples/Query_file/Query_file.mdl": Note(
        TOOLS,
        "`kWhPerStovePerDay` is `RANDOM UNIFORM`, and no two tools share random streams, so "
        "it and the variables that depend on it differ. The check also found a moniac bug, "
        "fixed in this change: `PULSE TRAIN` with an interval of 0 gave no pulse at all. "
        "The tool that produced the reference is not recorded.",
        "`kWhPerStovePerDay`는 `RANDOM UNIFORM`인데, 난수열은 도구마다 다르므로 이 변수와 이 "
        "변수에 의존하는 변수가 다르다. 이 점검에서 moniac 버그도 하나 찾아 이번 변경에서 "
        "고쳤다. 반복 간격이 0인 `PULSE TRAIN`이 펄스를 전혀 내지 않았다. 기준 결과를 만든 "
        "도구는 기록돼 있지 않다.",
        ("pulse_train_interval", "random_steps"),
    ),
    "random/random_exponential/": Note(
        SEMANTIC,
        "Vensim truncates the exponential distribution at the bounds; moniac clips "
        "([FN-RAND-5](spec/functions.md#FN-RAND-5)). The draws agree where the bounds are "
        "far from the distribution: `RANDOM EXPONENTIAL(0, 10000, 0, 1)` and "
        "`RANDOM EXPONENTIAL(0, 100, 2, 0.5)` have the mean and the variance of the "
        "reference. For `RANDOM EXPONENTIAL(2, 100, 0, 1)` the mean is 3 in Vensim and "
        "2.14 in moniac, where 86% of the draws lie on the lower bound.",
        "Vensim은 지수분포를 범위에서 자르고, moniac은 범위 밖의 값을 경계값으로 바꾼다"
        "([FN-RAND-5](spec/functions.md#FN-RAND-5)). 경계가 분포에서 멀면 두 결과는 일치한다. "
        "`RANDOM EXPONENTIAL(0, 10000, 0, 1)`과 `RANDOM EXPONENTIAL(0, 100, 2, 0.5)`의 평균과 "
        "분산은 기준과 같다. `RANDOM EXPONENTIAL(2, 100, 0, 1)`의 평균은 Vensim에서 3이고 "
        "moniac에서 2.14다. moniac에서는 뽑은 값의 86%가 아래쪽 경계값이다.",
        ("random_normal",),
    ),
    "random/random_normal/": Note(
        SEMANTIC,
        "Vensim truncates the normal distribution at the bounds; moniac clips. The draws "
        "agree where the bounds are far from the mean. Checked against the 500,000 Vensim "
        "PLE 10.1.4 draws in `normal_vensim.tab`: 3 of them lie on a bound, against 15.8% "
        "of moniac's for `RANDOM NORMAL(-100, 10, 5, 5)`.",
        "Vensim은 정규분포를 범위에서 자르고, moniac은 범위 밖의 값을 경계값으로 바꾼다. 경계가 "
        "평균에서 멀면 두 결과는 일치한다. `normal_vensim.tab`에는 Vensim PLE 10.1.4로 "
        "`RANDOM NORMAL(-100, 10, 5, 5)`를 50만 번 뽑은 표본이 있다. 그 가운데 경계값 10과 "
        "같은 표본은 3개뿐이지만, moniac에서는 15.8%가 경계값이다.",
        ("random_normal",),
    ),
}

_SINGLE_PRECISION = Note(
    TOOLS,
    "The reference was computed in single precision: a stock that grows by 0.1 a step "
    "reads 8.95002 where the double-precision sum is 8.95. The largest difference, "
    "5.3e-6, is the size of single-precision rounding.",
    "기준 결과는 단정밀도로 계산됐다. 한 스텝에 0.1씩 느는 저량이 배정밀도 합 8.95 대신 "
    "8.95002로 적혀 있다. 가장 큰 차이인 5.3e-6은 단정밀도 반올림 오차 수준이다.",
)
for _path in (
    "tests/subscript_2d_arrays/test_subscript_2d_arrays.mdl",
    "tests/subscript_3d_arrays/test_subscript_3d_arrays.mdl",
    "tests/subscript_individually_defined_1_of_2d_arrays/"
    "subscript_individually_defined_1_of_2d_arrays.mdl",
    "tests/subscript_individually_defined_stocks/test_subscript_individually_defined_stocks.mdl",
    "tests/subscripted_trend/test_subscripted_trend.mdl",
):
    NOTES[_path] = _SINGLE_PRECISION
NOTES["tests/subscripted_round/test_subscripted_round.mdl"] = Note(
    SEMANTIC,
    "As in `tests/rounding`: `MODULO` of a negative number keeps the dividend's sign in "
    "Vensim and the divisor's in moniac. Every other column agrees.",
    "`tests/rounding`과 같다. 음수의 `MODULO`가 Vensim에서는 나뉘는 수의 부호를, moniac에서는 "
    "나누는 수의 부호를 따른다. 다른 열은 모두 일치한다.",
    ("modulo",),
)
NOTES["tests/data_from_other_model/model_to_generate_data.mdl"] = Note(
    TOOLS,
    "The output file of the folder belongs to its other model, "
    "`test_data_from_other_model.mdl`, which reads this model's run as data. The two "
    "models share the name `conflict var` and nothing else that the file lists.",
    "이 폴더의 결과 파일은 다른 모형 `test_data_from_other_model.mdl`의 것이다. 그 모형은 이 "
    "모형의 실행 결과를 데이터로 읽는다. 두 모형에 함께 있는 이름은 `conflict var`뿐이다.",
)

# The XMILE files of a folder are translations of its Vensim model, so most notes hold for
# them as well.
for _mdl, _others in {
    "tests/exp/test_exp.mdl": ("tests/exp/test_exp.stmx", "tests/exp/test_exp.xmile"),
    "samples/SIR/SIR.mdl": (
        "samples/SIR/SIR.stmx",
        "samples/SIR/SIR.xmile",
        "samples/SIR/SIR_legacy.stmx",
        "samples/SIR/SIR_reciprocal-dt.xmile",
    ),
}.items():
    for _other in _others:
        NOTES[_other] = NOTES[_mdl]

_ACTIVE_INITIAL = Note(
    TOOLS,
    "The XMILE file is a translation of the Vensim model without `ACTIVE INITIAL`, so the "
    "stock starts at another value than in the canonical output, which comes from "
    "Vensim. moniac agrees with `output_stella.csv`, the output of Stella for this file.",
    "이 XMILE 파일은 Vensim 모형을 옮긴 것인데 `ACTIVE INITIAL`이 빠져 있다. 그래서 저량의 "
    "초기값이 Vensim으로 만든 기준 결과와 다르다. moniac의 결과는 Stella가 이 파일로 만든 "
    "`output_stella.csv`와 일치한다.",
)
_NON_NEGATIVE = Note(
    SEMANTIC,
    "The canonical output comes from PySD, which keeps a non-negative stock at zero and "
    "leaves its flows as they are. XMILE 1.0 limits the outflows of such a stock instead "
    "(sections 4.2 and 4.8.4), and moniac does so: an outflow takes at most what the stock "
    "holds for one time step. When `TestStock2` is empty, its outflow `if_else` takes "
    "nothing, so `TestStock3`, which shares that outflow and may go below zero, loses "
    "nothing either, where PySD lets it fall to −1160; `OutFlow` and `if_else` show the "
    "limit. `TestStock0`, `TestStock1` and `TestStock2` agree.",
    "기준 결과는 PySD에서 나왔다. PySD는 음수가 될 수 없는 저량을 0에 묶어 두고 유량은 그대로 "
    "둔다. XMILE 1.0은 그 대신 이런 저량의 유출량을 제한하며(4.2절, 4.8.4절), moniac도 그렇게 "
    "한다. 유출량은 저량이 한 타임스텝 동안 가진 양까지만 가져간다. `TestStock2`가 비면 그 "
    "유출량 `if_else`는 아무것도 가져가지 않으므로, 같은 유출량을 쓰며 0 아래로 내려갈 수 있는 "
    "`TestStock3`도 잃는 것이 없다. PySD에서는 −1160까지 내려간다. `OutFlow`와 `if_else`에 이 "
    "제한이 보인다. `TestStock0`, `TestStock1`, `TestStock2`는 일치한다.",
)
_SMOOTH_AND_STOCK = Note(
    TOOLS,
    "The canonical output lists `Input`, `Smoothed Input` and `Smoothing Time`, which the "
    "XMILE file does not define. Every column the file does define agrees.",
    "기준 결과에는 `Input`, `Smoothed Input`, `Smoothing Time`이 있는데, XMILE 파일에는 이 "
    "변수들이 없다. 파일에 있는 변수의 열은 모두 일치한다.",
)
NOTES.update(
    {
        "tests/active_initial/test_active_initial.stmx": _ACTIVE_INITIAL,
        "tests/active_initial/test_active_initial.xmile": _ACTIVE_INITIAL,
        "tests/non_negative_all/test_non_negative_all1.xmile": _NON_NEGATIVE,
        "tests/non_negative_all/test_non_negative_all2.xmile": _NON_NEGATIVE,
        "tests/smooth_and_stock/test_smooth_and_stock.stmx": _SMOOTH_AND_STOCK,
        "tests/smooth_and_stock/test_smooth_and_stock.xmile": _SMOOTH_AND_STOCK,
        "tests/rounding/test_rounding.xmile": Note(
            TOOLS,
            "The canonical output comes from Vensim, whose `INTEGER` drops the fraction and "
            "whose `MODULO` keeps the sign of the dividend. XMILE 1.0 defines `INT` as the "
            "next integer below and `MOD` as the floored remainder (section 3.3.1), and "
            "moniac reads the file that way: `INT(-9.9)` is −10 and `-9.1 MOD 3` is 2.9.",
            "기준 결과는 Vensim에서 나왔다. Vensim의 `INTEGER`는 소수부를 버리고 `MODULO`는 "
            "나뉘는 수의 부호를 따른다. XMILE 1.0은 `INT`를 그 수보다 크지 않은 가장 큰 정수로, "
            "`MOD`를 내림 나머지로 정의하며(3.3.1절), moniac은 파일을 그 정의대로 읽는다. "
            "`INT(-9.9)`는 −10이고 `-9.1 MOD 3`은 2.9다.",
            ("modulo",),
        ),
        "tests/zeroled_decimals/test_zeroled_decimals.xmile": Note(
            TOOLS,
            "The file asks for `RK4` and moniac integrates with it; the canonical output was "
            "computed with Euler's method. `stockmixed` has the outflow `Time`, which the "
            "two methods integrate differently. Read with the method set to `euler`, every "
            "column agrees.",
            "파일은 `RK4`를 지정하고 moniac은 그대로 적분한다. 기준 결과는 오일러 방법으로 "
            "계산됐다. `stockmixed`의 유출 `Time`은 두 방법에서 적분값이 다르다. 적분 방법을 "
            "`euler`로 바꿔 읽으면 모든 열이 일치한다.",
        ),
        "tests/delay_pipeline/test_pipeline_delays.mdl": Note(
            SEMANTIC,
            "The material delays agree with Vensim except a third-order delay whose stages "
            "are shorter than the time step, where moniac divides by the stage time as "
            "written, and the `DELAY FIXED` of 2.5 steps, which differs as in "
            "`tests/delay_fixed`.",
            "물질 지연은 Vensim과 일치한다. 다만 단계별 지연 시간이 타임스텝보다 짧은 3차 지연은 "
            "다르다. moniac은 단계별 지연 시간으로 그대로 나눈다. 2.5스텝의 `DELAY FIXED`는 "
            "`tests/delay_fixed`와 같은 이유로 다르다.",
            ("zero_delay", "delay_fixed"),
        ),
    }
)

# Details for models that are not supported, beyond the construct the reader names.
UNSUPPORTED_NOTES: dict[str, dict[str, str]] = {
    "tests/delays/test_delays.mdl": {
        "en": "With `DELAY N` taken out, `DELAY1`, `DELAY1I`, `DELAY3` and `DELAY3I` agree with "
        "Vensim, also after the delay time changes. The order of `DELAY N` here changes "
        "during the run, which moniac does not allow.",
        "ko": "`DELAY N`을 빼면 `DELAY1`, `DELAY1I`, `DELAY3`, `DELAY3I`는 지연 시간이 바뀐 뒤에도 "
        "Vensim과 일치한다. 이 모형의 `DELAY N`은 실행 중에 차수가 바뀌는데, moniac은 이를 "
        "허용하지 않는다.",
    },
    "tests/smooth/test_smooth.mdl": {
        "en": "With a fixed order, every column agrees with Vensim.",
        "ko": "차수를 고정하면 모든 열이 Vensim과 일치한다.",
    },
}

# Wider tolerances: path -> relative tolerance (the reason is the model's note).
TOLERANCES: dict[str, float] = {
    "tests/subscript_2d_arrays/test_subscript_2d_arrays.mdl": 2e-5,
    "tests/subscript_3d_arrays/test_subscript_3d_arrays.mdl": 2e-5,
    "tests/subscript_individually_defined_1_of_2d_arrays/"
    "subscript_individually_defined_1_of_2d_arrays.mdl": 2e-5,
    "tests/subscript_individually_defined_stocks/"
    "test_subscript_individually_defined_stocks.mdl": 2e-5,
    "tests/subscripted_trend/test_subscripted_trend.mdl": 2e-5,
    "tests/exp/test_exp.mdl": 2e-5,
    "tests/exp/test_exp.stmx": 2e-5,
    "tests/exp/test_exp.xmile": 2e-5,
    "tests/lookups_with_expr/test_lookups_with_expr.mdl": 2e-5,
    "samples/SIR/SIR.mdl": 2e-5,
    "samples/SIR/SIR.stmx": 2e-5,
    "samples/SIR/SIR.xmile": 2e-5,
    "samples/SIR/SIR_legacy.stmx": 2e-5,
    "samples/SIR/SIR_reciprocal-dt.xmile": 2e-5,
}

# Constructs moniac cannot read yet: (pattern on the error message, English, Korean).
CONSTRUCTS = [
    (
        r"calls VECTOR SELECT with an action",
        "`VECTOR SELECT` with action 5 or an action that is computed",
        "동작이 5이거나 계산으로 정해지는 `VECTOR SELECT`",
    ),
    (
        r"Vensim's function of this name belongs",
        "Vensim's functions of conveyor and queue variables",
        "Vensim의 컨베이어·대기열 변수 함수",
    ),
    (
        r"(ALLOCATE[ _]AVAILABLE|ALLOCATE BY PRIORITY|INVERT[ _]MATRIX|VECTOR SELECT|TABBED[ _]ARRAY)",
        "the function `{0}`",
        "`{0}` 함수",
    ),
    (
        r"GET DIRECT|GET XLS|inputs?\.xlsx?",
        "data equations and `GET` functions",
        "데이터 방정식과 `GET` 함수",
    ),
    (
        r"which two dimensions of one variable share",
        "an element that two dimensions of one variable share",
        "한 변수의 두 차원에 함께 있는 원소",
    ),
    (
        r"has the subscript range '[^']*' twice",
        "a subscript range twice on one variable",
        "한 변수에 두 번 쓴 첨자 범위",
    ),
    (
        r"not defined for every element",
        "a variable defined for a part of a subscript range",
        "첨자 범위의 일부에만 정의된 변수",
    ),
    (
        r"lookup '[^']*' has subscripts|unsupported syntax \(call\)",
        "lookups with subscripts",
        "첨자가 있는 표 함수",
    ),
    (
        r"is an array that moniac cannot read|cannot read this dimension",
        "an array in a form outside XMILE (several equations for one variable, a table "
        "with dimensions, an element that the dimension lacks)",
        "XMILE 밖의 형식으로 쓴 배열(한 변수에 방정식 여러 개, 차원이 있는 표, 차원에 없는 원소)",
    ),
    (
        r"cannot read the equation '\?\?\?'",
        "an equation that the converter left empty (`???`)",
        "변환기가 비워 둔 방정식(`???`)",
    ),
    (
        r":THE CONDITION:|:INTERPOLATE:",
        "reality checks and data variables with subscripts",
        "현실성 검사와 첨자가 있는 자료 변수",
    ),
    (
        r"subscript|cannot read Vensim equation: [^=\"]+:|is an array",
        "another use of subscripts",
        "그 밖의 첨자 용법",
    ),
    (
        r"MACRO\([^']*' uses '[^']+', and the file has no variable",
        "a call of a macro that the file does not define (the conversion from Vensim left "
        "the macro out)",
        "파일에 정의가 없는 매크로의 호출(Vensim에서 옮기면서 매크로가 빠졌다)",
    ),
    (r"macro", "macros that moniac cannot hold", "moniac이 담지 못하는 매크로"),
    (
        r"the module '|a variable of a module",
        "modules that moniac does not read (from another file, with settings of their own)",
        "moniac이 읽지 않는 모듈(다른 파일의 모듈, 자체 설정이 있는 모듈)",
    ),
    (
        r"data equations|GET \w+ DATA|GET_",
        "data equations and `GET` functions",
        "데이터 방정식과 `GET` 함수",
    ),
    (
        r"is non-negative in the file, and its inflow",
        "a non-negative stock with an inflow that can be negative, which XMILE does not limit",
        "음수가 될 수 있는 유입량이 있는, 음수가 될 수 없는 저량(XMILE은 유입량을 제한하지 않는다)",
    ),
    (
        r"is non-negative in the file",
        "a non-negative stock with an outflow of other dimensions",
        "차원이 다른 유출량이 있는, 음수가 될 수 없는 저량",
    ),
    (
        r"the time setting",
        "time settings that change during the run",
        "실행 중에 바뀌는 시간 설정",
    ),
    (
        r"(DELAYN|SMOOTHN): order must be",
        "an order of `{0}` that is not a constant",
        "상수가 아닌 `{0}`의 차수",
    ),
    (r":NA:", "the missing value `:NA:`", "결측값 `:NA:`"),
    (r"has no equation", "variables without an equation", "방정식이 없는 변수"),
    (r"not well-formed XML", "a file that is not well-formed XML", "올바른 XML이 아닌 파일"),
    (
        r"cannot read the equation",
        "an equation that is not XMILE syntax",
        "XMILE 문법이 아닌 방정식",
    ),
    (
        r"(?:unknown function|has no function) '?([\w ]+?)'?(?=\W|$)",
        "the function `{0}`",
        "`{0}` 함수",
    ),
]
NO_RANDOM = ("random functions that moniac does not have", "moniac에 없는 난수 함수")


def construct(message: str) -> tuple[str, str]:
    """English and Korean names for what moniac could not read or run."""
    for pattern, en, ko in CONSTRUCTS:
        m = re.search(pattern, message, re.IGNORECASE)
        if m:
            groups = [g.strip().replace("_", " ").upper() for g in m.groups()]
            return en.format(*groups), ko.format(*groups)
    first = message.strip().splitlines()[0] if message.strip() else "error"
    return first[:100], first[:100]


# --------------------------------------------------------------------------
# download
# --------------------------------------------------------------------------


def cache_root() -> Path:
    env = os.environ.get("MONIAC_TEST_MODELS")
    if env:
        return Path(env).expanduser()
    return Path.home() / ".cache" / "moniac" / "test-models"


def safe_members(tar: tarfile.TarFile) -> list[tarfile.TarInfo]:
    """Regular files and folders of the archive; refuse paths that leave the target."""
    members, size = [], 0
    for count, member in enumerate(tar, start=1):  # stops before it unpacks the rest
        size += member.size
        if size > MAX_UNPACKED or count > MAX_MEMBERS:
            raise RuntimeError(
                f"the archive holds more than {MAX_UNPACKED} bytes or {MAX_MEMBERS} files"
            )
        parts = Path(member.name).parts
        if member.name.startswith(("/", "\\")) or ".." in parts:
            raise RuntimeError(f"unsafe path in the archive: {member.name!r}")
        if member.isfile() or member.isdir():
            members.append(member)  # links and devices are skipped
    return members


def fetch(root: Path | None = None) -> Path:
    """The test-models tree at ``PIN``, downloaded into the cache on first use."""
    root = cache_root() if root is None else root
    target = root / PIN
    if (target / ".complete").exists():
        return target
    root.mkdir(parents=True, exist_ok=True)
    print(f"downloading {REPO} at {PIN[:7]} into {target}", file=sys.stderr)
    with tempfile.TemporaryDirectory(dir=root, prefix="download-") as tmp:
        archive = Path(tmp) / "test-models.tar.gz"
        with urllib.request.urlopen(ARCHIVE, timeout=120) as response:
            with archive.open("wb") as out:
                size = 0
                while chunk := response.read(1 << 20):
                    size += len(chunk)
                    if size > MAX_DOWNLOAD:
                        raise RuntimeError(f"the archive has more than {MAX_DOWNLOAD} bytes")
                    out.write(chunk)
        unpacked = Path(tmp) / "unpacked"
        unpacked.mkdir()
        with tarfile.open(archive, "r:gz") as tar:
            members = safe_members(tar)
            if hasattr(tarfile, "data_filter"):
                tar.extractall(unpacked, members=members, filter="data")
            else:  # pragma: no cover - Python 3.11 before 3.11.4
                tar.extractall(unpacked, members=members)  # noqa: S202 - members checked
        tops = [p for p in unpacked.iterdir() if p.is_dir()]
        if len(tops) != 1 or not tops[0].name.endswith(PIN):
            raise RuntimeError(f"unexpected archive layout: {[p.name for p in tops]}")
        (tops[0] / ".complete").write_text(PIN + "\n", encoding="utf-8")
        if target.exists():
            shutil.rmtree(target)
        tops[0].rename(target)
    return target


# --------------------------------------------------------------------------
# reference output
# --------------------------------------------------------------------------


def column_key(name: str) -> str:
    """Comparable form of a variable name: the identifier moniac's Vensim reader makes."""
    text = name.strip().strip('"').replace("\\n", " ")  # a line break written as \n
    key = re.sub(r"\W+", "_", text).strip("_").lower()
    if key[:1].isdigit():
        key = "v_" + key
    return key


def half_unit(text: str) -> float:
    """Half a unit in the last digit ``text`` prints (``"1.9531"`` gives 5e-5)."""
    m = re.fullmatch(r"\s*[+-]?\d*(?:\.(\d*))?(?:[eE]([+-]?\d+))?\s*", text)
    if not m or not re.search(r"\d", text):
        return 0.0
    decimals = len(m.group(1) or "")
    exponent = int(m.group(2) or 0)
    return 0.5 * 10.0 ** (exponent - decimals)


def _number(text: str) -> float:
    text = text.strip()
    try:
        return float(text)
    except ValueError:
        return math.nan  # empty cells, NA


def read_text(path: Path) -> str:
    raw = path.read_bytes()
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:  # some reference files are Windows (Latin-1) text
        return raw.decode("cp1252", errors="replace")


@dataclass
class Reference:
    """A canonical output table."""

    times: np.ndarray
    time_half: np.ndarray  # half a unit in the last printed digit of each time
    columns: dict[str, tuple[str, np.ndarray, np.ndarray]]  # key -> (name, values, half units)


def read_reference(path: Path) -> Reference:
    """Read ``output.csv`` or ``output.tab``, with time down the rows or across the columns."""
    lines = [ln for ln in read_text(path).splitlines() if ln.strip()]
    delimiter = "\t" if "\t" in lines[0] else ","
    rows = list(csv.reader(lines, delimiter=delimiter))
    first = [c for c in rows[0][1:] if c.strip()]
    if first and not any(math.isnan(_number(c)) for c in first):
        width = max(len(r) for r in rows)  # time runs across: one row per variable
        rows = [[r[i] if i < len(r) else "" for r in rows] for i in range(width)]
    header, body = rows[0], [r for r in rows[1:] if r]
    times = np.array([_number(r[0]) for r in body])
    keep = ~np.isnan(times)
    columns = {}
    for j, name in enumerate(header[1:], start=1):
        key = column_key(name)
        if not key or key in CONTROL_COLUMNS:
            continue
        cells = [r[j] if j < len(r) else "" for r in body]
        values = np.array([_number(c) for c in cells])[keep]
        halves = np.array([half_unit(c) for c in cells])[keep]
        columns[key] = (name.strip().strip('"'), values, halves)
    time_half = np.array([half_unit(r[0]) for r in body])[keep]
    return Reference(times[keep], time_half, columns)


# --------------------------------------------------------------------------
# comparison
# --------------------------------------------------------------------------


@dataclass
class Comparison:
    ok: bool = True
    compared: int = 0
    missing: list[str] = field(default_factory=list)
    variable: str = ""
    time: float | None = None
    moniac: float | None = None
    reference: float | None = None
    error: float | None = None  # relative error at the worst point
    ratio: float = 0.0  # worst |difference| / allowed difference


def compare(df, ref: Reference, rtol: float = RTOL) -> Comparison:
    """Compare a moniac result, saved every time step, with a reference table."""
    ours = {column_key(c): c for c in df.columns}
    index = df.index.to_numpy(dtype=float)
    result = Comparison()
    if len(index) == 0 or len(ref.times) == 0:
        return Comparison(ok=False)
    span = max(1.0, float(np.max(np.abs(index))))
    right = np.clip(np.searchsorted(index, ref.times), 0, len(index) - 1)
    left = np.clip(right - 1, 0, None)
    nearer = np.abs(index[left] - ref.times) < np.abs(index[right] - ref.times)
    pick = np.where(nearer, left, right)
    # printed times are rounded (10.03125 shows as 10.0312), so allow half a printed unit
    found = np.abs(index[pick] - ref.times) <= np.maximum(1e-9 * span, 1.001 * ref.time_half)
    for key, (name, theirs, half) in ref.columns.items():
        valid = found & ~np.isnan(theirs)
        if not np.any(valid):
            continue
        if key not in ours:
            result.missing.append(name)
            continue
        result.compared += 1
        mine = df[ours[key]].to_numpy(dtype=float)[pick]
        scale = float(np.max(np.abs(theirs[valid])))
        allowed = rtol * np.abs(theirs) + np.maximum(1.001 * half, rtol * scale)
        diff = np.where(np.isnan(mine), np.inf, np.abs(mine - theirs))
        with np.errstate(divide="ignore", invalid="ignore"):
            ratio = np.where(allowed > 0, diff / allowed, np.where(diff > 0, np.inf, 0.0))
        ratio = np.where(valid, ratio, 0.0)
        i = int(np.argmax(ratio))
        if ratio[i] > result.ratio:
            result.ratio = float(ratio[i])
            result.variable = name
            result.time = float(ref.times[i])
            result.moniac = float(mine[i])
            result.reference = float(theirs[i])
            result.error = float(diff[i] / abs(theirs[i])) if theirs[i] != 0 else float(diff[i])
    if not np.all(found):
        result.missing.append(f"time {ref.times[~found][0]:g}")
    result.ok = result.ratio <= 1.0 and not result.missing and result.compared > 0
    return result


# --------------------------------------------------------------------------
# one model
# --------------------------------------------------------------------------


@dataclass
class Result:
    """The outcome for one model file, or for one folder without a model moniac reads."""

    model: str  # path inside test-models: tests/abs/test_abs.mdl, or a folder ending in /
    status: str
    en: str = ""  # the construct, or what differs
    ko: str = ""
    variable: str = ""
    time: float | None = None
    moniac: float | None = None
    reference: float | None = None
    error: float | None = None
    compared: int = 0
    also_matches: list[str] = field(default_factory=list)  # other output files that agree


def _reference_files(folder: Path) -> tuple[Path | None, list[Path]]:
    canonical = next(
        (folder / n for n in ("output.csv", "output.tab") if (folder / n).exists()), None
    )
    others = sorted(
        p
        for p in folder.iterdir()
        if p.is_file() and p.name.startswith("output_") and p.suffix in (".csv", ".tab")
    )
    return canonical, others


def _run(model):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return model.run(saveper=model.dt, include_constants=True)


def read_model(path: Path):
    """The model of a ``.mdl`` or an XMILE file; a file with a part moniac cannot read is
    an error (``strict=True``), so it is counted as not supported."""
    if path.suffix.lower() in XMILE_SUFFIXES:
        return mn.read_xmile(path, strict=True)
    return mn.read_vensim(path, strict=True)


def run_model(path: Path, base: Path) -> Result:
    """Read, run and compare one ``.mdl`` or XMILE file."""
    rel = path.relative_to(base).as_posix()
    canonical, others = _reference_files(path.parent)
    try:
        df = _run(read_model(path))
    except Exception as exc:  # noqa: BLE001 - every failure is reported, not raised
        en, ko = construct(str(exc) or type(exc).__name__)
        return Result(rel, UNSUPPORTED, en, ko)
    if canonical is None:
        return Result(
            rel, NO_REFERENCE, "runs; the folder has no output file", "실행됨. 기준 결과 파일 없음"
        )
    cmp = compare(df, read_reference(canonical), TOLERANCES.get(rel, RTOL))
    result = Result(
        rel,
        PASSED if cmp.ok else DIFFERS,
        variable=cmp.variable,
        time=cmp.time,
        moniac=cmp.moniac,
        reference=cmp.reference,
        error=cmp.error,
        compared=cmp.compared,
    )
    if cmp.missing:
        result.en = "no value for " + ", ".join(cmp.missing[:3])
        result.ko = "값 없음: " + ", ".join(cmp.missing[:3])
    if not cmp.ok:
        for other in others:
            try:
                if compare(df, read_reference(other), TOLERANCES.get(rel, RTOL)).ok:
                    result.also_matches.append(other.name)
            except Exception:  # noqa: BLE001, S112 - an unreadable extra output is skipped
                continue
    return result


_CALL = re.compile(r"^\s*([A-Z][A-Z0-9 ]*?)\s*\((.*)\)\s*$", re.IGNORECASE)


def run_random(folder: Path, base: Path) -> Result:
    """Compare moniac's draws with the expected statistics of one random function."""
    rel = folder.relative_to(base).as_posix() + "/"
    expected = next(folder.glob("*_expected.tab"), None)
    if expected is None:
        return Result(rel, NO_REFERENCE, "no statistics file", "통계 파일 없음")
    rows = list(csv.reader(read_text(expected).splitlines(), delimiter="\t"))
    header, stats = rows[0], {r[0].strip(): r[1:] for r in rows[1:] if r}
    worst, compared, skipped = Comparison(), 0, []
    for j, call in enumerate(header[1:]):
        m = _CALL.match(call)
        name = m.group(1).upper().replace(" ", "_") if m else ""
        if not name.startswith("RANDOM_") or name not in F.BUILTINS:
            skipped.append(call.strip())
            continue
        model = mn.parse(f"aux x = {name}({m.group(2)})\n@sim stop=1 dt=1")
        x = model.run(replicates=RANDOM_SAMPLES, rng=1)["x"].iloc[0].to_numpy()
        lo, hi = float(stats["min"][j]), float(stats["max"][j])
        mean, var = float(stats["mean"][j]), float(stats["variance"][j])
        kurt = float(stats.get("kurtosis", ["0"] * len(header))[j] or 0)
        se_mean = math.sqrt(var / RANDOM_SAMPLES)
        se_var = var * math.sqrt((kurt + 2.0) / RANDOM_SAMPLES)
        compared += 1
        for label, mine, theirs, se in (
            ("mean", float(x.mean()), mean, se_mean),
            ("variance", float(x.var()), var, se_var),
        ):
            ratio = abs(mine - theirs) / (5 * se) if se > 0 else 0.0
            if ratio > worst.ratio:
                worst = Comparison(
                    ratio=ratio,
                    variable=f"{label} of {call.strip()}",
                    moniac=mine,
                    reference=theirs,
                    error=abs(mine - theirs) / abs(theirs) if theirs else abs(mine - theirs),
                )
        if x.min() < lo or x.max() > hi:
            worst.ratio = max(worst.ratio, math.inf)
            worst.variable = f"range of {call.strip()}"
    result = Result(
        rel,
        PASSED if compared and worst.ratio <= 1.0 else DIFFERS,
        variable=worst.variable,
        moniac=worst.moniac,
        reference=worst.reference,
        error=worst.error,
        compared=compared,
    )
    if not compared:
        result.status = UNSUPPORTED
        result.en, result.ko = NO_RANDOM
    elif skipped:
        names = ", ".join(f"`{s}`" for s in skipped)
        result.en = f"{compared} calls compared; not supported: {names}"
        result.ko = f"호출 {compared}개 비교. 지원하지 않음: {names}"
    else:
        result.en = f"{compared} calls compared"
        result.ko = f"호출 {compared}개 비교"
    return result


def model_folders(base: Path) -> list[Path]:
    """Every folder of ``tests/``, ``samples/`` and ``random/`` that holds files."""
    out = []
    for top in ("tests", "samples", "random"):
        for folder in sorted((base / top).rglob("*")):
            if folder.is_dir() and any(f.is_file() for f in folder.iterdir()):
                out.append(folder)
    return out


def run_all(base: Path, only: str | None = None, verbose: bool = False) -> list[Result]:
    results = []
    for folder in model_folders(base):
        rel = folder.relative_to(base).as_posix()
        files = sorted(f for f in folder.iterdir() if f.is_file())
        models = [f for f in files if f.suffix.lower() in (".mdl", *XMILE_SUFFIXES)]
        todo: list[tuple[str, object]] = []
        if rel.startswith("random/"):
            todo.append((rel + "/", lambda f=folder: run_random(f, base)))
        elif models:
            for path in models:
                todo.append((path.relative_to(base).as_posix(), lambda p=path: run_model(p, base)))
        else:
            r = Result(rel + "/", NO_MODEL, "the folder has no model file", "모형 파일 없음")
            todo.append((r.model, lambda r=r: r))
        for name, job in todo:
            if only and only not in name:
                continue
            result = job()
            results.append(result)
            if verbose:
                print(f"{result.status:14} {result.model}  {describe(result)}", file=sys.stderr)
    return results


# --------------------------------------------------------------------------
# baseline and regressions
# --------------------------------------------------------------------------


def load_baseline(path: Path = BASELINE) -> dict:
    if not path.exists():
        return {"pin": PIN, "passed": []}
    return json.loads(path.read_text(encoding="utf-8"))


def regressions(results: list[Result], baseline: dict) -> list[str]:
    """Models that passed in the baseline and do not pass now (among those that ran)."""
    now = {r.model: r.status for r in results}
    return sorted(m for m in baseline.get("passed", []) if m in now and now[m] != PASSED)


def write_baseline(results: list[Result], path: Path = BASELINE) -> None:
    data = {"pin": PIN, "passed": sorted(r.model for r in results if r.status == PASSED)}
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


# --------------------------------------------------------------------------
# report
# --------------------------------------------------------------------------

STATUS_LABEL = {
    PASSED: {"en": "passed", "ko": "통과"},
    DIFFERS: {"en": "differs", "ko": "차이"},
    UNSUPPORTED: {"en": "not supported", "ko": "지원 안 함"},
    NO_REFERENCE: {"en": "no reference output", "ko": "기준 결과 없음"},
    NO_MODEL: {"en": "no model file", "ko": "모형 파일 없음"},
}


def describe(r: Result, lang: str = "en") -> str:
    """One line on what differs, or why the model is not supported."""
    if r.status == DIFFERS and r.variable:
        where = f" at t={r.time:g}" if r.time is not None else ""
        where_ko = f" (t={r.time:g})" if r.time is not None else ""
        error = f"{r.error:.1e}" if r.error is not None else "?"
        if lang == "ko":
            text = (
                f"`{r.variable}`{where_ko}: {r.moniac:.6g}, 기준 {r.reference:.6g}"
                f"(상대 오차 {error})"
            )
        else:
            text = (
                f"`{r.variable}`{where}: {r.moniac:.6g} against {r.reference:.6g} "
                f"(relative error {error})"
            )
        extra = r.ko if lang == "ko" else r.en
        if extra and not extra.endswith("compared"):
            text += "; " + extra
        if r.also_matches:
            files = ", ".join(f"`{f}`" for f in r.also_matches)
            text += f"; {'일치하는 다른 결과' if lang == 'ko' else 'agrees with'} {files}"
        return text
    text = r.ko if lang == "ko" else r.en
    note = UNSUPPORTED_NOTES.get(r.model)
    if r.status == UNSUPPORTED and note:
        text += ". " + note[lang]
    if r.status == PASSED and r.model in TOLERANCES:
        tol = f"{TOLERANCES[r.model]:g}"
        text = (text + "; " if text else "") + (
            f"상대 허용 오차 {tol}" if lang == "ko" else f"relative tolerance {tol}"
        )
    return text


def _link(model: str) -> str:
    folder = model.endswith("/")
    target = (BROWSE if folder else BLOB) + urllib.parse.quote(model.rstrip("/"))
    return f"[{model}]({target})"


TEXT = {
    "en": {
        "title": "Conformance",
        "intro": """\
moniac runs the models of [SDXorg test-models]({repo}) and compares its results with the
reference output stored next to each model. The models are small, and most test one
construct each: a built-in function, a lookup, a name with odd characters. The reference
outputs come from Vensim, Stella or PySD, one tool each, so they record what that tool
does. They are not ground truth, and every difference below says which side it comes
from.

This page is written by `python scripts/conformance.py --write` from the commit
[`{short}`]({tree}) of test-models (MIT licence; nothing from it is copied into
moniac). The weekly workflow `conformance.yml` runs the same comparison and fails when a
model that passed before no longer passes.""",
        "how": "How models are compared",
        "how_body": """\
- Every `.mdl` file is read with `mn.read_vensim` and every XMILE file (`.xmile`, `.stmx`)
  with `mn.read_xmile(path, strict=True)`, run with its own time settings and saved at
  every time step. With `strict=True` a file with a part that moniac cannot represent
  (a conveyor, a queue, a module of another file) counts as not supported instead of being
  read without that part. Folders without a model file get one row.
- moniac is compared with the folder's `output.csv` or `output.tab` at every time the
  reference lists, in every column that names a variable. Other output files in the folder
  (`output_stella.csv` and the like) are checked when the canonical one differs.
- A value agrees when `|moniac − reference| ≤ rtol·|reference| + atol`, with
  `rtol = 1e-6` and `atol` the larger of half a unit in the last printed digit and
  `rtol` times the column's largest magnitude.
- The folders under `random/` hold statistics of Vensim's random functions. moniac draws
  {samples:,} values per call; the mean and variance agree when they are within five
  standard errors of the expected values.""",
        "tolerances": "Wider tolerances, each explained under Differences:",
        "summary": "Summary",
        "status": "Status",
        "count": "Models",
        "total": "total",
        "unsupported_by": "Not supported, by construct:",
        "construct": "Construct",
        "differences": "Differences",
        "differences_intro": "Every model that differs or needs a wider tolerance, with what was checked.",
        "rules": "Candidate rules for the specification",
        "rules_intro": """\
Each item is a choice the specification (T51) has to make. Some come from the differences
above, the others from writing the unit tests in `tests/functions/`.""",
        "all": "All models",
        "model": "Model",
        "details": "Details",
        "generated": "<!-- Generated by scripts/conformance.py. Edit the script, not this page. -->",
    },
    "ko": {
        "title": "적합성 점검",
        "intro": """\
moniac은 [SDXorg test-models]({repo})의 모형을 실행하고, 각 모형 옆에 저장된 기준 결과와
비교한다. 모형은 작고, 대부분 내장 함수나 표 함수, 특수 문자가 들어간 이름처럼 기능 하나를
점검한다. 기준 결과는 Vensim, Stella, PySD 가운데 한 도구로 만든 것이어서 그 도구의 동작을
기록할 뿐이다. 정답은 아니므로 아래의 차이마다 어느 쪽에서 생긴 차이인지 밝혔다.

이 페이지는 test-models의 커밋 [`{short}`]({tree})(MIT 라이선스)를 대상으로
`python scripts/conformance.py --write`가 만든다. 그 저장소의 파일은 moniac에 복사하지
않는다. 매주 도는 워크플로 `conformance.yml`이 같은 비교를 실행하고, 전에 통과한 모형이
통과하지 못하면 실패한다.""",
        "how": "비교 방법",
        "how_body": """\
- `.mdl` 파일은 `mn.read_vensim`으로, XMILE 파일(`.xmile`, `.stmx`)은
  `mn.read_xmile(path, strict=True)`로 하나씩 읽고, 파일에 적힌 시간 설정으로 실행하며,
  타임스텝마다 결과를 저장한다. `strict=True`이면 moniac이 나타낼 수 없는 부분(컨베이어, 대기열,
  다른 파일의 모듈)이 있는 파일을 그 부분만 빼고 읽지 않고, 지원하지 않는 모형으로
  센다. 모형 파일이 없는 폴더는 한 줄로 적는다.
- 폴더의 `output.csv`나 `output.tab`에 있는 모든 시각에서, 변수 이름이 붙은 모든 열을
  비교한다. 기준 결과와 다르면 폴더의 다른 결과 파일(`output_stella.csv` 등)과도 비교한다.
- `|moniac − 기준| ≤ rtol·|기준| + atol`이면 일치로 본다. `rtol`은 `1e-6`이고, `atol`은
  출력된 마지막 자리의 반 단위와 `rtol`에 그 열의 최대 절댓값을 곱한 값 가운데 큰 쪽이다.
- `random/` 아래의 폴더에는 Vensim 확률 함수의 통계가 있다. moniac은 호출마다 값을
  {samples:,}개 뽑고, 평균과 분산이 기댓값에서 표준오차의 다섯 배 안에 있으면 일치로 본다.""",
        "tolerances": "아래 모형은 허용 오차를 넓혔다. 이유는 '차이' 절에 있다.",
        "summary": "요약",
        "status": "상태",
        "count": "모형 수",
        "total": "합계",
        "unsupported_by": "지원하지 않는 요소별 모형 수:",
        "construct": "요소",
        "differences": "차이",
        "differences_intro": "기준 결과와 다르거나 허용 오차를 넓힌 모형이다. 원인과 확인 방법을 적었다.",
        "rules": "명세에 넣을 후보 규칙",
        "rules_intro": """\
명세(T51)가 정해야 할 선택이다. 일부는 위의 차이에서, 나머지는 `tests/functions/`의
단위 테스트를 쓰면서 찾았다.""",
        "all": "전체 모형",
        "model": "모형",
        "details": "내용",
        "generated": "<!-- scripts/conformance.py가 만든 페이지다. 이 페이지 대신 스크립트를 고친다. -->",
    },
}


def _cell(text: str) -> str:
    """``text`` for a cell of a table. An error may hold any text of a model file, so only
    the code spans of a line keep their meaning, and nothing in them can end the cell: the
    rest shows as it is written, no tag, no link and no attribute."""
    spans = re.split(r"(`[^`]+`)", " ".join(text.split()))
    for i in range(0, len(spans), 2):
        spans[i] = re.sub(r"[&<>\[\]{}*\\`]", lambda m: f"&#{ord(m[0])};", spans[i])
    return "".join(spans).replace("|", "\\|")


def render(results: list[Result], lang: str) -> str:
    """The report page in one language."""
    t = TEXT[lang]
    L = [t["generated"], "", f"# {t['title']}", ""]
    L.append(
        t["intro"].format(repo=f"https://github.com/{REPO}", short=PIN[:7], tree=BROWSE.rstrip("/"))
    )
    L += ["", f"## {t['how']}", "", t["how_body"].format(samples=RANDOM_SAMPLES), ""]
    if TOLERANCES:
        L += [t["tolerances"], ""]
        L += [f"- {_link(m)}: `rtol = {tol:g}`" for m, tol in TOLERANCES.items()]
        L.append("")
    counts = {s: sum(r.status == s for r in results) for s in STATUSES}
    L += [f"## {t['summary']}", "", f"| {t['status']} | {t['count']} |", "|---|---:|"]
    L += [f"| {STATUS_LABEL[s][lang]} | {n} |" for s, n in counts.items() if n]
    L += [f"| {t['total']} | {len(results)} |", ""]
    by_construct: dict[str, int] = {}
    for r in results:
        if r.status == UNSUPPORTED:
            label = (r.ko if lang == "ko" else r.en).split(": ")[0]
            by_construct[label] = by_construct.get(label, 0) + 1
    if by_construct:
        L += [t["unsupported_by"], "", f"| {t['construct']} | {t['count']} |", "|---|---:|"]
        for label, n in sorted(by_construct.items(), key=lambda kv: (-kv[1], kv[0])):
            L.append(f"| {_cell(label)} | {n} |")
        L.append("")
    noted = [r for r in results if r.model in NOTES and r.status in (DIFFERS, PASSED)]
    if noted:
        L += [f"## {t['differences']}", "", t["differences_intro"], ""]
        for r in noted:
            note = NOTES[r.model]
            status = STATUS_LABEL[r.status][lang]
            L.append(f"### {r.model.rstrip('/')}")
            L.append("")
            L.append(f"**{KINDS[note.kind][lang]}** ({status}). {getattr(note, lang)}")
            L.append("")
    L += [f"## {t['rules']}", "", t["rules_intro"], ""]
    for i, rule in enumerate(RULES.values(), start=1):
        L.append(f"{i}. {rule[lang]}")
    L += ["", f"## {t['all']}", "", f"| {t['model']} | {t['status']} | {t['details']} |"]
    L.append("|---|---|---|")
    for r in results:
        detail = describe(r, lang)
        if r.model in NOTES:
            detail = (detail + "; " if detail else "") + KINDS[NOTES[r.model].kind][lang]
        L.append(f"| {_link(r.model)} | {STATUS_LABEL[r.status][lang]} | {_cell(detail)} |")
    return "\n".join(L) + "\n"


def write_pages(results: list[Result]) -> list[Path]:
    written = []
    for lang, path in PAGES.items():
        text = render(results, lang)
        if not path.exists() or path.read_text(encoding="utf-8") != text:
            path.write_text(text, encoding="utf-8")
            written.append(path)
    return written


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("-k", dest="only", help="only models whose path contains this text")
    parser.add_argument("-v", "--verbose", action="store_true", help="print every model")
    parser.add_argument("--write", action="store_true", help="rewrite the pages and baseline")
    parser.add_argument("--json", type=Path, help="also write the results to this JSON file")
    args = parser.parse_args(argv)
    if args.write and args.only:
        parser.error("--write needs every model; leave out -k")
    base = fetch()
    results = run_all(base, args.only, args.verbose)
    counts = {s: sum(r.status == s for r in results) for s in STATUSES}
    print(", ".join(f"{n} {s}" for s, n in counts.items()))
    if args.json:
        args.json.write_text(json.dumps([asdict(r) for r in results], indent=1), "utf-8")
    baseline = load_baseline()
    if baseline.get("pin") != PIN:
        print(f"the baseline is for {baseline.get('pin')}, not {PIN}", file=sys.stderr)
    lost = regressions(results, baseline)
    gained = sorted(
        r.model for r in results if r.status == PASSED and r.model not in baseline["passed"]
    )
    if gained:
        print("passes now, not in the baseline: " + ", ".join(gained))
    if args.write:
        for path in write_pages(results):
            print(f"wrote {path.relative_to(ROOT)}")
        write_baseline(results)
        return 0
    if lost:
        print("REGRESSION: these models passed before and do not pass now:", file=sys.stderr)
        for m in lost:
            r = next(x for x in results if x.model == m)
            print(f"  {m}: {r.status}; {describe(r)}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
