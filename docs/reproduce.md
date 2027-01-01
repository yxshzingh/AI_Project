# Reproducing the project

There are four levels. Levels 1 and 2 need no model, no GPU and no data download, and take a few
minutes. Level 3 reproduces the reported language-model run. Level 4 is the full 2,000-session
design.

| Level | What it shows | Needs | Time |
|---|---|---|---|
| 1 | Tests, a deadlock fixed by the sandbox, the pipeline check | Python 3.11+ | 2–3 min |
| 2 | The live web UI and the results dashboards | Level 1, plus Node 20+ | 3 min |
| 3 | The reported Qwen2.5-7B run (25 tasks per group) | Ollama, Docker, about 10 GB free disk | about 1.5 h, 40 min of it the run |
| 4 | The full design (500 tasks per group) | an NVIDIA GPU with 24 GB, Docker | several hours |

## Install

Run these from the repository root.

```bash
git clone https://github.com/yxshzingh/AI_Project.git
cd AI_Project
python -m venv .venv
source .venv/bin/activate              # Windows (cmd or PowerShell): .venv\Scripts\activate
pip install -e ".[dev,bench,plots]"
```

This installs the `bb` command. If your shell cannot find `bb` (common on Windows when the
environment is not activated), use `python -m ai_project.cli` in its place. For example,
`python -m ai_project.cli run --cf analyst`.

## Level 1: tests and the mechanism (no model)

```bash
python -m pytest                       # expected: all passed
bb run --cf analyst                    # one session in the terminal
bb run --cf critic                     # the same session with only the critic capable
bb ablate experiments/configs/mock-synthetic.toml   # the 4 × 500 pipeline check, about 20 s
```

What to expect:
- **`bb run --cf analyst`:**
  - The analyst opens with Option A, the critic refutes, the specialist ratifies B, and the analyst
    rejects. This is the deadlock.
  - The sandbox tries 2 alternatives. Either would have led everyone to B (credit +0.67).
  - The later one is applied (weight 1.00 → 0.67), and the session ends `status CONSENSUS answer Option B`.
- **`bb run --cf critic`:** nothing the critic changes helps, and the session ends
  `status DEADLOCK`.
- **`bb ablate … mock-synthetic.toml`:**
  - It prints the pipeline-check table above (`cf0 0.49 … cf100 0.54`) and the McNemar tests.
  - It writes `runs/experiments/mock-synthetic/`: `summary.json`, `groups.csv`, `trials.jsonl`,
    `figures/` and `tables/`.

## Level 2: the web UI (no model)

```bash
cd web && npm ci && npm run build && cd ..
bb serve                               # then open http://127.0.0.1:8765
```

- **Sessions tab.** The start page shows the task and what each agent privately knows. With the
  analyst selected (the default), press **Run session**. Then:
  - **Story strip:** it lights up step by step (opening, discussion, deadlock in red, sandbox
    replay, fix applied, consensus in green).
  - **Graph and replay panel:** the reasoning graph grows around the task, and the counterfactual
    replay panel beside it shows the sandbox branches with their credit and the change applied.
  - **Scrubber:** under the graph, step back and forth through every event (← →), or press
    **Replay**.
  - **Contrast:** press **New session**, select only the critic, and run again. It stays
    deadlocked.
- **Analytics tab.** It shows every run under the experiments folder. `bb serve` alone shows the
  pipeline check from Level 1. To see the committed language-model results, start it with
  `bb serve --experiments results`.
- **Light or dark mode.** Use the button in the top bar.

For development, `cd web && npm run dev` serves the UI on http://127.0.0.1:5173 with hot reload,
proxied to `bb serve`. See [web/README.md](../web/README.md).

## Level 3: the reported language-model run

The run behind `results/ablation-quick-ollama-qwen2.5-7b/` used an Apple M5 laptop. Any machine
that can run Ollama and Docker works.

