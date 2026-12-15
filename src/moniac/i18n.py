"""Language settings (``en`` / ``ko``) for messages, table headers and plot labels.

The language is chosen, in order, from :func:`set_lang`, the ``MONIAC_LANG``
environment variable, and the system locale (Korean locales give ``ko``).
"""

from __future__ import annotations

import locale
import os

SUPPORTED = ("en", "ko")
_lang: str | None = None


def _detect() -> str:
    env = os.environ.get("MONIAC_LANG", "")
    if env[:2].lower() in SUPPORTED:
        return env[:2].lower()
    try:
        loc = locale.getlocale()[0] or ""
    except (ValueError, TypeError):
        loc = ""
    loc = loc or os.environ.get("LC_ALL", "") or os.environ.get("LANG", "")
    return "ko" if loc.lower().startswith("ko") else "en"


def get_lang() -> str:
    """Return the current language code (``"en"`` or ``"ko"``)."""
    global _lang
    if _lang is None:
        _lang = _detect()
    return _lang


def set_lang(lang: str) -> None:
    """Set the language for messages and plot labels: ``"en"`` or ``"ko"``."""
    global _lang
    code = str(lang).lower()[:2]
    if code not in SUPPORTED:
        raise ValueError(f"unsupported language {lang!r}; use one of {SUPPORTED}")
    _lang = code


def pick(text: str | dict | None, lang: str | None = None) -> str | None:
    """Pick the right language from a ``{"ko": ..., "en": ...}`` mapping.

    Plain strings are returned unchanged.
    """
    if text is None or isinstance(text, str):
        return text
    lang = lang or get_lang()
    if lang in text:
        return text[lang]
    for code in ("en", "ko"):
        if code in text:
            return text[code]
    return next(iter(text.values()), None)


