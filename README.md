# Blackboard: AI agents that get stuck, rewind, and try again

Three AI agents have to agree on a decision, and **each one knows something the others don't**. They
argue on a shared board where every message must say whether it agrees, objects or changed its mind.
When they reach a deadlock, an agent can go back to one of its own earlier messages, replay the
conversation with a different one in a sandbox, and bring the best outcome back to the real board.

![A session: the agents deadlock over a laptop, one of them replays its own message, and they agree](docs/images/demo.gif)

- **A protocol that code enforces.** The model says whether it agrees; code works out the message
  type and rejects any message that breaks the rules.
- **Every session can be replayed.** The board is an event log, which is what makes the "what if I
  had said something else" sandbox possible.
- **Measured, including where it fails.** The same decisions are also given to one agent, to a
  majority vote, and to a team that simply keeps talking.
- **Runs on a laptop.** Python and React, local models through Ollama or vLLM, or scripted agents
  that need no model at all.

## Does it work?

The facts behind each of 24 decisions were split between three agents, so that none could find the
right answer alone. A small local model (Gemma 4 E2B, run on a CPU) played every agent.

![Decisions answered correctly by each approach](docs/images/results.svg)

- **Replaying helped the team, but not provably.** It went from 4 right answers to 8. With 24
  decisions that could still be luck (p = 0.13).
- **Simply carrying on did at least as well, for less.** A team that is not stopped by an objection
  got 12 right with 11 model calls per decision. The replaying team used 19.
- **Talking can make up for split information.** That same team did about as well as one agent that
  was told everything (12 against 13).
- **Why replay falls short.** It rewards agreement, not being right: of the 7 deadlocks it broke, 3
  ended in agreement on a wrong answer.

The [experiments page](docs/experiments.md) has the full numbers, the scripted runs, and the course
project's original study, in which the agents never disagreed.

## Try it

No model, GPU or key needed: the default agents are scripted.

```bash
git clone https://github.com/yxshzingh/AI_Project.git && cd AI_Project
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -e ".[dev,bench,plots]"                    # Python 3.11 or later

bb run --cf analyst                                    # one session in the terminal
cd web && npm ci && npm run build && cd ..             # Node 20 or later
bb serve                                               # then open http://127.0.0.1:8765
```

**Your own decision.** Choose the *Your own decision* tab, type a question and two to six options,
and give each agent something only it knows. In the terminal, edit a copy of
[`examples/decision.json`](examples/decision.json) and run `bb run --decision my.json --cf analyst`.

**With a real model.** Start [Ollama](https://ollama.com), run `ollama pull gemma4:e2b`, and add
`--provider ollama:gemma4:e2b`. In the web page, pick the model in the list.

**As a static page.** `cd web && npm run build:demo` builds recorded sessions into `web/dist-demo`,
with no server and no model. The *Demo* workflow publishes the same page to GitHub Pages.

## How it works

```
 Web page     React + D3: live graph of the argument, replay panel, step-through, results
     ⇅        FastAPI, one WebSocket per session
 Scheduler    decides who speaks next; detects agreement and deadlock
 Blackboard   append-only event log; checks every message against the protocol
 Agents       persona + private facts → model → prediction, explanation, judgments
 Replay       on a deadlock: reflect → replay alternatives in a sandbox → score → apply the best
```

The protocol is the Two-Way Intelligibility Protocol (PXP) of Baskar et al. A message that agrees
with both the answer and the reasons is a `RATIFY`; changing your mind is a `REVISE`; objecting is a
`REFUTE`, and later a `REJECT`, which ends the conversation in a deadlock. An alternative earns
credit for how much closer its replay brings the team to agreement. The best one leaves a lesson in
that agent's prompt, moves its position, and lowers its vote.

| | |
|---|---|
| [Architecture](docs/architecture.md) | the layers, and how a session runs |
| [Protocol](docs/pxp.md) | tags, grammar, and the changes needed for three agents |
| [Counterfactual replay](docs/counterfactual.md) | the sandbox and credit, with a worked example |
| [Experiments](docs/experiments.md) | designs, full results, limitations |
| [Reproducing](docs/reproduce.md) | every command, config and result file, and troubleshooting |
| [API](docs/api.md) | REST, WebSocket, and the limits that protect a shared server |
| [Improvement log](docs/IMPROVEMENT_LOG.md) | every change after the course project, and how it was tested |

## Limitations

- The experiment is small: one small model and 24 generated decisions of one kind. The intervals in
  the chart are wide.
- The course project's three public benchmarks have not been run again since the protocol was fixed.
  The full 2,000-session design needs a GPU and has never been run.
- The security limits suit a small shared server. There are no user accounts.

## Credits

This began as a course project by team 404byArcticDonkeys (Naitik Gupta, Malay Neema, Mayank Sharma
and Yash Singh) for CS F407 Artificial Intelligence at BITS Pilani, K.K. Birla Goa Campus, 2026–27.
The team built the blackboard, the protocol engine, the replay sandbox, the benchmark loaders and
the web page; the [report](paper/project_report.pdf) says who did what.

Added afterwards in this fork: split-information decisions and the comparison approaches, the new
experiment, your own decisions, the server's security limits, the phone layout and the recorded
demo. They are in the [improvement log](docs/IMPROVEMENT_LOG.md).
