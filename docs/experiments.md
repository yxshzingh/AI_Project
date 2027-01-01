# Experiments

There are two studies, and they answer different questions.

| | [Split information](#split-information-2027) (2027) | [Share of agents that can replay](#question) (course project, 2026) |
|---|---|---|
| Question | Does talking, and then replaying, help when the facts are split between agents? | Does the share of agents that can replay matter on three public benchmarks? |
| Decisions | generated, every agent holds different facts | MSCoRe, KramaBench, MedAgentBench; every agent has the same information |
| Compared with | one agent, majority vote, a team that keeps talking | the team without replay |
| Outcome | a team that keeps talking matched one agent with every fact; replay helped less and cost more | no deadlock occurred, so replay never ran |

## Split information (2027)

### Design

Every decision has four options. The team should pick the option with the highest benefit rating
that no fact rules out. `finance` knows the ratings. `compliance` and `engineering` each know one fact
that rules out one of the two best-rated options. The answer is always the option rated third, and
no agent can work it out alone. This is the hidden-profile design from research on group decisions
(Stasser and Titus, 1985).

| Approach | What happens |
|---|---|
| `single` | one agent gets every fact and answers once; shows what the model can do when nothing is split |
| `vote` | three agents answer once from their own facts; the majority wins |
| `cf0` | the team discusses; the first `REJECT` ends the session in a deadlock |
| `talk` | the same team, but no objection ends the session; it stops at agreement or after 16 messages |
| `cf100` | like `cf0`, but on a deadlock every agent can replay; the best alternative is applied, once |

- **Model:** Gemma 4 E2B through Ollama 0.40.26 on a 4-core cloud machine without a GPU,
  temperature 0.
- **Decisions:** 24, seed 2027, the same for every approach.
- **Replay settings:** each agent reconsiders its latest message and tries two alternatives.
- **Trial runs** used other decisions (seed 1). Model, prompts and settings were fixed before this run.
- **Config:** [`hidden-profile.toml`](../experiments/configs/hidden-profile.toml).

### Results

Run `hidden-profile-gemma4-e2b`, files in
[`results/hidden-profile-gemma4-e2b/`](../results/hidden-profile-gemma4-e2b/).

| Approach | Right answers of 24 | 95% interval | Agreed on a wrong answer | Model calls | Tokens |
|---|---|---|---|---|---|
| `vote` | 6 (25%) | 12–45% | 18 | 3.0 | 1,828 |
| `cf0` | 4 (17%) | 7–36% | 1 | 5.0 | 4,357 |
| `talk` | 12 (50%) | 31–69% | 11 | 11.0 | 11,772 |
| `cf100` | 8 (33%) | 18–53% | 4 | 19.0 | 19,342 |
| `single` | 13 (54%) | 35–72% | 11 | 1.0 | 705 |

Calls and tokens are means per decision. Guessing would be right 25% of the time. For `vote` and
`single` the fourth column counts every wrong answer.

| Exact McNemar test | Only the first was right | Only the second was right | p |
|---|---|---|---|
| `cf100` against `cf0` | 4 | 0 | 0.125 |
| `cf100` against `talk` | 2 | 6 | 0.289 |
| `talk` against `cf0` | 8 | 0 | 0.008 |
| `single` against `cf0` | 11 | 2 | 0.022 |
| `vote` against `cf0` | 5 | 3 | 0.727 |

The p-values are not corrected for making five comparisons. With a Bonferroni correction only
`talk` against `cf0` stays below 0.05 (0.04).

**What it shows**

- **Split information makes agents disagree.** 19 of 24 sessions reached a deadlock. In the course
  project's run none did.
- **Replay broke some deadlocks.** In 14 of the 19 an alternative earned credit and was applied. 7 of
  those then reached agreement, 4 on the right answer and 3 on a wrong one. The gain over `cf0` is not
  statistically significant.
- **Ending at the first `REJECT` is what hurts.** Without that rule (`talk`) the team agreed in 23 of
  24 sessions and was right in 12. That is no proof that `talk` beats replay (p = 0.29), but there is no
  evidence here that replay is worth its extra cost.
- **Credit rewards agreement, not correctness.** See
  [counterfactual.md](counterfactual.md#what-credit-does-not-measure).

**What it does not show.** One small model, 24 decisions, one kind of generated task, and a single
replay per session with two alternatives per agent. A stronger model, or credit that checks the
facts on the board, could come out differently.

**When.** 1 January 2027, 20:36 to 22:05 UTC. `meta.json` shows 22:05, when the run was resumed for the
two sessions below.

**One interruption.** The model server ran out of memory near the end, and one request in each of two
`cf100` sessions (decisions 021 and 023) failed. Both sessions were run again. They took the same path
and ended the same way, in a deadlock, so no result changed. The very short run times recorded for those
two come from the response cache.

### Scripted runs

The same code with scripted agents, which follow fixed rules and never accept an option that their own facts
rule out. These numbers check the mechanism. They say nothing about language models.

| 300 split-information decisions | `vote` | `cf0` | `talk` | `cf100` | `single` |
|---|---|---|---|---|---|
| Right answer | 0.26 | 0.00 | 0.00 | 0.51 | 1.00 |
| Model calls per decision | 3.0 | 4.4 | 20.0 | 33.6 | 1.0 |

Scripted agents do not change their minds just because they hear more, so `talk` cannot help them.

| 500 synthetic decisions (`mock-synthetic.toml`) | 0% | 33% | 67% | 100% |
|---|---|---|---|---|
| Right answer agreed | 0.49 | 0.56 | 0.63 | 0.71 |
| Deadlocks recovered | 0.00 | 0.14 | 0.28 | 0.43 |

These are higher than in the course report (0.49, 0.50, 0.53, 0.54), because agreement reached
through different messages is no longer counted as a deadlock. See the
[improvement log](IMPROVEMENT_LOG.md).

---

# The course project's study

Everything below describes the run of 24 November 2026, made with the code as it was then. Its
prompts and protocol details have changed since, and it has not been run again.

## Question

Does giving a share of the agents counterfactual capability change how often a PXP blackboard
team converges on an accurate answer, how intelligible its sessions are, and what it costs in
tokens?

## Design (`experiments/configs/ablation.toml`)

| Group | Counterfactual-capable agents |
|---|---|
| Control | 0 of 3 |
| A | 1 of 3 (33%) |
| B | 2 of 3 (67%) |
| C | 3 of 3 (100%) |

- **Trials.** 500 trials per group: 300 MSCoRe, 100 KramaBench and 100 MedAgentBench, sampled
  with seed 0. That is 2,000 sessions in all.
- **Pairing.** Every task runs in every group, so groups are compared on the same tasks.
- **Rotation.** In groups A and B, which agents are capable rotates with the trial index, so
  each role is capable equally often.
- **Model.** Qwen2.5-7B-Instruct served by vLLM, temperature 0, seed 0, constrained JSON output.
- **Reported run.** The results below come from a reduced-scale run of this design (25 tasks
  per group) on a Mac with Ollama; see [Results](#results).
- **Session.**

  | Setting | Value |
  |---|---|
  | message budget | 12 |
  | k (REJECT allowed from) | 3 |
  | τ (consensus threshold) | 0.75 |
  | interventions | at most 2 |
  | apply | prompt change and voting weight |
  | tool calls | 4 per turn |

- **Cache.** The SQLite response cache lets the four groups share every model call up to the
  first deadlock, since nothing differs before it. Token costs are still counted per group as
  if each group had run alone; `cached_calls` is recorded separately.

## Benchmarks and how they are adapted

| Benchmark | Sample | Team (prompt matrix) | Answer | Accurate when |
|---|---|---|---|---|
| MSCoRe (value-chain QA, Chinese) | 300, stratified by chain × difficulty | three stage experts per chain | free-form, ≤ ~500 characters | ROUGE-L F1 ≥ 0.3 (also reported at 0.2 and 0.4) |
| KramaBench (data lakes) | 100 of 104 | data engineer, analyst, verifier, with `list_files` and sandboxed `python` | per answer type | KramaBench's metric: exact types must match; approximate ≥ 0.9 |
| MedAgentBench (FHIR) | 100, 10 per task type | retriever, clinician, safety reviewer, with `fhir_get` | `{"answer": [...], "posts": [...]}` | the official `refsol` grader returns true |

**Adaptation choices that affect results:**
- **MSCoRe answers are length-capped**, so the prompts stay within the context window; the
  references are long essays. ROUGE-L F1 is therefore lower than for unconstrained single-model
  answers. It is the same for every group, so group comparisons are unaffected.
- **KramaBench `string_approximate` answers** (10 of the 100) need a paraphrase judge. Without
  one configured, they are scored by ROUGE-1 and labelled that way in each trial's `score.detail`.
- **MedAgentBench POSTs** are graded from the transcript, as in the original harness. The team's
  agreed prediction is converted into that transcript.

## Metrics (`bb report`)

| Metric | Definition |
|---|---|
| Convergence success | consensus within the message budget **and** an accurate answer (95% Wilson interval) |
| Consensus, accuracy | the two parts separately |
| Deadlocked | sessions that deadlocked at least once |
| Recovered | deadlocked sessions that still reached consensus |
| Intelligibility depth | share of sessions that are Ultra-Strong, Strong, One-Way or None, whole session (Mestha et al. Def. 1–2, see [pxp.md](pxp.md)); the level after the last intervention is recorded per trial as our addition |
| Token cost | mean prompt + completion tokens per instance, live board and sandbox separately (95% bootstrap interval) |
| Paired test | exact McNemar on convergence success, each group against control, per benchmark |

Each trial line in `trials.jsonl` records:
- the group and the counterfactual-capable agents;
- status, answer and score;
- interventions and branches;
- message, collision and format-error counts;
- intelligibility (per agent and per session);
- token usage per phase;
- runtime.

## Running

The steps for the GPU machine are in [../scripts/gpu_runbook.md](../scripts/gpu_runbook.md).
Offline, `bb ablate experiments/configs/mock-synthetic.toml` runs the same 4 × 500 design on
synthetic tasks with the deterministic mock in about 10 seconds. Its numbers describe the mock's
rules, not language models, and are only a pipeline check.

## Results

Run `ablation-quick-ollama-qwen2.5-7b`, files in
[`results/ablation-quick-ollama-qwen2.5-7b/`](../results/ablation-quick-ollama-qwen2.5-7b/).

**Scale.** This is a reduced-scale run: 25 tasks per group (10 MSCoRe, 5 KramaBench and 10
MedAgentBench, one per task type), 100 sessions in all. The brief specifies 500 tasks per group
(2,000 sessions). Only a laptop was available for the final run, and the full design would take
many hours on it. `ablation.toml` (vLLM) and `ablation-ollama.toml` run the full design
unchanged. At this size the intervals are wide.

| Setup | |
|---|---|
| model | Qwen2.5-7B-Instruct, 4-bit (Q4_K_M), served by Ollama 0.40.3 with 4 parallel slots and an 8,192-token context |
| machine | Apple M5, 16 GB, macOS 27.0.1; FHIR server in Docker 29.7.2 under x86 emulation |
| config | `experiments/configs/ablation-quick-ollama.toml`, commit `45c0edb` of `main` |
| run | 24 Nov 2026, 22:45 to 23:23 (37 min) |
| health | `bb check`: 100 of 100 trials; no failed sessions, format errors, grader errors or judge fallbacks |

**Convergence success** with 95% Wilson intervals. The four groups gave the same result on every
task:

| Benchmark | n | Control (0%) | A (33%) | B (67%) | C (100%) |
|---|---|---|---|---|---|
| MSCoRe | 10 | 0.00 [0.00, 0.28] | 0.00 [0.00, 0.28] | 0.00 [0.00, 0.28] | 0.00 [0.00, 0.28] |
| KramaBench | 5 | 0.20 [0.04, 0.62] | 0.20 [0.04, 0.62] | 0.20 [0.04, 0.62] | 0.20 [0.04, 0.62] |
| MedAgentBench | 10 | 0.30 [0.11, 0.60] | 0.30 [0.11, 0.60] | 0.30 [0.11, 0.60] | 0.30 [0.11, 0.60] |
| All | 25 | 0.16 [0.06, 0.35] | 0.16 [0.06, 0.35] | 0.16 [0.06, 0.35] | 0.16 [0.06, 0.35] |

Every exact McNemar test against the control group, overall and per benchmark, has no discordant
pairs (b = c = 0, p = 1).

- **Convergence.** Every session in every group reached consensus in 4 messages: an INIT and then
  a RATIFY from each of the other two agents. Convergence success therefore equals accuracy. No
  session deadlocked (the deadlock and recovery rates are 0 in every group), so no counterfactual
  intervention ran, and the final answers were the same in all four groups on all 25 tasks. The
  run shows no effect of the share of counterfactual-capable agents, because the situation they
  act on never arose.
- **Intelligibility depth.** Every session is Strong; none is Ultra-Strong, One-Way or None.
  Ultra-Strong needs at least one REVISE, and every reply ratified the opening message.
- **Token cost.** Mean tokens per instance on the live board, over all tasks: 8,869 (0%), 8,758
  (33%), 8,886 (67%) and 8,867 (100%); per benchmark about 3,593 for MSCoRe, 8,960 for
  KramaBench and 13,823 to 14,142 for MedAgentBench. Sandbox tokens are zero, since no replay ran.
  The small MedAgentBench differences come from the FHIR server, which gives every search bundle a
  new id: later groups saw slightly different tool results and made those model calls again
  instead of reading them from the cache.
- **MSCoRe.** Accuracy at the 0.3 ROUGE-L threshold is 0 in every group. The answers are short (49
  to 91 characters, median 65) against long reference essays: mean ROUGE-L precision is 0.69 but
  recall 0.04, so F1 averages 0.08 (at most 0.12).
- **KramaBench and MedAgentBench.** KramaBench solved 1 of 5 tasks (`wildfire-easy-15`).
  MedAgentBench solved 3 of 10 (task types 4, 5 and 9), with the POST functions listed in the
  answer format.
- **Counterfactual example.** None: no session in the 100% group deadlocked. The intervention path
  is shown by the mock session (`bb run --cf analyst`) and the tests, not by this run.

## Limitations

- **Model.** One model family at one size. Results may not carry over to larger or
  instruction-tuned-for-debate models.
- **Judgments.** The model makes the explanation-agreement and reasoning-change judgments
  itself. The tag rule is applied exactly, but the judgments behind it are only as good as the
  model.
- **Data.** The MSCoRe items were generated with GLM-4 and expert-reviewed (see the dataset
  card). The KramaBench and MedAgentBench samples are 100 tasks each, so per-benchmark intervals
  are wide.
- **Scale of the reported run.** 25 tasks per group (100 sessions) instead of the specified 500
  (2,000), for lack of compute time. Per-benchmark intervals are up to 58 points wide, and
  KramaBench has only 5 tasks.
- **Build of the reported run.** A 4-bit (Q4_K_M) build through Ollama on a laptop, not the bf16
  vLLM build of the design. Ollama does not guarantee identical outputs across runs at
  temperature 0.
- **No deadlocks.** No session deadlocked in the reported run, so it cannot show whether
  counterfactual agents help. It shows that the pipeline runs end to end, and that without
  deadlocks the groups behave the same.
