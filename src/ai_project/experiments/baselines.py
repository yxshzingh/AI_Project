"""
Comparisons for the counterfactual team. None of them replays anything.

    single   one agent is given every role's private evidence and answers once. This is what the
             same model does when nothing is hidden from it: the ceiling the team is aiming at,
             and the cheapest thing to do whenever the information can simply be pooled.
    vote     each role answers once from its own evidence, without seeing anyone else, and the
             most common answer wins. Ties go to the answer with the higher total confidence,
             then to the role listed first. This is what the team gets without talking.

    talk     the blackboard team, except that an objection never ends the session: the agents
             simply keep talking until they agree or the message budget runs out. The published
             protocol stops at the first REJECT, so this shows how much of what a replay gains
             could be had by just carrying on. (Run by the runner as an ordinary session.)

``single`` and ``vote`` use the same model, prompts, output schema and retry rule as the team's
opening message, so the difference between the arms is who knows what and whether they interact.
"""

import time
from collections import defaultdict
from collections.abc import Callable
from typing import Any

from ai_project.agents import Agent, build_team
from ai_project.benchmarks.base import Benchmark, Evidence, Task
from ai_project.blackboard import Blackboard, BlackboardStatus
from ai_project.deadlock import DeadlockConfig
from ai_project.llm.base import LLMProvider
from ai_project.llm.usage import UsageMeter
from ai_project.protocol.pxp import PXPMessage

SINGLE, VOTE, TALK = "single", "vote", "talk"
NEVER_DEADLOCK = DeadlockConfig(refute_streak=None, stagnation=None, reject=False)
SINGLE_PERSONA = (
    "Role: decision maker. You work alone and hold every fact the organisation has about this "
    "task. Use all of it.")


def pooled_evidence(task: Task) -> Evidence:
    """All roles' evidence in one. Two reasons against the same option are both kept."""
    scores: dict[str, float] = {}
    objections: dict[str, str] = {}
    for evidence in task.evidence.values():
        scores.update(evidence.scores)
        for option, reason in evidence.objections.items():
            objections[option] = f"{objections[option]}; {reason}" if option in objections \
                else reason
    return Evidence(scores=scores, objections=objections)


def _opening(agent: Agent, task: Task) -> tuple[PXPMessage | None, int, str | None]:
    """The agent's opening message on an empty board."""
    board = Blackboard()
    board.initialize_task(task.question, task.board_metadata(), agents=[agent.agent_id])
    draft = agent.act(board)
    return draft.message, len(draft.rejected), draft.error


def run_single(task: Task, provider: LLMProvider,
               usage: UsageMeter) -> tuple[str | None, int, int, str | None]:
    agent = Agent("decider", "decider", task, provider, persona=SINGLE_PERSONA,
                  evidence=pooled_evidence(task), usage=usage)
    message, rejected, error = _opening(agent, task)
    return (message.prediction if message else None), 1, rejected, error


def majority(votes: list[tuple[str, float]]) -> str | None:
    """Winner of (answer, confidence) votes given in role order."""
    if not votes:
        return None
    count: dict[str, int] = defaultdict(int)
    confidence: dict[str, float] = defaultdict(float)
    for answer, c in votes:
        count[answer] += 1
        confidence[answer] += c
    return max(count, key=lambda a: (count[a], confidence[a]))  # dicts keep role order on ties


def run_vote(task: Task, provider: LLMProvider,
             usage: UsageMeter) -> tuple[str | None, int, int, str | None]:
    votes, rejected, errors = [], 0, []
    for agent in build_team(task, provider, usage=usage):
        message, bad, error = _opening(agent, task)
        rejected += bad
        if message is None:
            errors.append(f"{agent.agent_id}: {error}")
        else:
            votes.append((message.prediction, message.confidence or 0.0))
    return majority(votes), len(votes), rejected, "; ".join(errors) or None


BASELINES: dict[str, Callable[..., tuple[str | None, int, int, str | None]]] = {
    SINGLE: run_single, VOTE: run_vote,
}


BASELINE_NAMES = (*BASELINES, TALK)


def run_baseline(name: str, task: Task, provider: LLMProvider,
                 benchmark: Benchmark) -> dict[str, Any]:
    """Run ``single`` or ``vote``; returns the run-dependent fields of a trials.jsonl line."""
    start = time.perf_counter()
    usage = UsageMeter()
    answer, messages, rejected, error = BASELINES[name](task, provider, usage)
    score = benchmark.score(task, answer)
    return {
        "cf_agents": [],
        "status": "ANSWERED" if answer is not None else BlackboardStatus.FAILED.value,
        # A baseline always commits to its answer, so "success" is simply a right answer.
        "consensus": answer is not None,
        "final_prediction": answer,
        "score": score.to_dict(),
        "convergence_success": answer is not None and score.correct,
        "deadlocked": False, "recovered": False, "interventions_applied": 0, "branches": 0,
        "messages": messages, "rounds": 1, "collisions": 0, "format_errors": rejected,
        "intelligibility": {"session": "None", "per_agent": {}},
        "intelligibility_after_intervention": None,
        "usage": usage.to_dict(),
        "runtime_ms": round((time.perf_counter() - start) * 1000, 1),
        "stop_reason": "failed" if answer is None else "answered",
        "error": error,
    }
