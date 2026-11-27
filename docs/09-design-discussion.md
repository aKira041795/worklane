# 09 · Design discussion — alternatives considered

This file records the arguments behind the shape of worklane, including the options that were
rejected. It exists so the next person does not have to relitigate them from scratch — and so that a
rejected option has a stated condition under which it would win.

---

## Q1 · One document, or a kit?

| Option | Strength | Weakness |
|---|---|---|
| A single `HARNESS.md` | one download, one prompt, a model can implement from it | prose cannot enforce anything |
| Only runnable tooling | enforcement is real | nobody can review *why* it behaves that way |
| **Both (chosen)** | `HARNESS.md` is self-contained; `tools/wl.py` enforces the two rules that matter | small duplication between doc and code |

**Decision:** both. The document is the contract with the reader; the code is the contract with the
machine. Duplication is acceptable when the duplicated part is a *rule*, because rules are what
drift silently.

**Would reverse if:** the tool grew past a few thousand lines — at that point the document should
link rather than restate.

---

## Q2 · Bash (like the harness this came from), or Python?

| Option | Strength | Weakness |
|---|---|---|
| bash | zero install; native on macOS/Linux; excellent for process supervision | does not run on native Windows; `date -Iseconds`, `nohup`, `notify-send` all diverge |
| PowerShell | native Windows | absent on most CI images; verbose |
| Node | ubiquitous where JS projects live | requires a runtime install and a dependency tree for `--experimental-strip-types` |
| **Python stdlib only (chosen)** | on every CI image; single file; readable as a diff; no dependency drift | needs Python 3.9+ on Windows dev boxes |

**Decision:** Python stdlib core with `.sh` / `.cmd` finders.

**Would reverse if:** the target platform lacks Python entirely. In that case, reimplement the
*format* (contract JSON + exit-code gate), not the tool — the format is the stable interface.

---

## Q3 · JSON contracts, or YAML, or TOML?

- **YAML**: friendlier to hand-edit, but a second parser and indentation-sensitive failures that
  produce confusing errors in a CI path.
- **TOML**: no nesting pain for this shape, but less familiar to JS-centric teams and no better than
  JSON here.
- **JSON (chosen)**: parseable by every language with the stdlib, and *the tool writes it*, so
  hand-editing is the exception.

**Would reverse if:** contracts start being authored by humans more often than by `wl.py`.

---

## Q4 · Should the gate retry a flaky criterion?

No.

A retry converts "this is unstable" into "this is a schedule". The harness classifies a flaky result
as a defect in the criterion, and the correct fix is inside the criterion (wait for a condition,
seed a fixture, remove a shared mutable fixture) — not in the runner.

The only place limited retries are acceptable is a release-tier browser suite, and even there the
result must be reported as `FLAKY`, never as `PASS`.

---

## Q5 · Should the lane raise `--max-attempts` when it stops?

No — and this is the single most tempting wrong move.

Two attempts producing an **identical** failure means the diagnosis is not improving. A third
attempt spends the same budget to reach the same wall. Two attempts producing **different** failures
means the model is guessing, which means the **contract lacks information**, not that the model
lacks effort. In both cases the answer is a human or an architect step, not another loop.

The right knob is the *contract*: narrower scope, a more specific criterion, or a `pass_looks_like`
that actually constrains the shape of the solution.

---

## Q6 · Embeddings for retrieval instead of text search?

Rejected for the core.

- Text search (FTS, literal patterns) costs milliseconds and zero inference.
- An embedding model in the retrieval path is another process to install, another failure mode, and
  another thing to keep warm.
- On modest hardware, local inference has been measured in *minutes* for a handful of tokens; a
  retrieval step that slow will be disabled by its users, and then it is not part of the harness.

**Would reverse if:** a repository grows past the point where a good literal query is impossible to
formulate — i.e. when the *users* start failing to name what they are looking for, not when the
tools get cleverer.

---

## Q7 · Should the harness call model APIs directly?

No. Three reasons:

1. **Credentials.** A tool that needs an API key becomes a tool that needs a key in CI, in a shell
   history, in a settings file.
2. **Provider churn.** Model names, endpoints and auth schemes change faster than the loop does.
3. **Attribution.** Shelling out to a CLI means the same command a human would run produces the same
   evidence a human would produce.

The harness only knows how to *substitute two placeholders* into a command and read an exit code.

---

## Q8 · Should evidence be committed?

| Artifact | Committed? | Reason |
|---|---|---|
| contract | **yes** | it is a decision; decisions belong in history |
| gate log | no | bulky, machine-local; attach to the change record instead |
| model transcript | no | bulky; keep only for elevated/high risk |
| journal | no | append-only operational log, regenerable in effect |

The dividing line: **commit what explains a decision; discard what only proves a run happened.**

---

## Q9 · Should a reviewer be able to edit?

No. A reviewer with `edit` will eventually edit the evidence it is reviewing, and a reviewer with
`execute` will eventually "verify" by changing the thing under test.

Tool restrictions are cheaper than vigilance, and they also keep the reviewer's output small — a
read-only reviewer returns findings, not diffs.

---

## Q10 · Why refuse `routine` risk on sensitive paths?

Because "routine" is a **claim about consequence**, and some paths have consequences that no green
criterion can cover:

- a migration that runs before the code that needs it;
- an auth check whose absence passes every test that also mocks auth;
- a payment path where a rounding defect is a legal problem, not a test failure.

The harness cannot judge the consequence, so it refuses the claim and makes a human choose the risk
level explicitly. That is a two-second interaction that prevents a category of incident.

---

## The meta-question: is this too much ceremony?

It can be, and the failure mode is real: a harness that produces procedural evidence instead of
software.

Three guards are built in:

1. **The quickstart ends with one shipped change**, not with a folder structure.
2. **Stage 4 of adoption is optional indefinitely.** Contracts + gate + lane is the whole harness.
   Skills, agents, chains and debate are refinements.
3. **The rule that justifies the rest is one sentence.** If a component does not make that sentence
   more enforceable, it does not belong.

---

## Open questions worth arguing about

| Question | Current position | What would settle it |
|---|---|---|
| Is a `pass_looks_like` sentence enough to prevent mechanism-encoding criteria? | mostly — it forces the author to state the outcome in words | a study of contracts where it passed but the criterion was still wrong |
| Should risk level change the *model* as well as the review path? | not yet; model choice is cost-driven | evidence that high-risk tasks fail more often on cheap models |
| Should the journal be signed or hash-chained? | no; the diff is the artifact that matters | a compliance requirement |
| Should the gate run in a container by default? | no; opt-in for high risk | a measured case where in-tree execution invalidated a result |
| Two-model debate: signal or theatre? | signal only at genuine forks | it surfaces a real defect in ≥1 of 20 elevated tasks, or delete it |
