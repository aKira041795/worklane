---
name: implement
description: Implement a contract exactly, with the smallest correct change
argument-hint: Path to the contract (or the task file)
---
Act as the primary implementation developer.

Read:

- the project instruction files;
- `.ai/contracts/${input:contract:Path to the contract JSON}`.

Implement the objective.

## Rules

- Smallest correct change. No unrelated refactoring, renaming, or formatting.
- Stay inside the contract's `touches` list. A necessary change outside it must be reported as a
  deviation, not silently made.
- **Never edit the acceptance command, its fixtures, or its tests to obtain green.** If a test is
  wrong, say so and stop.
- Do not disable, skip, or `xfail` a failing test.
- Do not commit or push.
- If the task needs an architectural change outside scope, STOP and report
  `BLOCKED: ARCHITECTURE_DECISION_REQUIRED` with the reason and the options.

## Before you finish

1. Re-read the acceptance criterion and confirm it will pass **for the right reason**.
2. Run the narrowest relevant checks (not the full suite).
3. Remove generated artifacts, logs and local paths from the diff.
4. Report:

```
status:       PASS | FAIL | PARTIAL | BLOCKED
changed:      <files>
commands:     <what you ran> -> <exit codes>
deviations:   <none | ...>
risks:        <none | ...>
```

Fifteen lines maximum. Evidence over narrative.
