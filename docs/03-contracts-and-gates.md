# 03 · Contracts and gates in depth

## The contract is a *decision*, not a note

The difference between a note and a decision is that a decision can be **checked**. A contract is
checked by running its acceptance command. If the command cannot fail, the contract is a note.

```json
{
  "task": "reject-negative-quantity",
  "objective": "A cart line with quantity < 1 is rejected with 422 and no row is written.",
  "acceptance": "python -m pytest tests/cart/test_validation.py -q",
  "pass_looks_like": "test_negative_quantity_is_rejected passes; cart_rows count stays 0",
  "touches": ["src/cart/validation.py", "tests/cart/test_validation.py"],
  "risk": "routine",
  "base_rev": "a1b2c3d",
  "base_dirty_files": 0,
  "created": "2026-11-28T09:14:02+00:00",
  "status": "READY_FOR_IMPLEMENTATION"
}
```

### Field discipline

**objective** — the state of the world after the change. If it contains an implementation detail
("extract a class", "add a flag"), it is a plan that slipped into the objective slot. Plans are
allowed; they belong in `touches` or in a design note, not here.

**acceptance** — a command. Not a description of a command. If you cannot run it right now, in a
terminal, it is not ready.

**pass_looks_like** — the sentence that catches unsatisfiable criteria. Read it as: *"if the
implementer achieves exactly this, is the task done?"* If the answer is "no, but the command would
pass", the criterion is measuring the wrong thing.

**touches** — feeds the risk classifier. Also useful to the implementer as a scope fence, and to the
reviewer as a checklist.

**risk** — `routine` is a claim that the change cannot hurt anything irreversible. Sensitive paths
refute that claim automatically.

---

## Writing criteria: the six failure shapes

### 1. The vacuous criterion

```bash
--acceptance "npm test"          # green on base
--acceptance "exit 0"            # always green
```

Refused. Fix by narrowing to the behaviour that does not exist yet.

### 2. The mechanism criterion

```bash
--acceptance "grep -q roundHalfUp src/tax.py"
```

Fails on base (good) and is unsatisfiable if the correct fix uses a different function (bad). It
encodes *how*, not *what*. Replace with an assertion on the computed total.

### 3. The presence criterion

```bash
--acceptance "test -f out/report.pdf"
```

A file this size can exist and be empty, be stale, or be a 0-byte placeholder. Assert content:
page count, a required string, a checksum against a fixture.

### 4. The message criterion

```bash
--acceptance "playwright test --grep 'toast says Saved'"
```

A toast is evidence that the UI *rendered a string*. It is not evidence that the record persisted.
For anything that writes, assert the durable outcome as well — a follow-up read, an API call, a row
count.

### 5. The whole-suite criterion

```bash
--acceptance "pytest"            # 20 minutes, 800 tests, no attribution
```

Too slow to iterate and too broad to attribute a failure. Start narrow; widen only for the release
gate.

### 6. The flaky criterion

```bash
--acceptance "sleep 2 && curl -s localhost:8000/x | grep ok"
```

A sleep is a bet, not a wait. Assert the condition with a retry-until-deadline loop inside the
criterion, or use the framework's auto-waiting.

---

## The gate

```bash
wl.py gate run --contract .ai/contracts/x.json
```

What happens:

1. the command runs in a shell, in the repo root, with a timeout;
2. combined stdout+stderr is written to `.ai/runs/<task>-gate.log` with the exit code and duration;
3. a journal entry is appended;
4. the process exits with the command's exit code.

### Why the log matters more than the exit code

An exit code tells you *that* it failed. The log tells you *why*, and — critically — lets a reviewer
confirm later that the failure was the expected one, without re-running anything. This is what makes
"the criterion failed for the right reason" checkable rather than remembered.

### Gate hygiene

- The gate never retries. A flaky criterion is a defect in the criterion.
- The gate never interprets output. If the outcome is only visible in text, wrap it in a script that
  exits non-zero; do not add pattern-matching to the harness.
- The gate never runs inside the implementer's session if you need a stronger guarantee. Run it in a
  separate checkout or a container for high-risk work.

---

## From criterion to regression test

When the lane passes, the criterion does not disappear. It becomes a permanent test:

- if it *is* a test file, it is already permanent;
- if it is a script (`scripts/assert_invoice_total.py`), keep it under `tools/assertions/` and call
  it from CI.

An acceptance criterion that is thrown away after the task is a one-time proof; a criterion promoted
into the suite is a durable guarantee. Promote deliberately.

---

## Anti-patterns

| Pattern | Why it fails |
|---|---|
| Editing the criterion mid-task | the contract is the definition of done; changing it changes the task |
| Adding `--retries` to hide instability | converts a defect into a schedule |
| Marking a failing test `skip`/`xfail` | the gate sees green; the bug ships |
| Writing the criterion after the implementation | it will encode what was built, not what was needed |
| One giant contract for a multi-part change | no attempt can be attributed to an outcome; split it |
