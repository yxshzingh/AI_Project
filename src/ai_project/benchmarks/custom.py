"""
A decision someone typed in, as a ``Task``.

The person gives a question, a few options and what each of the three agents privately knows:
ratings from 0 to 1, and options it rules out with a reason. ``CustomDecision`` stands in for a
benchmark: the "right" answer is whatever the notes imply once they are all put together (an
option nobody rules out, with the highest average rating).
"""

from collections.abc import Mapping, Sequence
from typing import Any

from ai_project.benchmarks.base import Evidence, Score, Task
from ai_project.benchmarks.synthetic import ROLES, feasible_options

MIN_OPTIONS, MAX_OPTIONS = 2, 6
MAX_QUESTION, MAX_OPTION, MAX_REASON = 600, 60, 300
DOMAIN = "synthetic"  # the general analyst / critic / specialist team


def best_options(task: Task) -> tuple[str, ...]:
    """The options the pooled notes put first (several if they cannot separate them)."""
    feasible = feasible_options(task)

    def average(option: str) -> float:
        given = [e.scores[option] for e in task.evidence.values() if option in e.scores]
        return sum(given) / len(given) if given else 0.0

    top = max((average(o) for o in feasible), default=0.0)
    return tuple(o for o in feasible if average(o) >= top - 1e-9)


def custom_task(question: str, options: Sequence[str],
                evidence: Mapping[str, Mapping[str, Any]]) -> Task:
    """Validate the input and build the task. Raises ValueError with a message for the person."""
    question = _text(question, "The question", MAX_QUESTION)
    options = [_text(o, "An option", MAX_OPTION) for o in options]
    if not MIN_OPTIONS <= len(options) <= MAX_OPTIONS:
        raise ValueError(f"Give between {MIN_OPTIONS} and {MAX_OPTIONS} options")
    if len({o.casefold() for o in options}) != len(options):
        raise ValueError("Two options have the same name")
    unknown = set(evidence) - set(ROLES)
    if unknown:
        raise ValueError(f"Unknown agents {sorted(unknown)}. Use {', '.join(ROLES)}")
    notes = {}
    for role in ROLES:
        given = evidence.get(role) or {}
        scores, objections = given.get("scores") or {}, given.get("objections") or {}
        for option in [*scores, *objections]:
            if option not in options:
                raise ValueError(f"The {role}'s notes mention '{option}', which is not an option")
        for option, score in scores.items():
            if isinstance(score, bool) or not isinstance(score, int | float) \
                    or not 0 <= score <= 1:
                raise ValueError(f"The {role}'s rating of '{option}' must be from 0 to 1")
        notes[role] = Evidence(
            scores={o: float(s) for o, s in scores.items()},
            objections={o: _text(r, f"The {role}'s reason against '{o}'", MAX_REASON)
                        for o, r in objections.items()})
    task = Task(task_id="custom", benchmark="custom", question=question, options=tuple(options),
                domain=DOMAIN, evidence=notes)
    best = best_options(task)
    return Task(**{**task.__dict__, "reference": best[0] if len(best) == 1 else None})


def _text(value: Any, what: str, limit: int) -> str:
    text = " ".join(str(value).split()) if isinstance(value, str) else ""
    if not text:
        raise ValueError(f"{what} is empty")
    if len(text) > limit:
        raise ValueError(f"{what} is longer than {limit} characters")
    return text


class CustomDecision:
    name = "custom"

    def __init__(self, task: Task) -> None:
        self.task = task

    def load(self, n: int | None = None, seed: int = 0) -> list[Task]:
        return [self.task]

    def get(self, task_id: str) -> Task:
        return self.task

    def score(self, task: Task, prediction: str | None) -> Score:
        best = best_options(task)
        correct = prediction in best
        return Score(correct=correct, value=1.0 if correct else 0.0,
                     detail={"best": list(best), "feasible": list(feasible_options(task))})
