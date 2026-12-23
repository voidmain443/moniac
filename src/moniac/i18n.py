"""Language settings (``en`` / ``ko``) for messages, table headers and plot labels.

English is the default, whatever the system locale. :func:`set_lang` switches the
language in a session, and the ``MONIAC_LANG`` environment variable (``MONIAC_LANG=ko``)
sets it for every session.
"""

from __future__ import annotations

import os

from .errors import SHOWN, printable, shown_text

SUPPORTED = ("en", "ko")
_lang: str | None = None


def _detect() -> str:
    code = os.environ.get("MONIAC_LANG", "")[:2].lower()
    return code if code in SUPPORTED else "en"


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
    """Pick the right language from an ``{"en": ..., "ko": ...}`` mapping.

    Plain strings are returned unchanged. Any other value is given as text: the front
    matter of a model is YAML, in which ``title: 2024`` is a number.
    """
    if text is None or isinstance(text, str):
        return text
    if not isinstance(text, dict):
        return str(text)
    lang = lang or get_lang()
    codes = [code for code in (lang, "en", "ko") if code in text]
    got = text[codes[0]] if codes else next(iter(text.values()), None)
    return got if got is None or isinstance(got, str) else str(got)


MESSAGES: dict[str, dict[str, str]] = {
    # --- parsing -----------------------------------------------------------
    "parse_line": {
        "en": "line {line}: cannot read this definition: {text}",
        "ko": "{line}번째 줄: 정의를 읽을 수 없습니다: {text}",
    },
    "front_matter_yaml": {
        "en": "line {line}: the front matter is not YAML that moniac can read ({error})",
        "ko": "{line}번째 줄: 머리말이 moniac이 읽을 수 있는 YAML이 아닙니다({error})",
    },
    "front_matter_alias": {
        "en": "line {line}: the front matter uses an anchor or an alias of YAML (&name, *name); write each value where it stands",
        "ko": "{line}번째 줄: 머리말에 YAML의 앵커나 별칭(&name, *name)이 있습니다. 값은 쓰이는 자리마다 직접 적어 주십시오",
    },
    "front_matter_setting": {
        "en": "the time setting {setting} in the front matter is '{text}', which is not a number",
        "ko": "머리말의 시간 설정 {setting}에 적힌 '{text}'은(는) 숫자가 아닙니다",
    },
    "where_front_matter": {
        "en": "front matter",
        "ko": "머리말",
    },
    "where_experiment": {
        "en": "thought experiment {name}",
        "ko": "사고실험 {name}",
    },
    "where_game": {
        "en": "game",
        "ko": "게임",
    },
    "spec_experiment": {
        "en": "{where}: a thought experiment is a mapping with 'id' and 'params', not '{text}'",
        "ko": "{where}: 사고실험은 'id'와 'params'가 든 매핑이어야 하는데 '{text}'입니다",
    },
    "spec_mapping": {
        "en": "{where}: '{key}' must be a mapping from names to values, not '{text}'",
        "ko": "{where}: '{key}'에는 이름에서 값으로 가는 매핑을 써야 하는데 '{text}'입니다",
    },
    "spec_list": {
        "en": "{where}: '{key}' must be a list, not '{text}'",
        "ko": "{where}: '{key}'에는 목록을 써야 하는데 '{text}'입니다",
    },
    "spec_text": {
        "en": "{where}: '{key}' must be text, not '{text}'",
        "ko": "{where}: '{key}'에는 텍스트를 써야 하는데 '{text}'입니다",
    },
    "spec_number": {
        "en": "{where}: '{key}' must be a finite number, not '{text}'",
        "ko": "{where}: '{key}'에는 유한한 숫자를 써야 하는데 '{text}'입니다",
    },
    "spec_whole": {
        "en": "{where}: '{key}' must be a whole number, not '{text}'",
        "ko": "{where}: '{key}'에는 정수를 써야 하는데 '{text}'입니다",
    },
    "spec_positive": {
        "en": "{where}: '{key}' must be larger than 0, not '{text}'",
        "ko": "{where}: '{key}'에는 0보다 큰 수를 써야 하는데 '{text}'입니다",
    },
    "spec_bool": {
        "en": "{where}: '{key}' must be true or false, not '{text}'",
        "ko": "{where}: '{key}'에는 true나 false를 써야 하는데 '{text}'입니다",
    },
    "spec_missing": {
        "en": "{where}: '{key}' is missing",
        "ko": "{where}: '{key}'이(가) 없습니다",
    },
    "spec_key": {
        "en": "{where}: '{key}' is not one of its settings: {names}",
        "ko": "{where}: '{key}'은(는) 쓸 수 있는 설정이 아닙니다. 쓸 수 있는 설정: {names}",
    },
    "spec_constant": {
        "en": "{where}: '{name}' is not a constant of the model.{hint}",
        "ko": "{where}: '{name}'은(는) 모형의 상수가 아닙니다.{hint}",
    },
    "spec_input": {
        "en": "{where}: '{name}' is not a constant, a lookup or a data variable of the model.{hint}",
        "ko": "{where}: '{name}'은(는) 모형의 상수, 표 함수, 자료 변수가 아닙니다.{hint}",
    },
    "spec_data": {
        "en": "{where}: '{name}' is not a data variable of the model.{hint}",
        "ko": "{where}: '{name}'은(는) 모형의 자료 변수가 아닙니다.{hint}",
    },
    "spec_points": {
        "en": "{where}: '{key}' is a lookup and takes a list of points such as "
        "[[0, 0], [1, 3]], not '{text}'",
        "ko": "{where}: '{key}'은(는) 표 함수이므로 [[0, 0], [1, 3]] 같은 점의 목록을 "
        "써야 하는데 '{text}'입니다",
    },
    "spec_run_input": {
        "en": "{where}: '{key}' belongs to the model and is not a setting of the run. To change "
        "it in both runs, write it under 'baseline' and under 'params'",
        "ko": "{where}: '{key}'은(는) 모형에 속하며 실행의 설정이 아닙니다. 두 실행에서 모두 "
        "바꾸려면 'baseline'과 'params'에 각각 쓰십시오",
    },
    "spec_two_seeds": {
        "en": "{where}: 'seed' and 'rng' mean the same and differ: {seed} and {rng}",
        "ko": "{where}: 'seed'와 'rng'는 뜻이 같은데 값이 다릅니다: {seed}, {rng}",
    },
    "spec_id_baseline": {
        "en": "{where}: the id '{name}' is the name of the baseline run; give the experiment another",
        "ko": "{where}: id '{name}'은(는) 기준 시나리오의 이름이므로 다른 id를 쓰십시오",
    },
    "spec_same_id": {
        "en": "two thought experiments have the id '{name}'",
        "ko": "id가 '{name}'인 사고실험이 둘입니다",
    },
    "spec_variable": {
        "en": "{where}: '{name}' is not a variable that a run records.{hint}",
        "ko": "{where}: '{name}'은(는) 실행 결과에 나오는 변수가 아닙니다.{hint}",
    },
    "spec_column": {
        "en": "{where}: '{name}' does not name one element of the variable; write it as {example}",
        "ko": "{where}: '{name}'은(는) 변수의 한 원소를 가리키지 않습니다. {example}처럼 쓰십시오",
    },
    "spec_method": {
        "en": "there is no integration method '{text}'; the methods are {methods}",
        "ko": "'{text}'(이)라는 적분 방법은 없습니다. 쓸 수 있는 방법: {methods}",
    },
    "spec_element": {
        "en": "{where}: {error}",
        "ko": "{where}: {error}",
    },
    "vensim_comparison_row": {
        "en": "line {line}: the equation of '{name}' has comparisons in a row, as in a > b > c, and Vensim's documentation does not say how they are grouped: write the parentheses, (a > b) > c",
        "ko": "{line}번째 줄: '{name}'의 방정식에 a > b > c처럼 비교가 이어져 있는데, Vensim 문서에는 이를 어떻게 묶는지가 없습니다. (a > b) > c처럼 괄호를 적어 주십시오",
    },
    "vensim_range_number": {
        "en": "line {line}: the numbered range {text} writes a number with digits other than 0 to 9",
        "ko": "{line}번째 줄: 번호 범위 {text}의 숫자에 0부터 9까지가 아닌 글자가 있습니다",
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
    "parse_unit_twice": {
        "en": "line {line}: a definition has one unit, before the '=' or at the end, not both: {text}",
        "ko": "{line}번째 줄: 단위는 '=' 앞이나 줄 끝 가운데 한 곳에만 씁니다: {text}",
    },
    "parse_points": {
        "en": "line {line}: cannot read the points of this lookup; write them as (x, y) with numbers, like (0, 1), (5, 6): {text}",
        "ko": "{line}번째 줄: 표 함수의 점을 읽을 수 없습니다. (0, 1), (5, 6)처럼 숫자로 된 (x, y)로 씁니다: {text}",
    },
    "parse_data_value": {
        "en": "line {line}: the value of data '{name}' must be a number, not '{text}'",
        "ko": "{line}번째 줄: 자료 '{name}'의 값은 숫자여야 하는데 '{text}'입니다",
    },
    "parse_setting": {
        "en": "line {line}: cannot read '{text}'; settings are written key=value, like stop=100",
        "ko": "{line}번째 줄: '{text}'를 읽을 수 없습니다. 설정은 stop=100처럼 키=값으로 씁니다",
    },
    "parse_setting_value": {
        "en": "line {line}: '{text}' is not a valid value of {setting}",
        "ko": "{line}번째 줄: '{text}'는 {setting}의 값으로 쓸 수 없습니다",
    },
    "parse_method": {
        "en": "line {line}: '{text}' is not an integration method; use one of {methods}",
        "ko": "{line}번째 줄: '{text}'라는 적분법은 없습니다. {methods} 가운데 하나를 쓰십시오",
    },
    "line_error": {
        "en": "line {line}: {error}",
        "ko": "{line}번째 줄: {error}",
    },
    "parse_directive": {
        "en": "line {line}: unknown directive {text}",
        "ko": "{line}번째 줄: 알 수 없는 지시어입니다: {text}",
    },
    "equation_syntax": {
        "en": "equation of '{owner}' has a syntax error: {text}",
        "ko": "'{owner}' 식에 문법 오류가 있습니다: {text}",
    },
    "equation_number": {
        "en": "equation of '{owner}' has a number that is not written in decimal: {text} (write numbers like 16, 0.25, 1_000 or 1e-3)",
        "ko": "'{owner}' 식에 십진수로 쓰지 않은 수가 있습니다: {text} (16, 0.25, 1_000, 1e-3처럼 씁니다)",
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
    "names_more": {"en": "{names} and {count} more", "ko": "{names} 외 {count}개"},
    "did_you_mean": {"en": " Did you mean {options}?", "ko": " 혹시 {options}?"},
    "unknown_function": {
        "en": "unknown function '{name}' in '{owner}'.{hint}",
        "ko": "'{owner}' 식에 알 수 없는 함수 '{name}'가 있습니다.{hint}",
    },
    "not_a_function": {
        "en": "'{name}' is a variable, not a function or lookup (in '{owner}')",
        "ko": "'{name}'는 함수나 표 함수가 아니라 변수입니다 (사용 위치: '{owner}')",
    },
    "lookup_as_value": {
        "en": "lookup '{name}' must be called with an input, like {name}(x) (in '{owner}')",
        "ko": "표 함수 '{name}'는 {name}(x)처럼 입력값과 함께 써야 합니다 (사용 위치: '{owner}')",
    },
    "arity": {
        "en": "{name}() takes {expected} argument(s) but got {got} (in '{owner}')",
        "ko": "{name}() 함수의 인수는 {expected}개인데 {got}개를 넣었습니다 (사용 위치: '{owner}')",
    },
    "value_nan": {
        "en": "'{name}' cannot hold NaN, in a value or a point, because a model file has no way to write it; give a number (infinity, math.inf, is one)",
        "ko": "'{name}'의 값이나 점에는 NaN을 쓸 수 없습니다. 모형 파일에 NaN을 적을 방법이 없기 때문입니다. 숫자를 쓰십시오(무한대 math.inf도 됩니다)",
    },
    "write_setting": {
        "en": "the setting {setting} is '{text}', which the settings of an SD-Markdown document cannot hold, because it would read back as something else: give the model another {setting}, or save it as JSON",
        "ko": "설정 {setting}의 값 '{text}'은(는) 다시 읽으면 다른 값이 되므로 SD-Markdown 문서의 설정에 쓸 수 없습니다. 모형의 {setting}을(를) 바꾸거나 모형을 JSON으로 저장하십시오",
    },
    "ir_equation_deep": {
        "en": "equation of '{owner}' is nested more than {nested} levels deep, or has more than {row} terms on the way to one value, the limits of a model in JSON: split it into several variables",
        "ko": "'{owner}' 식이 {nested}단계보다 깊게 중첩되었거나 값 하나에 이르는 항이 {row}개를 넘습니다. JSON 형식 모형의 한도를 넘으므로 변수 여러 개로 나누십시오",
    },
    "ir_deep": {
        "en": "this model in JSON is nested too deep to read: an equation has at most {nested} levels and at most {row} terms on the way to one value",
        "ko": "이 JSON 모형은 너무 깊게 중첩되어 읽을 수 없습니다. 식 하나의 한도는 {nested}단계이고, 값 하나에 이르는 항은 {row}개까지입니다",
    },
    "game_period": {
        "en": "the 'period' of the game, {period}, is less than one time step of the model (dt = {dt}), and a round lasts at least one step. Give a period of at least one step, or the model a smaller dt",
        "ko": "게임의 'period' {period}이(가) 모형의 타임스텝(dt = {dt})보다 짧습니다. 한 라운드는 타임스텝 하나 이상이어야 합니다. period를 타임스텝 이상으로 하거나 모형의 dt를 줄이십시오",
    },
    "steps_too_many": {
        "en": "step by step to {stop}, this run would keep {count} values ({rows} time steps, {columns} columns), more than the {limit} that a run keeps: choose an earlier stop (the horizon of a game) or a larger dt (now {dt})",
        "ko": "{stop}까지 타임스텝마다 실행하면 값을 {count}개 보관해야 합니다(타임스텝 {rows}개, {columns}열). 한 번의 실행이 보관하는 한도 {limit}개를 넘습니다. 끝나는 시각(게임의 horizon)을 앞당기거나 dt(지금 {dt})를 키우십시오",
    },
    "const_nan": {
        "en": "constant '{name}' cannot be NaN, which a model file has no way to write; give "
        "a number (infinity, math.inf, is one)",
        "ko": "상수 '{name}'의 값은 NaN일 수 없습니다. 모형 파일에 NaN을 적을 방법이 없기 "
        "때문입니다. 숫자를 쓰십시오(무한대 math.inf는 쓸 수 있습니다)",
    },
    "magic_args": {
        "en": "cannot read the arguments of {magic}: {error}. Usage: {usage}",
        "ko": "{magic}의 인자를 읽을 수 없습니다: {error}. 사용법: {usage}",
    },
    "comparison_argument": {
        "en": "{name}() in '{owner}' cannot take a comparison as argument {pos} ({role}): "
        "{arg}. Equations have no keyword arguments, so time=3 reads as the comparison "
        "time = 3; write the arguments in order: {form}",
        "ko": "'{owner}'의 {name}() 함수는 {pos}번째 인수({role}) 자리에 비교식을 받을 수 "
        "없습니다: {arg}. 식에는 키워드 인수가 없어서 time=3은 비교식 time = 3으로 읽힙니다. "
        "인수를 순서대로 쓰십시오: {form}",
    },
    "arg_time": {"en": "a time", "ko": "시간"},
    "arg_initial": {"en": "an initial value", "ko": "초기값"},
    "arg_order": {"en": "an order", "ko": "차수"},
    "arg_rate": {"en": "a discount rate", "ko": "할인율"},
    "arg_factor": {"en": "a factor", "ko": "계수"},
    "arg_capacity": {"en": "a capacity", "ko": "용량"},
    "arg_flow": {"en": "a rate of flow", "ko": "유량"},
    "expr_table": {
        "en": "{name}() takes a lookup (what m.lookup() returns) as its first argument, not {what}",
        "ko": "{name}()의 첫 인수는 표 함수(m.lookup()이 돌려준 것)여야 하는데 {what}을(를) 넣었습니다",
    },
    "expr_data": {
        "en": "get_data_at_time() takes a data variable (what m.data() returns) as its first argument, not {what}",
        "ko": "get_data_at_time()의 첫 인수는 자료 변수(m.data()가 돌려준 것)여야 하는데 {what}을(를) 넣었습니다",
    },
    "expr_action": {
        "en": "vector_select() has no action '{action}'; use one of {actions}",
        "ko": "vector_select()에 '{action}'(이)라는 동작은 없습니다. {actions} 가운데 하나를 쓰십시오",
    },
    "table_argument": {
        "en": "argument {place} of {name}() in '{owner}' is the name of a lookup, not '{arg}'",
        "ko": "'{owner}'에서 {name}()의 {place}번째 인수는 표 함수의 이름이어야 하는데 '{arg}'을(를) 넣었습니다",
    },
    "data_argument": {
        "en": "argument {place} of {name}() in '{owner}' is the name of a data variable, not '{arg}'",
        "ko": "'{owner}'에서 {name}()의 {place}번째 인수는 자료 변수의 이름이어야 하는데 '{arg}'을(를) 넣었습니다",
    },
    "select_action": {
        "en": "the fourth argument of VECTOR_SELECT() in '{owner}' is one of the numbers 0 (sum), 1 (product), 2 (smallest), 3 (largest) and 4 (mean), not '{arg}'",
        "ko": "'{owner}'에서 VECTOR_SELECT()의 넷째 인수는 0(합), 1(곱), 2(최솟값), 3(최댓값), 4(평균) 가운데 하나여야 하는데 '{arg}'을(를) 넣었습니다",
    },
    "select_dims": {
        "en": "'{arg}' in VECTOR_SELECT() in '{owner}' has the dimension {extra}, which the selected values do not keep",
        "ko": "'{owner}'의 VECTOR_SELECT()에서 '{arg}'에 차원 {extra}이(가) 있는데, 고른 값에는 이 차원이 남지 않습니다",
    },
    "array_no_dims": {
        "en": "{func}() in '{owner}' works on the elements of a dimension, and this model has none",
        "ko": "'{owner}'의 {func}()는 차원의 원소를 다루는 함수인데 이 모형에는 차원이 없습니다",
    },
    "along_dim": {
        "en": "{func}() in '{owner}' does not say which dimension it works along: mark exactly one with '!', as in {func}(x[region!], ...)",
        "ko": "'{owner}'의 {func}()가 어느 차원을 따라 계산하는지 알 수 없습니다. {func}(x[region!], ...)처럼 차원 하나에만 '!'를 붙이십시오",
    },
    "allocate_dims": {
        "en": "'{arg}' in ALLOCATE_BY_PRIORITY() in '{owner}' has the dimension '{dim}' of the requesters: the width and the supply are the same for all of them",
        "ko": "'{owner}'의 ALLOCATE_BY_PRIORITY()에서 '{arg}'에 요청자의 차원 '{dim}'이(가) 있습니다. 폭과 공급량은 모든 요청자에게 같은 값이어야 합니다",
    },
    "conveyor_limit": {
        "en": "DELAY_CONVEYOR(): the transit time is not a number, or it is more than {limit} time steps",
        "ko": "DELAY_CONVEYOR(): 통과 시간이 수가 아니거나 타임스텝 {limit}개보다 깁니다",
    },
    "stateful_here": {
        "en": "{name}() keeps its own state and cannot be used in '{owner}' here",
        "ko": "{name}() 함수는 내부에 저량을 두므로 '{owner}'의 이 위치에서 쓸 수 없습니다",
    },
    "algebraic_loop": {
        "en": "simultaneous equations (algebraic loop) without a stock: {cycle}. Put a stock, SMOOTH or DELAY on the loop, or solve the equations by hand.",
        "ko": "저량 없이 서로를 참조하는 연립방정식(대수 루프)이 있습니다: {cycle}. 순환 경로에 저량, SMOOTH, DELAY를 넣거나 식을 직접 풀어서 쓰십시오.",
    },
    "init_loop": {
        "en": "initial values depend on each other in a circle: {cycle}",
        "ko": "초기값끼리 서로를 참조하는 순환이 있습니다: {cycle}",
    },
    "const_depends": {
        "en": "constant '{name}' may only use numbers and other constants, but uses '{dep}'. Declare it as aux instead.",
        "ko": "상수 '{name}'에는 숫자와 다른 상수만 쓸 수 있는데 '{dep}'를 썼습니다. aux로 선언하십시오.",
    },
    "time_function_const": {
        "en": "{name}() changes with the time and cannot be used in the constant '{owner}'. Declare it as aux instead.",
        "ko": "{name}() 함수는 시각에 따라 값이 바뀌므로 상수 '{owner}'에 쓸 수 없습니다. aux로 선언하십시오.",
    },
    "flow_endpoint": {
        "en": "flow '{flow}' connects to '{name}', which is not a stock",
        "ko": "유량 '{flow}'가 저량이 아닌 '{name}'에 연결되어 있습니다",
    },
    "stock_both": {
        "en": "stock '{name}' has both INTEG(...) and connected flows; use one or the other",
        "ko": "저량 '{name}'에 INTEG(...)와 연결된 유량이 함께 있습니다. 둘 중 하나만 쓰십시오",
    },
    "unknown_param": {
        "en": "'{name}' is not a constant, lookup or data variable of this model.{hint}",
        "ko": "'{name}'는 이 모형의 상수, 표 함수, 자료 변수가 아닙니다.{hint}",
    },
    # --- named dimensions ---------------------------------------------------
    "dim_bad_name": {
        "en": "'{name}' cannot be used as the name of a dimension",
        "ko": "'{name}' 이름은 차원 이름으로 쓸 수 없습니다",
    },
    "dim_bad_label": {
        "en": "'{label}' cannot be an element of dimension '{dim}': an element is words of visible characters with one blank between them, without commas, square brackets, quotes, backslashes or ! # ; : =",
        "ko": "'{label}'는 차원 '{dim}'의 원소가 될 수 없습니다. 원소 이름은 눈에 보이는 문자로 된 낱말을 공백 하나로 구분해 적으며, 쉼표, 대괄호, 따옴표, 역슬래시와 ! # ; : = 를 쓸 수 없습니다",
    },
    "dim_empty": {
        "en": "dimension '{dim}' has no elements",
        "ko": "차원 '{dim}'에 원소가 없습니다",
    },
    "dim_label_twice": {
        "en": "dimension '{dim}' has the element '{label}' twice",
        "ko": "차원 '{dim}'에 원소 '{label}'가 두 번 나옵니다",
    },
    "dim_no_label": {
        "en": "'{label}' is not an element of dimension '{dim}' ({elements})",
        "ko": "'{label}'는 차원 '{dim}'의 원소가 아닙니다 ({elements})",
    },
    "dim_type": {
        "en": "a dimension is a moniac.Dim or its name, not {what}",
        "ko": "차원은 moniac.Dim 객체나 그 이름으로 지정합니다. {what}는 쓸 수 없습니다",
    },
    "dim_redefined": {
        "en": "dimension '{dim}' is already defined with other elements",
        "ko": "차원 '{dim}'는 이미 다른 원소로 정의되어 있습니다",
    },
    "dim_name_clash": {
        "en": "'{name}' is the name of a dimension and of a variable; give one of them another name",
        "ko": "'{name}'가 차원 이름이면서 변수 이름입니다. 둘 중 하나의 이름을 바꾸십시오",
    },
    "dim_label_clash": {
        "en": "'{label}', an element of dimension '{dim}', is also the name of a dimension; give one of them another name",
        "ko": "차원 '{dim}'의 원소 '{label}'가 차원 이름과 같습니다. 둘 중 하나의 이름을 바꾸십시오",
    },
    "dim_unknown": {
        "en": "'{owner}' has the unknown dimension '{dim}'.{hint}",
        "ko": "'{owner}'에 정의되지 않은 차원 '{dim}'가 있습니다.{hint}",
    },
    "dim_twice": {
        "en": "'{owner}' has the dimension '{dim}' twice",
        "ko": "'{owner}'에 차원 '{dim}'가 두 번 나옵니다",
    },
    "dim_not_allowed": {
        "en": "'{owner}' is a {kind} and cannot have dimensions",
        "ko": "'{owner}'는 {kind} 요소이므로 차원을 가질 수 없습니다",
    },
    "dims_needed": {
        "en": "'{owner}' is given values or equations by element, so it needs its dimensions (dims=, or [dimension] after its name)",
        "ko": "'{owner}'에 원소별 값이나 식을 주려면 차원을 지정해야 합니다(dims= 또는 이름 뒤의 [차원])",
    },
    "dim_none": {"en": "none", "ko": "없음"},
    "numbers_too_many": {
        "en": "equation of '{owner}' computes {count} numbers at a time, one for each combination of {dims}; an expression may compute at most {limit}",
        "ko": "'{owner}' 식은 한 번에 숫자를 {count}개 계산합니다({dims}의 조합마다 하나). 식 하나가 한 번에 계산할 수 있는 숫자는 {limit}개까지입니다",
    },
    "dims_too_many": {
        "en": "'{owner}' has {count} dimensions; a variable may have at most {limit}",
        "ko": "'{owner}'의 차원은 {count}개입니다. 변수 하나의 차원은 {limit}개까지입니다",
    },
    "dims_meet_too_many": {
        "en": "equation of '{owner}' brings {count} dimensions together in one expression; an expression may work over at most {limit} dimensions at a time",
        "ko": "'{owner}' 식의 한 표현식에서 차원 {count}개가 만납니다. 표현식 하나에서 만날 수 있는 차원은 {limit}개까지입니다",
    },
    "values_too_many": {
        "en": "'{owner}' has {count} values, one for each combination of {dims}, and the variables before it have {have}; the variables of one model may have at most {limit} values in all. Use fewer dimensions, or dimensions with fewer elements",
        "ko": "'{owner}'의 값은 {count}개입니다({dims}의 조합마다 하나). 앞선 변수들의 값은 {have}개이고, 한 모형의 변수가 담을 수 있는 값은 모두 합쳐 {limit}개까지입니다. 차원의 수나 차원의 원소를 줄이십시오",
    },
    "values_too_many_hidden": {
        "en": "a hidden variable of '{owner}' has {count} values, one for each combination of {dims}, and the variables before it have {have}; the variables of one model, the hidden ones of its smooths and delays included, may have at most {limit} values in all. Use fewer dimensions, or dimensions with fewer elements",
        "ko": "'{owner}'의 숨은 변수의 값은 {count}개입니다({dims}의 조합마다 하나). 앞선 변수들의 값은 {have}개이고, 한 모형의 변수가 담을 수 있는 값은 평활과 지연의 숨은 변수까지 합쳐 {limit}개까지입니다. 차원의 수나 차원의 원소를 줄이십시오",
    },
    "dim_mismatch": {
        "en": "the equation of '{owner}' has the dimension {extra}, which '{owner}' does not have (its dimensions: {have}). Give '{owner}' that dimension, select one element (x[element]), or remove the dimension with SUM(x[dimension!])",
        "ko": "'{owner}'의 식에 차원 {extra}가 있지만 '{owner}'에는 그 차원이 없습니다('{owner}'의 차원: {have}). '{owner}'에 그 차원을 주거나, 원소 하나를 고르거나(x[원소]), SUM(x[차원!])으로 차원을 없애십시오",
    },
    "flow_dims": {
        "en": "flow '{flow}' has the dimension {extra}, which its stock '{stock}' does not have",
        "ko": "유량 '{flow}'에 차원 {extra}가 있지만 연결된 저량 '{stock}'에는 그 차원이 없습니다",
    },
    "sub_no_dims": {
        "en": "'{var}' has no dimensions, so {text} cannot be read (used in '{owner}')",
        "ko": "'{var}'에는 차원이 없으므로 {text}를 읽을 수 없습니다 (사용 위치: '{owner}')",
    },
    "sub_unknown": {
        "en": "'{sub}' in {text} (used in '{owner}') is neither a dimension of '{var}' ({dims}) nor one of their elements.{hint}",
        "ko": "{text}의 '{sub}'는 '{var}'의 차원({dims})도 그 원소도 아닙니다 (사용 위치: '{owner}').{hint}",
    },
    "sub_ambiguous": {
        "en": "'{sub}' in {text} (used in '{owner}') is an element of more than one dimension of '{var}': {dims}",
        "ko": "{text}의 '{sub}'는 '{var}'의 여러 차원({dims})에 있는 원소입니다 (사용 위치: '{owner}')",
    },
    "sub_twice": {
        "en": "{text} (used in '{owner}') gives the dimension '{dim}' twice",
        "ko": "{text}에 차원 '{dim}'가 두 번 나옵니다 (사용 위치: '{owner}')",
    },
    "sub_mark_element": {
        "en": "{text} (used in '{owner}'): '!' marks a dimension, and '{sub}' is an element",
        "ko": "{text}: '!'는 차원에 붙이는 표시인데 '{sub}'는 원소입니다 (사용 위치: '{owner}')",
    },
    "mark_outside": {
        "en": "'{dim}!' in '{owner}' is not inside SUM, PROD, VMIN or VMAX: write SUM({text}), or leave out the '!'",
        "ko": "'{owner}'의 '{dim}!'가 SUM, PROD, VMIN, VMAX 안에 있지 않습니다. SUM({text})처럼 쓰거나 '!'를 지우십시오",
    },
    "reduce_no_mark": {
        "en": "{func}() in '{owner}' does not say which dimension it removes: mark it with '!', as in {func}(x[region!])",
        "ko": "'{owner}'의 {func}()가 어느 차원을 없애는지 알 수 없습니다. {func}(x[region!])처럼 차원에 '!'를 붙이십시오",
    },
    "elmcount_arg": {
        "en": "ELMCOUNT() in '{owner}' takes the name of a dimension",
        "ko": "'{owner}'의 ELMCOUNT()에는 차원 이름을 넣어야 합니다",
    },
    "dim_as_value": {
        "en": "'{name}' is a dimension, not a variable (used in '{owner}'); ELMCOUNT({name}) gives the number of its elements",
        "ko": "'{name}'는 변수가 아니라 차원입니다 (사용 위치: '{owner}'). 원소 수는 ELMCOUNT({name})로 구합니다",
    },
    "values_count": {
        "en": "'{owner}' needs {expected} values, one for each element of {dims}, and has {got}",
        "ko": "'{owner}'에는 {dims}의 원소마다 하나씩 값 {expected}개가 필요한데 {got}개가 있습니다",
    },
    "values_number": {
        "en": "the values of '{owner}' by element must be numbers, not {value}",
        "ko": "'{owner}'의 원소별 값은 숫자여야 합니다 ({value})",
    },
    "values_levels": {
        "en": "the value of '{owner}' has {got} index level(s); its dimensions {dims} need one level each",
        "ko": "'{owner}'에 준 값의 인덱스 수준이 {got}개입니다. 차원 {dims}마다 수준이 하나씩 있어야 합니다",
    },
    "values_missing": {
        "en": "the value of '{owner}' has no entry for {text}",
        "ko": "'{owner}'에 준 값에 {text}의 값이 없습니다",
    },
    "values_shape": {
        "en": "the value of '{owner}' has the shape {got}; its dimensions {dims} need {expected}",
        "ko": "'{owner}'에 준 값의 모양이 {got}입니다. 차원 {dims}에는 {expected}이어야 합니다",
    },
    "key_unknown": {
        "en": "'{sub}' is not an element of the dimensions of '{owner}' ({dims}).{hint}",
        "ko": "'{sub}'는 '{owner}'의 차원({dims})에 있는 원소가 아닙니다.{hint}",
    },
    "case_count": {
        "en": "'{owner}' is written {text}, but its dimensions are {dims}",
        "ko": "'{owner}'를 {text}로 썼지만 차원은 {dims}입니다",
    },
    "case_unknown": {
        "en": "'{sub}' is not an element of dimension '{dim}' (in the definition of '{owner}').{hint}",
        "ko": "'{sub}'는 차원 '{dim}'의 원소가 아닙니다 ('{owner}'의 정의).{hint}",
    },
    "cases_missing": {
        "en": "{text} has no equation: '{owner}' is defined element by element, and every element needs one",
        "ko": "{text}의 식이 없습니다. '{owner}'는 원소별로 정의했으므로 모든 원소에 식이 있어야 합니다",
    },
    "cases_twice": {
        "en": "{text} has more than one equation in the definition of '{owner}'",
        "ko": "'{owner}'의 정의에서 {text}의 식이 두 번 이상 나옵니다",
    },
    "stock_net_cases": {
        "en": "stock '{name}' has net= and initial values given as an expression for each element; give the initial values as numbers, or through a constant with dimensions",
        "ko": "저량 '{name}'에 net=과 원소별 초기값 식을 함께 줄 수 없습니다. 초기값을 숫자로 주거나 차원이 있는 상수로 주십시오",
    },
    "dim_override": {
        "en": "'{name}' has dimensions: give it a number, values by element (a dictionary, a pandas Series or an array), or an array with one more axis in front for the runs of an ensemble; a constant with dimensions cannot vary in time",
        "ko": "'{name}'에는 차원이 있습니다. 숫자, 원소별 값(딕셔너리, pandas Series, 배열), 또는 앙상블 실행 축을 맨 앞에 더한 배열을 주십시오. 차원이 있는 상수는 시간에 따라 바꿀 수 없습니다",
    },
    "expr_no_dim": {
        "en": "'{expr}' has no dimension '{dim}' (its dimensions: {dims})",
        "ko": "'{expr}'에는 차원 '{dim}'가 없습니다 (차원: {dims})",
    },
    "expr_reduce_inside": {
        "en": "the dimension '{dim}' of '{expr}' comes only from inside another SUM, PROD, VMIN or VMAX; make that part an auxiliary of its own first",
        "ko": "'{expr}'의 차원 '{dim}'는 다른 SUM, PROD, VMIN, VMAX 안에서만 나옵니다. 그 부분을 먼저 보조변수로 따로 만드십시오",
    },
    "expr_sel_many": {
        "en": "sel() and isel() take one element for each dimension; '{value}' is not one",
        "ko": "sel()과 isel()에는 차원마다 원소 하나를 줍니다. '{value}'는 원소 하나가 아닙니다",
    },
    "parse_dim": {
        "en": "line {line}: cannot read this dimension: {text}. Write: dim region: seoul, busan",
        "ko": "{line}번째 줄: 차원 정의를 읽을 수 없습니다: {text}. 예: 차원 지역: 서울, 부산",
    },
    "parse_values": {
        "en": "line {line}: the values of '{name}' must be numbers separated by commas: {text}",
        "ko": "{line}번째 줄: '{name}'의 값은 쉼표로 나눈 숫자여야 합니다: {text}",
    },
    "parse_subscript_unit": {
        "en": "line {line}: {error} A unit before the '=' needs a blank in front of its bracket in a model with dimensions: {name} [unit] = ...",
        "ko": "{line}번째 줄: {error} 차원이 있는 모형에서 '=' 앞에 단위를 쓰려면 대괄호 앞에 빈칸을 두십시오: {name} [단위] = ...",
    },
    "parse_case_kind": {
        "en": "line {line}: '{name}' is defined as {first} on line {first_line} and as {second} here",
        "ko": "{line}번째 줄: '{name}'를 {first_line}번째 줄에서는 {first}로, 여기서는 {second}로 정의했습니다",
    },
    "parse_case_differs": {
        "en": "line {line}: the parts of '{name}' must have the same {what}; line {first_line} has another",
        "ko": "{line}번째 줄: '{name}'의 부분들은 {what}가 같아야 합니다. {first_line}번째 줄과 다릅니다",
    },
    "parse_case_dims": {"en": "dimensions", "ko": "차원"},
    "parse_case_ends": {"en": "source and target", "ko": "출발 저량과 도착 저량"},
    "parse_case_unit": {"en": "unit", "ko": "단위"},
    "parse_case_whole": {
        "en": "line {line}: '{name}' is defined for all elements on line {first_line}; it cannot also be defined element by element",
        "ko": "{line}번째 줄: '{name}'는 {first_line}번째 줄에서 모든 원소에 대해 정의했으므로 원소별로 다시 정의할 수 없습니다",
    },
    "parse_case_integ": {
        "en": "line {line}: INTEG() defines '{name}' for all its elements at once: write {name}[dimension] = INTEG(rate, initial), with a number for each element after the rate if the initial values differ",
        "ko": "{line}번째 줄: INTEG()는 '{name}'의 모든 원소를 한꺼번에 정의합니다. {name}[차원] = INTEG(변화율, 초기값)으로 쓰고, 초기값이 원소마다 다르면 변화율 뒤에 원소별 숫자를 나열하십시오",
    },
    "equilibrium_guess": {
        "en": "'{name}' in guess= is not a stock of this model; stocks: {stocks}",
        "ko": "guess=의 '{name}'는 이 모형의 저량이 아닙니다. 저량: {stocks}",
    },
    "ensemble_family": {
        "en": "'{name}' has dimensions; ask for one of its columns, such as '{example}', or use to_xarray()",
        "ko": "'{name}'에는 차원이 있습니다. '{example}' 같은 열 하나를 고르거나 to_xarray()를 쓰십시오",
    },
    "sd_get_unknown": {
        "en": "'{name}' is not a variable of this table.{hint}",
        "ko": "'{name}'는 이 표에 있는 변수가 아닙니다.{hint}",
    },
    # --- Python expressions (moniac.Variable, moniac.Expr) -------------------
    "expr_bool": {
        "en": "'{expr}' has no True/False value while the model is being built: it is computed at every time step of a run. Use mn.where(condition, a, b) instead of if/else, mn.minimum/mn.maximum instead of min/max, and & | ~ instead of and/or/not (with parentheses around each comparison).",
        "ko": "'{expr}'는 모형을 만드는 동안에는 참·거짓 값이 없습니다. 이 식은 시뮬레이션의 매 시점에 계산됩니다. if/else 대신 mn.where(조건, a, b)를, min/max 대신 mn.minimum/mn.maximum을, and/or/not 대신 & | ~ 를 쓰십시오(비교식마다 괄호를 씌웁니다).",
    },
    "expr_number": {
        "en": "'{expr}' is part of a model, not a number: run the model to get its values (m.run()), or use mn.exp, mn.log ... instead of the math module.",
        "ko": "'{expr}'는 모형의 일부라서 아직 값이 없습니다. 값을 보려면 모형을 실행하고(m.run()), math 모듈 대신 mn.exp, mn.log 등을 쓰십시오.",
    },
    "expr_array": {
        "en": "an array or list cannot be one equation; make one variable per element, for example with a for loop or a list comprehension",
        "ko": "배열이나 리스트는 식 하나가 될 수 없습니다. for 문이나 리스트 컴프리헨션으로 원소마다 변수를 하나씩 만드십시오",
    },
    "expr_string": {
        "en": "the text '{text}' cannot be combined with variables; write the expression with variables (m['name'] gives one), or pass the whole equation as one string",
        "ko": "문자열 '{text}'는 변수와 섞어 쓸 수 없습니다. 변수로 식을 쓰거나(m['이름']으로 변수를 얻습니다) 식 전체를 문자열 하나로 넘기십시오",
    },
    "expr_operand": {
        "en": "a {what} cannot be used in a model equation",
        "ko": "{what} 값은 모형의 식에 쓸 수 없습니다",
    },
    "expr_nan": {
        "en": "NaN cannot be used in a model equation",
        "ko": "NaN은 모형의 식에 쓸 수 없습니다",
    },
    "expr_round": {
        "en": "equations can only round to whole numbers; use mn.round(x) or mn.quantum(x, 0.01)",
        "ko": "식에서는 정수로만 반올림할 수 있습니다. mn.round(x)나 mn.quantum(x, 0.01)을 쓰십시오",
    },
    "expr_numpy": {
        "en": "numpy.{name} cannot be used on model variables; see the function table in the Python guide (mn.where, mn.minimum, mn.exp ...)",
        "ko": "numpy.{name}는 모형 변수에 쓸 수 없습니다. 파이썬 가이드의 함수 표(mn.where, mn.minimum, mn.exp 등)를 보십시오",
    },
    "expr_order": {
        "en": "order must be a whole number of at least 1, not {order}",
        "ko": "order는 1 이상의 정수여야 합니다(받은 값: {order})",
    },
    "expr_not_name": {
        "en": "'{expr}' is an expression, not a variable; give the variable itself or its name",
        "ko": "'{expr}'는 식입니다. 변수나 변수 이름을 넘기십시오",
    },
    "expr_clip": {
        "en": "clip() needs a lower limit, an upper limit or both",
        "ko": "clip()에는 하한과 상한 가운데 하나 이상을 주어야 합니다",
    },
    "no_variable": {
        "en": "this model has no variable '{name}'.{hint}",
        "ko": "이 모형에는 '{name}' 변수가 없습니다.{hint}",
    },
    "var_removed": {
        "en": "variable '{name}' is no longer in its model",
        "ko": "변수 '{name}'가 모형에서 삭제되었습니다",
    },
    "var_kind": {
        "en": "'{name}' is a {kind}, not a {need}",
        "ko": "'{name}'의 종류는 {kind}입니다. 이 속성은 {need}에만 있습니다",
    },
    "var_value": {
        "en": "'{name}' is a {kind}; only constants have a value before the model runs",
        "ko": "'{name}'의 종류는 {kind}입니다. 실행 전에 값이 있는 것은 상수뿐입니다",
    },
    "lookup_value": {
        "en": "'{name}' is a table function: call it with an input, like {name}(x)",
        "ko": "'{name}'는 표 함수입니다. {name}(x)처럼 입력값을 넣어 쓰십시오",
    },
    "lookup_no_points": {
        "en": "the table function '{name}' has no points; a table needs at least one",
        "ko": "표 함수 '{name}'에 점이 없습니다. 표에는 점이 하나 이상 있어야 합니다",
    },
    "lookup_empty": {
        "en": "a table function needs points: [(x1, y1), (x2, y2), ...] or x=..., y=...",
        "ko": "표 함수에는 점이 필요합니다: [(x1, y1), (x2, y2), ...] 또는 x=..., y=...",
    },
    "lookup_lengths": {
        "en": "x and y have different lengths ({nx} and {ny})",
        "ko": "x와 y의 길이가 다릅니다({nx}개와 {ny}개)",
    },
    "function_name": {
        "en": "'{name}' cannot name a Python function in equations: use an identifier that is not a built-in function name",
        "ko": "'{name}'는 식에서 부를 파이썬 함수의 이름으로 쓸 수 없습니다. 내장 함수와 겹치지 않는 식별자를 쓰십시오",
    },
    "function_clash": {
        "en": "the Python function '{name}' has the same name as a variable of the model",
        "ko": "파이썬 함수 '{name}'의 이름이 모형의 변수 이름과 같습니다",
    },
    # --- modules and macros ------------------------------------------------
    "name_clash": {
        "en": "'{first}' and '{second}' are one name: a member of a module is written with two underscores in the model's code, so no other variable may have that name",
        "ko": "'{first}'와(과) '{second}'은(는) 같은 이름입니다. 모듈의 변수는 모형 코드에서 밑줄 두 개로 이어 쓰므로 다른 변수가 그 이름을 쓸 수 없습니다",
    },
    "module_bad_name": {
        "en": "'{name}' cannot be the name of a module: a module is named by a name, or by the path of the module it is in, a dot and a name, and that module comes first",
        "ko": "'{name}'은(는) 모듈 이름으로 쓸 수 없습니다. 모듈 이름은 이름 하나이거나, 그 모듈이 들어 있는 모듈의 경로에 점과 이름을 붙인 것이며, 바깥 모듈을 먼저 정의합니다",
    },
    "module_holds_itself": {
        "en": "the module '{module}' would be a copy of '{source}' inside '{source}' itself: a module cannot hold a copy of itself",
        "ko": "모듈 '{module}'은(는) '{source}'의 사본인데 '{source}' 안에 놓입니다. 모듈 안에는 그 모듈의 사본을 둘 수 없습니다",
    },
    "module_copies": {
        "en": "line {line}: the modules that this document makes with 'from' would add {asked} variables and modules in all; a document may add at most {limit} in this way",
        "ko": "{line}번째 줄: 이 문서가 'from'으로 만드는 모듈에 변수와 모듈이 모두 {asked}개 들어갑니다. 한 문서에서 이렇게 더할 수 있는 변수와 모듈은 모두 {limit}개까지입니다",
    },
    "module_copy_nodes": {
        "en": "line {line}: the equations of what this document makes with 'from' would have {asked} nodes in all (every number, name, operator and call of an equation is one, as is a point of a lookup and a value of an array); a document may add at most {limit} in this way",
        "ko": "{line}번째 줄: 이 문서가 'from'으로 만드는 모듈의 수식이 모두 노드 {asked}개가 됩니다(수식의 수, 이름, 연산자, 호출이 하나씩이고 표 함수의 점과 배열의 값도 하나씩입니다). 한 문서에서 이렇게 더할 수 있는 노드는 모두 {limit}개까지입니다",
    },
    "module_copy_names": {
        "en": "line {line}: the text of what this document makes with 'from' would have {asked} characters in all (the paths of the variables and modules, their units and descriptions, and the names, subscripts and numbers in their equations); a document may add at most {limit} characters in this way",
        "ko": "{line}번째 줄: 이 문서가 'from'으로 만드는 모듈의 글자가 모두 {asked}자가 됩니다(변수와 모듈의 경로, 단위와 설명, 수식 속 이름과 첨자와 수를 셉니다). 한 문서에서 이렇게 더할 수 있는 글자는 모두 {limit}자까지입니다",
    },
    "module_deep": {
        "en": "the module '{module}' would stand more than {limit} modules deep; modules nest at most {limit} deep",
        "ko": "모듈 '{module}'이(가) {limit}단계보다 깊이 중첩됩니다. 모듈은 {limit}단계까지 중첩할 수 있습니다",
    },
    "module_long": {
        "en": "the path of the module '{module}' would have {length} characters; the path of a module has at most {limit} characters",
        "ko": "모듈 '{module}'의 경로가 {length}자입니다. 모듈의 경로는 {limit}자까지입니다",
    },
    "module_lookup": {
        "en": "line {line}: the library model '{source}' calls {func}(), and the module '{module}' made from it would find the lookup '{lookup}' of this document under that name. A function that a library model calls is the function of the library: give the lookup another name",
        "ko": "{line}번째 줄: 라이브러리 모형 '{source}'이(가) {func}()을(를) 호출하는데, 이 모형으로 만든 모듈 '{module}'에서는 그 이름이 이 문서의 표 함수 '{lookup}'을(를) 가리킵니다. 라이브러리 모형이 호출하는 함수는 라이브러리의 함수입니다. 표 함수의 이름을 바꾸십시오",
    },
    "module_twice": {
        "en": "the module '{name}' is defined twice",
        "ko": "모듈 '{name}' 정의가 두 번 나옵니다",
    },
    "module_name_taken": {
        "en": "'{name}' is the name of a module and of a variable; give one of them another name",
        "ko": "'{name}'은(는) 모듈 이름이면서 변수 이름입니다. 둘 중 하나의 이름을 바꾸십시오",
    },
    "module_unknown": {
        "en": "'{name}' is named as a member of the module '{module}', which the model does not have",
        "ko": "'{name}'은(는) 모듈 '{module}'의 변수 이름인데 모형에 그 모듈이 없습니다",
    },
    "module_unknown_expand": {
        "en": "expand: this model has no module '{name}'.{hint}",
        "ko": "expand: 이 모형에는 '{name}' 모듈이 없습니다.{hint}",
    },
    "module_port": {
        "en": "the module '{module}' has no variable '{port}' for its port of that name",
        "ko": "모듈 '{module}'에 포트 '{port}'에 해당하는 변수가 없습니다",
    },
    "module_input_kind": {
        "en": "the input '{port}' of the module '{module}' is a {kind}; an input is an auxiliary",
        "ko": "모듈 '{module}'의 입력 '{port}'의 종류가 {kind}입니다. 입력은 보조변수여야 합니다",
    },
    "module_port_twice": {
        "en": "the module '{module}' lists a port twice",
        "ko": "모듈 '{module}'의 포트 목록에 같은 이름이 두 번 나옵니다",
    },
    "module_input_missing": {
        "en": "the module '{module}' needs a value for its input '{port}'",
        "ko": "모듈 '{module}'의 입력 '{port}'에 값을 주어야 합니다",
    },
    "pattern_count": {
        "en": "'{name}' of a structure is a whole number from {least} to 100, not {value}",
        "ko": "구조의 '{name}'에는 {least}부터 100까지의 정수를 주어야 합니다. 받은 값: {value}",
    },
    "pattern_param": {
        "en": "the parameter '{name}' of the structure '{module}' is a number or an expression of the model, not a truth value or NaN",
        "ko": "구조 '{module}'의 매개변수 '{name}'에는 수나 모형의 식을 주어야 합니다. 참·거짓 값이나 NaN은 쓸 수 없습니다",
    },
    "pattern_each": {
        "en": "'{name}' has {given} values for {cohorts} cohorts: give one value for all cohorts, or one for each",
        "ko": "'{name}'에 준 값은 {given}개인데 코호트는 {cohorts}개입니다. 모든 코호트에 쓸 값 하나를 주거나 코호트마다 하나씩 주어야 합니다",
    },
    "pattern_member_twice": {
        "en": "the structure '{module}' would have two members called '{name}': give the cohort another name",
        "ko": "구조 '{module}'에 '{name}'(이)라는 변수가 두 개 생깁니다. 코호트 이름을 바꿔야 합니다",
    },
    "pattern_cohorts": {
        "en": 'the aging chain \'{module}\' needs the names of its cohorts, at least one: cohorts=["young", "old"]',
        "ko": '노화 사슬 \'{module}\'에는 코호트 이름을 하나 이상 주어야 합니다. 예: cohorts=["young", "old"]',
    },
    "module_output_missing": {
        "en": "build() of the module '{module}' made no variable for its output '{port}'",
        "ko": "모듈 '{module}'의 build()가 출력 '{port}'에 해당하는 변수를 만들지 않았습니다",
    },
    "module_no_member": {
        "en": "the module '{module}' has no variable or module '{name}'.{hint}",
        "ko": "모듈 '{module}'에 '{name}'(이)라는 변수나 모듈이 없습니다.{hint}",
    },
    "module_bind": {
        "en": "'{name}' of the module '{module}' is a {kind}; an argument replaces a constant or an auxiliary",
        "ko": "모듈 '{module}'의 '{name}'의 종류가 {kind}입니다. 인수로는 상수나 보조변수만 바꿀 수 있습니다",
    },
    "module_source": {
        "en": "cannot make the module '{module}' from {source!r}: give a model, the id of a library model, or the path of a model file",
        "ko": "{source!r}(으)로 모듈 '{module}'을(를) 만들 수 없습니다. 모형, 라이브러리 모형의 id, 모형 파일의 경로 가운데 하나를 주십시오",
    },
    "module_from_unknown": {
        "en": "line {line}: module '{module}' from \"{source}\": no module of this document and no library model has that name.{hint}",
        "ko": "{line}번째 줄: 모듈 '{module}'이(가) 가져오려는 \"{source}\"(이)라는 이름의 모듈이 이 문서에 없고, 그런 라이브러리 모형도 없습니다.{hint}",
    },
    "module_cycle": {
        "en": "modules include each other: {path}",
        "ko": "모듈이 서로를 포함합니다: {path}",
    },
    "module_nested_source": {
        "en": "the model '{source}' cannot become the module '{module}': {reason}",
        "ko": "모형 '{source}'을(를) 모듈 '{module}'(으)로 넣을 수 없습니다: {reason}",
    },
    "write_flow_stocks": {
        "en": "cannot write the model as SD-Markdown: the stocks '{first}' and '{second}' both name the flow '{flow}' among their {side}, and the language writes one stock at each end of a flow. Save the model as the IR's JSON, which keeps this: save() to a file that ends in .json",
        "ko": "모형을 SD-Markdown으로 적을 수 없습니다. 저량 '{first}'와(과) '{second}'이(가) 모두 유량 '{flow}'을(를) {side}에 넣었는데, 이 언어에서는 유량의 한쪽 끝에 저량을 하나만 적습니다. 이를 그대로 담는 IR의 JSON으로 저장하십시오. .json으로 끝나는 파일에 save()를 쓰면 됩니다",
    },
    "write_unit": {
        "en": "cannot write the model as SD-Markdown: the unit of '{name}', '{unit}', does not read back as the same unit. Inside the brackets of a unit the language has no way to write [, ] or #, and its parentheses must close. Change the unit, or save the model as the IR's JSON, which keeps it: save() to a file that ends in .json",
        "ko": "모형을 SD-Markdown으로 적을 수 없습니다. '{name}'의 단위 '{unit}'은(는) 다시 읽으면 같은 단위가 되지 않습니다. 이 언어에는 단위의 대괄호 안에 [, ], #를 적는 방법이 없고, 단위의 괄호는 닫혀야 합니다. 단위를 바꾸거나, 이를 그대로 담는 IR의 JSON으로 저장하십시오. .json으로 끝나는 파일에 save()를 쓰면 됩니다",
    },
    "write_extrapolate": {
        "en": "cannot write the model as SD-Markdown: the lookup '{name}' extends its end segments (extrapolate), which the language has no way to write. Save the model as the IR's JSON, which keeps this: save() to a file that ends in .json",
        "ko": "모형을 SD-Markdown으로 적을 수 없습니다. 표 함수 '{name}'은(는) 양 끝 구간을 연장하는데(extrapolate), 이 언어에는 이를 적는 방법이 없습니다. 이를 그대로 담는 IR의 JSON으로 저장하십시오. .json으로 끝나는 파일에 save()를 쓰면 됩니다",
    },
    "write_shared_element": {
        "en": "cannot write the model as SD-Markdown: '{name}' is defined for the element '{element}', which more than one dimension holds ({dims}), and the language has no subranges, so the text would not read back. Save the model as the IR's JSON, which keeps this: save() to a file that ends in .json",
        "ko": "모형을 SD-Markdown으로 적을 수 없습니다. '{name}'은(는) 원소 '{element}'에 대해 정의되었는데 이 원소가 여러 차원({dims})에 속합니다. 이 언어에는 부분 범위가 없어서 적은 글을 다시 읽을 수 없습니다. 이를 그대로 담는 IR의 JSON으로 저장하십시오. .json으로 끝나는 파일에 save()를 쓰면 됩니다",
    },
    "write_bad_name": {
        "en": "cannot write the model as text: '{name}' stands where a name belongs and is no name",
        "ko": "모형을 글로 적을 수 없습니다. 이름이 올 자리에 있는 '{name}'은(는) 이름이 아닙니다",
    },
    "stack_deep": {
        "en": "an equation of this model is nested too deep for the program that called moniac, whose own calls are nested deep already: call moniac from fewer nested calls, or split the equation into several variables",
        "ko": "moniac을 부른 프로그램의 호출이 이미 깊어서 이 모형의 식을 처리할 수 없습니다. 호출을 덜 깊게 하거나 식을 변수 여러 개로 나누십시오",
    },
    "model_deep": {
        "en": "an equation of this model is too long or nested too deep to compile: split it into several variables",
        "ko": "이 모형의 식 하나가 너무 길거나 너무 깊게 중첩되어 컴파일할 수 없습니다. 변수 여러 개로 나누십시오",
    },
    "equation_deep": {
        "en": "equation of '{owner}' is too long or nested too deep to read: split it into several variables",
        "ko": "'{owner}' 식이 너무 길거나 너무 깊게 중첩되어 읽을 수 없습니다. 변수 여러 개로 나누십시오",
    },
    "expand_type": {
        "en": "expand must be the path of a module, a list of paths or True, not {value}",
        "ko": "expand에는 모듈 경로, 경로의 목록 또는 True를 주어야 합니다. {value}은(는) 줄 수 없습니다",
    },
    "module_shadow": {
        "en": "cannot write '{owner}' as text: inside the module '{module}', '{name}' reads as '{local}'. Give one of the two another name",
        "ko": "'{owner}'을(를) 글로 적을 수 없습니다. 모듈 '{module}' 안에서는 '{name}'이(가) '{local}'(으)로 읽힙니다. 둘 중 하나의 이름을 바꾸십시오",
    },
    "parse_block_open": {
        "en": "line {line}: the block '{name}' that starts here has no 'end'",
        "ko": "{line}번째 줄: 여기서 시작한 블록 '{name}'에 'end'가 없습니다",
    },
    "parse_block_end": {
        "en": "line {line}: 'end' without a module or a macro to end",
        "ko": "{line}번째 줄: 끝낼 모듈이나 매크로가 없는 'end'입니다",
    },
    "parse_block_line": {
        "en": "line {line}: this line cannot stand {where}: {text}",
        "ko": "{line}번째 줄: 이 줄은 {where} 쓸 수 없습니다: {text}",
    },
    "where_in_macro": {"en": "in a macro", "ko": "매크로 안에"},
    "where_in_module": {"en": "in a module", "ko": "모듈 안에"},
    "where_outside_module": {"en": "outside a module", "ko": "모듈 밖에"},
    "where_outside_macro": {"en": "outside a macro", "ko": "매크로 밖에"},
    "macro_bad_name": {
        "en": "'{name}' cannot be the name of a macro",
        "ko": "'{name}'은(는) 매크로 이름으로 쓸 수 없습니다",
    },
    "macro_name_taken": {
        "en": "the macro '{name}' has the name of a built-in function or of a variable of the model",
        "ko": "매크로 '{name}'의 이름이 내장 함수나 모형의 변수 이름과 같습니다",
    },
    "macro_twice": {
        "en": "the macro '{name}' is defined twice",
        "ko": "매크로 '{name}' 정의가 두 번 나옵니다",
    },
    "macro_bad_local": {
        "en": "macro '{macro}': '{name}' cannot be a parameter or a variable of the macro, or is one twice",
        "ko": "매크로 '{macro}': '{name}'은(는) 매개변수나 매크로의 변수 이름으로 쓸 수 없거나 두 번 나옵니다",
    },
    "macro_no_result": {
        "en": "macro '{macro}' has no 'return' line",
        "ko": "매크로 '{macro}'에 'return' 줄이 없습니다",
    },
    "macro_bad_element": {
        "en": "macro '{macro}': '{name}' ({kind}) cannot be in a macro, which holds stocks, flows, auxiliaries and constants without dimensions",
        "ko": "매크로 '{macro}': '{name}'({kind})은(는) 매크로에 넣을 수 없습니다. 매크로에는 차원이 없는 저량, 유량, 보조변수, 상수만 둡니다",
    },
    "macro_subscript": {
        "en": "macro '{macro}': an equation of a macro takes no subscripts; a call gives its variables the dimensions of its arguments",
        "ko": "매크로 '{macro}': 매크로의 수식에는 첨자를 쓸 수 없습니다. 매크로의 변수는 호출할 때 인수의 차원을 받습니다",
    },
    "macro_error": {
        "en": "macro '{macro}': {error}",
        "ko": "매크로 '{macro}': {error}",
    },
    "macro_cycle": {
        "en": "a macro calls itself: {path}",
        "ko": "매크로가 자기 자신을 호출합니다: {path}",
    },
    "stateful_total": {
        "en": "'{owner}': this call of {name}{order} would add {more} hidden variables, and the smooths, delays and other stateful functions of this model have added {have} so far; a model may have at most {limit} of them. Use a lower order, or fewer of these calls",
        "ko": "'{owner}': {name}의 이 호출은{order} 숨은 변수를 {more}개 더합니다. 이 모형의 평활, 지연과 그 밖의 상태 함수가 지금까지 {have}개를 더했고, 한 모형에서는 모두 {limit}개까지만 더할 수 있습니다. 차수를 낮추거나 이런 호출을 줄이십시오",
    },
    "order_from": {
        "en": ", with the constant '{name}' as its order,",
        "ko": " 상수 '{name}'을(를) 차수로 삼아",
    },
    "order_constant": {
        "en": "the constant '{name}' is the order of {function} in '{owner}', and an order must be a positive whole number, not {value}",
        "ko": "상수 '{name}'은(는) '{owner}'에서 {function}의 차수입니다. 차수는 1 이상의 정수여야 하는데 받은 값은 {value}입니다",
    },
    "order_time": {
        "en": "the constant '{name}' is the order of {function}, which is part of the model's structure, so it cannot change with time; give it one whole number",
        "ko": "상수 '{name}'은(는) {function}의 차수이고 차수는 모형의 구조에 속하므로 시간에 따라 바뀔 수 없습니다. 정수 하나를 주십시오",
    },
    "simulator_order": {
        "en": "the constant '{name}' is the order of {function}, which is part of the model's structure, so it cannot change while a simulation is under way. Give it when the simulation starts: m.simulator(params={{'{name}': 3}})",
        "ko": "상수 '{name}'은(는) {function}의 차수이고 차수는 모형의 구조에 속하므로 시뮬레이션 도중에 바꿀 수 없습니다. 시뮬레이션을 시작할 때 주십시오: m.simulator(params={{'{name}': 3}})",
    },
    "simulator_one_run": {
        "en": "Simulator runs one model at a time; pass scalar parameters",
        "ko": "Simulator는 한 번에 실행 하나만 다룹니다. 매개변수에는 값을 하나씩 주십시오",
    },
    "macro_total": {
        "en": "the calls of macros in this model would add {asked} hidden variables; a model may add at most {limit}, which the call in '{owner}' passes. Call the macros in fewer places, or make them smaller",
        "ko": "이 모형의 매크로 호출을 모두 전개하면 숨은 변수가 {asked}개 생깁니다. 한 모형에서는 {limit}개까지만 만들 수 있고, '{owner}'의 호출에서 이 수를 넘습니다. 매크로를 호출하는 곳을 줄이거나 매크로를 작게 만드십시오",
    },
    "macro_nodes": {
        "en": "the calls of macros in this model would copy equations of {asked} nodes (every number, name, operator and call of an equation is one node); a model may copy at most {limit}, which the call in '{owner}' passes. Call the macros in fewer places, or make their equations smaller",
        "ko": "이 모형의 매크로 호출을 모두 전개하면 복사하는 수식이 노드 {asked}개가 됩니다(수식의 수, 이름, 연산자, 호출이 하나씩입니다). 한 모형에서는 {limit}개까지만 복사할 수 있고, '{owner}'의 호출에서 이 수를 넘습니다. 매크로를 호출하는 곳을 줄이거나 매크로의 수식을 작게 만드십시오",
    },
    "macro_chars": {
        "en": "the calls of macros in this model would copy {asked} characters, the names of the macros' variables and the names and numbers in their equations; a model may copy at most {limit}, which the call in '{owner}' passes. Call the macros in fewer places, or give shorter names",
        "ko": "이 모형의 매크로 호출을 모두 전개하면 복사하는 글자가 {asked}자가 됩니다(매크로의 변수 이름과 수식 속 이름과 수를 셉니다). 한 모형에서는 {limit}자까지만 복사할 수 있고, '{owner}'의 호출에서 이 수를 넘습니다. 매크로를 호출하는 곳을 줄이거나 이름을 짧게 지으십시오",
    },
    "macro_lookup": {
        "en": "macro '{macro}' calls {name}(), and the model has a lookup named '{name}', which would take the call. A macro uses nothing of the model: give the lookup another name, or hand it to the macro as an argument",
        "ko": "매크로 '{macro}'이(가) {name}()을(를) 호출하는데, 모형에 '{name}'(이)라는 표 함수가 있어 그 호출이 표 함수 호출이 됩니다. 매크로는 모형의 것을 쓰지 않습니다. 표 함수의 이름을 바꾸거나 표 함수를 매크로의 인수로 넘기십시오",
    },
    "macro_growth": {
        "en": "the macro '{macro}' grows too large when it is expanded ({path}): one call may expand to at most {bodies} copies of macros, at most {depth} levels deep",
        "ko": "매크로 '{macro}'을(를) 전개하면 너무 커집니다 ({path}). 호출 하나는 매크로 사본 {bodies}개, 깊이 {depth}단계까지만 전개할 수 있습니다",
    },
    "macro_python": {
        "en": "the function that builds the macro '{macro}' must return an expression of its parameters and variables",
        "ko": "매크로 '{macro}'을(를) 만드는 함수는 매개변수와 변수로 된 식을 돌려주어야 합니다",
    },
    "need_polars": {
        "en": 'this needs polars: pip install "moniac[polars]"',
        "ko": 'polars가 필요합니다: pip install "moniac[polars]"',
    },
    "need_xarray": {
        "en": 'this needs xarray: pip install "moniac[xarray]"',
        "ko": 'xarray가 필요합니다: pip install "moniac[xarray]"',
    },
    "option_value": {
        "en": "mn.options.{name} must be one of {options}, not {value}",
        "ko": "mn.options.{name}에는 {options} 가운데 하나를 넣어야 합니다. 받은 값: {value}",
    },
    "option_unknown": {
        "en": "no option named {names}; options: {options}",
        "ko": "없는 설정입니다: {names}. 있는 설정: {options}",
    },
    "seed_deprecated": {
        "en": "seed= is deprecated and goes away in moniac 1.0; use rng=, which takes an int, a numpy.random.Generator or None (fresh random numbers)",
        "ko": "seed=는 더 이상 쓰지 않으며 moniac 1.0에서 없어집니다. rng=를 쓰십시오. rng에는 정수, numpy.random.Generator, None(매번 새 난수)을 넣을 수 있습니다",
    },
    "bad_rng": {
        "en": "rng must be an int, a numpy.random.Generator or None, not {kind}",
        "ko": "rng에는 정수, numpy.random.Generator, None 가운데 하나를 넣어야 합니다. 받은 형식: {kind}",
    },
    "ensemble_no_param": {
        "en": "'{name}' is not a parameter of this ensemble; parameters: {options}",
        "ko": "'{name}'는 이 앙상블의 매개변수가 아닙니다. 매개변수: {options}",
    },
    "ensemble_no_value": {
        "en": "no run has {name} = {value}; values: {options}",
        "ko": "{name} = {value}인 실행이 없습니다. 있는 값: {options}",
    },
    "ensemble_no_runs": {
        "en": "no run matches {selection}",
        "ko": "{selection}에 맞는 실행이 없습니다",
    },
    "sweep_nothing": {
        "en": "nothing to sweep: give a constant and its values, sweep('saving_rate', [0.1, 0.2]), or constants as keywords, sweep(saving_rate=[0.1, 0.2], depreciation=[0.03, 0.05])",
        "ko": "바꿔 가며 실행할 상수가 없습니다. 상수와 값을 sweep('saving_rate', [0.1, 0.2])처럼 넘기거나, sweep(saving_rate=[0.1, 0.2], depreciation=[0.03, 0.05])처럼 키워드로 넘기십시오",
    },
    "function_save": {
        "en": "this model calls the Python function(s) {names}, which a model file cannot hold; keep the model in a .py file or a notebook",
        "ko": "이 모형은 파이썬 함수 {names}를 호출하는데, 모형 파일에는 파이썬 코드를 담을 수 없습니다. 모형을 .py 파일이나 노트북에 두십시오",
    },
    "ensemble_size": {
        "en": "parameter arrays must all have the same length (got {sizes})",
        "ko": "배열로 넘긴 매개변수의 길이가 모두 같아야 합니다 (받은 길이: {sizes})",
    },
    "bad_setting": {
        "en": "the time setting {setting} is {value}: a run needs a number with which it can count its steps and the times it saves",
        "ko": "시간 설정 {setting}이(가) {value}입니다. 실행하려면 단계 수와 저장 시점을 셀 수 있는 숫자여야 합니다",
    },
    "run_too_large": {
        "en": "the run would save {count} values ({rows} rows, {columns} columns, {members} member(s)), more than the {limit} that a run saves; with start={start}, stop={stop}, dt={dt} and saveper={saveper}, raise saveper to save fewer rows",
        "ko": "이 실행은 값을 {count}개 저장해야 합니다({rows}행, {columns}열, 앙상블 {members}개). 한 번의 실행이 저장하는 한도 {limit}개를 넘습니다. 지금 설정은 start={start}, stop={stop}, dt={dt}, saveper={saveper}입니다. saveper를 키워 저장하는 행을 줄이십시오",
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
        "ko": "자료 변수 '{name}'에 값이 없습니다. run(data={{'{name}': series}})로 넘기십시오",
    },
    "simulator_method": {
        "en": "the step-by-step simulator cannot use the adaptive method '{method}', so it "
        "runs rk4 with dt={dt}; if the run grows unstable, choose a smaller dt or a "
        "fixed-step method (euler, rk2 or rk4)",
        "ko": "단계별 시뮬레이터는 적응형 적분기({method})를 쓸 수 없어 dt={dt}의 rk4로 "
        "계산합니다. 계산이 불안정해지면 dt를 줄이거나 고정 타임스텝 방법(euler, rk2, rk4)을 "
        "지정하십시오",
    },
    "calibrate_outside": {
        "en": "{n} data point(s) lie outside the run's time span {start}–{stop} and are left "
        "out of the fit; to use them, run longer (start= and stop= in run_kwargs, or the "
        "model's settings)",
        "ko": "자료 {n}개가 실행 기간({start}–{stop}) 밖에 있어 추정에서 뺐습니다. 이 자료도 "
        "쓰려면 실행 기간을 늘리십시오(run_kwargs의 start=, stop= 또는 모형의 시간 설정)",
    },
    "calibrate_no_data": {
        "en": "no data point lies within the run's time span {start}–{stop}: the data run "
        "from {first} to {last}. Check the data's times (dates become decimal years) or "
        "set start= and stop= in run_kwargs",
        "ko": "실행 기간({start}–{stop}) 안에 있는 자료가 없습니다. 자료의 시간은 {first}부터 "
        "{last}까지입니다. 자료의 시간(날짜는 소수 연도로 바뀝니다)을 확인하거나 run_kwargs에 "
        "start=, stop=을 지정하십시오",
    },
    "dt_test_adaptive": {
        "en": "dt_test measures the error of a fixed time step, but the adaptive method "
        "'{method}' chooses its own steps: a smaller dt only changes the times it reports, so "
        "the test would always pass. Test a fixed step with method='rk4' (or 'euler', 'rk2'), "
        "or compare two adaptive methods, such as m.run(method='rk45') and "
        "m.run(method='radau')",
        "ko": "dt_test는 고정 타임스텝의 오차를 재는데, 적응형 적분기({method})는 계산 간격을 "
        "스스로 정합니다. dt를 줄여도 결과를 기록하는 시점만 바뀌므로 시험은 언제나 통과합니다. "
        "고정 타임스텝은 method='rk4'(또는 'euler', 'rk2')로 시험하십시오. 적응형 적분기는 "
        "m.run(method='rk45')와 m.run(method='radau')처럼 두 적분기의 결과를 비교하십시오",
    },
    # --- model IR ----------------------------------------------------------
    "random_here": {
        "en": "{name}() draws a new number at every time step and cannot be used in '{owner}' here; use it in an auxiliary",
        "ko": "{name}() 함수는 타임스텝마다 새 값을 뽑으므로 '{owner}'의 이 위치에서 쓸 수 없습니다. 보조변수에서 쓰십시오",
    },
    "ir_duplicate_dim": {
        "en": "the model IR defines the dimension '{name}' twice; a dimension is defined once",
        "ko": "모형 IR에 차원 '{name}' 정의가 두 번 나옵니다. 차원은 한 번만 정의합니다",
    },
    "ir_duplicate": {
        "en": "the model IR defines '{name}' twice; element names must be unique",
        "ko": "모형 IR에 '{name}' 정의가 두 번 나옵니다. 요소 이름은 서로 달라야 합니다",
    },
    "ir_bad": {
        "en": "not a moniac model IR: {what}",
        "ko": "moniac 모형 IR이 아닙니다: {what}",
    },
    "ir_version": {
        "en": "this model IR has version {version}, but this moniac reads versions up to {supported}; update moniac",
        "ko": "이 모형 IR의 버전은 {version}인데 지금 moniac은 {supported} 버전까지 읽습니다. moniac을 새 버전으로 올리십시오",
    },
    "ir_expanded": {
        "en": "'{name}' was added by a stateful function: an expanded IR cannot become a model again; use m.to_ir()",
        "ko": "'{name}'는 상태 함수가 더한 요소입니다. 전개된 IR은 모형으로 되돌릴 수 없으니 m.to_ir()의 결과를 쓰십시오",
    },
    "data_store": {
        "en": "data variable '{name}' is a Python function of time, which a model file cannot hold; give it a Series or pass it with run(data=...)",
        "ko": "자료 변수 '{name}'의 값이 시간의 파이썬 함수라서 모형 파일에 담을 수 없습니다. Series로 주거나 run(data=...)로 넘기십시오",
    },
    "explain_plan": {"en": "Plan of '{name}'", "ko": "'{name}'의 실행 계획"},
    "explain_ir": {"en": "IR of '{name}'", "ko": "'{name}'의 IR"},
    "explain_expanded": {
        "en": "Expanded IR of '{name}'",
        "ko": "'{name}'의 전개된 IR",
    },
    "explain_time": {
        "en": "time {start} → {stop}{unit} · dt {dt} · saved every {saveper} · method {method}",
        "ko": "시간 {start} → {stop}{unit} · 타임스텝 {dt} · 저장 간격 {saveper} · 적분 방법 {method}",
    },
    "explain_stocks": {
        "en": "Stocks (the state, in order) and their rates of change",
        "ko": "저량(상태 변수, 순서대로)과 변화율",
    },
    "explain_stateful": {
        "en": "Stateful functions and the hidden elements they add",
        "ko": "상태 함수와 그 함수가 더한 숨은 요소",
    },
    "explain_constants": {
        "en": "Computed constants, in order",
        "ko": "계산하는 상수(계산 순서)",
    },
    "explain_initial": {
        "en": "Initial values, in order",
        "ko": "초기값을 계산하는 순서",
    },
    "explain_step": {
        "en": "At every time step, in order",
        "ko": "타임스텝마다 계산하는 순서",
    },
    "explain_elements": {"en": "Elements", "ko": "요소"},
    "explain_none": {"en": "none", "ko": "없음"},
    "explain_rate": {"en": "rate of change", "ko": "변화율"},
    "explain_from": {"en": "in", "ko": "쓰인 곳"},
    "explain_call": {"en": "call", "ko": "호출"},
    "explain_adds": {"en": "hidden elements", "ko": "숨은 요소"},
    "explain_result": {"en": "replaced by", "ko": "바뀐 식"},
    "explain_definition": {"en": "definition", "ko": "정의"},
    "explain_hidden": {"en": "hidden {kind}", "ko": "숨은 {kind}"},
    "explain_pipeline": {"en": "pipeline", "ko": "파이프라인"},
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
    "data": {"en": "data", "ko": "자료"},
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
    # --- summaries of analysis results (moniac.analysis.protocol) -----------
    "converged": {"en": "converged", "ko": "수렴"},
    "not_converged": {"en": "not converged", "ko": "수렴하지 않음"},
    "summary_calibration": {
        "en": "Calibration ({method}, {nfev} runs): {status}, cost {cost:.4g}",
        "ko": "보정({method}, 실행 {nfev}회): {status}, 비용 {cost:.4g}",
    },
    "summary_optimize": {
        "en": "Optimisation ({nfev} runs): {status}, {objective} = {value:.6g}",
        "ko": "최적화(실행 {nfev}회): {status}, {objective} = {value:.6g}",
    },
    "summary_backcast": {
        "en": "Backcast: {status}, largest gap to a target {gap:.4g}",
        "ko": "백캐스팅: {status}, 목표와의 최대 차이 {gap:.4g}",
    },
    "real_part": {"en": "real part", "ko": "실수부"},
    "imag_part": {"en": "imaginary part", "ko": "허수부"},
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
    "vensim_no_file": {
        "en": "no Vensim file at {path}. A string of one line is read as the path of a file: pass the text of a model as text=",
        "ko": "{path}에 Vensim 파일이 없습니다. 한 줄짜리 문자열은 파일 경로로 읽습니다. 모형의 텍스트는 text=로 넘기십시오",
    },
    "layout_not_a_file": {
        "en": "the layout was not saved: {path} is a link or not an ordinary file. Remove it and save again",
        "ko": "배치를 저장하지 않았습니다. 배치 파일({path})이 링크이거나 일반 파일이 아닙니다. 그 파일을 지우고 다시 저장하십시오",
    },
    "lines_shown": {
        "en": "the first {shown} of {total}",
        "ko": "{total}개 중 앞의 {shown}개",
    },
    "explore_no_range": {
        "en": "no slider for {names}: the value or its range is infinite or too large or small. Give a range: ranges={{'{name}': (0, 1)}}",
        "ko": "슬라이더를 만들 수 없습니다: {names}. 값이나 범위가 무한대이거나 너무 크거나 작습니다. 범위를 직접 주십시오. 예: ranges={{'{name}': (0, 1)}}",
    },
    "position_bad": {
        "en": "the position of '{name}' must be two numbers from -{limit} to {limit}, such as (120, 80), not {text}",
        "ko": "'{name}'의 위치는 (120, 80)처럼 -{limit}부터 {limit}까지의 수 두 개로 쓰십시오. 받은 값: {text}",
    },
    "positions_type": {
        "en": "positions must map the names of variables to pairs of numbers, such as {{'debt': (120, 80)}}, not {text}",
        "ko": "positions는 변수 이름마다 수 두 개를 주는 사전으로 쓰십시오. 예: {{'debt': (120, 80)}}. 받은 값: {text}",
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
    "studio_equation": {"en": "Equation", "ko": "식"},
    "studio_at": {"en": "at {t}", "ko": "{t} 시점"},
    "studio_question": {"en": "Question", "ko": "질문"},
    "studio_hint": {
        "en": "Drag a slider to re-run the model; the grey line is the default run. Press play to watch the stocks fill and the flows run. Click a variable for its chart, drag it to move it.",
        "ko": "슬라이더를 움직이면 모형을 다시 실행하고, 회색 선은 기본값 실행입니다. 재생을 누르면 저량이 차오르고 유량이 흐르는 모습을 볼 수 있습니다. 변수를 누르면 그래프가 나오고, 끌면 자리를 옮깁니다.",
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
    # the page replaces {n}, {shown}, {total} and {name} itself
    "studio_points": {"en": "{n} points", "ko": "점 {n}개"},
    "studio_elements": {"en": "Elements", "ko": "원소"},
    "studio_lines_by": {"en": "One line for each element of", "ko": "선으로 나눌 차원"},
    "studio_find": {"en": "Find an element", "ko": "원소 찾기"},
    "studio_more": {
        "en": "{n} more. Type to narrow the list.",
        "ko": "{n}개가 더 있습니다. 입력해서 목록을 좁히십시오.",
    },
    "studio_full": {
        "en": "At most {n} lines. Remove one to show another.",
        "ko": "선은 {n}개까지 그립니다. 다른 원소를 보려면 하나를 빼십시오.",
    },
    "studio_shown": {
        "en": "{shown} of {total} shown",
        "ko": "{total}개 중 {shown}개를 보여 줍니다",
    },
    "studio_values": {"en": "Values", "ko": "값"},
    "studio_no_sliders": {
        "en": "This constant has no sliders: it has too many elements, or a value without a range. Change it with m.run() in Python.",
        "ko": "이 상수에는 슬라이더가 없습니다. 원소가 너무 많거나 범위를 정할 수 없는 값이 있습니다. 파이썬에서 m.run()으로 바꾸십시오.",
    },
    "studio_changes": {"en": "Changes", "ko": "바꾸는 것"},
    "studio_part_baseline": {"en": "Baseline", "ko": "기준 시나리오"},
    "studio_part_run": {"en": "Settings of the run", "ko": "실행 설정"},
    "studio_no_slider": {"en": "no slider", "ko": "슬라이더 없음"},
    "studio_exp_baseline": {"en": "baseline of the experiment", "ko": "사고실험의 기준 시나리오"},
    "studio_kept_runs": {"en": "kept runs", "ko": "고정한 실행"},
    "studio_module": {"en": "Module", "ko": "모듈"},
    "studio_open": {"en": "Open", "ko": "펼치기"},
    "studio_close": {"en": "Close", "ko": "접기"},
    "studio_open_module": {"en": "Open the module {name}", "ko": "모듈 {name} 펼치기"},
    "studio_close_module": {"en": "Close the module {name}", "ko": "모듈 {name} 접기"},
    "studio_inputs": {"en": "Inputs", "ko": "입력"},
    "studio_outputs": {"en": "Outputs", "ko": "출력"},
    "studio_variables": {"en": "{n} variables", "ko": "변수 {n}개"},
    "studio_vs_base": {"en": "baseline {v}", "ko": "기준 시나리오 {v}"},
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
    # --- glossary ----------------------------------------------------------
    "glossary_unknown": {
        "en": "no term '{term}' in the glossary.{hint}",
        "ko": "용어집에 '{term}' 용어가 없습니다.{hint}",
    },
    "glossary_related": {"en": "Related", "ko": "관련 용어"},
    "glossary_avoid": {"en": "Avoid", "ko": "쓰지 않는 말"},
    "glossary_guide": {"en": "First used in", "ko": "처음 나오는 곳"},
    "glossary_guide_n": {"en": "practice guide {n}", "ko": "실습 {n}"},
    "glossary_other": {"en": "Korean", "ko": "영어"},
    "font_missing": {
        "en": "No Korean font found for matplotlib. Install one (e.g. 'fonts-nanum' or 'pip install koreanize-matplotlib') or call moniac.use_korean_font(path).",
        "ko": "matplotlib에서 쓸 한글 글꼴을 찾지 못했습니다. 글꼴을 설치하거나('fonts-nanum', 'pip install koreanize-matplotlib') moniac.use_korean_font(경로)를 호출하십시오.",
    },
    # --- data services -----------------------------------------------------
    "data_key_missing": {
        "en": "{service} needs an API key, and each person uses their own: set {variable} or pass api_key= (free at {where})",
        "ko": "{service} API 키가 없습니다. 키는 사람마다 따로 발급받습니다. 환경 변수 {variable}에 넣거나 api_key=로 넘기십시오(무료 발급: {where}).",
    },
    "data_key_malformed": {
        "en": "The {service} API key holds a blank, a line break or a letter that no key has: copy the key again into {variable} or api_key= (it is shown at {where})",
        "ko": "{service} API 키에 키가 될 수 없는 문자가 있습니다(빈칸, 줄바꿈, 한글 등). 키를 다시 복사해 환경 변수 {variable}나 api_key=에 넣으십시오. 키는 {where}에서 확인할 수 있습니다.",
    },
    "data_key_rejected": {
        "en": "{service} did not accept the API key{said}: check {variable} or api_key=, or get a key at {where}",
        "ko": "{service}에서 API 키를 받아들이지 않았습니다{said}. 환경 변수 {variable}나 api_key=의 값을 확인하십시오. 키는 {where}에서 무료로 발급받을 수 있습니다.",
    },
    "data_refused": {
        "en": "{service} did not accept the request{said}: {status} {reason} for {url}",
        "ko": "{service}에서 요청을 받아들이지 않았습니다{said}: {status} {reason}, {url}",
    },
    "data_too_many": {
        "en": "{service} answered that too many requests came in a short time{said}: wait a minute and ask again",
        "ko": "{service}에서 짧은 시간에 요청이 너무 많았다고 응답했습니다{said}. 1분쯤 기다린 뒤 다시 요청하십시오.",
    },
    "data_no_answer": {
        "en": "{host} did not respond after {attempts} attempts ({reason})",
        "ko": "{host}에서 응답이 없습니다. {attempts}번 요청했습니다({reason}).",
    },
    "data_moved": {
        "en": "{service} sent the request on to another address ({host}), and moniac does not follow it there: an API key goes only to the service it belongs to",
        "ko": "{service}에서 요청을 다른 주소({host})로 넘겼습니다. API 키는 발급한 서비스에만 보내므로 moniac은 그 주소로 요청하지 않습니다.",
    },
    "data_too_large": {
        "en": "{service} sent more than {limit} MB, and moniac stopped reading: ask for a shorter period or fewer rows",
        "ko": "{service}의 응답이 {limit}MB를 넘어 읽기를 멈췄습니다. 기간이나 행 수를 줄여 요청하십시오.",
    },
    "data_unreadable": {
        "en": "{service} did not answer with data, perhaps because it is under maintenance: {excerpt}",
        "ko": "{service}의 응답이 자료가 아닙니다. 서비스가 점검 중일 수 있습니다: {excerpt}",
    },
    "data_service_error": {"en": "{service} error: {said}", "ko": "{service} 오류: {said}"},
    "data_no_data": {
        "en": "World Bank returned no data for {indicator} / {country}{said}",
        "ko": "세계은행에 {indicator} / {country} 자료가 없습니다{said}.",
    },
    "data_said": {"en": " ({said})", "ko": "({said})"},
    "data_world_bank": {"en": "World Bank", "ko": "세계은행"},
    # --- importing and exporting (XMILE, Vensim) ---------------------------
    "import_strict_more": {
        "en": "and {count} more (read the file without strict=True to see them all in the import report)",
        "ko": "그 밖에 {count}곳이 더 있습니다(strict=True 없이 읽으면 가져오기 보고서에서 모두 볼 수 있습니다)",
    },
    "import_strict": {
        "en": "the file has {count} part(s) that moniac cannot read (strict=True): {details}",
        "ko": "파일에 moniac이 읽을 수 없는 부분이 {count}곳 있습니다(strict=True): {details}",
    },
    "import_array": {
        "en": "'{name}' is an array that moniac cannot read (a table function with dimensions, or a subscript that is not a name), so the variable was left out",
        "ko": "'{name}'은(는) moniac이 읽지 못하는 배열입니다(차원이 있는 표 함수이거나 이름이 아닌 첨자). 이 변수를 뺐습니다",
    },
    "import_bad_element": {
        "en": "{where}: '{text}' cannot name an element of a dimension: an element is words of visible characters with one blank between them, without a comma, a bracket, a quote, a backslash or one of ! # ; : =",
        "ko": "{where}: '{text}'은(는) 차원의 원소 이름이 될 수 없습니다. 원소 이름은 보이는 글자로 된 낱말을 빈칸 하나로 이은 것이고, 쉼표, 대괄호, 따옴표, 역슬래시와 ! # ; : = 는 쓸 수 없습니다",
    },
    "import_too_many_elements": {
        "en": "{where}: the file asks for a dimension of {count} elements, and a reader builds at most {limit}",
        "ko": "{where}: 파일이 원소가 {count}개인 차원을 요구합니다. 가져올 때는 {limit}개까지만 만듭니다",
    },
    "import_too_many_parts": {
        "en": "{where}: the file asks for {count} equations for the parts of one variable, and a reader builds at most {limit}",
        "ko": "{where}: 파일이 한 변수의 부분별 방정식 {count}개를 요구합니다. 가져올 때는 {limit}개까지만 만듭니다",
    },
    "import_too_many_numbers": {
        "en": "{where}: the file asks for {count} numbers for one variable, and a reader builds at most {limit}",
        "ko": "{where}: 파일이 한 변수에 숫자 {count}개를 요구합니다. 가져올 때는 {limit}개까지만 만듭니다",
    },
    "import_too_many_dims": {
        "en": "{where}: '{name}' has {count} subscripts, and a reader takes a variable of at most {limit} dimensions",
        "ko": "{where}: '{name}'의 첨자는 {count}개입니다. 가져올 때는 변수 하나에 차원을 {limit}개까지만 받습니다",
    },
    "import_too_many_cells": {
        "en": "{where}: the dimensions of '{name}' give it {count} elements, and a reader takes a variable of at most {limit}",
        "ko": "{where}: '{name}'의 차원을 곱하면 원소가 {count}개입니다. 가져올 때는 변수 하나에 {limit}개까지만 받습니다",
    },
    "import_subscript_cover": {
        "en": "'{name}' is not defined for every element of a subscript range of the file, so the variable was left out",
        "ko": "'{name}'은(는) 파일의 어느 첨자 범위에 대해서도 모든 원소가 정의되어 있지 않아 이 변수를 뺐습니다",
    },
    "import_subscript_use": {
        "en": "'{name}' uses the subscript '{text}' where moniac cannot say which element it means, so the variable was left out",
        "ko": "'{name}'에 쓴 첨자 '{text}'이(가) 어느 원소를 뜻하는지 moniac이 정할 수 없어 이 변수를 뺐습니다",
    },
    "import_subscript_shared": {
        "en": "'{name}' picks the element '{text}', which two dimensions of one variable share; moniac picks an element by its name alone, so the variable was left out",
        "ko": "'{name}'이(가) 고르는 원소 '{text}'은(는) 한 변수의 두 차원에 모두 있습니다. moniac은 원소를 이름만으로 고르므로 이 변수를 뺐습니다",
    },
    "import_subscript_twice": {
        "en": "'{name}' has the subscript range '{text}' twice; a variable of moniac has each dimension once, so the variable was left out",
        "ko": "'{name}'에 첨자 범위 '{text}'이(가) 두 번 있습니다. moniac의 변수는 차원마다 한 번만 가질 수 있으므로 이 변수를 뺐습니다",
    },
    "import_subscript_lookup": {
        "en": "the lookup '{name}' has subscripts; a table function of moniac has no dimensions, so it was left out",
        "ko": "표 함수 '{name}'에 첨자가 있습니다. moniac의 표 함수에는 차원이 없으므로 뺐습니다",
    },
    "import_subscript_value": {
        "en": "'{name}' uses the subscript range '{text}' as a number, which moniac does not read, so the variable was left out",
        "ko": "'{name}'이(가) 첨자 범위 '{text}'을(를) 숫자로 씁니다. moniac은 이를 읽지 못하므로 이 변수를 뺐습니다",
    },
    "import_mapping": {
        "en": "the mapping of '{name}' onto '{text}' lists its elements one by one; it was left out, so a variable that needs it is left out as well",
        "ko": "'{name}'을(를) '{text}'에 대응시키는 규칙이 원소를 하나씩 나열합니다. 이 대응은 읽지 않았고, 이 대응이 필요한 변수도 빠집니다",
    },
    "import_stock_parts": {
        "en": "the stock '{name}' is defined part by part; its rates are the flow '{flow}'",
        "ko": "저량 '{name}'은(는) 부분별로 정의되어 있습니다. 변화율은 유량 '{flow}'(으)로 옮겼습니다",
    },
    "import_module_resource": {
        "en": "the module '{name}' takes its model from another file, '{resource}', which moniac does not open, so the module was left out. Copy the <model> of that file into this one, with the name of the module, and read the file again",
        "ko": "모듈 '{name}'은(는) 다른 파일 '{resource}'에서 모형을 가져오는데, moniac은 그 파일을 열지 않으므로 이 모듈을 뺐습니다. 그 파일의 <model>을 모듈 이름으로 이 파일에 옮겨 넣은 뒤 다시 읽으십시오",
    },
    "import_module_missing": {
        "en": "the module '{name}' names a model that the file does not have, so it was left out",
        "ko": "모듈 '{name}'이(가) 가리키는 모형이 파일에 없어 이 모듈을 뺐습니다",
    },
    "import_model_unused": {
        "en": "the model '{name}' is the model of no module, so it has no part in the simulation and was not read",
        "ko": "모형 '{name}'은(는) 어느 모듈의 모형도 아니어서 시뮬레이션에 쓰이지 않으므로 읽지 않았습니다",
    },
    "import_module_sim_specs": {
        "en": "the model of the module '{name}' has simulation settings of its own. moniac runs every module with the settings of the whole model, so the module may compute something else here",
        "ko": "모듈 '{name}'의 모형에 자체 시뮬레이션 설정이 있습니다. moniac은 모든 모듈을 전체 모형의 설정으로 실행하므로, 여기서는 이 모듈이 다른 값을 계산할 수 있습니다",
    },
    "import_connect_missing": {
        "en": "the module '{name}' connects '{source}' to '{to}', and the file has no such variable there, or it belongs to a module that was left out; the input keeps its own equation",
        "ko": "모듈 '{name}'이(가) '{source}'을(를) '{to}'에 연결하는데, 그 자리에 그런 변수가 없거나 빠진 모듈의 변수입니다. 입력은 자기 식을 그대로 씁니다",
    },
    "import_connect_kind": {
        "en": "the module '{name}' connects '{source}' to '{to}': a graphical function, a stock with flows, or two variables with other dimensions, which moniac does not connect; the input keeps its own equation",
        "ko": "모듈 '{name}'이(가) '{source}'을(를) '{to}'에 연결하는데, 표 함수나 유량이 달린 저량, 또는 차원이 서로 다른 두 변수여서 moniac은 연결하지 않습니다. 입력은 자기 식을 그대로 씁니다",
    },
    "import_input_stock": {
        "en": "the stock '{name}' is an input of its module and takes the value of '{source}'; it was read as an auxiliary",
        "ko": "저량 '{name}'은(는) 모듈의 입력이고 '{source}'의 값을 받습니다. 보조변수로 읽었습니다",
    },
    "import_function_other": {
        "en": "'{name}' calls {text}. Vensim's function of this name belongs to its conveyor and queue variables and takes other arguments than moniac's, so the variable was left out",
        "ko": "'{name}'이(가) {text}을(를) 호출합니다. Vensim에서 이 이름의 함수는 컨베이어·대기열 변수에 딸린 것이고 인수가 moniac의 함수와 달라 이 변수를 뺐습니다",
    },
    "import_function_arguments": {
        "en": "'{name}' calls {text} with {count} arguments, and Vensim's function takes {expected}; the variable was left out",
        "ko": "'{name}'이(가) {text}을(를) 인수 {count}개로 호출하는데 Vensim의 함수는 인수가 {expected}개입니다. 이 변수를 뺐습니다",
    },
    "import_vector_select_action": {
        "en": "'{name}' calls VECTOR SELECT with an action that moniac does not read: it reads the numbers 0 to 4 and 6 to 10 written in the call, not action 5 and not an action that is computed. The variable was left out",
        "ko": "'{name}'이(가) moniac이 읽지 않는 동작으로 VECTOR SELECT를 호출합니다. 호출에 숫자로 쓴 0~4와 6~10만 읽고, 동작 5와 계산해서 정하는 동작은 읽지 않습니다. 이 변수를 뺐습니다",
    },
    "import_vector_select_error": {
        "en": "'{name}' calls VECTOR SELECT with an error action other than a written 0. Vensim then stops the run when none or several values are selected, which moniac does not do, so the variable was left out",
        "ko": "'{name}'이(가) 오류 동작을 0이 아닌 값으로 두고 VECTOR SELECT를 호출합니다. 이 경우 Vensim은 선택된 값이 없거나 여럿이면 실행을 멈추는데 moniac은 그렇게 하지 않으므로 이 변수를 뺐습니다",
    },
    "import_vector_along": {
        "en": "'{name}' calls {text}, which works along the last subscript of its first argument in Vensim. moniac reads the call where that argument is a variable whose last subscript is a whole range that the left side has too; the variable was left out",
        "ko": "'{name}'이(가) {text}을(를) 호출합니다. Vensim에서 이 함수는 첫 인수의 마지막 첨자를 따라 계산합니다. moniac은 첫 인수가 변수이고 그 마지막 첨자가 좌변에도 있는 범위 전체일 때만 이 호출을 읽으므로 이 변수를 뺐습니다",
    },
    "import_too_many_file_elements": {
        "en": "{where}: the dimensions of the file have {count} elements together, more than the {limit} that moniac reads from one file",
        "ko": "{where}: 파일의 차원들에 원소가 모두 {count}개 있습니다. moniac이 파일 하나에서 읽는 한도 {limit}개를 넘습니다",
    },
    "import_too_much_again": {
        "en": "{where}: the file asks moniac to write more than {limit} terms a second time, inside functions that moniac writes with their argument twice; give the argument a variable of its own",
        "ko": "{where}: 이 파일을 읽으려면 인수를 두 번 적어야 하는 함수 안에서 항을 {limit}개 넘게 다시 써야 합니다. 그 인수를 별도 변수로 만들어 주십시오",
    },
    "import_too_much_text": {
        "en": "{where}: the file asks moniac to write names of more than 32 characters so often that what they add is more than {limit} characters; give the long name a shorter one",
        "ko": "{where}: 이 파일을 읽으려면 32자를 넘는 이름을 여러 번 써야 하고, 그렇게 늘어나는 글자가 {limit}자를 넘습니다. 긴 이름을 짧게 바꿔 주십시오",
    },
    "import_too_much_written": {
        "en": "{where}: the file asks moniac to write out more than {limit} names, numbers and calls for single elements; moniac reads no file that takes more",
        "ko": "{where}: 이 파일을 읽으려면 원소별로 풀어 써야 하는 이름·숫자·호출이 {limit}개를 넘습니다. moniac은 그보다 많이 필요한 파일을 읽지 않습니다",
    },
    "import_element_reserved": {
        "en": "'{name}' uses '{text}', which is an element of the file and a name with a meaning of its own in moniac; in the equation it keeps that meaning and is not the number of the element",
        "ko": "'{name}'이(가) '{text}'을(를) 씁니다. 이 이름은 파일의 원소이면서 moniac에서 따로 뜻이 있는 이름입니다. 방정식에서는 그 뜻으로 읽고 원소의 번호로 읽지 않습니다",
    },
    "vensim_name_quotes": {
        "en": "line {line}: the name '{name}' has a character that Vensim reads as something else than part of a name; write the name in double quotes",
        "ko": "{line}번째 줄: 이름 '{name}'에 Vensim이 이름의 일부로 읽지 않는 문자가 있습니다. 이름을 큰따옴표로 감싸 쓰십시오",
    },
    "vensim_range_depth": {
        "en": "line {line}: the subscript range '{name}' stands inside itself, or inside more than {limit} ranges",
        "ko": "{line}번째 줄: 첨자 범위 '{name}'이(가) 자기 자신 안에 있거나, {limit}개가 넘는 범위 안에 겹쳐 있습니다",
    },
    "vensim_range_digits": {
        "en": "line {line}: a number of the numbered range {text} has more than {limit} digits, and a dimension has at most {most} elements",
        "ko": "{line}번째 줄: 번호 범위 {text}의 숫자가 {limit}자리를 넘습니다. 차원 하나의 원소는 {most}개까지입니다",
    },
    "vensim_except": {
        "en": "line {line}: the exception [{text}] of '{name}' does not fit its subscripts: it has one subscript for each of them, each inside the one on the left side",
        "ko": "{line}번째 줄: '{name}'의 예외 [{text}]이(가) 첨자와 맞지 않습니다. 예외에는 좌변의 첨자마다 하나씩, 그 첨자 안에 드는 첨자를 씁니다",
    },
    "import_dotted_name": {
        "en": "'{name}' uses the name '{text}', which has a dot; in moniac a dot names a variable of a module, and this name is none of the file, so the variable was left out",
        "ko": "'{name}'이(가) 점이 든 이름 '{text}'을(를) 씁니다. moniac에서 점은 모듈의 변수를 가리키는데 이 이름은 파일의 어떤 변수도 아니므로 이 변수를 뺐습니다",
    },
    "import_module_reference": {
        "en": "'{name}' uses '{ref}', a variable of a module that the file does not have or that was left out; the variable was left out",
        "ko": "'{name}'이(가) 파일에 없거나 빠진 모듈의 변수 '{ref}'을(를) 씁니다. 이 변수를 뺐습니다",
    },
    "import_macro_filter": {
        "en": "the macro '{name}' is an option filter (filter=\"{filter}\"), which would change every such variable of the model; moniac has no option filters, so it was left out",
        "ko": "매크로 '{name}'은(는) 옵션 필터(filter=\"{filter}\")라서 모형의 해당 변수를 모두 바꿉니다. moniac에는 옵션 필터가 없으므로 이 매크로를 뺐습니다",
    },
    "import_macro_namespace": {
        "en": "the macro '{name}' belongs to the namespace {namespace}; moniac reads the macros of the file's own names only, so it was left out",
        "ko": "매크로 '{name}'은(는) 네임스페이스 {namespace}에 속합니다. moniac은 파일 자체 이름의 매크로만 읽으므로 이 매크로를 뺐습니다",
    },
    "import_macro_sim_specs": {
        "en": "the macro '{name}' has simulation settings of its own, which a macro of moniac cannot hold; it was left out",
        "ko": "매크로 '{name}'에 자체 시뮬레이션 설정이 있습니다. moniac의 매크로는 이를 담지 못하므로 뺐습니다",
    },
    "import_macro_overload": {
        "en": "the file defines the macro '{name}' more than once (XMILE allows one definition for each number of parameters); a macro of moniac has one definition, so every definition of this name was left out",
        "ko": "파일에 매크로 '{name}'의 정의가 둘 이상 있습니다(XMILE은 매개변수 개수마다 정의를 하나씩 둘 수 있습니다). moniac의 매크로는 정의가 하나뿐이므로 이 이름의 정의를 모두 뺐습니다",
    },
    "import_macro_recursive": {
        "en": "the macro '{name}' calls itself, directly or through other macros, which a macro of moniac cannot; it was left out",
        "ko": "매크로 '{name}'이(가) 직접 또는 다른 매크로를 거쳐 자기 자신을 호출합니다. moniac의 매크로는 그럴 수 없으므로 뺐습니다",
    },
    "import_macro_default": {
        "en": "'{name}' calls the macro '{text}' without the parameters that have default values; a macro of moniac has no default values, so it was left out",
        "ko": "'{name}'이(가) 매크로 '{text}'을(를) 기본값이 있는 매개변수 없이 호출합니다. moniac의 매크로에는 기본값이 없으므로 뺐습니다",
    },
    "import_macro_default_value": {
        "en": "parameters of the macro '{name}' have default values, which a macro of moniac cannot hold. A call that gives every parameter computes the same; one that leaves a parameter out is left out",
        "ko": "매크로 '{name}'의 매개변수에 기본값이 있는데, moniac의 매크로는 기본값을 담지 못합니다. 매개변수를 모두 주는 호출은 같은 값을 계산하고, 매개변수를 빠뜨린 호출은 뺍니다",
    },
    "import_macro_graphical": {
        "en": "'{name}' is or calls a graphical function, which a macro of moniac cannot hold; it was left out",
        "ko": "'{name}'은(는) 표 함수이거나 표 함수를 호출합니다. moniac의 매크로는 표 함수를 담지 못하므로 뺐습니다",
    },
    "import_element": {
        "en": "'{name}' is a <{tag}>, which moniac does not read; it was left out",
        "ko": "'{name}'은(는) moniac이 읽지 않는 <{tag}>입니다. 이 요소를 뺐습니다",
    },
    "import_conveyor": {
        "en": "'{name}' is a conveyor or a queue, which moniac does not have; it was left out",
        "ko": "'{name}'은(는) moniac에 없는 컨베이어나 대기열입니다. 이 저량을 뺐습니다",
    },
    "import_no_equation": {
        "en": "'{name}' has no equation; it was left out",
        "ko": "'{name}'에 방정식이 없어 뺐습니다",
    },
    "import_gf_type": {
        "en": "the graphical function of '{name}' has the type '{type}', which moniac cannot represent here; the variable was left out",
        "ko": "'{name}'의 표 함수는 종류가 '{type}'인데, moniac은 이를 여기서 나타낼 수 없습니다. 이 변수를 뺐습니다",
    },
    "import_non_negative_inflow": {
        "en": "the stock '{name}' is non-negative in the file, and its inflow '{flow}' can be negative. XMILE keeps such a stock from going negative by limiting its outflows only, so here it can go below zero through that inflow",
        "ko": "저량 '{name}'은(는) 파일에서 음수가 될 수 없게 되어 있는데 유입량 '{flow}'이(가) 음수일 수 있습니다. XMILE은 이런 저량의 유출량만 제한해 음수를 막으므로, 여기서는 이 유입량 때문에 저량이 0 아래로 내려갈 수 있습니다",
    },
    "import_non_negative_dims": {
        "en": "the stock '{name}' is non-negative in the file, and its outflow '{flow}' has other dimensions than the stock. moniac writes the limit of a stock only into outflows with its dimensions, so its outflows were not limited and it can go below zero here",
        "ko": "저량 '{name}'은(는) 파일에서 음수가 될 수 없게 되어 있는데 유출량 '{flow}'의 차원이 저량과 다릅니다. moniac은 저량과 차원이 같은 유출량에만 제한을 쓰므로, 이 저량의 유출량은 제한하지 않았고 여기서는 저량이 0 아래로 내려갈 수 있습니다",
    },
    "import_non_negative_outflow": {
        "en": "the flow '{name}' is an outflow of the non-negative stock {stocks}. As XMILE defines it, it takes at most what the stock holds for one time step, less what the outflows listed before it take: its equation is written as MIN(equation, stock / DT - those outflows)",
        "ko": "유량 '{name}'은(는) 음수가 될 수 없는 저량 {stocks}의 유출량입니다. XMILE의 정의대로, 저량이 한 타임스텝 동안 가진 양에서 앞에 적힌 유출량이 가져가는 양을 뺀 만큼까지만 가져갑니다. 식을 MIN(식, 저량 / DT - 앞의 유출량)으로 썼습니다",
    },
    "import_non_negative_method": {
        "en": "the file runs with the method '{method}', which takes steps of its own and so cannot run the limit of a non-negative stock, which holds DT; run the model with euler, rk2 or rk4: m.run(method=\"rk4\")",
        "ko": "파일의 적분 방법 '{method}'은(는) 스스로 스텝을 정하므로, DT를 쓰는 음수가 될 수 없는 저량의 제한을 실행할 수 없습니다. euler, rk2, rk4로 실행하십시오: m.run(method=\"rk4\")",
    },
    "import_non_negative_text": {
        "en": "<non_negative> holds '{text}', which is neither true nor false; it counts as <non_negative/>, which may not be what the file means",
        "ko": "<non_negative>에 true도 false도 아닌 '{text}'이(가) 있습니다. <non_negative/>로 읽었는데, 파일의 뜻과 다를 수 있습니다",
    },
    "import_model_unnamed": {
        "en": "the file has another model without a name; a file has one root model, so moniac read the first one and left this one out",
        "ko": "파일에 이름 없는 모형이 하나 더 있습니다. 파일의 루트 모형은 하나이므로 moniac은 첫 번째 모형을 읽고 이 모형은 뺐습니다",
    },
    "import_non_negative_stock_free": {
        "en": "the stock '{name}' is non-negative in the file; no flow can lower it, so nothing is lost",
        "ko": "저량 '{name}'은(는) 파일에서 음수가 될 수 없게 되어 있습니다. 이 저량을 줄이는 유량이 없으므로 달라지는 것은 없습니다",
    },
    "import_flow_missing": {
        "en": "the stock '{name}' names the flow '{flow}', which the model does not have; the stock was read without it",
        "ko": "저량 '{name}'이(가) 모형에 없는 유량 '{flow}'을(를) 가리킵니다. 이 유량 없이 저량을 읽었습니다",
    },
    "import_control_value": {
        "en": "the variable '{name}' ({text}) differs from the file's simulation settings; the settings are used, as {setting}",
        "ko": "변수 '{name}'({text})이(가) 파일의 시뮬레이션 설정과 다릅니다. 설정값을 {setting}(으)로 씁니다",
    },
    "import_control": {
        "en": "the variable '{name}' repeats a simulation setting; equations read it as {setting}",
        "ko": "변수 '{name}'은(는) 시뮬레이션 설정을 되풀이합니다. 방정식에서는 {setting}(으)로 읽습니다",
    },
    "import_macro_left_out": {
        "en": "the macro '{name}' was left out, because moniac cannot hold its variable '{text}'",
        "ko": "매크로 '{name}'을(를) 뺐습니다. moniac이 매크로의 변수 '{text}'을(를) 담지 못합니다",
    },
    "import_macro_call": {
        "en": "'{name}' calls the macro '{text}', which was left out, so it was left out as well",
        "ko": "'{name}'이(가) 호출하는 매크로 '{text}'이(가) 빠져서 함께 뺐습니다",
    },
    "import_macro_subscript": {
        "en": "'{name}' has subscripts or a function over subscripts, which a macro of moniac does not take; it was left out",
        "ko": "'{name}'에 첨자나 첨자에 대한 함수가 있습니다. moniac의 매크로에는 첨자를 쓸 수 없으므로 뺐습니다",
    },
    "import_macro_outside": {
        "en": "'{name}' reads '{text}$', and a macro of moniac reads no subscripted variable, subscript range or element of the model; it was left out",
        "ko": "'{name}'이(가) '{text}$'을(를) 읽습니다. moniac의 매크로는 모형의 첨자 변수, 첨자 범위, 원소를 읽지 못하므로 뺐습니다",
    },
    "import_macro_parameter_function": {
        "en": "'{name}' calls {text}, which is an input of the macro and also a function, so its meaning is not clear; it was left out",
        "ko": "'{name}'이(가) 호출하는 {text}은(는) 매크로의 입력이면서 함수 이름이기도 해서 뜻이 분명하지 않습니다. 그래서 뺐습니다",
    },
    "import_macro_initial": {
        "en": "'{name}' calls a macro in the initial value of a stock, where moniac allows none; it was left out",
        "ko": "'{name}'이(가) 저량의 초기값에서 매크로를 호출합니다. moniac에서는 초기값에 매크로를 쓸 수 없으므로 뺐습니다",
    },
    "import_macro_sum": {
        "en": "'{name}' calls the macro '{text}' with a subscript marked with '!', which moniac does not read; it was left out",
        "ko": "'{name}'이(가) '!'를 붙인 첨자를 매크로 '{text}'의 인수에 씁니다. moniac은 이를 읽지 못하므로 뺐습니다",
    },
    "import_macro_random": {
        "en": "the macro '{name}' has outputs after the colon and calls a random function. moniac computes every output in a copy of its own, which would draw other numbers, so the macro was left out",
        "ko": "매크로 '{name}'에는 콜론 뒤의 출력이 있고 난수 함수도 호출합니다. moniac은 출력마다 사본을 따로 계산하므로 사본마다 다른 난수를 뽑습니다. 그래서 이 매크로를 뺐습니다",
    },
    "import_macro_random_argument": {
        "en": "'{name}' calls a random function in an argument of the macro '{text}', which has outputs after the colon. moniac computes every output in a copy of its own, which would draw other numbers, so it was left out",
        "ko": "'{name}'이(가) 콜론 뒤의 출력이 있는 매크로 '{text}'의 인수에서 난수 함수를 호출합니다. moniac은 출력마다 사본을 따로 계산하므로 사본마다 다른 난수를 뽑습니다. 그래서 뺐습니다",
    },
    "import_macro_outputs": {
        "en": "the macro '{name}' has outputs after the colon. A macro of moniac returns one value, so every output has a macro of its own: {text}",
        "ko": "매크로 '{name}'에는 콜론 뒤의 출력이 있습니다. moniac의 매크로는 값 하나를 돌려주므로 출력마다 매크로를 따로 만들었습니다: {text}",
    },
    "import_macro_parameter": {
        "en": "the macro '{name}' reads variables of the model, each of which became one more parameter of the macro: {text}",
        "ko": "매크로 '{name}'이(가) 읽는 모형의 변수를 매크로의 매개변수로 더했습니다: {text}",
    },
    "import_macro_table": {
        "en": "the lookup '{name}' of a macro became the lookup {ident} of the model",
        "ko": "매크로의 표 함수 '{name}'을(를) 모형의 표 함수 {ident}(으)로 옮겼습니다",
    },
    "import_name": {
        "en": "'{name}' is called {ident} in moniac",
        "ko": "'{name}'은(는) moniac에서 {ident}(으)로 부릅니다",
    },
    "import_method": {
        "en": "the integration method '{method}' is not one of moniac's; euler is used",
        "ko": "적분 방법 '{method}'은(는) moniac에 없어 euler를 씁니다",
    },
    "import_non_negative_flow": {
        "en": "the flow '{name}' goes one way only; its equation is written as MAX(equation, 0)",
        "ko": "유량 '{name}'은(는) 한 방향으로만 흐릅니다. 방정식을 MAX(방정식, 0)으로 썼습니다",
    },
    "import_aux_as_flow": {
        "en": "'{name}' is an auxiliary that a stock uses as a flow; it was read as a flow",
        "ko": "'{name}'은(는) 저량이 유량으로 쓰는 보조변수입니다. 유량으로 읽었습니다",
    },
    "import_data": {
        "en": "the file imports or exports data (<data>); moniac reads no other file for a model, so the values that the import would bring are not in the model",
        "ko": "파일에 데이터를 가져오거나 내보내는 부분(<data>)이 있습니다. moniac은 모형을 읽을 때 다른 파일을 읽지 않으므로, 가져왔을 값은 모형에 없습니다",
    },
    "import_layout": {
        "en": "the diagram of the file is not read; moniac draws its own",
        "ko": "파일의 그림 배치는 읽지 않습니다. moniac이 구조도를 새로 그립니다",
    },
    "import_unit_range": {
        "en": "the range of values after the unit of '{name}' is not kept",
        "ko": "'{name}'의 단위 뒤에 적힌 값의 범위는 보존하지 않습니다",
    },
    "import_gf_called": {
        "en": "the graphical function of '{name}' is called by an equation: its points are the lookup '{ident}', which the calls name",
        "ko": "방정식이 '{name}'의 표 함수를 호출합니다. 그 점들을 표 함수 '{ident}'(으)로 만들었고 호출은 이 이름을 씁니다",
    },
    "import_comparison_row": {
        "en": "the equation of '{name}' compares a comparison without parentheses, as in a > b > c: it was read as XMILE groups its operators, (a > b) > c, and not as a chain",
        "ko": "'{name}'의 방정식에 a > b > c처럼 괄호 없이 비교가 이어져 있습니다. XMILE이 연산자를 묶는 대로 (a > b) > c로 읽었으며, 연쇄 비교로 읽지 않았습니다",
    },
    "import_game": {
        "en": "GAME in the equation of '{name}' was read as its argument; moniac has no gaming mode",
        "ko": "'{name}'의 방정식에 있는 GAME을 그 인수로 읽었습니다. moniac에는 게임 모드가 없습니다",
    },
    "import_group": {
        "en": "the group marker '{name}' is not kept",
        "ko": "그룹 표시 '{name}'은(는) 보존하지 않습니다",
    },
    "import_flag": {
        "en": "the flag {flag} of '{name}' is not kept",
        "ko": "'{name}'의 표시 {flag}은(는) 보존하지 않습니다",
    },
    "xmile_no_file": {
        "en": "no XMILE file at {path}. A string without a tag is read as the path of a file: pass the text of a model as text=",
        "ko": "{path}에 XMILE 파일이 없습니다. 태그가 없는 문자열은 파일 경로로 읽습니다. 모형의 텍스트는 text=로 넘기십시오",
    },
    "xmile_character": {
        "en": "the model has the character {code}, which no XML document may hold, after '{text}'; take it out of the text of the model before writing XMILE",
        "ko": "모형의 '{text}' 뒤에 XML 문서에 쓸 수 없는 문자 {code}이(가) 있습니다. XMILE로 쓰기 전에 모형의 글에서 이 문자를 빼십시오",
    },
    "xmile_unknown_name": {
        "en": "{where}: the equation '{text}' uses '{name}', and the file has no variable of that name",
        "ko": "{where}: 방정식 '{text}'이(가) '{name}'을(를) 쓰는데, 파일에 그런 이름의 변수가 없습니다",
    },
    "import_moniac_part": {
        "en": "the attributes moniac:part of '{name}' do not say what its elements say, so they were not used: each element was read with its own equation",
        "ko": "'{name}'의 moniac:part 속성이 원소별 방정식과 맞지 않아 쓰지 않았습니다. 원소마다 그 원소의 방정식으로 읽었습니다",
    },
    "import_equation_deep": {
        "en": "{where}: the equation of '{name}' is nested more than {nested} levels deep, or has a row of more than {row} terms: split it into several variables",
        "ko": "{where}: '{name}'의 방정식이 {nested}단계보다 깊게 중첩되었거나 한 줄로 이은 항이 {row}개를 넘습니다. 변수 여러 개로 나누십시오",
    },
    "xmile_encoding": {
        "en": "the XMILE file is in {encoding} and its first line names the encoding '{declared}'; moniac reads XMILE in UTF-8, UTF-16 and UTF-32, named as it is",
        "ko": "XMILE 파일은 {encoding}인데 첫 줄에는 인코딩이 '{declared}'(이)라고 적혀 있습니다. moniac은 UTF-8, UTF-16, UTF-32로 된 XMILE을 읽으며, 첫 줄의 이름도 그 인코딩이어야 합니다",
    },
    "xmile_not_text": {
        "en": "the XMILE file is not text in {encoding}; moniac reads XMILE in UTF-8, UTF-16 and UTF-32",
        "ko": "XMILE 파일이 {encoding} 텍스트가 아닙니다. moniac은 UTF-8, UTF-16, UTF-32로 된 XMILE을 읽습니다",
    },
    "xmile_doctype": {
        "en": "the XMILE file has a document type or an entity declaration; moniac does not read such files",
        "ko": "XMILE 파일에 문서 형식 선언이나 엔티티 선언이 있습니다. moniac은 이런 파일을 읽지 않습니다",
    },
    "xmile_xml": {
        "en": "the XMILE file is not well-formed XML: {error}",
        "ko": "XMILE 파일이 올바른 XML이 아닙니다: {error}",
    },
    "xmile_root": {
        "en": "not an XMILE file: the root element is <{tag}>, not <xmile>",
        "ko": "XMILE 파일이 아닙니다. 최상위 요소가 <xmile>이 아니라 <{tag}>입니다",
    },
    "xmile_no_model": {
        "en": "the XMILE file has no <model>",
        "ko": "XMILE 파일에 <model>이 없습니다",
    },
    "xmile_number": {
        "en": "{where}: '{text}' is not a number",
        "ko": "{where}: '{text}'은(는) 숫자가 아닙니다",
    },
    "xmile_duplicate": {
        "en": "{where}: '{name}' is defined twice (XMILE names ignore case, blanks and underscores)",
        "ko": "{where}: '{name}' 정의가 두 번 나옵니다(XMILE 이름은 대소문자, 빈칸, 밑줄을 구별하지 않습니다)",
    },
    "xmile_function": {
        "en": "{where}: moniac has no function '{name}' (in: {text})",
        "ko": "{where}: moniac에 '{name}' 함수가 없습니다(방정식: {text})",
    },
    "xmile_connect_twice": {
        "en": "{where}: the input '{name}' is connected a second time",
        "ko": "{where}: 입력 '{name}'이(가) 두 번 연결되어 있습니다",
    },
    "xmile_module_twice": {
        "en": "{where}: the model '{name}' is the model of a second module; in one file each model belongs to one module, whose name it has",
        "ko": "{where}: 모형 '{name}'이(가) 두 번째 모듈의 모형으로 쓰였습니다. 한 파일에서 모형 하나는 이름이 같은 모듈 하나에만 속합니다",
    },
    "xmile_module_cycle": {
        "en": "{where}: the module '{name}' stands inside its own model",
        "ko": "{where}: 모듈 '{name}'이(가) 자기 모형 안에 들어 있습니다",
    },
    "xmile_module_path": {
        "en": "{where}: {error}",
        "ko": "{where}: {error}",
    },
    "xmile_macro_count": {
        "en": "{where}: the file has more than {limit} macros",
        "ko": "{where}: 파일의 매크로가 {limit}개를 넘습니다",
    },
    "xmile_macro_params": {
        "en": "{where}: the macro '{name}' has more than {limit} parameters",
        "ko": "{where}: 매크로 '{name}'의 매개변수가 {limit}개를 넘습니다",
    },
    "xmile_macro_arity": {
        "en": "{where}: the macro '{name}' takes {expected} parameters and is called with {got}",
        "ko": "{where}: 매크로 '{name}'의 매개변수는 {expected}개인데 {got}개로 호출했습니다",
    },
    "xmile_macro_depth": {
        "en": "{where}: the macro '{name}' calls macros more than {limit} levels deep",
        "ko": "{where}: 매크로 '{name}'에서 매크로 호출이 {limit}단계보다 깊게 이어집니다",
    },
    "xmile_macro_check": {
        "en": "{where}: {error}",
        "ko": "{where}: {error}",
    },
    "xmile_equation": {
        "en": "{where}: cannot read the equation '{text}' ({error})",
        "ko": "{where}: 방정식 '{text}'을(를) 읽을 수 없습니다({error})",
    },
    "xmile_gf": {
        "en": "{where}: cannot read the graphical function ({detail})",
        "ko": "{where}: 표 함수를 읽을 수 없습니다({detail})",
    },
    "xmile_dim": {
        "en": "{where}: cannot read this dimension or subscript ({detail})",
        "ko": "{where}: 차원이나 첨자를 읽을 수 없습니다({detail})",
    },
    "xmile_modules": {
        "en": 'PySD gets no model with modules or macros: its reader of XMILE puts every model of a file into one and reads no macro, so it would run another model. This model has {names}. Run it with moniac, or save it with m.to_xmile() or as SD-Markdown: m.save("model.md")',
        "ko": 'PySD에는 모듈이나 매크로가 있는 모형을 넘기지 않습니다. PySD의 XMILE 리더는 파일의 모형을 모두 하나로 합치고 매크로를 읽지 않아서 다른 모형을 실행하게 됩니다. 이 모형에는 {names}이(가) 있습니다. moniac으로 실행하거나, m.to_xmile() 또는 SD-Markdown으로 저장하십시오: m.save("model.md")',
    },
    "xmile_module_flow": {
        "en": "the flow '{flow}' joins the stock '{stock}' of another module, and a stock of XMILE has flows of its own model only. Save the model as SD-Markdown or JSON, which keep it: m.save(\"model.md\")",
        "ko": "유량 '{flow}'이(가) 다른 모듈의 저량 '{stock}'에 이어져 있는데, XMILE의 저량에는 같은 모형의 유량만 이을 수 있습니다. 이 모형을 그대로 담는 SD-Markdown이나 JSON으로 저장하십시오: m.save(\"model.md\")",
    },
    "xmile_macro_table": {
        "en": "the macro or element '{name}' looks a value up in a table inside a macro, or in a parameter that stands for a lookup; a macro of XMILE holds no graphical function that moniac reads back. Save the model as SD-Markdown or JSON, which keep it: m.save(\"model.md\")",
        "ko": "매크로 또는 요소 '{name}'이(가) 매크로 안에서 표 함수로 값을 찾거나, 표 함수를 대신하는 매개변수를 씁니다. XMILE의 매크로에는 moniac이 다시 읽을 수 있는 표 함수를 담을 수 없습니다. 이 모형을 그대로 담는 SD-Markdown이나 JSON으로 저장하십시오: m.save(\"model.md\")",
    },
    "xmile_case": {
        "en": "'{first}' and '{second}' differ only in case, blanks or underscores, which make no difference in a name of XMILE; rename one before writing XMILE",
        "ko": "'{first}'와(과) '{second}'은(는) 대소문자나 공백, 밑줄만 다른데, XMILE 이름은 이들을 구별하지 않습니다. XMILE로 쓰기 전에 한쪽 이름을 바꾸십시오",
    },
    "xmile_data": {
        "en": "data variable '{name}' gets its values at run time, which XMILE cannot hold; give it values in the model first",
        "ko": "자료 변수 '{name}'은(는) 실행할 때 값을 받는데, XMILE에는 이를 담을 수 없습니다. 먼저 모형 안에서 값을 주십시오",
    },
    "xmile_too_much_again": {
        "en": "XMILE has no function that names the argument once for some functions of this model (a chain of comparisons, INTEGER, XIDZ, ZIDZ, PULSE), and written out they repeat more than {limit} characters: give the repeated argument a variable of its own, or save the model as the IR's JSON",
        "ko": "XMILE에는 이 모형의 일부 함수(연쇄 비교, INTEGER, XIDZ, ZIDZ, PULSE)를 인수를 한 번만 적어 나타낼 함수가 없어서, 풀어 쓰면 {limit}자 넘게 되풀이해 적어야 합니다. 되풀이되는 인수를 별도 변수로 만들거나 모형을 IR의 JSON으로 저장하십시오",
    },
    "xmile_get_data": {
        "en": "GET_DATA_AT_TIME reads a data variable, which XMILE does not have; write the series as a lookup and call it with the time",
        "ko": "GET_DATA_AT_TIME은 자료 변수를 읽는데, XMILE에는 자료 변수가 없습니다. 시계열을 표 함수로 적고 시간으로 호출하십시오",
    },
    "pysd_missing": {
        "en": 'to_pysd() needs PySD: pip install "moniac[interop]"',
        "ko": 'to_pysd()에는 PySD가 필요합니다: pip install "moniac[interop]"',
    },
    "pysd_names": {
        "en": "PySD writes the names of dimensions and elements into Python code, so it gets them only when they are ASCII letters, digits and underscores and do not begin with a digit. Rename: {names}",
        "ko": "PySD는 차원과 원소의 이름을 파이썬 코드에 써 넣습니다. 그래서 ASCII 영문자, 숫자, 밑줄로만 되어 있고 숫자로 시작하지 않는 이름만 넘깁니다. 다음 이름을 바꿔 주십시오: {names}",
    },
    "pysd_dimensions": {
        "en": "PySD reads an underscore in the name of a dimension as a blank and then does not find the dimension, so it gets no dimension with an underscore in its name. Rename: {names}",
        "ko": "PySD는 차원 이름의 밑줄을 빈칸으로 읽고, 그 뒤에는 그 차원을 찾지 못합니다. 그래서 이름에 밑줄이 있는 차원은 넘기지 않습니다. 다음 이름을 바꿔 주십시오: {names}",
    },
    "pysd_failed": {
        "en": "PySD could not load the model ({error}); a variable with a name that PySD uses for itself, such as 'component', is one cause",
        "ko": "PySD가 모형을 불러오지 못했습니다({error}). PySD가 내부에서 쓰는 이름(예: 'component')을 가진 변수가 원인일 수 있습니다",
    },
    "pysd_functions": {
        "en": "PySD's reader of XMILE cannot run {names}, which this model uses; the model cannot be given to PySD",
        "ko": "PySD의 XMILE 리더는 이 모형이 쓰는 {names}을(를) 실행하지 못합니다. 이 모형은 PySD로 넘길 수 없습니다",
    },
    "vensim_null": {
        "en": "line {line}: the text has the character U+0000, which no Vensim file has",
        "ko": "{line}번째 줄: Vensim 파일에 있을 수 없는 문자 U+0000이 있습니다",
    },
    "vensim_not_vensim": {
        "en": "line {line}: the equation of '{name}' has '{text}', which is no text of Vensim. Vensim writes {instead}",
        "ko": "{line}번째 줄: '{name}'의 방정식에 Vensim의 표기가 아닌 '{text}'이(가) 있습니다. Vensim에서는 {instead}(으)로 씁니다",
    },
    "vensim_hash": {
        "en": "line {line}: the equation of '{name}' has a '#' outside quotes, which means nothing in Vensim. A comment stands in braces, {{comment}}",
        "ko": "{line}번째 줄: '{name}'의 방정식에 따옴표 밖의 '#'가 있습니다. Vensim에서 이 문자는 아무 뜻도 없습니다. 주석은 {{주석}}처럼 중괄호 안에 씁니다",
    },
    "vensim_comma": {
        "en": "line {line}: the equation of '{name}' has a comma with nothing after it in front of ')'",
        "ko": "{line}번째 줄: '{name}'의 방정식에서 ')' 바로 앞에 쉼표가 있습니다. 쉼표 뒤의 값이 빠졌습니다",
    },
    "vensim_macro_input": {
        "en": "line {line}: '{name}' is defined twice: it is an input of the macro '{macro}', which calls it, and also a macro of the file, and the call could mean either. Give the input another name",
        "ko": "{line}번째 줄: '{name}' 정의가 두 번 나옵니다. 매크로 '{macro}'의 입력이면서 파일의 매크로이기도 한데, '{macro}'에서 이 이름을 호출하므로 어느 쪽인지 알 수 없습니다. 입력의 이름을 바꿔 주십시오",
    },
    "vensim_macro_setting": {
        "en": "line {line}: a call of a macro names '{name}' as an output, which is the time or a setting of the time. Give the output another name",
        "ko": "{line}번째 줄: 매크로를 호출하면서 출력의 이름을 '{name}'(으)로 적었는데, 이 이름은 시간이나 시간 설정을 가리킵니다. 출력의 이름을 바꿔 주십시오",
    },
    "write_dimension": {
        "en": "cannot write the model as SD-Markdown: the line of the dimension '{dim}' does not read back, because of its element '{element}'. The parentheses in the name of an element must close. Change the name, or save the model as the IR's JSON, which keeps it: save() to a file that ends in .json",
        "ko": "모형을 SD-Markdown으로 적을 수 없습니다. 차원 '{dim}'의 줄은 원소 '{element}' 때문에 다시 읽을 수 없습니다. 원소 이름의 괄호는 닫혀야 합니다. 이름을 바꾸거나, 이를 그대로 담는 IR의 JSON으로 저장하십시오. .json으로 끝나는 파일에 save()를 쓰면 됩니다",
    },
    "vensim_macro_header": {
        "en": "line {line}: cannot read this line of a macro: {text}. It is written ':MACRO: NAME(input, input : output)'",
        "ko": "{line}번째 줄: 매크로를 여는 줄을 읽을 수 없습니다: {text}. ':MACRO: 이름(입력, 입력 : 출력)' 꼴로 씁니다",
    },
    "vensim_macro_open": {
        "en": "line {line}: the macro '{name}' has no ':END OF MACRO:'",
        "ko": "{line}번째 줄: 매크로 '{name}'에 ':END OF MACRO:'가 없습니다",
    },
    "vensim_macro_no_start": {
        "en": "line {line}: ':END OF MACRO:' ends no macro",
        "ko": "{line}번째 줄: ':END OF MACRO:'가 있지만 열린 매크로가 없습니다",
    },
    "vensim_macro_nested": {
        "en": "line {line}: a macro starts inside the macro '{name}'",
        "ko": "{line}번째 줄: 매크로 '{name}' 안에서 다른 매크로를 정의합니다",
    },
    "vensim_macro_undefined": {
        "en": "line {line}: the macro '{macro}' has no equation for '{name}', whose value it returns",
        "ko": "{line}번째 줄: 매크로 '{macro}'에 '{name}'의 방정식이 없습니다. 이 변수의 값이 매크로의 결과입니다",
    },
    "vensim_macro_name": {
        "en": "line {line}: '{name}' is no variable of the macro and no function. A macro reads a variable of the model only as 'name$'",
        "ko": "{line}번째 줄: '{name}'은(는) 매크로의 변수도 함수도 아닙니다. 매크로에서 모형의 변수를 읽으려면 '이름$'으로 씁니다",
    },
    "vensim_macro_call": {
        "en": "line {line}: '{name}' is called here, and the file has no macro, table or function of this name",
        "ko": "{line}번째 줄: 여기서 '{name}'을(를) 호출하는데, 파일에 이런 이름의 매크로나 표 함수가 없고 함수도 아닙니다",
    },
    "vensim_macro_arity": {
        "en": "line {line}: the macro '{name}' takes {expected} inputs and is called with {got}",
        "ko": "{line}번째 줄: 매크로 '{name}'의 입력은 {expected}개인데 {got}개로 호출했습니다",
    },
    "vensim_macro_outputs": {
        "en": "line {line}: the macro '{name}' has {expected} outputs after the colon and this call names {got}",
        "ko": "{line}번째 줄: 매크로 '{name}'의 출력(콜론 뒤의 이름)은 {expected}개인데 이 호출에는 {got}개가 있습니다",
    },
    "vensim_macro_error": {
        "en": "line {line}: macro '{macro}': {error}",
        "ko": "{line}번째 줄: 매크로 '{macro}': {error}",
    },
    "vensim_macro_check": {
        "en": "line {line}: {error}",
        "ko": "{line}번째 줄: {error}",
    },
    "vensim_macro_cycle": {
        "en": "line {line}: the macro '{name}' calls itself, directly or through other macros",
        "ko": "{line}번째 줄: 매크로 '{name}'이(가) 자기 자신을 직접 또는 다른 매크로를 거쳐 호출합니다",
    },
    "vensim_macro_depth": {
        "en": "line {line}: the macro '{name}' calls macros more than {limit} levels deep",
        "ko": "{line}번째 줄: 매크로 '{name}'에서 매크로 호출이 {limit}단계보다 깊게 이어집니다",
    },
    "vensim_macro_count": {
        "en": "line {line}: the file has more than {limit} macros, where every output after a colon counts as one more",
        "ko": "{line}번째 줄: 파일의 매크로가 {limit}개를 넘습니다. 콜론 뒤의 출력도 하나씩 셉니다",
    },
    "vensim_macro_params": {
        "en": "line {line}: the macro '{name}' has more than {limit} inputs and outputs, the variables of the model that it reads included",
        "ko": "{line}번째 줄: 매크로 '{name}'의 입력과 출력이 {limit}개를 넘습니다. 매크로가 읽는 모형의 변수도 셉니다",
    },
    "vensim_macro_nodes": {
        "en": "line {line}: for the outputs of macros and the variables that macros read, more than {limit} variables, names, numbers and operators would be written beyond the text of the file. The macro '{name}' passes the limit: give it fewer outputs, or a call shorter arguments",
        "ko": "{line}번째 줄: 매크로의 출력과 매크로가 읽는 변수 때문에 파일에 없는 변수, 이름, 수, 연산자를 {limit}개 넘게 써야 합니다. 매크로 '{name}'에서 한도를 넘습니다. 이 매크로의 출력을 줄이거나 호출의 인수를 짧게 해 주십시오",
    },
    "vensim_macro_text": {
        "en": "line {line}: the file asks moniac to write more than {limit} characters beyond its own text: long names, and for each output of a macro the arguments of the call and the units and descriptions of the macro once more. Shorten the name, the description or the unit, or give the macro fewer outputs",
        "ko": "{line}번째 줄: 이 파일을 읽으려면 파일에 없는 글자를 {limit}자 넘게 써야 합니다. 긴 이름을 다시 쓰고, 매크로의 출력마다 호출의 인수와 매크로의 단위, 설명을 한 번씩 더 쓰기 때문입니다. 이름, 설명, 단위를 짧게 하거나 매크로의 출력을 줄여 주십시오",
    },
    "vensim_data": {
        "en": "line {line}: Vensim data equations are not supported yet: {text}",
        "ko": "{line}번째 줄: Vensim 데이터 방정식은 아직 지원하지 않습니다: {text}",
    },
    "vensim_subscript_use": {
        "en": "line {line}: '{name}' writes '{var}' with subscripts that '{var}' does not have",
        "ko": "{line}번째 줄: '{name}'에서 '{var}'에 붙인 첨자가 '{var}'의 첨자와 맞지 않습니다",
    },
    "vensim_subscript_unknown": {
        "en": "line {line}: '{text}' is not a subscript range or an element of one",
        "ko": "{line}번째 줄: '{text}'은(는) 첨자 범위도 그 원소도 아닙니다",
    },
    "vensim_subscript_element": {
        "en": "line {line}: '{text}' is not an element of '{name}'",
        "ko": "{line}번째 줄: '{text}'은(는) '{name}'의 원소가 아닙니다",
    },
    "vensim_subscript_count": {
        "en": "line {line}: the definitions of '{name}' do not have the same subscripts",
        "ko": "{line}번째 줄: '{name}'의 정의마다 첨자가 다릅니다",
    },
    "vensim_element_twice": {
        "en": "line {line}: the subscript range '{name}' has the element '{text}' twice",
        "ko": "{line}번째 줄: 첨자 범위 '{name}'에 원소 '{text}'이(가) 두 번 나옵니다",
    },
    "vensim_values": {
        "en": "line {line}: '{name}' needs {expected} numbers here and has {got}",
        "ko": "{line}번째 줄: '{name}'에는 여기서 숫자 {expected}개가 필요한데 {got}개가 있습니다",
    },
    "vensim_equation": {
        "en": "line {line}: cannot read Vensim equation: {text}",
        "ko": "{line}번째 줄: Vensim 방정식을 읽을 수 없습니다: {text}",
    },
    "vensim_lookup": {
        "en": "line {line}: cannot read lookup '{name}'",
        "ko": "{line}번째 줄: 표 함수 '{name}'을(를) 읽을 수 없습니다",
    },
    "vensim_integ": {
        "en": "line {line}: cannot read INTEG of '{name}'",
        "ko": "{line}번째 줄: '{name}'의 INTEG를 읽을 수 없습니다",
    },
    "vensim_control": {
        "en": "line {line}: the time setting {name} is '{text}', not a number or a constant of the model; moniac fixes the time settings before a run",
        "ko": "{line}번째 줄: 시간 설정 {name}의 값 '{text}'이(가) 숫자나 모형의 상수가 아닙니다. moniac은 실행 전에 시간 설정을 고정합니다",
    },
    "vensim_duplicate": {
        "en": "line {line}: '{name}' is defined twice (Vensim names ignore case, blanks and underscores)",
        "ko": "{line}번째 줄: '{name}' 정의가 두 번 나옵니다(Vensim 이름은 대소문자, 빈칸, 밑줄을 구별하지 않습니다)",
    },
    # --- files in and out: what the review of phase 2 found ------------------
    "import_too_many_file_numbers": {
        "en": "{where}: the lists of numbers of this file give its variables more than {limit} numbers; moniac reads at most that many",
        "ko": "{where}: 이 파일의 숫자 목록이 변수에 주는 숫자가 {limit}개를 넘습니다. moniac은 그만큼까지만 읽습니다",
    },
    "xmile_built_in": {
        "en": "the variable '{name}' has a name that XMILE uses itself ({built_in}), and a reader of the file would take one for the other; rename the variable before writing XMILE",
        "ko": "변수 '{name}'의 이름을 XMILE도 스스로 씁니다({built_in}). 파일을 읽는 프로그램이 둘을 혼동하므로 XMILE로 쓰기 전에 변수 이름을 바꾸십시오",
    },
    "xmile_built_in_macro": {
        "en": "the parameter or variable '{name}' of the macro '{macro}' has a name that XMILE uses itself ({built_in}), and a reader of the file would take one for the other; rename it before writing XMILE",
        "ko": "매크로 '{macro}'의 매개변수 또는 변수 '{name}'의 이름을 XMILE도 스스로 씁니다({built_in}). 파일을 읽는 프로그램이 둘을 혼동하므로 XMILE로 쓰기 전에 이름을 바꾸십시오",
    },
    "xmile_macro_name": {
        "en": "the macro '{name}' has, for XMILE, the name {word}, which an equation of XMILE has itself: a reader would call the macro where the document means {word}, or not read the call. Rename the macro before writing XMILE",
        "ko": "매크로 '{name}'의 이름은 XMILE에서 {word}와(과) 같은데, {word}은(는) XMILE 방정식에 원래 있는 이름입니다. 파일을 읽는 프로그램이 문서가 {word}을(를) 뜻하는 곳에서 매크로를 부르거나 호출을 읽지 못하므로, XMILE로 쓰기 전에 매크로 이름을 바꾸십시오",
    },
    "xmile_inner": {
        "en": "in the equation of '{name}', a function over a dimension stands inside another one that removes '{dim}', and uses '{dim}' itself; XMILE cannot say which one is meant, so give the inner function a variable of its own",
        "ko": "'{name}'의 방정식에서 '{dim}'을(를) 없애는 함수 안에 있는 다른 차원 함수가 '{dim}'을(를) 다시 씁니다. XMILE로는 어느 쪽인지 나타낼 수 없으므로 안쪽 함수를 별도 변수로 만드십시오",
    },
    "xmile_deep": {
        "en": "written as XMILE, an equation of this model is nested deeper or longer than a reader takes ({error}); give a part of the equation a variable of its own",
        "ko": "이 모형의 방정식을 XMILE로 쓰면 읽을 수 있는 한도보다 깊게 중첩되거나 길어집니다({error}). 방정식의 일부를 별도 변수로 만드십시오",
    },
    "pysd_time": {
        "en": "the variable '{name}' has the name that PySD gives a setting of the time ({built_in}); rename the variable before giving the model to PySD",
        "ko": "변수 '{name}'의 이름은 PySD가 시간 설정에 쓰는 이름({built_in})과 같습니다. 모형을 PySD로 넘기기 전에 변수 이름을 바꾸십시오",
    },
    "import_twice": {
        "en": "there are several <{tag}> here where XMILE has one; the first one is read",
        "ko": "XMILE에서 하나만 쓰는 <{tag}>이(가) 여기에 여러 개 있습니다. 첫 번째 것을 읽습니다",
    },
    "import_multiplier": {
        "en": "the flow '{name}' has a <multiplier> ({text}): the stock that it fills gets that many times what the stock that it drains loses; moniac moves the same amount and leaves the multiplier out",
        "ko": "유량 '{name}'에 <multiplier>({text})이(가) 있습니다. 유량이 들어가는 저량은 유량이 나오는 저량이 잃는 양에 이 값을 곱한 만큼 받습니다. moniac은 양쪽에서 같은 양을 옮기므로 이 값을 뺐습니다",
    },
    "not_utf8": {
        "en": "the file {path} is not in UTF-8, the encoding that moniac reads; save it as UTF-8",
        "ko": "파일 {path}의 인코딩이 UTF-8이 아닙니다. moniac은 UTF-8로 된 파일을 읽으므로 UTF-8로 저장하십시오",
    },
    "vensim_brace": {
        "en": "line {line}: the comment that '{{' opens in this equation never closes: {text}",
        "ko": "{line}번째 줄: 이 방정식에서 '{{'로 연 주석이 닫히지 않습니다: {text}",
    },
    "vensim_text_argument": {
        "en": "the equation of '{name}' calls {func} with a text in quotes; moniac has no function that takes a text",
        "ko": "'{name}'의 방정식이 따옴표로 묶은 글을 {func}에 넘깁니다. moniac에는 글을 받는 함수가 없습니다",
    },
    "import_comment_open": {
        "en": "a comment that '{{' opens here never closes; it ends where its unit or description ends",
        "ko": "여기서 '{{'로 연 주석이 닫히지 않습니다. 그 단위나 설명이 끝나는 곳에서 주석이 끝난 것으로 읽습니다",
    },
    "import_comment_long": {
        "en": "a comment that '{{' opens here in a unit or a description closes behind the end of its equation; everything in it was left out",
        "ko": "여기 단위나 설명에서 '{{'로 연 주석이 방정식이 끝난 뒤에야 닫힙니다. 주석 안의 내용은 모두 뺐습니다",
    },
    "import_control_twice": {
        "en": "the time setting '{name}' is defined twice with two values, here and in line {text}; the last one is used",
        "ko": "시간 설정 '{name}'을(를) 여기와 {text}번째 줄에서 서로 다른 값으로 두 번 정의합니다. 마지막 값을 씁니다",
    },
    "import_macro_order": {
        "en": "'{name}' calls {text} in the macro '{macro}' with an order that a variable of the macro gives; moniac needs the order before the run, as a number or an input of the macro",
        "ko": "매크로 '{macro}'의 '{name}'이(가) {text}의 차수를 매크로 안의 변수에서 가져옵니다. moniac은 실행 전에 차수를 알아야 하므로 숫자나 매크로의 입력으로 써야 합니다",
    },
    # --- browser kernels (Pyodide, JupyterLite) -----------------------------
    "browser_data": {
        "en": "{service} cannot be reached from a kernel that runs in the browser. Read a saved file with pandas instead: the practice guides use the snapshots in examples/data/ (the folder data/ beside the notebooks). To download new figures, run moniac on your computer.",
        "ko": "브라우저에서 실행되는 커널에서는 {service}에 접속할 수 없습니다. 저장해 둔 파일을 pandas로 읽으십시오. 실습 가이드는 examples/data/의 자료(노트북 옆 data/ 폴더)를 씁니다. 새 자료를 내려받으려면 내 컴퓨터에서 moniac을 실행하십시오.",
    },
    "browser_studio": {
        "en": "The studio is a server on your own computer, so it cannot start in a kernel that runs in the browser. Use m.explore() for sliders and m.diagram(run=m.run()) for the diagram with a run, or install moniac on your computer and run `moniac studio`.",
        "ko": "스튜디오는 내 컴퓨터에서 띄우는 서버여서 브라우저에서 실행되는 커널에서는 시작할 수 없습니다. 슬라이더는 m.explore()로, 실행 결과가 들어간 저량-유량도는 m.diagram(run=m.run())으로 보십시오. 내 컴퓨터에 moniac을 설치하면 `moniac studio`를 쓸 수 있습니다.",
    },
    "browser_llm": {
        "en": 'moniac.llm cannot call Claude from a kernel that runs in the browser. Run it on your computer (pip install "moniac[llm]"), or pass a client of your own as client=.',
        "ko": '브라우저에서 실행되는 커널에서는 moniac.llm이 Claude를 호출할 수 없습니다. 내 컴퓨터에서 실행하거나(pip install "moniac[llm]") client=에 직접 만든 클라이언트를 넘기십시오.',
    },
}


def msg(key: str, /, *, language: str | None = None, **kwargs) -> str:
    """Return the message ``key`` in the current language (or ``language``), formatted."""
    entry = MESSAGES.get(key)
    if entry is None:
        return key
    template = entry.get(language or get_lang()) or entry["en"]
    # several long values share the room of one, so the number of them adds little
    long = sum(isinstance(v, str) and len(v) > SHOWN and k not in _WHOLE for k, v in kwargs.items())
    most = max(LONGEST_VALUE // max(long, 1), SHOWN)
    return template.format(**{k: _shown(k, v, most) for k, v in kwargs.items()})


#: The most characters of the values in a message that are longer than a quoted piece of
#: text. The text of a model is shorter where a message quotes it
#: (:func:`moniac.errors.shown_text`); this bounds a name, and a list of names.
LONGEST_VALUE = 400


def _shown(key: str, value: object, most: int) -> object:
    """A value as a message shows it. An error inside a message was made by a message, and
    the path of a file or an address is of use only in full."""
    if isinstance(value, str) and key not in _WHOLE:
        return shown_text(value, most)
    if isinstance(value, (str, Exception)):
        return printable(str(value))
    return value


_WHOLE = ("error", "path", "url", "details", "usage")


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
