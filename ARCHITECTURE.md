# ARCHITECTURE

## Components

```text
┌──────────────────────────────────────────────────────────────────────────┐
│  OWNER                                                                   │
│  states the outcome; owns product direction and irreversible operations   │
└───────────────────────────────┬──────────────────────────────────────────┘
                                ▼
┌──────────────────────────────────────────────────────────────────────────┐
│  CONTRACT FILE  (.ai/contracts/<slug>.json)                              │
│  objective · acceptance · pass_looks_like · touches · risk · base_rev     │
└───────────────────────────────┬──────────────────────────────────────────┘
                                ▼
┌─────────────────────────┐   prompt   ┌──────────────────────────────────┐
│  LANE (wl.py lane run)  │ ─────────▶ │  MODEL / AGENT (any CLI)         │
│  attempt cap            │            │  reads prompt file, edits tree   │
│  wall clock             │ ◀───────── │  returns exit status             │
│  failure-hash dedupe    │            └──────────────────────────────────┘
└───────────┬─────────────┘
            │ runs the acceptance command (separate process)
            ▼
┌──────────────────────────────────────────────────────────────────────────┐
│  GATE  (wl.py gate run)                                                  │
│  exit code = verdict · log = evidence · journal = audit trail            │
└───────────────────────────────┬──────────────────────────────────────────┘
                                ▼
┌──────────────────────────────────────────────────────────────────────────┐
│  REVIEW + LAND                                                           │
│  human or reviewer role reads diff + contract + gate log; commits        │
└──────────────────────────────────────────────────────────────────────────┘
```

## Data flow

| Artifact | Written by | Committed | Why |
|---|---|---|---|
| `.ai/contracts/*.json` | `contract new` | **yes** | it is a decision record |
| `.ai/runs/journal.jsonl` | every command | no | append-only evidence |
| `.ai/runs/*-gate.log` | `gate run` | no | re-readable failure evidence |
| `.ai/runs/*-prompt-N.md` | `lane run` | no | exactly what the model was asked |
| `.ai/runs/*-model-*.log` | `lane run` | no | exactly what the model emitted |
| `.ai/models.json` | `lane run`, `models mark` | no | machine-local cooldown state |

## Design decisions

Each decision is recorded with the failure it removes and the observation that would reverse it.

### D1 — The gate is a process, not a model

**Removes:** a producer certifying its own output.
**Reversal signal:** a criterion whose pass/fail cannot be expressed as an exit code (e.g. purely
aesthetic review). Those stay human; do not weaken the gate to absorb them.

### D2 — A criterion that already passes is refused

**Removes:** the optimistic green — the most expensive failure in the set, because it looks like
success.
**Reversal signal:** tasks whose criterion legitimately passes today and must keep passing
(regression guards). Those are *not contracts*; they belong in the test suite, not in the lane.

### D3 — Attempt cap + repeated-failure hash

**Removes:** unbounded repair loops and their token cost.
**Reversal signal:** a class of failures where the *second* attempt legitimately differs only in
timing. If you find one, normalise the timing out of the hash rather than raising the cap.

### D4 — Fail-open availability ledger

**Removes:** a harness that stalls because a JSON file is unreadable.
**Reversal signal:** a case where an unavailable model must block the work — i.e. a compliance
requirement that a specific model produced the change. That is not a lane concern; pin the model.

### D5 — The lane never commits or pushes

**Removes:** autonomous changes landing without a human decision.
**Reversal signal:** none in-repo. Landing policy belongs to the owner and to deterministic gates.

### D6 — Python stdlib core, thin OS wrappers

**Removes:** the "works on my machine" harness — bash tooling excludes native Windows, and
PowerShell tooling excludes macOS CI.
**Reversal signal:** a platform where Python 3.9 is unavailable. Then the contract/gate logic must
be reimplemented in that platform's runtime; the *format* is the stable part, not the binary.

### D7 — Instructions are always-on, skills are on-demand

**Removes:** context flooding through always-loaded procedures.
**Reversal signal:** a skill that must fire on every request — that is an instruction file with the
wrong extension.

### D8 — Evidence is machine-local, decisions are committed

**Removes:** log noise in the repository and unreviewable decision history.
**Reversal signal:** a regulated environment that requires durable gate logs. Then publish them as
release artifacts rather than committing every run.

## What is intentionally excluded

- **No auto-merge.** No harness will ever push to a protected branch here.
- **No model API client.** The harness shells out to whatever CLI you already trust, so credentials
  never enter the tool.
- **No local inference requirement.** A local model in the critical path turns a 4-second response
  into minutes on modest hardware; if you add one, keep it out of the lane.
- **No telemetry.** Nothing leaves the machine.

## Extending safely

1. Add behaviour behind a **flag**, never by changing an existing default.
2. Prove the new behaviour with a `selftest` check that can fail.
3. Write the contract for the extension itself, and run it through the lane.

If an extension cannot be verified that way, it is a preference, not a mechanism — put it in a
document instead of the code.
