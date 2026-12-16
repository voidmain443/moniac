# T53 · Open course with self-checking exercises

Phase 3 · depends on: T17, T50, T52 · size: L

## Goal

Turn the practice material into a course that a teacher can adopt as it is: units with
learning objectives, notebooks that run in the browser, exercises that check themselves,
and notes for teachers. The units follow the topics of the textbook in order, with all text
written independently.

## What exists

- Practice guides 1–3 in `examples/{en,ko}/`, about an hour each, with questions at the
  end; T33 adds guides 4–8 on a separate track.
- T50: notebooks run in JupyterLite and Colab. T17: the structure catalog. T52: the
  glossary.

## Scope

1. Unit notebooks in `examples/{en,ko}/course/`, written by `scripts/make_notebooks.py`
   under the rules of T33, and a page per unit in `docs/{en,ko}/course/`.
2. Four units: stocks, flows and feedback; structure and behaviour (growth, goal seeking
   and S-shaped growth from the catalog); delays and oscillation (stock management and the
   beer game built from four modules); data, calibration and validation (`m.validate()` if
   T19 is merged, otherwise the separate checks).
3. `moniac.course.check(answer, exercise_id)` compares a learner's answer with an expected
   property (a value within a tolerance, a behaviour mode, a loop polarity, units) and
   prints a hint in the learner's language. Expected answers live in a separate data file.
   At least five checked exercises per unit.
4. Teacher notes per unit (timing, common mistakes, discussion questions, extensions) and
   solution notebooks.
5. A course overview page with the unit-to-textbook-topic table and the glossary terms each
   unit introduces.

## Acceptance criteria

- Four units in both languages. For every exercise, a test shows that the reference
  solution passes and a wrong answer fails.
- Every unit notebook runs in CI and in the JupyterLite smoke test of T50.