MESSAGES: dict[str, dict[str, str]] = {
    # --- parsing -----------------------------------------------------------
    "parse_line": {
        "en": "line {line}: cannot read this definition: {text}",
        "ko": "{line}번째 줄: 정의를 읽을 수 없습니다: {text}",
    },
    "parse_no_blocks": {
        "en": "no ```sd code block found in the document",
        "ko": "문서에서 ```sd 코드 블록을 찾지 못했습니다",
    },
    "parse_duplicate": {
        "en": "'{name}' is defined twice (lines {first} and {second})",
        "ko": "'{name}' 정의가 두 번 나옵니다 ({first}번째 줄, {second}번째 줄)",
    },
    "parse_bad_name": {
        "en": "'{name}' cannot be used as a variable name",
        "ko": "'{name}' 이름은 변수 이름으로 쓸 수 없습니다",
    },
    "parse_reserved": {
        "en": "'{name}' is a reserved name (time settings or built-in values)",
        "ko": "'{name}' 이름은 예약어입니다 (시간 설정이나 내장 값)",
    },
    "parse_directive": {
        "en": "line {line}: unknown directive {text}",
        "ko": "{line}번째 줄: 알 수 없는 지시어입니다: {text}",
    },
    "equation_syntax": {
        "en": "equation of '{owner}' has a syntax error: {text}",
        "ko": "'{owner}' 식에 문법 오류가 있습니다: {text}",
    },
    "equation_unsupported": {
        "en": "equation of '{owner}' uses unsupported syntax ({what})",
        "ko": "'{owner}' 식에 지원하지 않는 문법이 있습니다 ({what})",
    },
    # --- model structure ---------------------------------------------------
    "undefined_name": {
        "en": "'{name}' is not defined (used in '{owner}').{hint}",
        "ko": "정의되지 않은 이름 '{name}' (사용 위치: '{owner}').{hint}",
    },
    "did_you_mean": {"en": " Did you mean {options}?", "ko": " 혹시 {options}?"},
    "unknown_function": {
        "en": "unknown function '{name}' in '{owner}'.{hint}",
        "ko": "'{owner}' 식에 알 수 없는 함수 '{name}'가 있습니다.{hint}",
    },
    "not_a_function": {
        "en": "'{name}' is a variable, not a function or lookup (in '{owner}')",
        "ko": "'{name}'는 함수나 표(lookup)가 아니라 변수입니다 (사용 위치: '{owner}')",
    },
    "lookup_as_value": {
        "en": "lookup '{name}' must be called with an input, like {name}(x) (in '{owner}')",
        "ko": "표(lookup) '{name}'는 {name}(x)처럼 입력값과 함께 써야 합니다 (사용 위치: '{owner}')",
    },
    "arity": {
        "en": "{name}() takes {expected} argument(s) but got {got} (in '{owner}')",
        "ko": "{name}() 함수의 인수는 {expected}개인데 {got}개를 넣었습니다 (사용 위치: '{owner}')",
    },
    "stateful_here": {
        "en": "{name}() keeps its own state and cannot be used in '{owner}' here",
        "ko": "{name}() 함수는 내부 저량을 가지므로 '{owner}'의 이 위치에서 쓸 수 없습니다",
    },
    "algebraic_loop": {
        "en": "simultaneous equations (algebraic loop) without a stock: {cycle}. Put a stock, SMOOTH or DELAY on the loop, or solve the equations by hand.",
        "ko": "저량 없이 서로를 참조하는 순환(동시방정식)이 있습니다: {cycle}. 순환 경로에 저량, SMOOTH, DELAY를 넣거나 식을 풀어서 쓰세요.",
    },
    "init_loop": {
        "en": "initial values depend on each other in a circle: {cycle}",
        "ko": "초기값끼리 서로를 참조하는 순환이 있습니다: {cycle}",
    },
    "const_depends": {
        "en": "constant '{name}' may only use numbers and other constants, but uses '{dep}'. Declare it as aux instead.",
        "ko": "상수 '{name}'에는 숫자와 다른 상수만 쓸 수 있는데 '{dep}'를 썼습니다. aux로 선언하세요.",
    },
    "flow_endpoint": {
        "en": "flow '{flow}' connects to '{name}', which is not a stock",
        "ko": "유량 '{flow}'가 저량이 아닌 '{name}'에 연결되어 있습니다",
    },
    "stock_both": {
        "en": "stock '{name}' has both INTEG(...) and connected flows; use one or the other",
        "ko": "저량 '{name}'에 INTEG(...)와 연결된 유량이 함께 있습니다. 둘 중 하나만 쓰세요",
    },
    "unknown_param": {
        "en": "'{name}' is not a constant, lookup or data variable of this model.{hint}",
        "ko": "'{name}'는 이 모델의 상수, 표(lookup), 데이터 변수가 아닙니다.{hint}",
    },
    "ensemble_size": {
        "en": "parameter arrays must all have the same length (got {sizes})",
        "ko": "배열로 넘긴 매개변수의 길이가 모두 같아야 합니다 (받은 길이: {sizes})",
    },
    "bad_time": {
        "en": "time settings are invalid: start={start}, stop={stop}, dt={dt}",
        "ko": "시간 설정이 올바르지 않습니다: start={start}, stop={stop}, dt={dt}",
    },
    "nonfinite": {
        "en": "simulation produced NaN or infinity: '{name}' at time {time}",
        "ko": "시뮬레이션 값이 NaN 또는 무한대가 되었습니다: '{name}', 시간 {time}",
    },
    "missing_data": {
        "en": "data variable '{name}' has no series; pass it with run(data={{'{name}': series}})",
        "ko": "데이터 변수 '{name}'에 값이 없습니다. run(data={{'{name}': series}})로 넘기세요",
    },
    # --- unit checks -------------------------------------------------------
    "unit_mismatch": {
        "en": "'{name}': declared unit [{declared}] but the equation gives [{inferred}]",
        "ko": "'{name}': 선언한 단위는 [{declared}]인데 식의 단위는 [{inferred}]입니다",
    },
    "unit_add": {
        "en": "'{name}': adding or comparing [{a}] and [{b}]",
        "ko": "'{name}': 단위가 다른 값끼리 더하거나 비교합니다 ([{a}]와 [{b}])",
    },
    "unit_flow": {
        "en": "flow '{flow}' has unit [{flow_unit}] but stock '{stock}' needs [{expected}]",
        "ko": "유량 '{flow}'의 단위는 [{flow_unit}]인데 저량 '{stock}'에는 [{expected}]가 필요합니다",
    },
    "unit_dimensionless": {
        "en": "'{name}': {func}() needs a dimensionless input but got [{unit}]",
        "ko": "'{name}': {func}() 함수에는 무차원 값이 들어가야 하는데 [{unit}]가 들어갔습니다",
    },
    "unit_expect": {
        "en": "'{name}': {func}() expects a time in [{expected}] but got [{got}]",
        "ko": "'{name}': {func}() 함수에는 [{expected}] 단위의 시간이 들어가야 하는데 [{got}]가 들어갔습니다",
    },
    "unit_missing": {
        "en": "'{name}' has no unit",
        "ko": "'{name}'에 단위가 없습니다",
    },
    "flow_unconnected": {
        "en": "flow '{name}' is not connected to any stock",
        "ko": "유량 '{name}'이 어떤 저량에도 연결되어 있지 않습니다",
    },
    # --- table headers / labels -------------------------------------------
    "time": {"en": "Time", "ko": "시간"},
    "kind": {"en": "kind", "ko": "종류"},
    "equation": {"en": "equation", "ko": "식"},
    "unit": {"en": "unit", "ko": "단위"},
    "doc": {"en": "description", "ko": "설명"},
    "name": {"en": "name", "ko": "이름"},
    "stock": {"en": "stock", "ko": "저량"},
    "flow": {"en": "flow", "ko": "유량"},
    "aux": {"en": "auxiliary", "ko": "보조변수"},
    "const": {"en": "constant", "ko": "상수"},
    "lookup": {"en": "lookup", "ko": "표 함수"},
    "data": {"en": "data", "ko": "데이터"},
    "reinforcing": {"en": "reinforcing", "ko": "강화"},
    "balancing": {"en": "balancing", "ko": "균형"},
    "undetermined": {"en": "undetermined", "ko": "판별 불가"},
    "median": {"en": "median", "ko": "중앙값"},
    "band": {"en": "{lo:g}–{hi:g}% of runs", "ko": "실행의 {lo:g}–{hi:g}%"},
    "ensemble_title": {"en": "{name}, {n} runs", "ko": "{name}, {n}회 실행"},
    "eq_found": {"en": "Equilibrium found", "ko": "균형점"},
    "eq_not_found": {"en": "Equilibrium NOT found", "ko": "균형점을 찾지 못함"},
    "period": {"en": "period", "ko": "주기"},
    "observed": {"en": "observed", "ko": "관측값"},
    "simulated": {"en": "simulated", "ko": "시뮬레이션"},
    "target": {"en": "target", "ko": "목표"},
    # --- explorer (sliders) ----------------------------------------------
    "explore_default": {"en": "default", "ko": "기본값"},
    "explore_current": {"en": "current", "ko": "현재 값"},
    "explore_reset": {"en": "Reset", "ko": "기본값으로"},
    "explore_experiment": {"en": "Thought experiment", "ko": "사고실험"},
    "explore_none": {"en": "none", "ko": "선택 안 함"},
    "explore_not_constant": {
        "en": "explore() takes constants with a number value; not one: {names}",
        "ko": "explore()에는 숫자 값을 가진 상수만 넣을 수 있습니다. 해당하지 않는 이름: {names}",
    },
    "explore_no_experiment": {
        "en": "no thought experiment '{id}' in this model; available: {names}",
        "ko": "이 모형에 없는 사고실험입니다: '{id}'. 있는 사고실험: {names}",
    },
    "explore_unknown_variable": {
        "en": "no variable named {names} in the results",
        "ko": "결과에 없는 변수입니다: {names}",
    },
    "studio_title": {"en": "moniac studio", "ko": "moniac 스튜디오"},
    "studio_pin": {"en": "Keep this run", "ko": "이 실행 고정"},
    "studio_clear_pins": {"en": "Clear kept runs", "ko": "고정 지우기"},
    "studio_current_run": {"en": "current run", "ko": "현재 실행"},
    "studio_default_run": {"en": "default run", "ko": "기본값 실행"},
    "studio_effects": {"en": "What it affects", "ko": "이 상수가 영향을 주는 변수"},
    "studio_range": {"en": "Slider range", "ko": "슬라이더 범위"},
    "studio_vs_default": {"en": "default run {v}", "ko": "기본값 실행 {v}"},
    "studio_stocks": {"en": "Stocks", "ko": "저량"},
    "studio_lookup": {"en": "Lookup table", "ko": "표 함수"},
    "studio_fit": {"en": "Fit", "ko": "화면 맞춤"},
    "studio_save_layout": {"en": "Save layout", "ko": "배치 저장"},
    "studio_saved": {"en": "Layout saved to {path}", "ko": "배치를 저장했습니다: {path}"},
    "studio_play": {"en": "Play", "ko": "재생"},
    "studio_pause": {"en": "Pause", "ko": "일시정지"},
    "studio_speed": {"en": "Speed", "ko": "속도"},
    "studio_loops": {"en": "Feedback loops", "ko": "피드백 루프"},
    "studio_no_loops": {"en": "No feedback loops found.", "ko": "피드백 루프가 없습니다."},
    "studio_causes": {"en": "What drives it", "ko": "이 변수를 움직이는 변수"},
    "studio_flows": {"en": "Inflows and outflows", "ko": "유입과 유출"},
    "studio_equation": {"en": "Equation", "ko": "방정식"},
    "studio_at": {"en": "at {t}", "ko": "{t} 시점"},
    "studio_question": {"en": "Question", "ko": "질문"},
    "studio_hint": {
        "en": "Drag a slider to re-run the model; the grey line is the default run. Press play to watch the stocks fill and the flows run. Click a variable for its chart, drag it to move it.",
        "ko": "슬라이더를 움직이면 모형을 다시 실행하고, 회색 선은 기본값 실행이다. 재생을 누르면 저량이 차오르고 유량이 흐르는 모습을 볼 수 있다. 변수를 누르면 그래프가 나오고, 끌면 자리를 옮긴다.",
    },
    "studio_error": {"en": "The run failed: {error}", "ko": "실행하지 못했습니다: {error}"},
    "studio_ms": {"en": "run in {ms} ms", "ko": "{ms}ms에 실행"},
    "studio_other_lang": {"en": "한국어", "ko": "English"},
    "studio_opened": {
        "en": "moniac studio is running at {url} (stop it with .stop())",
        "ko": "moniac 스튜디오를 열었습니다: {url} (멈추려면 .stop())",
    },
    "studio_stopped": {"en": "moniac studio stopped", "ko": "moniac 스튜디오를 멈췄습니다"},
    "studio_serving": {
        "en": "moniac studio: {url}  (press Ctrl+C to stop)",
        "ko": "moniac 스튜디오: {url}  (멈추려면 Ctrl+C)",
    },
    "kind_stock": {"en": "Stock", "ko": "저량"},
    "kind_flow": {"en": "Flow", "ko": "유량"},
    "kind_aux": {"en": "Auxiliary", "ko": "보조변수"},
    "kind_const": {"en": "Constant", "ko": "상수"},
    "kind_lookup": {"en": "Lookup", "ko": "표 함수"},
    "kind_data": {"en": "Data", "ko": "자료"},
    "explore_needs_ipywidgets": {
        "en": 'the sliders need ipywidgets: pip install "moniac[jupyter]"',
        "ko": '슬라이더를 쓰려면 ipywidgets가 필요합니다: pip install "moniac[jupyter]"',
    },
    "model_summary": {
        "en": "{stocks} stocks · {flows} flows · {aux} auxiliaries · {consts} constants",
        "ko": "저량 {stocks}개 · 유량 {flows}개 · 보조변수 {aux}개 · 상수 {consts}개",
    },
    "font_missing": {
        "en": "No Korean font found for matplotlib. Install one (e.g. 'fonts-nanum' or 'pip install koreanize-matplotlib') or call moniac.use_korean_font(path).",
        "ko": "matplotlib에서 쓸 한글 글꼴을 찾지 못했습니다. 글꼴을 설치하거나('fonts-nanum', 'pip install koreanize-matplotlib') moniac.use_korean_font(경로)를 호출하세요.",
    },
}


