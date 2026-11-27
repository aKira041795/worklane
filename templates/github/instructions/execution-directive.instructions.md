---
description: "How work is executed and verified in this repository. Loaded for every file."
applyTo: "**/*"
---
# Execution directive

## The loop

```
intent → contract → implement → harness-verified gate → review → land
```

The gate is a process, not a model. Its exit code is the only accepted proof that a change works.

## Non-negotiables

1. **A criterion that already passes is not a criterion.** If the acceptance command is green before
   any work, stop and report it.
2. **The implementation may not certify itself.** Quote the gate's exit code; do not narrate success.
3. **Scope is the contract's `touches` list.** Anything outside it needs an explicit deviation note.
4. **A repeated identical failure ends the loop.** Report it; do not take a third attempt.
5. **Never commit or push from inside an implementation task.**

## When to stop instead of continuing

- the task requires an architectural change outside the contract → `BLOCKED: ARCHITECTURE_DECISION_REQUIRED`
- two attempts produced the same failure → `BLOCKED: REPEATED_FAILURE`
- the criterion cannot run in under five minutes → the contract is too big; split it
- the change touches migrations, auth, payments or CI policy → human review, regardless of a green gate

## Reporting

```
status:      PASS | FAIL | PARTIAL | BLOCKED
changed:     <files>
verification: <command> -> exit <n>
deviations:  <none | ...>
risks:       <none | ...>
```

Evidence over narrative. Fifteen lines maximum.
