# Improvement log

Every change made after the course project (which ends at commit `4569327`), why it was made, and
how it was tested, including what failed the first time. The work was done on 1 January 2027 with
Claude Code.

## Before the changes

| Check | Result |
|---|---|
| Python tests | 355 passed |
| ruff | clean |
| Web tests and build | 7 passed, build OK |
| Known npm vulnerabilities | 0 |
| Page on a 390 px phone screen | overflows: 1,031 px wide |
| Real-model result | 100 sessions, no disagreement in any of them, so replay never ran |
| A server request naming another machine as the model | accepted; the server sent requests there |

The code was in good shape. The problem was the evidence: the project's main idea had never been
exercised by a real language model.

## Changes

### 1. Decisions that the agents cannot solve alone

In the original run all three agents got the same information, so they agreed in four messages every
time. The new `hidden-profile` benchmark splits the facts. One agent knows how good each option is,
and each of the other two knows a fact that rules out one of the two best-rated options. The right
answer is always the third-rated one, and nobody can find it alone.

**Tested:** 5 new tests: among others, every task has exactly one right answer, no role's own facts
reveal it, pooling the facts does, and the same seed gives the same tasks. All passed.

### 2. Something to compare with

"The team with replay beats the team without it" is a weak claim if a simpler approach does better.
Experiments can now also run, on the same decisions:

- `single`: one agent that is told every fact;
- `vote`: three agents answer separately and the majority wins;
- `talk`: the same team, but an objection never ends the conversation.

`bb report` adds them to the tables, tests `cf` groups against `talk` as well as against the team
without replay, and draws `comparison.svg`. The Analytics page shows the same chart.

**Tested:** tests for the vote's tie-breaks, for who sees which facts, for a model that is down or
answers nonsense, for resuming a run, and for the chart. The chart test failed at first because the
test itself called the runner wrongly; fixed. A scripted run of 300 decisions × 5 approaches
finished with no failed session.

### 3. Agreement was counted as a deadlock

Two agents that agreed on an answer, but had replied to different messages, were counted as two
separate camps. Consensus now groups supporters by the answer they support.

**Tested:** a new scheduler test, and the scripted 4 × 500 run from the course project, before and
after:

| Agents that can replay | 0% | 33% | 67% | 100% |
|---|---|---|---|---|
| Right answer agreed, before | 0.49 | 0.50 | 0.53 | 0.54 |
| Right answer agreed, after | 0.49 | 0.56 | 0.63 | 0.71 |

The course report in `paper/` keeps its original numbers, because they describe the code it was
written about.

### 4. An agent could be ignored

Two agents could argue to a deadlock before the third had said a word. An agent that has not been
heard now gains priority when there is something new to respond to.

**Tested:** a new arbiter test. The scripted numbers above did not change.

### 5. Models answered first and reasoned afterwards

The answer format asked for the prediction before the explanation, so the model had committed to an
answer before it thought. The order is now explanation, then prediction.

**Tested:** Qwen2.5-3B, told every fact, on 4 trial decisions: 0 right before, 3 right after. Later
trial runs of the same setting gave 2 of 4 and 2 of 3, so this is a clear direction on a small
sample, not a measured effect.

### 6. Being persuaded ended the conversation

An agent that gave up its own answer and took a colleague's could be tagged `REJECT`, if the two
disagreed about the reasons. That ended the session in a deadlock at the moment it was being
solved. Moving to the other agent's answer is now a `REVISE`.

**Tested:** new protocol and agent tests. One older test failed afterwards: it expected the replay of
message 1 to be chosen, and now the replay of message 4 earns the same credit and wins the tie. The
new choice changes less of the conversation, so the test was updated. Scripted numbers unchanged.

### 7. Your own decision

`bb run --decision FILE` and a form in the web page take a question, two to six options, and what
each agent knows. The result says whether the team found the best option on everyone's notes
together.

**Tested:** tests for validation and scoring, 3 web tests for the form, and a browser run on desktop
and phone: an empty option is refused with a message, and the example reaches the best option.

### 8. Security of the web server

A caller could name any address as the model server, and the server would send requests to it. This
was confirmed with a listener on the same machine. From reading the code, a configured OpenAI key
would have been sent along. Now:

