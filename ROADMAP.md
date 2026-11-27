# ROADMAP — proposed extensions

Ordered by *failure removed per unit of work*. Nothing here is required for the core loop to be
useful; each item names the observation that would prove it worth building.

---

## P1 — Evidence bundles

**Failure removed:** "the build was green when I ran it" with nothing to show a reviewer.

`wl.py bundle --contract F` produces `.ai/bundles/<task>.zip` containing the contract, the gate
log, the prompt(s), the model log(s), the diff, and the journal slice for that task.

**Proves itself if:** a reviewer can adjudicate a change from the bundle alone, without the
machine it ran on.

## P1 — Policy file, not policy prose

**Failure removed:** risk rules living in three places (docs, code, habit).

`worklane.policy.json`:

```json
{
  "risk_paths": ["(^|/)migrations?/", "(^|/)src/payments/"],
  "landing": { "routine": "auto-commit", "elevated": "human-review", "high": "two-reviewers" },
  "max_attempts": { "routine": 2, "elevated": 1, "high": 1 },
  "require_chain": true
}
```

**Proves itself if:** changing one JSON value changes behaviour with no code edit.

## P2 — Cost and latency ledger

**Failure removed:** nobody knows which tasks are expensive until the bill arrives.

Per attempt: model, wall time, prompt bytes, output bytes, exit code. Aggregate per task and per
model. No token counting — byte size and duration are already the useful signal and need no
provider API.

**Proves itself if:** it identifies the most expensive task class in a week of real work.

## P2 — Criteria templates per language

**Failure removed:** every user rewrites the same "narrow test command" decision.

`wl.py contract new --template pytest --path tests/cart/test_validation.py`

Ships templates for pytest, jest/vitest, go test, cargo test, dotnet test, and a generic
`script` template. Each one demonstrates a criterion that fails for the right reason.

**Proves itself if:** a new user's first contract is correct without reading §4.3.

## P2 — Two-model disagreement as a signal

**Failure removed:** a single model's blind spot passing review.

For elevated/high risk: run the reviewer role on a *different* provider than the implementer, and
record where they disagree. Disagreement is the artifact; agreement by volume is not.

**Proves itself if:** it surfaces a real defect that the implementer's model missed at least once
in twenty elevated tasks. If it does not, delete it — it costs double.

## P3 — CI bridge

**Failure removed:** the harness and CI disagreeing about "green".

A `--ci` mode that emits JUnit XML from gate runs, so the same criterion shows up as a check.

**Proves itself if:** a change can be blocked in CI by the same criterion that blocked the lane,
with no second definition of "passing".

## P3 — Cross-editor config generation

**Failure removed:** writing the same rules four times for Copilot, Claude Code, Cursor and Codex.

`wl.py export --target copilot|claude|cursor` renders one canonical rule set into each tool's
format. The canonical source stays markdown; the export is generated, never hand-edited.

**Proves itself if:** adding a rule requires one edit, not four.

## Explicitly not planned

| Idea | Why not |
|---|---|
| Auto-merge after a green gate | a green criterion is evidence about *one* outcome, not about the diff |
| A hosted dashboard | the journal is a JSONL file; `git log` + `jq` is enough |
| Local model in the lane path | measured: a small local model can take minutes for a four-token answer |
| Embedding-based retrieval in the harness | FTS + a good task string costs milliseconds and no inference; a local model in the path is not free |
| Counting "defects avoided" | counterfactuals cannot be observed. Record *use* and *verified use*, never imagined savings |

---

## How to propose an addition

1. Name the failure it removes, with an observation — not a hypothetical.
2. State what would prove it: a measurement, not an opinion.
3. State what would make you delete it.
4. Keep it behind a flag.
