# Server API

`bb serve` (default http://127.0.0.1:8765). Code: `src/ai_project/server/`.

## REST

| Method | Path | Body / query | Returns |
|---|---|---|---|
| GET | `/api/health` | | `{"status": "ok"}` |
| GET | `/api/catalog` | | benchmarks, each with `available` and its first tasks (id, question, options, domain, roles, and each role's private `evidence` where the task has any) |
| GET | `/api/providers` | | the providers a session may use: `mock`, models found on Ollama and vLLM, and those given to `--allow-provider` |
| POST | `/api/sessions` | `custom` (see below) or `benchmark`, `task_id`, `provider`, `cf_agents`, `pace`, `max_messages`, `reject_after`, `max_concurrent_agents`, `apply`, `start_paused` | session summary (`id`, `state`, `paused`, `status`, …) |
| GET | `/api/sessions` | | live sessions, then stored ones |
| GET | `/api/sessions/{id}` | | summary; `result` once finished |
| GET | `/api/sessions/{id}/events` | `since` (seq) | board events after `since` |
| GET | `/api/sessions/{id}/state` | `at` (version) | board state after the first `at` events (current if omitted) |
| POST | `/api/sessions/{id}/control` | `{"action": "pause" \| "resume" \| "step" \| "stop"}` | summary |
| GET | `/api/experiments` | | runs that have a `summary.json` |
| GET | `/api/experiments/{name}` | | `{name, meta, groups: [...], tests: [...]}` (see [experiments.md](experiments.md)) |

### Your own decision

`custom` replaces `benchmark` and `task_id`:

```json
{"custom": {
   "question": "Which laptop should we buy?",
   "options": ["Aero 14", "Forge 16"],
   "evidence": {
     "analyst": {"scores": {"Aero 14": 0.9, "Forge 16": 0.75}},
     "critic": {"objections": {"Aero 14": "the screen is too small"}}}},
 "provider": "mock", "cf_agents": ["analyst"]}
```

Two to six options; the agents are `analyst`, `critic` and `specialist`; ratings go from 0 to 1.
The result's `score` says whether the team reached the best option on everyone's notes together.

### Who may call it

| Rule | Default | Change it with |
|---|---|---|
| Access token, as `Authorization: Bearer …` or the cookie set by opening `/?token=…` | none on this machine, required when serving other machines | `BB_TOKEN` or `--token` |
| A session may only name an offered provider | `mock` and local models | `--allow-provider SPEC` |
| Host names answered | this machine's | `--allowed-host NAME` |
| New sessions per client address | 30 a minute | `--sessions-per-minute N` |
| Sessions running at once | 8, each for at most an hour | `--max-running N` |
| Request body | 32 KB | – |

Requests from other websites are refused. Behind a reverse proxy every visitor shares one client
address, so set the rate limit there.

## WebSocket `/ws/sessions/{id}`

On connect the server sends everything so far, then live messages, each exactly once.

```json
{"type": "board", "event": {"seq": 7, "kind": "message", "data": {"message": {...}}, "timestamp": "..."}}
{"type": "cf", "kind": "cf.start",        "data": {"cf_agents": [...], "proximity": 0.33, "at_iteration": 4}}
{"type": "cf", "kind": "cf.branch_start", "data": {"branch_id": "...", "agent_id": "...", "target": {...}, "candidate": {...}}}
{"type": "cf", "kind": "cf.branch_event", "data": {"branch_id": "...", "event": {...}}}
{"type": "cf", "kind": "cf.branch_end",   "data": {"branch_id": "...", "status": "CONSENSUS", "credit": 0.67, "messages": [...]}}
{"type": "cf", "kind": "cf.applied",      "data": {...intervention...}}      // or "cf.none"
{"type": "end", "result": {...SessionResult...}}
{"type": "error", "message": "..."}
```

For a stored session (no longer live), the socket sends the stored board events and then
`{"type": "end", "result": null, "stored": true}`.

## Event kinds

`task`, `message`, `status`, `weight`, `context_revision` change the board state. The other
kinds only record what happened:
- `activation`: the arbiter's ranked queue for one round;
- `intervention`: the full counterfactual search;
- `tool`: an agent's tool call and its result;
- `format_error`: a rejected attempt;
- `collision`: a draft written against a stale board.

The state transition is `apply_event` in `blackboard/models.py`.
