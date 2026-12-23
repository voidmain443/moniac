"""Large language models and system dynamics.

Offline helpers (no network, no extra packages):

* :func:`system_prompt` — instructions that teach an LLM the moniac model language
* :func:`retrieve` — the library models most similar to a description, used as
  worked examples in the prompt (a small retrieval-augmented generation step)
* :func:`extract` — the model document inside an LLM reply
* :func:`validate` — problems to send back to the LLM (syntax, structure,
  simulation, units)

With Claude (``pip install "moniac[llm]"``; sign in with ``ant auth login``
or set ``ANTHROPIC_API_KEY``):

* :func:`generate` — write a model from a description, check it, send the
  problems back, and repeat until it is clean
* :class:`LLMAgent` — an LLM that makes the decision in a
  :class:`~moniac.experiment.game.DecisionGame`, so LLM behaviour can be
  compared with people and with decision rules

Every call to :func:`generate` or :class:`LLMAgent` is a paid API request.
Server-side fallback is on by default (``fallbacks="default"``): if the model
declines a request for policy reasons, the API retries it on a fallback
model. Pass ``fallbacks=None`` to turn it off, which is also needed on
platforms without server-side fallback (Amazon Bedrock, Vertex AI, Foundry).
"""

from __future__ import annotations

import json
import math
import re
import warnings
from collections import Counter
from dataclasses import dataclass, field

from ._runtime import in_browser
from .errors import MoniacError
from .i18n import msg

__all__ = [
    "GenerationResult",
    "LLMAgent",
    "LLMError",
    "extract",
    "generate",
    "retrieve",
    "system_prompt",
    "validate",
]

DEFAULT_MODEL = "claude-opus-5-5"
FALLBACK_BETA = "server-side-fallback-2026-07-01"

_OPEN_RE = re.compile(r"```[ \t]*(?:sd|moniac|stockflow)\b")


class LLMError(MoniacError, RuntimeError):
    """The LLM did not return a usable answer."""


# ----------------------------------------------------------------------
# prompt pack
# ----------------------------------------------------------------------
_SPEC = """\
# The moniac model language (SD-Markdown)

A model is a Markdown document: YAML front matter, prose for people, and
equations in fenced code blocks marked `sd`.

```sd
stock NAME = INITIAL [unit]              # a stock and its initial value
flow NAME: FROM -> TO = RATE [unit]      # a flow; FROM/TO are stocks, leave a side empty for a cloud
const NAME = 0.03 [unit]                 # a constant (may be an expression of constants)
aux NAME = EXPR [unit]                   # an auxiliary variable
lookup NAME = (0, 0), (1, 0.5), (2, 1)   # a table function, used as NAME(x)
data NAME [unit]                         # a time series supplied at run time
NAME = INTEG(net_flow, initial)          # Vensim-style stock (do not mix with flow lines)
@sim start=0 stop=100 dt=0.25 time_unit=year method=euler
```

Rules
- One definition per line. A `#` comment after a definition is its description.
- Names are identifiers (letters, digits, `_`; Korean letters allowed). Do not use
  `time`, `dt`, `TIME_STEP`, `INITIAL_TIME`, `FINAL_TIME`, `SAVEPER` as names.
- Give every stock, flow, constant and auxiliary a unit in square brackets. A flow's
  unit is its stock's unit divided by the time unit. Use `[1]` for dimensionless.
- Every stock changes only through flows (or INTEG). Flows that leave a stock go
  `stock ->`, flows that enter go `-> stock`.
- No algebraic loops: an auxiliary may not depend on itself without a stock in between.
- `time` is the current time. Arithmetic: `+ - * / ^`, comparisons, `and`/`or`/`not`.
- Pick `dt` small enough: at most a quarter of the shortest time constant.

Functions
{functions}

Stateful functions (keep their own hidden stocks): SMOOTH(x, delay), SMOOTHI(x, delay, init),
SMOOTH3, SMOOTHN(x, delay, init, n), DELAY1(x, delay), DELAY3, DELAYN(x, delay, init, n),
DELAY_FIXED(x, delay, init), TREND(x, avg_time, init_trend), FORECAST(x, avg_time, horizon),
NPV(stream, rate, init, factor), INITIAL(x), SAMPLE_IF_TRUE(cond, x, init),
PINK_NOISE(mean, sd, corr_time, seed), DELAY_CONVEYOR(x, transit_time, init_outflow, capacity),
QUEUE_FIFO(x, max_rate, init_waiting), ACTIVE_INITIAL(active, initial). Use them directly in
an equation; do not nest them. DELAY_CONVEYOR and QUEUE_FIFO return the outflow: the amount
inside is a stock you write, with the input as inflow and the function as outflow.

Front matter keys: `title`, `description` (both may be `{{en: ..., ko: ...}}`), `time`
(`{{start, stop, dt, unit}}`), `method`, `references` (list of citations), and
`experiments`: a list of thought experiments, each with `id`, `question`,
`params` (constant overrides) and `watch` (variables to compare).
"""

