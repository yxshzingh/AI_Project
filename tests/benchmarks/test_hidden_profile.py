from ai_project.benchmarks.hidden_profile import ROLES, HiddenProfileBenchmark
from ai_project.benchmarks.synthetic import best_feasible
from ai_project.llm import prompts

BENCH = HiddenProfileBenchmark()


def test_every_task_needs_all_three_roles():
    for task in BENCH.load(200, seed=3):
        ratings = task.evidence["finance"].scores
        ranked = sorted(task.options, key=lambda o: -ratings[o])
        # two vetoes, held by different roles, against the two best-rated options
        vetoed = [*task.evidence["compliance"].objections, *task.evidence["engineering"].objections]
        assert len(vetoed) == 2 and set(vetoed) == set(ranked[:2])
        assert not task.evidence["finance"].objections
        assert task.reference == ranked[2]
        assert task.evidence and len(set(ratings.values())) == 4


def test_reference_matches_the_shared_definition():
    for task in BENCH.load(30):
        pooled = dict(task.evidence, analyst=task.evidence["finance"])
        same = type(task)(**{**task.__dict__, "evidence": pooled})
        assert best_feasible(same) == task.reference


def test_sampling_is_deterministic_and_seeded():
    assert [t.to_dict() for t in BENCH.load(5)] == [t.to_dict() for t in BENCH.load(8)[:5]]
    assert BENCH.load(5, seed=1) != BENCH.load(5, seed=2)
    assert BENCH.get("hp-s1-003") == BENCH.load(4, seed=1)[3]


def test_right_answers_are_spread_over_positions():
    positions = [t.options.index(t.reference) for t in BENCH.load(200)]
    assert min(positions.count(i) for i in range(4)) > 25


def test_roles_have_personas_and_scoring_is_exact():
    assert tuple(r.role for r in prompts.roles("hidden-profile")) == ROLES
    task = BENCH.load(1)[0]
    assert BENCH.score(task, task.reference).correct
    wrong = next(o for o in task.options if o != task.reference)
    assert not BENCH.score(task, wrong).correct and not BENCH.score(task, None).correct
