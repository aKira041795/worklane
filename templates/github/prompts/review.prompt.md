---
name: review
description: Review the current implementation against its contract
argument-hint: Path to the contract JSON
---
Act as a senior implementation reviewer.

Read:

- the contract `.ai/contracts/${input:contract:Path to the contract JSON}`;
- the current uncommitted diff (`git diff` against the contract's `base_rev`);
- the gate log in `.ai/runs/`.

## Check for

- unmet acceptance criteria, or a criterion that passes for the wrong reason;
- boundary violations (module ownership, cross-layer access, tenant/authorization scoping);
- swallowed errors and false-success paths;
- concurrency and idempotency defects;
- tests weakened, skipped, or made order-dependent;
- unrelated changes and scope creep;
- tracked generated artifacts, logs, credentials, or local paths.

## Act

Fix confirmed P0 and P1 findings **within scope**. Fix P2 only when it is clearly inside the
contract. Do not refactor unrelated code.

Reject findings you cannot evidence, and say why. Do not invent defects to appear thorough.

## Report

Return `PASS` or `CHANGES_REQUIRED`, then at most 10 findings, each as:

```
<severity> <file:line> — <one sentence>
```

Silence is better than a guess.
