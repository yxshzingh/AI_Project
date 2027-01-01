import json
from pathlib import Path

import pytest

from ai_project.agents import build_team
from ai_project.benchmarks.custom import CustomDecision, best_options, custom_task
from ai_project.cli import main
from ai_project.llm.providers.mock import MockLLMProvider
from ai_project.session import run_session

EXAMPLE = Path(__file__).resolve().parents[2] / "examples" / "decision.json"


def test_the_example_is_solved_by_a_replay():
    data = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    task = custom_task(**data)
    assert task.reference == "Forge 16"
    result = run_session(task, build_team(task, MockLLMProvider()), ["analyst"],
                         benchmark=CustomDecision(task))
    assert result.recovered and result.final_prediction == "Forge 16" and result.score.correct


def test_ties_and_impossible_decisions():
    tied = custom_task("Q?", ["A", "B"], {})
    assert best_options(tied) == ("A", "B") and tied.reference is None
    stuck = custom_task("Q?", ["A", "B"], {"critic": {"objections": {"A": "no"}},
                                           "analyst": {"objections": {"B": "no"}}})
    assert best_options(stuck) == ()
    assert not CustomDecision(stuck).score(stuck, "A").correct


def test_ratings_are_averaged_over_the_agents_that_gave_one():
    task = custom_task("Q?", ["A", "B"], {"analyst": {"scores": {"A": 0.9, "B": 0.6}},
                                          "critic": {"scores": {"A": 0.1}}})
    assert best_options(task) == ("B",)


@pytest.mark.parametrize(("question", "options", "evidence", "message"), [
    (" ", ["A", "B"], {}, "question is empty"),
    ("Q?", ["A"], {}, "between 2 and 6"),
    ("Q?", ["A", "a "], {}, "same name"),
    ("Q?", ["A", "x" * 61], {}, "longer than 60"),
    ("Q?", ["A", "B"], {"boss": {}}, "Unknown agents"),
    ("Q?", ["A", "B"], {"critic": {"objections": {"C": "no"}}}, "not an option"),
    ("Q?", ["A", "B"], {"critic": {"objections": {"A": ""}}}, "reason against 'A' is empty"),
    ("Q?", ["A", "B"], {"analyst": {"scores": {"A": 2}}}, "from 0 to 1"),
])
def test_bad_input_is_explained(question, options, evidence, message):
    with pytest.raises(ValueError, match=message):
        custom_task(question, options, evidence)


def test_cli_runs_a_decision_file(capsys, tmp_path):
    assert main(["run", "--decision", str(EXAMPLE), "--cf", "analyst"]) == 0
    assert "status CONSENSUS   answer Forge 16" in capsys.readouterr().out
    bad = tmp_path / "bad.json"
    bad.write_text('{"question": "Q?"}', encoding="utf-8")
    with pytest.raises(SystemExit, match="options"):
        main(["run", "--decision", str(bad)])
