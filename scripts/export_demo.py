"""
Write the recordings the static demo plays (web/demo/).

    python scripts/export_demo.py                      the scripted sessions and result files
    python scripts/export_demo.py --run RUN_DIR ...    also sessions from a language-model run

For a run directory (it needs its ``sessions/``) up to ``--per-run`` sessions are taken: one where
a replay led to the right answer, one where it did not, and one that never deadlocked.
"""

import argparse
import json
import shutil
from pathlib import Path
from typing import Any

from ai_project.agents import build_team
from ai_project.benchmarks import SyntheticBenchmark, architecture_task
from ai_project.benchmarks.custom import CustomDecision, custom_task
from ai_project.blackboard import JsonStore
from ai_project.experiments import load_trials
from ai_project.llm.providers.mock import MockLLMProvider
from ai_project.session import Session

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "web" / "demo"


def _write(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n",
                    encoding="utf-8")


def scripted(session_id: str, task, benchmark, cf: list[str]) -> tuple[list[dict], dict]:
    """Run a session with the scripted agents and keep everything a browser would have received."""
    stream: list[dict[str, Any]] = []
    session = Session(task, build_team(task, MockLLMProvider()), cf, session_id=session_id,
                      benchmark=benchmark,
                      listener=lambda kind, data: stream.append(
                          {"type": "cf", "kind": kind, "data": data}))
    stream += [{"type": "board", "event": e.to_dict()} for e in session.board.get_events()]
    session.board.subscribe(lambda e: stream.append({"type": "board", "event": e.to_dict()}))
    result = session.run().to_dict()
    stream.append({"type": "end", "result": result})
    return stream, result


def recorded(run: Path, limit: int) -> list[tuple[dict, list[dict]]]:
    """Language-model sessions from an experiment run, as (trial, stream)."""
    trials = [t for t in load_trials(run / "trials.jsonl")
              if t.get("session_id") and not t.get("failed")]
    picks = [
        [t for t in trials if t["recovered"] and t["convergence_success"]],
        [t for t in trials if t["interventions_applied"] and not t["convergence_success"]],
        [t for t in trials if not t["deadlocked"]],
    ]
    store = JsonStore(run / "sessions", fsync=False)
    out = []
    for group in picks:
        if group and len(out) < limit:
            trial = min(group, key=lambda t: (t["messages"], t["trial_id"]))
            stream: list[dict[str, Any]] = [{"type": "board", "event": e.to_dict()}
                                            for e in store.load(trial["session_id"])]
            stream.append({"type": "end", "result": {
                k: trial.get(k) for k in (
                    "session_id", "status", "final_prediction", "score", "consensus", "recovered",
                    "convergence_success", "messages", "rounds", "collisions", "format_errors",
                    "intelligibility", "intelligibility_after_intervention", "usage",
                    "runtime_ms")}})
            out.append((trial, stream))
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--run", action="append", default=[], type=Path)
    parser.add_argument("--per-run", type=int, default=3)
    args = parser.parse_args()
    if OUT.exists():
        shutil.rmtree(OUT)
    index = []

    def add(session_id: str, stream: list[dict], title: str, about: str) -> None:
        task = stream[0]["event"]["data"]
        _write(OUT / "sessions" / f"{session_id}.json", stream)
        index.append({"id": session_id, "state": "stored", "title": title, "about": about,
                      "question": task["task"], "status": stream[-1]["result"]["status"]})

    for run in args.run:
        for trial, stream in recorded(run, args.per_run):
            model = json.loads((run / "meta.json").read_text(encoding="utf-8"))["provider"]["model"]
            if not trial["deadlocked"]:
                title = "A real model agrees without a fight"
            elif trial["convergence_success"]:
                title = "A real model gets stuck, then finds the answer"
            else:
                title = "A real model gets stuck, and the replay isn't enough"
            add(trial["session_id"], stream, title, f"Recorded with {model}.")

    decision = json.loads((ROOT / "examples" / "decision.json").read_text(encoding="utf-8"))
    laptop = custom_task(**decision)
    note = "Scripted agents, so every step is easy to follow."
    for session_id, task, bench, cf, title in (
        ("laptop", laptop, CustomDecision(laptop), ["analyst"],
         "Someone's own decision, solved by a replay"),
        ("architecture-replay", architecture_task(), SyntheticBenchmark(), ["analyst"],
         "The agent that caused the deadlock fixes it"),
        ("architecture-stuck", architecture_task(), SyntheticBenchmark(), ["critic"],
         "Only the wrong agent can replay, so they stay stuck"),
    ):
        stream, _ = scripted(session_id, task, bench, cf)
        add(session_id, stream, title, note)
    _write(OUT / "sessions.json", index)

    experiments = []
    for path in sorted((ROOT / "results").glob("*/summary.json")):
        summary = json.loads(path.read_text(encoding="utf-8"))
        config = summary["meta"]["config"]
        name = path.parent.name
        _write(OUT / "experiments" / f"{name}.json", summary)
        experiments.append({"name": name, "provider": config["provider"],
                            "benchmarks": [b["name"] for b in config["benchmarks"]],
                            "trials": summary["meta"]["trials"],
                            "created": summary["meta"]["started"]})
    experiments.sort(key=lambda e: e["created"], reverse=True)
    _write(OUT / "experiments.json", experiments)
    print(f"wrote {len(index)} sessions and {len(experiments)} results to {OUT}")  # noqa: T201


if __name__ == "__main__":
    main()