- sessions may only use models the server offers;
- serving other machines requires an access token;
- host and origin are checked, and request size, sessions per minute, sessions at once and session
  length are limited;
- pages are sent with a content security policy and related headers.

**Tested:** `tests/server/test_security.py` covers each limit, including the original attack, which is
now refused.

### 9. Phone layout

**Tested:** in a 390 px wide browser, the start page, form, session, results and demo are all exactly
390 px wide, with no console errors. In the first version the labels of the graph were cut off at
the edges; the graph was made taller and its labels moved, and it was checked again.

### 10. Recorded demo

`npm run build:demo` builds a static site that plays recorded sessions. It has no server, needs no
model and costs nothing to host. A manual GitHub workflow publishes it.

**Tested:** built and played in desktop and phone sizes. Publishing was not tested, because GitHub
Pages must first be switched on in the repository's settings.

### 11. README, results chart and GIF

The README went from 368 lines to about 110. The reproduction steps, command reference, result files
and troubleshooting moved to [reproduce.md](reproduce.md), and the repository layout to
[architecture.md](architecture.md). Nothing was dropped.

**Tested:** the setup commands were run in a fresh clone with a new Python environment: install, both
terminal sessions, the web build and the page all worked. The GIF was recorded from the demo.

## The real-model experiment

24 split-information decisions × 5 approaches with Gemma 4 E2B, 120 runs, about an hour and a half on
a 4-core CPU.

| Approach | Right answers | Model calls per decision |
|---|---|---|
| Three agents, majority vote | 6 of 24 | 3 |
| Team, stops at a deadlock | 4 of 24 | 5 |
| Team, just keeps talking | 12 of 24 | 11 |
| Team, can replay after a deadlock | 8 of 24 | 19 |
| One agent told everything | 13 of 24 | 1 |

Replay doubled the team's right answers, but the sample is too small to rule out luck (p = 0.13), and
letting the team keep talking did at least as well for fewer calls. The README says so. Details:
[experiments.md](experiments.md#split-information-2027).

**Tested:** `bb check` reports 120 of 120 runs, no failed session and no format errors. First it
showed 2 errors: the model server had been killed for lack of memory, and one request in each of two
sessions failed. Those two sessions were run again and ended the same way.

## Choices made along the way

- **The repository keeps its name.** A new name is the owner's choice.
- **Gemma 4 E2B instead of the original Qwen2.5-7B.** No GPU was available. On this 4-core machine
  the 7B model took 163 seconds for 4 calls. Of the small models tried on 8 trial decisions with all
  facts given, Gemma 4 E2B got 5 right, Granite 4 Tiny 4, and two others were too slow. Qwen2.5-3B
  was fast enough but agreed to options its own facts ruled out.
- **Settings were fixed before the experiment.** All trial runs used other decisions (seed 1). The
  reported run uses seed 2027.
- **Commit recorded in the results.** The model run started just before its code was committed as
  `5ff3055`, and nothing under `src/` changed in between except the code that draws the new chart.
  The scripted run's `meta.json` names `4569327`, the last commit at that moment, but it used the same
  new code.
- **A generated file** (`web/tsconfig.tsbuildinfo`) is no longer tracked.

## Final check

Run on the finished project, 1 January 2027:

| Check | Result |
|---|---|
| Python tests | 400 passed |
| ruff | clean |
| Web tests | 10 passed |
| Web build and demo build | OK |
| Setup steps in a fresh clone | worked, 0 known npm vulnerabilities |
| Browser: own decision, sessions, results | worked, no console errors |
| Browser: recorded demo, including a real-model session | worked at 390 px and 1,280 px, no overflow |

The browser check of the demo failed twice first. Both times the check script was wrong (it expected
a scripted session where a real one is now listed first, then clicked a hidden menu entry), not the
page.

## Not tested

- The course project's three benchmarks with the new prompts and protocol fixes. Its results in
  `results/ablation-quick-ollama-qwen2.5-7b/` come from the older code.
- The 7B model on a GPU, vLLM, and the full 2,000-session design.
- The Docker code sandbox and the FHIR server.
- Publishing the demo to GitHub Pages.
