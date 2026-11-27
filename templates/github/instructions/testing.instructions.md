---
description: "Testing conventions: what to run, what to assert, and what never counts as proof. Loaded for test files and when writing tests."
applyTo: "**/tests/** **/*Test.php **/*_test.py **/*.test.ts **/*.spec.ts"
---
# Testing conventions

## What a test must assert

Assert an **observable outcome**: a persisted row, a returned status, a computed total, an emitted
event. Never assert that a function was called — that is a statement about the implementation, and
it will keep passing after the behaviour breaks.

## Sizes

| Size | Budget | Scope |
|---|---|---|
| unit | < 1s | one function, no I/O |
| integration | < 30s | real database or real HTTP, seeded fixtures |
| browser | < 2 min | one journey, resilient locators |

If a test is slower than its size budget, it is a different kind of test wearing the wrong name.

## Determinism

- No dependency on wall-clock time; inject a clock or freeze it.
- No dependency on test ordering; each test seeds what it needs.
- No shared mutable fixtures across tests.
- No `sleep`. Wait for a condition, with a deadline.

## What never counts as proof

- a green run of a test that could not fail;
- a skipped or `xfail`-ed test;
- a UI toast, without the durable record behind it;
- a retried run that passed on the second attempt (that is a flake, and a flake is a defect).

## Running

```bash
{{NARROW_COMMAND}}     # during the loop: the file you are changing
{{AREA_COMMAND}}       # after: the affected area
```

Never run the full suite during an implementation loop. It is the release gate's job.
