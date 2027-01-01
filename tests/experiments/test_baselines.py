import json

import pytest

from ai_project.benchmarks.hidden_profile import HiddenProfileBenchmark
from ai_project.experiments import ExperimentConfig, ExperimentRunner, load_trials, write_report
from ai_project.experiments.analysis import health
from ai_project.experiments.baselines import majority, pooled_evidence, run_baseline
from ai_project.experiments.runner import BenchmarkSpec
from ai_project.llm.base import LLMProvider, LLMProviderError, LLMResponse
from ai_project.llm.providers.mock import MockLLMProvider

BENCH = HiddenProfileBenchmark()


def test_majority_and_its_tie_breaks():
    assert majority([("A", 0.9), ("B", 0.1), ("B", 0.1)]) == "B"
    assert majority([("A", 0.2), ("B", 0.9), ("C", 0.5)]) == "B"
    assert majority([("A", 0.5), ("B", 0.5)]) == "A"
    assert majority([]) is None


def test_pooled_evidence_keeps_every_fact():
    task = BENCH.load(1)[0]
    pooled = pooled_evidence(task)
    assert len(pooled.scores) == 4 and len(pooled.objections) == 2


def test_single_sees_everything_and_voters_only_their_own_facts():
    seen = []

    class Spy(MockLLMProvider):
        def generate(self, request):
            seen.append((request.context.agent_id, request.context.evidence,
                         request.context.messages))
            return super().generate(request)

    task = BENCH.load(1)[0]
    single = run_baseline("single", task, Spy(), BENCH)
    assert single["convergence_success"] and single["usage"]["total"]["calls"] == 1
    assert len(seen) == 1 and len(seen[0][1].objections) == 2
    seen.clear()
    vote = run_baseline("vote", task, Spy(), BENCH)
    assert vote["messages"] == 3
    assert all(evidence == task.evidence[agent] and not messages
               for agent, evidence, messages in seen)


def test_a_dead_provider_is_a_failure_not_an_answer():
    class Dead(LLMProvider):
        def generate(self, request):
            raise LLMProviderError("down")

    row = run_baseline("vote", BENCH.load(1)[0], Dead(), BENCH)
    assert row["status"] == "FAILED" and row["final_prediction"] is None
    assert not row["convergence_success"] and "down" in row["error"]


def test_an_unparseable_answer_is_retried_then_reported():
    class Junk(LLMProvider):
        def generate(self, request):
            return LLMResponse("no json here")

    row = run_baseline("single", BENCH.load(1)[0], Junk(), BENCH)
    assert row["status"] == "FAILED" and row["format_errors"] == 2


def test_experiment_with_baselines(tmp_path):
    config = ExperimentConfig(name="hp", provider="mock", workers=2, cache=False,
                              keep_sessions=False, fractions=(0.0, 1.0),
                              baselines=("single", "vote", "talk"),
                              benchmarks=(BenchmarkSpec("hidden-profile", 12),))
    runner = ExperimentRunner(config, tmp_path)
    runner.run()
    rows = load_trials(runner.trials_path)
    assert len(rows) == 60
    summary = write_report(runner.out)
    assert [g["group"] for g in summary["groups"]] == ["cf0", "cf100", "single", "talk", "vote"]
    by = {g["group"]: g for g in summary["groups"]}
    assert by["single"]["accuracy"] == 1.0 and by["single"]["cf_fraction"] is None
    assert by["cf0"]["deadlock"] == 1.0 and by["cf100"]["recovered"] > 0
    assert {t["comparison"] for t in summary["tests"]} == {"cf100 vs cf0", "single vs cf0",
                                                          "vote vs cf0", "talk vs cf0",
                                                          "cf100 vs talk"}
    talk = [r for r in rows if r["group"] == "talk"]
    assert all(r["status"] != "DEADLOCK" and not r["deadlocked"] for r in talk)
    assert by["talk"]["messages_mean"] > by["cf0"]["messages_mean"]
    assert health(runner.out)["problems"] == []
    runner.run()  # resumable: nothing is run twice
    assert len(load_trials(runner.trials_path)) == 60
    assert json.loads((runner.out / "meta.json").read_text())["config"]["baselines"]


def test_unknown_baseline_is_rejected():
    with pytest.raises(ValueError, match="Unknown baselines"):
        ExperimentConfig(name="x", provider="mock", benchmarks=(), baselines=("oracle",))


def test_comparison_figure_shows_every_approach(tmp_path):
    pytest.importorskip("matplotlib")
    from ai_project.experiments.plots import make_figures

    runner = ExperimentRunner(
        ExperimentConfig(name="plot", provider="mock", fractions=(0.0, 1.0),
                         baselines=("single", "vote", "talk"),
                         benchmarks=(BenchmarkSpec("hidden-profile", 4),)), tmp_path)
    runner.run()
    made = make_figures(write_report(runner.out), runner.out)
    svg = next(p for p in made if p.name == "comparison.svg").read_text(encoding="utf-8")
    for label in ("One agent told everything", "Three agents, majority vote",
                  "Team, just keeps talking", "Team, can replay after a deadlock"):
        assert label in svg