_INSTRUCTIONS = {
    "en": """\
You write system dynamics models in the moniac model language described below.

Reply with exactly one Markdown document:
1. YAML front matter with title, description, time settings and one or two
   thought experiments (`experiments`) that probe the model's key feedback loop.
2. At most five sentences naming the stocks and the main feedback loops.
3. One ```sd code block with the complete model.

Prefer a small model that captures the dynamics over a large one. Use realistic
parameter values and say where they come from in comments. Do not invent
citations.""",
    "ko": """\
아래에 설명한 moniac 모형 언어로 시스템 다이내믹스 모형을 작성한다.

답은 Markdown 문서 하나로 낸다.
1. YAML 머리말: 제목(title), 설명(description), 시간 설정(time), 모형의 핵심
   피드백 루프를 시험하는 사고실험(experiments) 한두 개.
2. 저량과 주요 피드백 루프를 다섯 문장 이내로 설명한다.
3. 완성된 모형을 담은 ```sd 코드 블록 하나.

큰 모형보다 동태를 잡아내는 작은 모형을 쓴다. 매개변수는 현실적인 값을 쓰고
근거를 주석에 적는다. 없는 문헌을 지어내지 않는다. 제목, 설명, 주석은 한국어로
쓰고, 변수 이름은 한글이나 영문 식별자 모두 쓸 수 있다.""",
}

# The glossary's standard terms (moniac.terms), so that drafts use the same words
# as the documentation and the messages.
_TERMS = {
    "en": "# Terms\n\nIn prose and comments use these system dynamics terms, not the words "
    "after the colon:\n\n{terms}",
    "ko": "# 용어\n\n설명과 주석에는 아래 표준 용어를 쓰고, 콜론 뒤의 말은 쓰지 않는다.\n\n{terms}",
}


def system_prompt(lang: str | None = None, examples: list[str] | None = None) -> str:
    """Instructions that teach an LLM the moniac language, with optional example models.

    ``examples`` are library model ids (see :func:`retrieve`); their full
    Markdown source is appended as worked examples.
    """
    from .core.functions import PUBLIC_FUNCTIONS
    from .i18n import get_lang
    from .terms import prompt_terms

    lang = lang or get_lang()
    lang = lang if lang in _INSTRUCTIONS else "en"
    funcs = ", ".join(PUBLIC_FUNCTIONS)
    parts = [
        _INSTRUCTIONS[lang],
        _TERMS[lang].format(terms=prompt_terms(lang)),
        _SPEC.format(functions=funcs),
    ]
    if examples:
        from . import library

        parts.append("# Worked examples from the moniac library")
        for name in examples:
            parts.append(f'<example id="{name}">\n{library.read(name)}\n</example>')
    return "\n\n".join(parts)


def _tokens(text: str) -> list[str]:
    text = text.lower()
    words = re.findall(r"[a-z][a-z0-9]+", text)
    hangul = re.findall(r"[가-힣]+", text)
    grams = [w[i : i + 2] for w in hangul for i in range(max(1, len(w) - 1))]
    return words + grams


def retrieve(description: str, k: int = 2) -> list[str]:
    """Ids of the ``k`` library models closest to ``description`` (TF-IDF cosine)."""
    from . import library

    docs = {}
    for name in library.names():
        docs[name] = Counter(_tokens(library.read(name)))
    if not docs or k <= 0:
        return []
    n = len(docs)
    df = Counter(t for c in docs.values() for t in c)
    idf = {t: math.log((1 + n) / (1 + d)) + 1 for t, d in df.items()}

    def vec(counter):
        v = {t: (1 + math.log(c)) * idf.get(t, math.log(1 + n) + 1) for t, c in counter.items()}
        norm = math.sqrt(sum(x * x for x in v.values())) or 1.0
        return {t: x / norm for t, x in v.items()}

    q = vec(Counter(_tokens(description)))
    scores = {name: sum(q.get(t, 0.0) * w for t, w in vec(c).items()) for name, c in docs.items()}
    return [name for name, _ in sorted(scores.items(), key=lambda kv: -kv[1])[:k]]