def msg(key: str, *, language: str | None = None, **kwargs) -> str:
    """Return the message ``key`` in the current language (or ``language``), formatted."""
    entry = MESSAGES.get(key)
    if entry is None:
        return key
    template = entry.get(language or get_lang()) or entry["en"]
    return template.format(**kwargs)


def label(key: str, language: str | None = None) -> str:
    """Short label in the current language (falls back to the key)."""
    return msg(key, language=language)


# Display names for common unit words in Korean charts and tables. Only whole
# words are replaced; the model's own unit strings stay unchanged.
_KO_UNITS = {
    "year": "년",
    "years": "년",
    "yr": "년",
    "month": "개월",
    "months": "개월",
    "week": "주",
    "weeks": "주",
    "day": "일",
    "days": "일",
    "hour": "시간",
    "hours": "시간",
    "minute": "분",
    "minutes": "분",
    "second": "초",
    "seconds": "초",
    "liter": "리터",
    "liters": "리터",
    "litre": "리터",
    "litres": "리터",
    "people": "명",
    "person": "명",
    "persons": "명",
    "unit": "개",
    "units": "개",
    "case": "상자",
    "cases": "상자",
    "USD": "달러",
    "KRW": "원",
    "won": "원",
}


# English names for Korean unit words, for models written with Korean units.
_EN_UNITS = {
    "만원": "10k KRW",
    "억원": "100M KRW",
    "원": "KRW",
    "명": "people",
    "년": "year",
    "개월": "month",
    "월": "month",
    "주": "week",
    "일": "day",
    "시간": "hour",
    "분": "minute",
    "개": "units",
}


def unit_text(unit, language: str | None = None) -> str:
    """A unit as shown to the reader, with unit words in the current language.

    Korean charts show common English unit words in Korean (``year`` as 년) and
    English charts show Korean unit words in English (``만원`` as 10k KRW). Only
    whole words are replaced; the model's own unit strings stay unchanged.
    """
    if unit is None:
        return ""
    import re

    text = str(unit)
    if (language or get_lang()) == "ko":
        return re.sub(r"[A-Za-z]+", lambda m: _KO_UNITS.get(m.group(0), m.group(0)), text)
    return re.sub(r"[가-힣]+", lambda m: _EN_UNITS.get(m.group(0), m.group(0)), text)
