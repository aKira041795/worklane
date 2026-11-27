---
name: acceptance-gate
description: Turn a vague task into a command that fails now and passes when the work is right. Use when writing a contract, when a test is already green before any change, when a bug cannot be reproduced deterministically, or when "tests pass" is the only evidence available.
---
# Acceptance gate

A criterion is only useful if it **fails on the tree you are about to change**. A green criterion
before the work is not evidence of quality; it is evidence that you are not measuring the change.

## Procedure

1. **Name the observable outcome.** Not "fix validation" — "a cart line with quantity < 1 returns
   422 and no row is written".
2. **Find the narrowest command that observes it.** Not the whole suite. The file, the `-k` filter,
   the assertion script.
3. **Run it now.** Expect failure. If it passes, you have not found the outcome — return to step 1.
4. **Write `pass_looks_like`.** One sentence describing a *correct* green. This is what catches
   criteria that encode the mechanism being replaced.
5. **Check the failure is the right failure.** Read the log. If it fails for an import error or a
   missing fixture, the criterion is not yet exercising the behaviour.
6. **Record it.** `python3 tools/wl.py contract new ...` — the tool refuses a criterion that
   already passes, and refuses `routine` risk on sensitive paths.

## Refuse these

| Criterion | Why |
|---|---|
| `exit 0` | always passes |
| `npm test` on a green base | cannot discriminate |
| `test -f out/report.pdf` | a file can exist and be empty |
| `grep -q <symbol you are adding>` | asserts a mechanism |
| `sleep 2 && curl ...` | a bet, not a wait |
| the whole suite | too slow to iterate, too broad to attribute |

## If the outcome is only reachable through the UI

Drive the UI in the criterion and assert the **durable** result as well:

```bash
python -m pytest tests/browser/test_checkout.py -q     # journey
python scripts/assert_order_row.py --order 8812 --status paid   # durable fact
```

A toast is evidence that a string rendered. It is not evidence that anything persisted.

## Reporting

State the criterion, the exit code you observed **before** the change, and the exit code **after**.
Two numbers, one direction each. That is the whole proof.