# ----------------------------------------------------------------------
# checking LLM output
# ----------------------------------------------------------------------
def extract(text: str) -> str:
    """The model document in an LLM reply: front matter plus the ``sd`` blocks.

    Text without ``sd`` fences is returned unchanged (it may be bare model code).
    """
    # one pass over the lines, so that the time grows with the text and not with its square
    blocks: list[str] = []
    block: list[str] | None = None  # the lines of the block that is open
    front: list[str] | None = None  # the lines between the first pair of "---"
    closed = fenced = False
    for line in text.split("\n"):
        mark = line.rstrip(" \t")
        if block is not None:
            if mark == "```":
                blocks.append("".join(f"{x}\n" for x in block))
                block = None
            else:
                block.append(line)
        elif _OPEN_RE.match(line):
            block = []
        if front is not None and not closed:
            if mark == "---" and front:
                closed = True
            else:
                front.append(line)
        elif front is None and not fenced and mark == "---":
            front = []
        fenced = fenced or "```" in line
    if not blocks:
        return text.strip()
    head = "---\n" + "\n".join(front) + "\n---\n\n" if front and closed else ""
    return head + "\n\n".join(f"```sd\n{b}```" for b in blocks) + "\n"


def validate(text: str, run: bool = True, units: bool = True) -> list[str]:
    """Problems in a model document, as sentences an LLM can act on (empty = clean)."""
    from .core.model import Model

    try:
        model = Model.from_text(text)
        _ = model.compiled
    except MoniacError as exc:
        return [str(exc)]
    except Exception as exc:  # unexpected parser failure: still useful feedback
        return [f"{type(exc).__name__}: {exc}"]
    problems: list[str] = []
    if not model.stocks:
        problems.append(
            "The model has no stocks; a system dynamics model needs at least one stock."
        )
    if run:
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            try:
                model.run()
            except MoniacError as exc:
                problems.append(f"Simulation failed: {exc}")
        problems += [f"Simulation warning: {w.message}" for w in caught]
    if units:
        for issue in model.check():
            if issue.level != "info":
                problems.append(f"Units: {issue}")
    return problems


# ----------------------------------------------------------------------
# Claude
# ----------------------------------------------------------------------
def _client(client):
    if client is not None:
        return client
    if in_browser():  # the SDK needs sockets, which a browser kernel does not have
        raise MoniacError(msg("browser_llm"))
    try:
        import anthropic
    except ImportError as exc:
        raise ImportError('moniac.llm needs the Anthropic SDK: pip install "moniac[llm]"') from exc
    return anthropic.Anthropic()


def _create(client, *, model, system, messages, max_tokens, effort, fallbacks, output_format=None):
    output_config: dict = {"effort": effort}
    if output_format is not None:
        output_config["format"] = output_format
    kwargs = dict(
        model=model,
        max_tokens=max_tokens,
        system=system,
        messages=messages,
        output_config=output_config,
    )
    if fallbacks is not None:
        response = client.beta.messages.create(betas=[FALLBACK_BETA], fallbacks=fallbacks, **kwargs)
    else:
        response = client.messages.create(**kwargs)
    if response.stop_reason == "refusal":
        details = getattr(response, "stop_details", None)
        category = getattr(details, "category", None) if details else None
        raise LLMError(f"the model declined the request (category: {category})")
    if response.stop_reason == "max_tokens":
        raise LLMError("the reply hit max_tokens before it was complete; raise max_tokens")
    return response


def _text(response) -> str:
    return "".join(block.text for block in response.content if block.type == "text")


@dataclass
class GenerationResult:
    """What :func:`generate` returned.

    Attributes
    ----------
    model:
        The parsed :class:`~moniac.Model`, or None when the text never parsed.
    text:
        The model document from the last reply.
    problems:
        Problems :func:`validate` still finds (empty when ``ok``).
    rounds:
        Number of replies used.
    """

    model: object | None
    text: str
    problems: list[str]
    rounds: int
    messages: list = field(default_factory=list, repr=False)

    @property
    def ok(self) -> bool:
        return self.model is not None and not self.problems

    def __repr__(self) -> str:
        state = "clean" if self.ok else f"{len(self.problems)} problem(s) left"
        return f"<GenerationResult: {state} after {self.rounds} round(s)>"

    def _repr_markdown_(self) -> str:
        # The reply of a language model is text to read. Shown as Markdown it could hold
        # HTML that a notebook runs, so the problems and the document go into code blocks.
        from .viz.diagram import fenced

        head = f"**{repr(self)[1:-1]}**\n\n"
        issues = "".join(f"- {p}\n" for p in self.problems)
        problems = fenced(issues, "text") + "\n\n" if issues else ""
        return head + problems + fenced(self.text, "markdown")


