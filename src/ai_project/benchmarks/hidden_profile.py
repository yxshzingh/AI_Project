"""
Hidden-profile decisions: tasks a team can only solve by sharing what each member knows.

The hidden profile is a standard design from the psychology of group decisions (Stasser and
Titus, 1985): the information that identifies the best option is split between members, so
everyone's private view points to a wrong one. It is used here because agents that hold the same
information simply agree, and then there is nothing for the protocol or the counterfactual layer
to resolve.

Every task has four options and a public rule: pick the option with the highest benefit rating
that no team member's facts rule out.

    finance      knows the four benefit ratings and nothing else
    compliance   knows one fact that rules out the option rated 1st or 2nd
    engineering  knows one fact that rules out the other of those two

The answer is therefore always the option rated 3rd. No role can work it out alone, and every
task has exactly one right answer. The tasks are generated, so they test information sharing,
not domain knowledge.
"""

import random

from ai_project.benchmarks.base import Evidence, Score, Task
from ai_project.benchmarks.synthetic import feasible_options

ROLES = ("finance", "compliance", "engineering")
DOMAIN = "hidden-profile"

RULE = ("The right choice is the option with the highest benefit rating that is not ruled out by "
        "any team member's facts. Each member holds different facts, and no one sees the others' "
        "unless they are posted on the board.")

# (what is being chosen, option names, compliance facts, engineering facts)
_SCENARIOS: tuple[tuple[str, tuple[str, ...], tuple[str, ...], tuple[str, ...]], ...] = (
    ("a payment provider for an online shop",
     ("Finch Pay", "Harbor", "Lumen", "Quill"),
     ("it stores card data in a country our licence does not cover",
      "it cannot give auditors the transaction history the regulator asks for"),
     ("its API rejects more than 50 requests a second and we peak at 400",
      "it has no way to refund part of an order")),
    ("a hospital's appointment system",
     ("CareLine", "Medora", "Slate", "Tandem"),
     ("it shares patient names with an advertising partner",
      "it keeps no record of who opened a patient file"),
     ("it cannot import our existing patient records",
      "it stops working when the internet connection drops")),
    ("a warehouse for a grocery company",
     ("Dockside", "Elm Park", "Millbrook", "Northgate"),
     ("its permit does not allow food storage",
      "lorries are banned on its only access road at night, when we deliver"),
     ("its power supply cannot run the cold rooms",
      "its loading bays are too low for our lorries")),
    ("a database for a ride-booking app",
     ("Basalt", "Cobalt", "Onyx", "Topaz"),
     ("its licence forbids use in a paid service",
      "it cannot delete a customer's data on request, which the law requires"),
     ("it loses recent writes when a server restarts",
      "its map queries take 9 seconds and our limit is 1 second")),
    ("a venue for a 600-person conference",
     ("Arcadia Hall", "Beacon Centre", "Foundry", "Riverside"),
     ("its fire certificate allows only 400 people",
      "its insurance excludes events with outside catering, which we have booked"),
     ("its stage cannot carry the lighting rig",
      "its network supports only 150 devices at once")),
    ("a supplier of delivery drones",
     ("Aerolite", "Kestrel", "Skylark", "Windrow"),
     ("its drones are not certified to fly over houses",
      "it is on the customs watch list, so imports are blocked"),
     ("its drones carry 1 kg and our parcels weigh up to 3 kg",
      "its batteries fail below 5 degrees and we fly all winter")),
)


class HiddenProfileBenchmark:
    name = "hidden-profile"

    def load(self, n: int | None = None, seed: int = 0) -> list[Task]:
        n = 60 if n is None else n
        rng = random.Random(f"hidden-profile-{seed}")
        return [self._make(rng, seed, i) for i in range(n)]

    def _make(self, rng: random.Random, seed: int, index: int) -> Task:
        subject, names, compliance, engineering = _SCENARIOS[index % len(_SCENARIOS)]
        options = list(names)
        rng.shuffle(options)
        ranked = rng.sample(options, len(options))
        # ratings are well separated, so the order never hinges on a close call
        ratings = dict(zip(ranked, (rng.randint(88, 95), rng.randint(76, 83),
                                    rng.randint(62, 70), rng.randint(40, 52)), strict=True))
        first, second = rng.sample(ranked[:2], 2)
        task = Task(
            task_id=f"hp-s{seed}-{index:03d}",
            benchmark=self.name,
            question=f"Choose {subject}: {', '.join(options)}. {RULE}",
            options=tuple(options),
            domain=DOMAIN,
            evidence={
                "finance": Evidence(scores={o: ratings[o] / 100 for o in options}),
                "compliance": Evidence(objections={first: rng.choice(compliance)}),
                "engineering": Evidence(objections={second: rng.choice(engineering)}),
            },
            metadata={"scenario": subject},
        )
        reference = max(feasible_options(task), key=ratings.__getitem__)
        return Task(**{**task.__dict__, "reference": reference})

    def get(self, task_id: str) -> Task:
        """A task by id: ``hp-s<seed>-<index>``."""
        try:
            seed_part, index_part = task_id.removeprefix("hp-s").rsplit("-", 1)
            seed, index = int(seed_part), int(index_part)
            if index < 0 or index > 9999:
                raise ValueError
        except ValueError:
            raise KeyError(f"Unknown hidden-profile task '{task_id}'") from None
        return self.load(index + 1, seed=seed)[index]

    def score(self, task: Task, prediction: str | None) -> Score:
        correct = prediction is not None and prediction == task.reference
        return Score(correct=correct, value=1.0 if correct else 0.0,
                     detail={"reference": task.reference,
                             "feasible": list(feasible_options(task))})


__all__ = ["DOMAIN", "ROLES", "HiddenProfileBenchmark"]
