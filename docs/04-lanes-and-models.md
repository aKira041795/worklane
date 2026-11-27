# 04 · Lanes, models, and stop conditions

## What a lane actually is

A lane is **one contract**, **one model chain**, **bounded attempts**, and **a gate that owns the
verdict**. It is not an agent loop with a personality; it is a for-loop with a stop condition.

```
attempt = 1
while attempt <= max_attempts and now < deadline:
    prompt  = task_prompt(contract)            if attempt == 1
              repair_prompt(contract, evidence) otherwise
    rc      = run_model(prompt)                # chain fallback on quota signatures
    ok      = run_gate(contract)               # separate process, exit code only
    if ok: return PASS
    if hash(evidence) == previous_hash:  return STOPPED("repeated-failure")
    if attempt == max_attempts:          return STOPPED("attempt-limit")
    previous_hash = hash(evidence); attempt += 1
return STOPPED("wall-clock")
```

Everything that makes this safe is in the stop conditions, not in the prompt.

---

## Stop conditions, and what to do at each

| Stop | Meaning | Correct response |
|---|---|---|
| `PASS` | the gate ran the criterion and it exited 0 | review the diff; confirm it passed *for the right reason* |
| `repeated-failure` | two attempts produced the same normalised failure | escalate: a human or an architect role, with the evidence |
| `attempt-limit` | N attempts, each different, none passing | usually means the contract is wrong, not the model |
| `wall-clock` | the task is bigger than the budget | split the contract |
| `model-failed` | the CLI errored for a non-quota reason | fix the tooling; this is not a task failure |
| quota signature | provider exhausted | automatic: park and fall through the chain |

**Raising `--max-attempts` is almost always the wrong response** to a stop. If two attempts produced
identical failures, a third will produce a third. If they produced different failures, the model is
guessing — which means the contract lacks information, and more attempts will not add any.

---

## The model command contract

`--model-cmd` is a template. Exactly two substitutions:

| Placeholder | Replaced with |
|---|---|
| `{model}` | the current entry from the chain |
| `{prompt_file}` | absolute path to the generated prompt markdown |

Examples:

```bash
# a CLI that takes a prompt file
--model-cmd "myagent --model {model} --prompt-file {prompt_file}"

# a CLI that takes a prompt argument (note the shell substitution)
--model-cmd "myagent --model {model} \"\$(cat {prompt_file})\""

# a local wrapper script you control
--model-cmd "./scripts/run-agent.sh {model} {prompt_file}"
```

```powershell
# Windows
--model-cmd "myagent.exe --model {model} --prompt-file {prompt_file}"
```

Rules:

1. **The command must exit non-zero on failure.** If your CLI returns 0 after an error, the chain
   will treat that as success and the gate will then fail — wasted attempt. Fix the wrapper.
2. **The command must not commit or push.** Add the guard in the wrapper if the CLI can.
3. **The command must be non-interactive.** A prompt in a lane is a hang.

---

## Chains

```text
# tools/model-chain.txt
deepseek/deepseek-v4-flash
openai/gpt-5.6-terra
anthropic/claude-sonnet-4
```

Order by cost per unit of work. Two entries minimum.

### Why "skip, never retry"

A provider that is exhausted stays exhausted for a while. Retrying it:
- costs wall-clock time you cannot get back;
- produces no new information;
- can burn the whole attempt budget on one dead provider.

The ledger records the reset time; `available()` is fail-open (missing/unreadable = available) so a
corrupt file never stops dispatch.

### Quota signatures vs real failures

Exit status decides success. Patterns only *classify*. This distinction matters because a lane whose
job is to implement quota handling will write the word "quota" in its output — and a content-based
success check would reject correct work.

---

## Concurrency

- **One lane per working tree.** Two lanes editing one checkout produce an unattributable diff.
- Need parallel work? Use `git worktree add ../lane-b -b lane-b` and run the second lane there.
- The gate reads `.ai/runs/` relative to `WL_ROOT`; set `WL_ROOT` when running outside the cwd.

---

## Reviewing a lane result

```
1. gate PASS?                  → read .ai/runs/<task>-gate.log
2. would it have passed on base? → `git stash` and re-run the gate   (must FAIL)
3. diff inside `touches`?       → `git diff --stat`
4. anything generated/secret?   → inspect untracked files
5. tests weakened?              → diff the test files specifically
6. behaviour beyond the objective? → read the diff, not the report
```

Step 2 is the one people skip, and it is the one that catches a wrong criterion.

---

## When not to use a lane

| Situation | Use instead |
|---|---|
| a design decision, not an outcome | architect prompt, then a contract |
| security-sensitive change | a contract at `--risk=high`, and a human implementer |
| exploratory work with no known outcome | a spike branch; no gate; throw it away |
| the criterion takes > 5 minutes | split the task until it does not |
| the criterion is a human judgement | review checklist, not a lane |
