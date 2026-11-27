# 07 · Evidence and review

## Evidence is what survives the session

A terminal that scrolled past a green line is not evidence. The session ends, the buffer clears, and
the claim remains. Evidence is something a different person can inspect tomorrow.

| Claim | Sufficient evidence |
|---|---|
| "the criterion passes" | gate exit code + `.ai/runs/<task>-gate.log` |
| "it would have failed without the change" | the same criterion run on the base commit, failing |
| "the UI works" | a browser trace or screenshot **and** the durable record it produced |
| "nothing else broke" | the named narrow suite, and which suite that was |
| "it's faster" | the same measurement, same machine, before and after |
| "it's fixed in production" | an observation from production, not a deploy log line |

"A model said so" is never evidence. Neither is a green check whose criterion could not have failed.

---

## The review packet

Everything a reviewer needs, and nothing else:

```text
1. the contract            .ai/contracts/<task>.json
2. the diff                git diff against base_rev
3. the gate log            .ai/runs/<task>-gate.log   (the PASSING run)
4. the base-run proof      the same criterion failing before the change
5. scope check             git diff --stat  vs  contract.touches
6. model transcript        .ai/runs/<task>-model-*.log   (optional, for elevated/high risk)
```

A reviewer who has to reconstruct any of these from memory is doing archaeology, not review.

---

## Review checklist

**Objective**
- [ ] The change achieves the objective, not merely the criterion.
- [ ] Nothing in the diff exists only because the criterion demanded it.

**Scope**
- [ ] Every changed file is inside `touches`, or the deviation is explained.
- [ ] No unrelated refactor, rename, or formatting sweep.

**Correctness**
- [ ] The failure paths were considered, not only the happy path.
- [ ] Errors propagate; nothing is swallowed to produce a green result.
- [ ] The same request twice has the same effect (idempotency) where that matters.
- [ ] Concurrency: what happens if two of these run at once?

**Boundaries**
- [ ] No cross-module database access, no reaching past an API.
- [ ] Authorization and tenant scoping are enforced at the boundary, not in the UI.
- [ ] Public contracts (routes, schemas, events) are unchanged, or the change is intentional.

**Tests**
- [ ] The criterion is permanent, not deleted after the task.
- [ ] No test was skipped, weakened, or made order-dependent.
- [ ] The test would fail if the fix were reverted (mutate one line and check — mind the budget).

**Hygiene**
- [ ] No generated artifacts, logs, credentials, or local paths are tracked.
- [ ] No debugging output left behind.

---

## Browser evidence

For user-facing work, the criterion should drive the real UI. Three tiers:

| Tier | When | Scope | Retries |
|---|---|---|---|
| T1 target | during the loop | the one changed journey | 0 |
| T2 feature | after T1 is green | the affected area | 0 |
| T3 release | before landing | critical journeys, required browsers | limited, and failures classified |

Locator discipline:

```javascript
await page.getByRole('button', { name: 'Save invoice' }).click();   // resilient
await page.getByTestId('invoice-save').click();                     // explicit contract
await page.locator('div:nth-child(3) > span').click();              // fragile — will break silently
```

- Prefer role/label/test-id. A CSS chain that passes today proves nothing about tomorrow.
- No fixed `waitForTimeout` to paper over a race. Wait for the condition.
- A UI assertion is not a business assertion. After the click, assert the durable fact.

---

## Log discipline

- Check **both** the application log and the error log on every reproduction. One of them usually
  tells a different story than the other.
- Correlate with a request id where the stack supports one; timestamps alone lie under concurrency.
- Clear logs before a reproduction, then read them after. Pre-existing noise wastes the scan.
- Log the shape, not the payload: `count=3 keys=[a,b,c]`, never the values of a request that may
  contain a credential.

---

## The base-run proof

The single most valuable habit in this harness:

```bash
# 1. On the base commit, the criterion must FAIL
git stash && wl.py gate run --contract .ai/contracts/<task>.json   # expect non-zero
git stash pop

# 2. On the changed tree, it must PASS
wl.py gate run --contract .ai/contracts/<task>.json                # expect zero
```

One direction alone is meaningless. Both directions, recorded, is a proof.

---

## Evidence retention

| Artifact | Retention |
|---|---|
| contract | forever (committed) |
| gate log | attach to the PR or release artifact; do not commit |
| model transcript | keep for elevated/high risk; purge otherwise |
| browser trace | attach to the PR for T2/T3 runs |
| journal | machine-local, can be rotated |

Do not commit logs to grow the repository. If a log must be durable, attach it to the change record
in whatever system already stores change records.