1. **Install the services.** Install [Ollama](https://ollama.com) and Docker Desktop. On Apple
   Silicon, also turn on "Use Rosetta for x86/amd64 emulation" in Docker Desktop, because the
   MedAgentBench FHIR image is x86 only.
2. **Start the model server** in its own terminal (quit the Ollama app first), then pull the model:
   ```bash
   OLLAMA_NUM_PARALLEL=4 OLLAMA_MAX_LOADED_MODELS=1 ollama serve
   ollama pull qwen2.5:7b-instruct                       # about 4.7 GB
   ```
   If Ollama listens somewhere other than `127.0.0.1:11434`, set `OLLAMA_HOST`.
3. **Start the FHIR server and build the sandbox image** for KramaBench's `python` tool:
   ```bash
   docker compose up -d fhir
   docker compose build sandbox
   curl -s http://127.0.0.1:8080/fhir/metadata | head -c 200   # should print FHIR metadata
   ```
4. **Get the data,** about 1 GB, written to `data/`:
   ```bash
   bb fetch mscore kramabench medagentbench
   ```
   MedAgentBench's official grader, `refsol.py`, is distributed separately. Download it from the
   link in the [MedAgentBench README](https://github.com/stanfordmlgroup/MedAgentBench) and save
   it as `data/medagentbench/refsol.py`.
5. **Run, check and report:**
   ```bash
   bb ablate experiments/configs/ablation-quick-ollama.toml      # about 40 min; resumable
   bb check  runs/experiments/ablation-quick-ollama-qwen2.5-7b   # expected: OK
   bb report runs/experiments/ablation-quick-ollama-qwen2.5-7b   # summary.json, groups.csv, figures/, tables/
   ```
   - **Resuming.** If the run stops, run the same command again: finished trials are kept.
   - **Comparing.** Compare `summary.json` with
     `results/ablation-quick-ollama-qwen2.5-7b/summary.json`. Ollama does not guarantee
     bit-identical output at temperature 0, so single answers can differ.
     `results/…/trials.jsonl.gz` holds every recorded trial.

## Level 4: the full design on a GPU

`experiments/configs/ablation.toml` runs the specified design: 4 groups × 500 tasks (300 MSCoRe,
100 KramaBench and 100 MedAgentBench), 2,000 sessions. It serves Qwen2.5-7B-Instruct in bf16 through
vLLM. The bf16 weights alone take 15.2 GB, so this needs a 24 GB NVIDIA GPU. Then run:

```bash
docker compose up -d vllm fhir && docker compose build sandbox
bb fetch mscore kramabench medagentbench          # plus refsol.py, as in Level 3
bb ablate experiments/configs/smoke.toml          # 20 sessions first; bb check must print OK
bb ablate experiments/configs/ablation.toml       # 2,000 sessions, resumable
bb check  runs/experiments/ablation-qwen2.5-7b
bb report runs/experiments/ablation-qwen2.5-7b
```

[scripts/gpu_runbook.md](../scripts/gpu_runbook.md) covers every hardware path step by step:
- bf16 on 24 GB GPUs;
- the AWQ 4-bit build on 12–23 GB GPUs;
- Ollama on Apple Silicon;
- what `bb check` looks for.

## Command reference

| Command | Does |
|---|---|
| `bb run [--cf AGENT …] [--provider SPEC] [--task-id ID]` | Runs one session and prints the transcript. The default is the synthetic `architecture` task with the mock. |
| `bb serve [--port 8765] [--runs runs] [--experiments DIR]` | Starts the API and the web UI. |
| `bb fetch mscore kramabench medagentbench` | Downloads benchmark data into `data/` (or `$BB_DATA_DIR`). |
| `bb ablate CONFIG [--out DIR] [--restart]` | Runs an experiment and resumes unfinished ones. Results go to `runs/experiments/<name>/`. |
| `bb check RUN_DIR` | Runs health checks (crashed trials, failed sessions, grader errors, missing token counts) and prints OK or the problems. |
| `bb report RUN_DIR` | Writes `summary.json`, `groups.csv`, the figures and the LaTeX table. |

Provider specs are:
- `mock`;
- `ollama:<model>`;
- `vllm:<model>`;
- `openai:<model>@<base_url>`;
- `hf:<model>`.

## Experiment configurations (`experiments/configs/`)

| File | Design | Model |
|---|---|---|
| `mock-synthetic.toml` | 4 × 500 synthetic tasks | scripted agents (no model) |
| `ablation-quick-ollama.toml` | 4 × 25 (10 MSCoRe, 5 KramaBench, 10 MedAgentBench), **the reported run** | Qwen2.5-7B via Ollama |
| `ablation.toml` | 4 × 500 (300 / 100 / 100), the full design | Qwen2.5-7B bf16 via vLLM |
| `ablation-ollama.toml` | 4 × 500, the same design | Qwen2.5-7B via Ollama |
| `smoke.toml`, `smoke-ollama.toml` | 2 groups × 10 tasks, a check before a long run | vLLM / Ollama |

Settings shared by every design:
- **Seed and decoding:** seed 0, temperature 0.
- **Session:** a 12-message budget, `REJECT` allowed from message 4, a consensus threshold of 0.75,
  at most 2 interventions per session, and up to 4 tool calls per turn.