def generate(
    description: str,
    *,
    lang: str | None = None,
    model: str = DEFAULT_MODEL,
    client=None,
    max_rounds: int = 3,
    examples: int | list[str] = 2,
    effort: str = "high",
    max_tokens: int = 16000,
    fallbacks="default",
    units: bool = True,
) -> GenerationResult:
    """Ask Claude for a model of ``description``; validate it and ask for fixes.

    The loop stops when :func:`validate` finds no problems or after
    ``max_rounds`` replies. The result holds the parsed :class:`Model` (or
    None), the document text and any problems left.
    """
    from .core.model import Model

    client = _client(client)
    example_ids = examples if isinstance(examples, list) else retrieve(description, int(examples))
    system = system_prompt(lang, example_ids)
    messages: list = [{"role": "user", "content": description}]
    text, problems = "", ["no reply"]
    rounds = 0
    while rounds < max_rounds:
        rounds += 1
        response = _create(
            client,
            model=model,
            system=system,
            messages=messages,
            max_tokens=max_tokens,
            effort=effort,
            fallbacks=fallbacks,
        )
        messages.append({"role": "assistant", "content": response.content})
        text = extract(_text(response))
        problems = validate(text, units=units)
        if not problems:
            break
        feedback = "\n".join(f"- {p}" for p in problems)
        messages.append(
            {
                "role": "user",
                "content": "Checking the model found these problems:\n"
                f"{feedback}\n\nReply with the corrected complete document.",
            }
        )
    parsed = None
    try:
        parsed = Model.from_text(text)
        _ = parsed.compiled
    except Exception:
        parsed = None
    return GenerationResult(parsed, text, problems, rounds, messages)


_DECISION_SCHEMA = {
    "type": "json_schema",
    "schema": {
        "type": "object",
        "properties": {
            "decision": {"type": "number"},
            "reasoning": {"type": "string"},
        },
        "required": ["decision", "reasoning"],
        "additionalProperties": False,
    },
}


class LLMAgent:
    """An LLM decision-maker for :class:`~moniac.experiment.game.DecisionGame`.

        agent = mn.llm.LLMAgent("You manage a retailer. Each week choose how many "
                                "cases to order. Keep inventory near 12 cases.",
                                decision="orders")
        game.play(agent)
        agent.log   # decisions with the model's stated reasons

    Each round is one API request with the instructions, the current
    observation and the last ``memory`` rounds.
    """

    def __init__(
        self,
        instructions: str,
        decision: str = "decision",
        *,
        model: str = DEFAULT_MODEL,
        client=None,
        memory: int = 8,
        effort: str = "medium",
        max_tokens: int = 4000,
        fallbacks="default",
        bounds: tuple[float, float] | None = (0.0, math.inf),
    ):
        self.instructions = instructions
        self.decision = decision
        self.model = model
        self.client = _client(client)
        self.memory = memory
        self.effort = effort
        self.max_tokens = max_tokens
        self.fallbacks = fallbacks
        self.bounds = bounds
        self.history: list[dict] = []

    def _prompt(self, observation: dict, time: float) -> str:
        recent = self.history[-self.memory :] if self.memory else []
        lines = [
            f"Time: {time:g}",
            "Current observation: " + json.dumps(observation, ensure_ascii=False),
        ]
        if recent:
            lines.append("Recent rounds (oldest first):")
            for h in recent:
                lines.append(
                    json.dumps(
                        {"time": h["time"], **h["observation"], self.decision: h["decision"]},
                        ensure_ascii=False,
                    )
                )
        lines.append(f"Choose the value of '{self.decision}' for the next period.")
        return "\n".join(lines)

    def __call__(self, observation: dict, time: float) -> float:
        response = _create(
            self.client,
            model=self.model,
            system=self.instructions,
            messages=[{"role": "user", "content": self._prompt(observation, time)}],
            max_tokens=self.max_tokens,
            effort=self.effort,
            fallbacks=self.fallbacks,
            output_format=_DECISION_SCHEMA,
        )
        try:
            answer = json.loads(_text(response))
            value = float(answer["decision"])
            if not math.isfinite(value):
                raise ValueError("not a finite number")
        except (ValueError, KeyError, TypeError, OverflowError, RecursionError) as exc:
            raise LLMError(
                f"could not read a decision from the reply: {_text(response)[:200]!r}"
            ) from exc
        if self.bounds is not None:
            value = min(max(value, self.bounds[0]), self.bounds[1])
        self.history.append(
            {
                "time": time,
                "observation": dict(observation),
                "decision": value,
                "reasoning": answer.get("reasoning", ""),
            }
        )
        return value

    @property
    def log(self):
        import pandas as pd

        rows = [
            {
                "time": h["time"],
                **h["observation"],
                self.decision: h["decision"],
                "reasoning": h["reasoning"],
            }
            for h in self.history
        ]
        return pd.DataFrame(rows)
