# T32 · LLM features and an evaluation suite

Track G, after phase 2 · depends on: T25 · blocks: T33 · size: M

## Goal

Extend the Claude integration from drafting models to reading them: causal loop diagrams
from text, explanations grounded in loop dominance, and a way to measure the quality of
generated models before changing prompts or models.

## What exists

`src/moniac/llm.py`: `generate` (retrieves the two most similar library models by TF-IDF,
sends them with the language reference, then parses, runs and unit-checks the reply and
asks for repairs, up to `max_rounds=3`), `LLMAgent` for decision games (structured output
with a JSON schema). Defaults: model `claude-opus-5-5`, effort `high` for generation and
`medium` for the agent, server-side fallback `fallbacks="default"` (turn off with
`fallbacks=None` on platforms without it). Offline tests use a fake client
(`tests/test_cld_viz_io.py`).

## Scope

1. `llm.cld_from_text(text)`: a ```cld block with variables, links, polarities and delays
   extracted from prose; validated by `mn.cld` and returned with the quotes that support
   each link. Background: Hosseinichimeh et al. (2024), *System Dynamics Review* 40(3),
   e1782, doi:10.1002/sdr.1782; Liu and Keith (2025), arXiv:2503.21798.
2. `llm.explain(model, run=None)`: a description of the behaviour that cites the
   dominant loops from `m.loop_dominance()` (T25) by name and time window.
3. `moniac.llm.evals`: cases of (description, reference library model, scenario);
   structural metrics (overlap of stocks, flows and loops after name matching) and
   behavioural metrics (normalised error of key variables under the scenario); a report
   in JSON and Markdown; a command `python -m moniac.llm.evals --model claude-opus-5-5`.
   Background: Schoenberg et al. (2025), arXiv:2503.15580, compared 11 LLMs on SD model
   building; Akhavan and Jalali (2024), *System Dynamics Review* 40(3), e1773,
   doi:10.1002/sdr.1773.
4. Docs in both languages; authentication line `ant auth login   # or set ANTHROPIC_API_KEY`.

## Rules

- Automated tests never call the API: fake clients only. A live evaluation runs only when
  the user passes an explicit flag, and prints the number of requests first.
- Keep the defaults above unless the maintainer decides otherwise.

## Acceptance criteria

- Offline tests cover parsing, validation and repair paths of every new function.
- The evaluation report on a fake client is deterministic and documented.
