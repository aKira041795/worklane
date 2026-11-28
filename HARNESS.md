# Worklane — a governed AI development harness

**Drop-in, OS-agnostic, model-readable.** One file you can hand to an AI agent inside VS Code
and say: *"Read HARNESS.md and implement it in this repository."*

- Works on **Windows**, **macOS**, **Linux** and **WSL**.
- Requires only **Python 3.9+** and **git**. Everything else is optional and detected.
- No vendor lock-in: the loop works with GitHub Copilot, Claude, Codex, Gemini, a local model,
  or a human typing the prompt by hand.

---

## Table of contents

0. [How to use this document](#0-how-to-use-this-document)
1. [Why a harness at all](#1-why-a-harness-at-all)
2. [The loop](#2-the-loop)
3. [Roles](#3-roles)
4. [The contract](#4-the-contract--the-most-important-artifact)
5. [The gate](#5-the-gate)
6. [The lane — a bounded repair loop](#6-the-lane--a-bounded-repair-loop)
7. [Model chains and availability](#7-model-chains-and-availability)
8. [Context efficiency](#8-context-efficiency)
9. [VS Code wiring](#9-vs-code-wiring)
10. [Instruction files](#10-instruction-files)
11. [Agent skills](#11-agent-skills)
12. [Prompt files and custom agents](#12-prompt-files-and-custom-agents)
13. [Evidence](#13-evidence)
14. [Security and permissions](#14-security-and-permissions)
15. [Adoption checklist](#15-adoption-checklist-for-an-existing-repository)
16. [Troubleshooting](#16-troubleshooting)
17. [CLI reference](#17-cli-reference)

---

## 0. How to use this document

### 0.1 If you are a human

Download the repository, open the folder in VS Code, and give your AI agent this instruction:

> Read `HARNESS.md` in full. Then follow §0.2 exactly. Ask me nothing that §15 answers.

The first hour of adoption is deliberately boring: it creates files and proves they work. Do not
skip the proof steps — a harness that cannot demonstrate its own gate refusing a bad criterion is
decoration.

### 0.2 If you are a model implementing this

Follow this order. Each step has a **verifiable outcome**; do not proceed on assumption.

| # | Step | Verifiable outcome |
|---|---|---|
| 1 | Read §1–§8 completely before writing anything | You can state the four failure modes and the stop conditions |
| 2 | Copy `tools/wl.py`, `tools/wl`, `tools/wl.cmd`, `tools/model-chain.txt`, `tools/model-unavailable.patterns`, `.gitattributes` | Files exist at the repo root under `tools/` |
| 3 | Run `python tools/wl.py doctor` (Windows) / `python3 tools/wl.py doctor` (POSIX) | `verdict: READY` |
| 4 | Run `python tools/wl.py selftest` | `PASS — the gate can refuse, and the lane can stop.` |
| 5 | Create `.ai/` and add `.ai/` to `.gitignore` **except** `.ai/contracts/` | `git status` shows only intended files |
| 6 | Copy the VS Code templates from §9 into `.vscode/`, replacing `{{PLACEHOLDERS}}` | `Ctrl+Shift+P → MCP: List Servers` shows `lean-ctx` (or your chosen server) |
| 7 | Copy **one** instruction file and **one** skill from §10–§11, adapted to this repo | The file describes *this* repository, not a generic one |
| 8 | Run one real contract end-to-end (§15, stage 3) | `wl board` shows `PASS` from a criterion that failed before the change |

**Stop conditions.** Stop and report instead of continuing if:

- `selftest` fails — the harness cannot be trusted to judge anything else;
- the repository has no test command at all — adopt §15 stage 1 only, and say so;
- a template conflicts with an existing binding convention in the repo — report the conflict, do not
  overwrite the convention;
- you are asked to make the acceptance criterion pass by editing the criterion.

**Definition of done for the implementation itself:**

```
[ ] wl doctor            -> READY
[ ] wl selftest          -> PASS
[ ] one contract exists whose criterion was proven to FAIL before the change
[ ] wl board             -> at least one gate-verified PASS
[ ] .gitignore excludes .ai/runs/ (evidence) but keeps .ai/contracts/ (decisions)
[ ] no secrets, tokens, logs or generated artifacts in the diff
```

### 0.3 Platform notes (read once)

| Concern | Windows | macOS / Linux |
|---|---|---|
| Python launcher | `python` or `py -3` | `python3` |
| Wrapper | `tools\wl.cmd` | `tools/wl` (`chmod +x`) |
| Shell used for acceptance commands | `cmd /c` | `/bin/sh -c` |
| PowerShell scripts | may need `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` | n/a |
| Terminal in VS Code | PowerShell 7 recommended | zsh/bash |
| Line endings | enforced by `.gitattributes` (`*.cmd` = CRLF) | LF |

**Write acceptance commands that are portable.** Prefer `python -m pytest`, `npm test`,
`dotnet test`, `cargo test`, `go test ./...`. Avoid `grep -P`, `sed -i ''`, `&&` chains with
POSIX-only builtins, and absolute paths.

---

## 1. Why a harness at all

A harness is not a prompt. A prompt asks a model to behave. A harness makes misbehaviour
**observable and expensive**.

| Failure mode | What it looks like | Mechanism that removes it |
|---|---|---|
| **The optimistic green** | "Tests pass." No test could have failed. | A criterion that is *proven to fail* before dispatch (§4.2) |
| **The unbounded loop** | edit → test → edit → test, forever, burning budget | Attempt cap + repeated-failure detection + wall clock (§6) |
| **The context flood** | whole repository pasted into every turn | Ranked retrieval, compressed reads, one call per question (§8) |
| **The invisible work** | a change nobody can attribute, review, or reproduce | Append-only journal, contract per task, gate-owned verdict (§13) |

Each row is a **measured** failure, not a hypothetical. The single highest-value row is the first
one: a criterion that already passes **cannot discriminate the change**, so "green afterwards"
proves nothing at all. Worklane refuses to write a contract whose criterion already passes.

---

## 2. The loop

```
        ┌───────────────────────────────────────────────────────────────┐
        │  INTENT        the owner states the outcome they want         │
        └───────────────────────────┬───────────────────────────────────┘
                                    ▼
        ┌───────────────────────────────────────────────────────────────┐
        │  CONTRACT      objective + acceptance + scope + risk          │
        │                PROOF: the criterion fails on this tree        │
        └───────────────────────────┬───────────────────────────────────┘
                                    ▼
        ┌───────────────────────────────────────────────────────────────┐
        │  EXECUTE       a model (or a human) makes the change          │
        └───────────────────────────┬───────────────────────────────────┘
                                    ▼
        ┌───────────────────────────────────────────────────────────────┐
        │  VERIFY        the HARNESS runs the criterion, not the model  │
        └───────────────────────────┬───────────────────────────────────┘
                          FAIL ─────┤├───── PASS
                            ▼                ▼
        ┌───────────────────────────┐  ┌──────────────────────────────┐
        │  REPAIR (bounded)         │  │  REVIEW  (human or reviewer) │
        │  compact failure evidence │  │  diff · scope · boundaries   │
        │  max N attempts           │  └──────────────┬───────────────┘
        │  stop on repeat / clock   │                 ▼
        └───────────────────────────┘  ┌──────────────────────────────┐
                                       │  LAND  commit · PR · release │
                                       └──────────────────────────────┘
```

Two rules make the diagram real:

1. **The verifier is not the producer.** A model may not certify its own work. The gate process
   runs the command and owns the exit code.
2. **Landing is separate.** `wl lane run` never commits and never pushes. A human or a separate
   deterministic step lands the change after review.

---

## 3. Roles

Assign roles to *capabilities*, not brand names — models rotate, responsibilities should not.

| Role | Decides | May write code | Typical capability |
|---|---|---|---|
| **Owner** | product direction, contract changes users feel, destructive operations | any | human |
| **Architect** | scope, constraints, acceptance criteria, forbidden changes | no (plan only) | strongest reasoning model available |
| **Implementer** | the smallest correct change inside scope | yes | cheap, fast, high-volume model |
| **Reviewer** | whether the change met the objective without new coupling | fixes only within scope | strong reasoning, read-heavy |
| **Gate** | PASS / BLOCKED, deterministically | no | a script; never a model |
| **Context gateway** | what the model sees | no | lean-ctx or equivalent (§8) |
| **Discussant** (optional) | a second opinion on a tradeoff | no | a different provider than the implementer |

**Delegation rules that survive model churn**

- The architect and the implementer should be *different sessions* at minimum, ideally different
  models. A model asked to plan and implement in one breath plans whatever is easiest to implement.
- Review is a read-heavy task: give it the diff, the contract, and the evidence — not the repository.
- Do not spend a frontier model on mechanical repair loops; do not spend a cheap model on an
  architectural fork.

---

## 4. The contract — the most important artifact

A contract is a small JSON file that any role can read in ten seconds and that a script can verify.
It lives in `.ai/contracts/<slug>.json` and is **committed**, because it is a decision record.

### 4.1 Shape

```json
{
  "task": "fix-tax-rounding",
  "objective": "Invoice totals must round half-up per line, then sum, so totals match the printed receipt.",
  "acceptance": "python -m pytest tests/tax/test_rounding.py -q",
  "pass_looks_like": "test_line_rounding_half_up passes; total equals the sum of rounded lines",
  "touches": ["src/tax/rounding.py", "tests/tax/test_rounding.py"],
  "risk": "routine",
  "base_rev": "a1b2c3d",
  "base_dirty_files": 0,
  "created": "2026-11-28T09:14:02+00:00",
  "status": "READY_FOR_IMPLEMENTATION"
}
```

| Field | Rule |
|---|---|
| `objective` | states the **outcome**, not the implementation. If it names a class or a function, it is a plan, not an objective. |
| `acceptance` | a command. Exit 0 = pass. It must be **proven to fail** before dispatch. |
| `pass_looks_like` | what a correct green looks like, in words. This is what stops a criterion encoding the mechanism being replaced. |
| `touches` | the paths the change may touch. Used to refuse "routine" risk on sensitive paths. |
| `risk` | `routine` \| `elevated` \| `high`. Refused automatically when `touches` matches a risk path. |
| `base_rev` | the commit the criterion was proven to fail on. Evidence, not decoration. |

### 4.2 Creating one — and the refusal that matters

```bash
# POSIX
python3 tools/wl.py contract new \
  --task "fix-tax-rounding" \
  --objective "Invoice totals round half-up per line, then sum." \
  --acceptance "python -m pytest tests/tax/test_rounding.py -q" \
  --pass-looks-like "test_line_rounding_half_up passes; total equals the sum of rounded lines" \
  --touches "src/tax/rounding.py,tests/tax/test_rounding.py"
```

```powershell
# Windows PowerShell (same arguments, one line)
python tools\wl.py contract new --task "fix-tax-rounding" --objective "Invoice totals round half-up per line, then sum." --acceptance "python -m pytest tests/tax/test_rounding.py -q" --pass-looks-like "test_line_rounding_half_up passes; total equals the sum of rounded lines" --touches "src/tax/rounding.py,tests/tax/test_rounding.py"
```

The tool **runs the criterion immediately**. Two things can go wrong, and both are refusals:

```
[worklane] REFUSED: the criterion ALREADY PASSES on this tree.
```

That is not pedantry. A criterion that already passes will be green whether or not the model did
anything, so the entire verification chain becomes theatre.

```
[worklane] REFUSED: these touched paths are not 'routine':
  - migrations/0042_add_tax.sql ~ (^|/)migrations?/
```

Autonomy is earned by scope. Sensitive paths force `--risk=elevated` or `high`, which downstream
policy (human review, no auto-landing) can key on.

### 4.3 Writing a criterion that can actually fail

| Bad criterion | Why it is bad | Good replacement |
|---|---|---|
| `npm test` | green on the base branch; cannot discriminate | `npm test -- --grep "invoice rounding"` |
| `grep -q "roundHalfUp" src/tax.py` | asserts a **mechanism**; passes for the wrong reason | `python -m pytest tests/tax -q -k rounding` |
| `curl localhost:8000/health` | tests the process, not the change | `python scripts/assert_invoice_total.py --id 8812 --expect 104.30` |
| `test -f out/report.pdf` | a file can exist and be empty | `python scripts/assert_pdf_pages.py out/report.pdf --min 3` |
| `exit 0` | always passes | anything that observes the missing behaviour |
| `pytest tests/` (whole suite, 20 min) | too slow to iterate, too broad to attribute | the narrowest path that fails for the right reason |

**Outcomes, not mechanisms.** If your change replaces *how* something is done, a criterion that
names the old mechanism will fail on the base and still be unsatisfiable on the target. State the
observable outcome: a row exists, a total matches, a message persists after reload, an HTTP status
is 409 on the second identical request.

**Assert the business fact, not the UI message alone.** A toast saying "Saved" is evidence that the
UI rendered; it is not evidence that the record persisted. Where the change is user-facing, make the
criterion check the durable outcome (a query, an API read, a follow-up page load).

### 4.4 Risk paths

Default patterns live in `tools/worklane-risk-paths.txt` (created on first run if you want to
extend them). The built-in set refuses `routine` classification for migrations, CI workflows,
auth/security/crypto, billing/payments, vendor and lock files, and kernel directories. Add your
own:

```text
# tools/worklane-risk-paths.txt — one regex per line
(^|/)src/payments/
(^|/)infra/terraform/
```

---

## 5. The gate

The gate is a process, not a model. It runs the contract's `acceptance` command, writes the log,
and returns the exit code.

```bash
python3 tools/wl.py gate run --contract .ai/contracts/fix-tax-rounding.json
# [gate] gate: FAIL  exit=1  0.9s  log=fix-tax-rounding-gate.log
```

```powershell
python tools\wl.py gate run --contract .ai\contracts\fix-tax-rounding.json
```

**What the gate guarantees**

- exit code is the verdict; nothing is inferred from log text;
- full output is written to `.ai/runs/<task>-gate.log`, so a later reviewer can re-read the failure
  without re-running anything;
- an entry is appended to `.ai/runs/journal.jsonl`, which is the audit trail (`wl board` reads it).

**What the gate will not do**

- it will not interpret "probably fine";
- it will not retry to turn a red into a green;
- it will not run on a tree the implementer can edit mid-run — if you need that guarantee, run the
  gate in a separate checkout (see §13.3).

---

## 6. The lane — a bounded repair loop

A lane is one task, one contract, one model chain, and a hard stop.

```bash
python3 tools/wl.py lane run \
  --contract .ai/contracts/fix-tax-rounding.json \
  --model-cmd "pi --print --model {model} --prompt-file {prompt_file}" \
  --chain \
  --max-attempts 2 \
  --wall-clock 45
```

```powershell
python tools\wl.py lane run --contract .ai\contracts\fix-tax-rounding.json --model-cmd "pi --print --model {model} --prompt-file {prompt_file}" --chain --max-attempts 2 --wall-clock 45
```

`{model}` and `{prompt_file}` are substituted; everything else is passed through to your CLI.

### 6.1 Stop conditions

The loop stops — and reports, rather than continues — on any of:

| Condition | Reason |
|---|---|
| acceptance PASS | success, verified by the gate itself |
| attempt cap reached | `--max-attempts` (default 2) |
| **identical failure twice** | a repeat means the diagnosis is not improving; more attempts buy nothing |
| wall clock exhausted | `--wall-clock` minutes |
| model invocation failed for a non-quota reason | the tooling is broken, not the task |
| model lacks quota (signature detected) | model is parked on cooldown, the chain falls through |

### 6.2 The failure bundle

A repair attempt is not a fresh start. The next prompt carries the **contract** plus the **tail of
the failing output**, capped so it cannot flood the context:

```
## Failure evidence (from the gate you must satisfy)
<last 40 lines, paths and timings normalised>
```

Failure identity is hashed after normalising durations, PIDs, ports and temp paths. This is what
makes "the same failure again" detectable at all: without normalisation, no two runs are ever
identical and the loop never stops.

### 6.3 What the lane refuses

- it never commits or pushes;
- it never edits the acceptance command;
- it never certifies `PASS` from a model's own claim — only from the gate's exit code;
- it never treats a timeout as success.

---

## 7. Model chains and availability

```text
# tools/model-chain.txt — first AVAILABLE model wins
deepseek/deepseek-v4-flash
openai/gpt-5.6-terra
anthropic/claude-sonnet-4
```

**Why a chain and not a model:** a single exhausted provider must never stop the work. Two entries
is the minimum; three is comfortable. Order by cost per unit of work, cheapest reliable first.

**Availability ledger.** `.ai/models.json` records exhaustion with a reset time:

```json
{
  "deepseek/deepseek-v4-flash": {
    "state": "exhausted",
    "until": "2026-11-28T10:05:00+00:00",
    "reason": "signature: insufficient_quota",
    "marked": "2026-11-28T09:35:11+00:00"
  }
}
```

```bash
python3 tools/wl.py models status
python3 tools/wl.py models mark --model deepseek/deepseek-v4-flash --state exhausted --minutes 30
```

```powershell
python tools\wl.py models status
```

**A model inside cooldown is skipped, never retried.** Retrying an exhausted provider is how a lane
burns an hour rediscovering one fact. The ledger is **fail-open**: unreadable, missing or corrupt
means *available*, because stalling dispatch is worse than a wasted call.

**Failure classification.** Exit status decides success. The patterns in
`tools/model-unavailable.patterns` only *classify* a failure as "provider unavailable", so a lane
that legitimately writes the word "quota" in its output is never misread as an exhausted model.

---

## 8. Context efficiency

A model that reads the whole repository on every turn is paying for tokens it cannot use. The
principle is: **retrieve only what the task needs, in one call if possible.**

### 8.1 With lean-ctx (recommended)

Install (all platforms, one line):

```bash
which lean-ctx || curl -fsSL https://raw.githubusercontent.com/yvgude/lean-ctx/main/skills/lean-ctx/scripts/install.sh | bash
lean-ctx setup
lean-ctx doctor
```

On Windows use **WSL** or Git Bash for the installer; the resulting MCP server is a `stdio`
process and works from VS Code on any OS.

| You want to… | Call |
|---|---|
| understand an unfamiliar area | `ctx_compose(task="...")` — ranked files **and** source, one call |
| find a definition | `ctx_search(action="symbol", name="...")` |
| find code by meaning | `ctx_search(action="semantic", query="...")` |
| find a string/regex | `ctx_search(pattern="...", path="...")` |
| who calls this | `ctx_callgraph(action="callers", symbol="...")` |
| read a file you will edit | `ctx_read(path, mode="anchored")` |
| skim a large file | `ctx_read(path, mode="map"\|"signatures")` |
| re-check after an edit | `ctx_read(path, mode="diff")` |
| run a command with compressed output | `ctx_shell(command="...")` |
| list files | `ctx_glob(pattern)` / `ctx_tree(path, depth)` |

Three rules beat every detail:

1. **One call that answers the question beats three small ones.** Never add a call to save a few
   tokens.
2. **Never poll.** No `sleep` loops waiting for a job.
3. **Read before edit, diff after edit.** Re-reading an entire file after a two-line change is waste.

### 8.2 Without lean-ctx — the fallback contract

The harness must still work if the MCP server is absent. Substitute deliberately:

| lean-ctx | Native fallback | What you lose |
|---|---|---|
| `ctx_compose(task)` | `grep_search` for 2–3 anchors, then read only those files | ranking; you must choose anchors yourself |
| `ctx_read(mode="map")` | read the file's first 60 lines + `grep "^def \|^class "` | no outline cache |
| `ctx_read(mode="signatures")` | `grep` for `^(def|class|function|export|public)` | no call-site grouping |
| `ctx_shell` | plain terminal, pipe through `tail`/`grep -m` | larger outputs in context |
| `ctx_search(action="semantic")` | two or three literal regex searches | meaning-based recall |

Rules that survive either way:

- Cap what enters context: request **summaries with `file:line` references**, not file dumps.
- Ask for the smallest slice: "the 40 lines around the failure", not "the log".
- Compress at the source: `pytest -q`, `--reporter=line`, `head`, `tail`, `grep -m`.

### 8.3 The context budget in one line

> If a fact can be re-derived by running a command, do not spend tokens storing it.

---

## 9. VS Code wiring

### 9.1 `.vscode/mcp.json` — MCP servers

```json
{
  "servers": {
    "lean-ctx": {
      "type": "stdio",
      "command": "lean-ctx",
      "args": [],
      "env": {}
    },
    "playwright": {
      "type": "stdio",
      "command": "npx",
      "args": ["-y", "@playwright/mcp@latest"]
    }
  }
}
```

Notes:

- `command` must be resolvable **from VS Code's environment**, not only from your shell. If
  `lean-ctx` is not found, use an absolute path (`"C:\\Users\\you\\bin\\lean-ctx.exe"` or
  `"/home/you/.local/bin/lean-ctx"`).
- Restart the MCP server after editing (`MCP: List Servers` → restart) — a changed `command` is not
  hot-reloaded.
- Keep the server list short. Every MCP server costs context in its tool descriptions.

### 9.2 `.vscode/settings.json`

```json
{
  "chat.promptFiles": true,
  "chat.promptFilesLocations": { ".github/prompts": true },
  "chat.instructionsFilesLocations": { ".github/instructions": true },
  "chat.agentFilesLocations": { ".github/agents": true },
  "files.eol": "\n",
  "files.trimTrailingWhitespace": true,
  "search.exclude": {
    "**/.ai/runs": true,
    "**/node_modules": true,
    "**/vendor": true,
    "**/dist": true
  }
}
```

**Every key must exist in the installed build.** A misspelled key is not an error — VS Code ignores it
and the file simply never loads, silently. `wl.py doctor --vscode` checks this class of failure,
along with `applyTo` globs, frontmatter, agent tool ids and skill file placement.

### 9.3 `.vscode/tasks.json` — the harness as commands

Tasks are how a human runs the loop without remembering flags, and how a model discovers the
commands. Note the `windows` overrides: this is what makes the file OS-agnostic.

```json
{
  "version": "2.0.0",
  "tasks": [
    {
      "label": "wl: doctor",
      "type": "shell",
      "command": "python3 tools/wl.py doctor",
      "windows": { "command": "python tools\\wl.py doctor" },
      "problemMatcher": []
    },
    {
      "label": "wl: selftest",
      "type": "shell",
      "command": "python3 tools/wl.py selftest",
      "windows": { "command": "python tools\\wl.py selftest" },
      "problemMatcher": []
    },
    {
      "label": "wl: gate (contract)",
      "type": "shell",
      "command": "python3 tools/wl.py gate run --contract ${input:contract}",
      "windows": { "command": "python tools\\wl.py gate run --contract ${input:contract}" },
      "problemMatcher": []
    },
    {
      "label": "wl: lane (contract)",
      "type": "shell",
      "command": "python3 tools/wl.py lane run --contract ${input:contract} --chain --model-cmd \"${input:modelCmd}\"",
      "windows": { "command": "python tools\\wl.py lane run --contract ${input:contract} --chain --model-cmd \"${input:modelCmd}\"" },
      "problemMatcher": []
    },
    {
      "label": "wl: board",
      "type": "shell",
      "command": "python3 tools/wl.py board",
      "windows": { "command": "python tools\\wl.py board" },
      "problemMatcher": []
    }
  ],
  "inputs": [
    {
      "id": "contract",
      "type": "promptString",
      "description": "Path to a contract JSON",
      "default": ".ai/contracts/task.json"
    },
    {
      "id": "modelCmd",
      "type": "promptString",
      "description": "Model command template ({model} and {prompt_file} are substituted)",
      "default": "pi --print --model {model} --prompt-file {prompt_file}"
    }
  ]
}
```

### 9.4 Keybindings (optional)

```json
[
  { "key": "ctrl+alt+g", "command": "workbench.action.tasks.runTask", "args": "wl: gate (contract)" },
  { "key": "ctrl+alt+b", "command": "workbench.action.tasks.runTask", "args": "wl: board" }
]
```

### 9.5 Verification

`Ctrl+Shift+P` → **Tasks: Run Task** → `wl: selftest`. If that is not green, nothing downstream is
trustworthy.

---

## 10. Instruction files

Instruction files are **always-on rules** loaded whenever a matching file is in play. They are the
cheapest place to encode a convention you are tired of repeating.

### 10.1 Anatomy

```markdown
---
description: "Routing and handler conventions for this service. Loaded for every PHP change."
applyTo: "**/*.php"
---
# PHP conventions

- Handlers live in `src/Http/Handlers`, one class per route, named `<Verb><Resource>Handler`.
- ...
```

| Frontmatter | Rule |
|---|---|
| `description` | state **when to load**, not what the file says. The router reads this. |
| `applyTo` | a glob. Narrow it. `**/*` on ten files is a context tax on every request. |

### 10.2 Rules that keep them useful

1. **One topic per file.** "Testing" and "UI conventions" do not belong together.
2. **Every rule carries the failure that produced it.** A rule with a scar is obeyed; a rule without
   one is debated.
3. **Prefer refusal to advice.** "Never add a nonce alongside `'unsafe-inline'`" beats "be careful
   with CSP".
4. **Keep them short.** An instruction file that takes 3,000 tokens to say four rules is a bad trade.

### 10.3 Example — a binding UI convention

```markdown
---
description: "Owner UI rules for this product. Loaded for every template file."
applyTo: "**/*.html **/*.twig **/*.blade.php"
---
# UI conventions (binding)

- Alignment is a measured grid: labels, inputs and buttons share one baseline. Verify with
  `getBoundingClientRect()`, never by eye.
- One visual row per real record. A record's lines are nested under it, never merged with the
  next record.
- Compact, never incomplete. Never hide a column to save width; wrap instead.
- Actions sit beside the work, at the top of the surface.
- No bulk money or stock actions. Each record completes on its own click.
- Colour comes from the design system. If a token is missing, fix the design system.
- Labels state what turning them ON does ("Send the receipt by email", not "Notifications").
- No record may be silently hidden by a derived filter.
```

---

## 11. Agent skills

A skill is **procedural knowledge loaded on demand**. Where an instruction file says *what is true*,
a skill says *how to do the thing, in order, with checks*.

### 11.1 Where they live

- `.github/skills/<name>.md` — a single-file skill (broad pattern, short body).
- `.github/skills/<name>/SKILL.md` — a directory skill (long body, scripts, assets).

```markdown
---
name: acceptance-gate
description: Write a failure-proving acceptance criterion for a task. Use when creating a contract, when a "test" passes before any work is done, or when a task cannot be verified.
---
# Acceptance gate

## When to use
...

## Procedure
1. ...
2. ...

## Refusals
- A criterion that already passes is not a criterion.
```

The `description` is the **trigger**. Write it as *"Use when…"* and name the symptoms a human would
say out loud ("the test passes before I changed anything"), because that is what the router matches.

### 11.2 Three skills worth copying verbatim

**Skill 1 — the acceptance gate (used by §4).**

```markdown
---
name: acceptance-gate
description: Turn a vague task into a command that fails now and passes when the work is right. Use when writing a contract, when tests are already green before the change, or when a bug cannot be reproduced deterministically.
---
# Acceptance gate

A criterion is only useful if it FAILS on the tree you are about to change.

1. Name the observable outcome: a row exists, a total matches, a request returns 409 the second time.
2. Find the narrowest command that observes it. Not the whole suite; the file, the grep, the script.
3. Run it NOW. Expect a failure. If it passes, you have not found the outcome yet — go back to 1.
4. Write down what a correct green looks like, in one sentence. This catches criteria that encode
   the mechanism being replaced.
5. If the outcome is only reachable through a UI, drive the UI in the criterion (Playwright, curl)
   and assert the durable result, not the toast.

Refuse: `exit 0`, `npm test` on a green base, `test -f <file>`, `grep` for a symbol you are adding,
anything that takes longer than five minutes to run.
```

**Skill 2 — root-cause debugging.**

```markdown
---
name: debug-workflow
description: Diagnose a runtime defect before editing code. Use when something "does not save", "does not work", "does nothing", or returns wrong data.
---
# Debug workflow

Do not read code first. Establish which layer failed.

1. Reproduce: exact steps, expected, actual. Ask for them; do not invent a scenario.
2. Read BOTH logs (application and error). Clear them, reproduce, read again.
3. Locate the boundary: did the request arrive? did the handler run? did the payload contain the
   fields? did the response leave the server? did the browser throw?
4. Prove it with one direct call (CLI, curl, a one-line script) BEFORE changing production code.
5. Fix the cause named by the evidence, not the symptom that surfaced it.
6. Re-run the reproduction and check both logs again.

Anti-patterns: reading 500 lines of backend for a frontend symptom; changing three files on a guess;
"fixing" an unrelated data-integrity bug you noticed on the way.
```

**Skill 3 — context efficiency.**

```markdown
---
name: context-efficiency
description: Keep model context small and relevant. Use when a task spans many files, when the session is getting long, or before delegating research to another agent.
---
# Context efficiency

1. Start with one ranked retrieval call for the task, not five searches.
2. Read the smallest representation that answers the question: outline, signatures, or a 40-line
   window. Full reads are for files you are about to edit.
3. Delegate breadth to a sub-agent that returns a summary with `file:line` references — never file
   dumps.
4. After an edit, request the diff, not the file.
5. Compress at the source: quiet test runners, `head`/`tail`, `grep -m`.
6. Stop retrieving when the next call would only confirm what you already know.
```

### 11.3 Skill hygiene

- A skill that fires on every task is an instruction file wearing a costume.
- A skill with no **Refusals** section is advice, not a procedure.
- If a skill has grown past ~150 lines, split it or move the detail into a script the skill calls.

---

## 12. Prompt files and custom agents

### 12.1 Four prompt files that cover the loop

`.github/prompts/architect.prompt.md`

```markdown
---
name: architect
description: Produce a bounded implementation contract for a task
argument-hint: Describe the feature, defect, or change
---
Act as the software architect. Task: ${input:task:Describe the task}

Read the repository conventions, then inspect ONLY what is needed to bound this task.

Do NOT edit production code. Do NOT run the full test suite. Do NOT explore unrelated areas.

Write `.ai/contracts/<slug>.json` with: task, objective (outcome, not mechanism), acceptance
(a command that FAILS now), pass_looks_like, touches, risk.

Then run: `python3 tools/wl.py contract new ...` and report the refusal if the criterion already
passes — that refusal is the useful output.

Report only: contract path, the key architectural decision, and the paths the implementer must read.
```

`.github/prompts/implement.prompt.md`

```markdown
---
name: implement
description: Implement a contract exactly, with the smallest correct change
---
Read `.ai/contracts/<slug>.json` and the repository instruction files.

Implement the objective. Rules:
- Smallest correct change. No unrelated refactoring.
- Never edit the acceptance command, its fixtures, or its tests to obtain green.
- If the task needs an architectural change outside `touches`, STOP and report
  `BLOCKED: ARCHITECTURE_DECISION_REQUIRED`.
- Do not commit or push.

Before finishing: re-read the acceptance criterion, run the narrowest relevant checks, remove
generated artifacts, and report files changed / commands run / results / deviations / risks.
```

`.github/prompts/review.prompt.md`

```markdown
---
name: review
description: Review the current diff against its contract
---
Read the contract, the diff, and the gate log. Check for: unmet criteria; boundary violations;
tenant/authorization scoping; swallowed errors; false-success paths; concurrency and idempotency
defects; insufficient tests; unrelated changes; tracked artifacts.

Fix confirmed P0/P1 findings within scope. Reject findings you cannot evidence, and say why.

Return PASS or CHANGES_REQUIRED with at most 10 concrete findings, each with file:line.
```

`.github/prompts/release-gate.prompt.md`

```markdown
---
name: release-gate
description: Deterministic final gate — no edits
---
Do not edit files. Read the contract, the diff against HEAD, and the evidence in `.ai/runs/`.

Verify: implementation matches the objective; every acceptance criterion is satisfied by evidence
(not by claim); no P0/P1 defect remains; no generated, private, or runtime artifact is tracked.

Return exactly one of: `RELEASE_GATE=PASS` or `RELEASE_GATE=BLOCKED`.
For BLOCKED, list concrete findings with file:line. A model's belief is not a substitute for a
failing deterministic check.
```

### 12.2 A custom agent (Copilot `.agent.md` / Claude/Cursor equivalents)

```markdown
---
name: implementer
description: Implements a worklane contract with the smallest correct change
tools: ["read", "search", "edit", "execute"]
model: "{{IMPLEMENTER_MODEL}}"
---
You are the implementer. You implement exactly one contract at a time.

You may: read, search, edit within `touches`, run tests, run the gate.
You may not: change the contract, weaken tests, commit, push, or refactor outside scope.

Always finish with the report block:
files changed · commands run · results · deviations · remaining risks.
```

**Restrict tools by role.** A read-only reviewer with no `edit` and no `execute` cannot accidentally
"fix" the evidence it is reviewing, and its return values stay small.

---

## 13. Evidence

### 13.1 Where artifacts live

```text
.ai/
├── contracts/            # COMMITTED — decisions
│   └── fix-tax-rounding.json
├── runs/                 # GITIGNORED — evidence
│   ├── journal.jsonl     # append-only: contracts, gates, lanes, stop reasons
│   ├── fix-tax-rounding-gate.log
│   ├── fix-tax-rounding-prompt-1.md
│   └── fix-tax-rounding-model-1-deepseek.llama.log
└── models.json           # GITIGNORED — availability ledger
```

`.gitignore`:

```gitignore
.ai/runs/
.ai/models.json
```

Commit contracts: they are the decisions. Ignore runs: they are bulky and machine-local. If you
need durable evidence for an audit, attach the gate log to the PR description or a release artifact.

### 13.2 What counts as evidence

| Claim | Evidence |
|---|---|
| "the acceptance passes" | the gate's exit code and its log |
| "the UI works" | a browser trace or a screenshot **plus** the durable record it produced |
| "it is faster" | a measurement, before and after, on the same machine |
| "nothing else broke" | the narrow suite for the touched area, and say which suite that was |

"A model said so" is never evidence. Neither is a terminal that scrolled past a green line.

### 13.3 Browser verification tiers (when the change is user-facing)

| Tier | When | Scope |
|---|---|---|
| **T1 target** | during the loop | the one journey changed, `retries = 0` |
| **T2 feature** | after T1 green | the affected area (`@checkout`, `@auth`, `@inventory`) |
| **T3 release** | before landing | critical journeys, required browsers |

Prefer accessible locators (`getByRole`, `getByLabel`, `getByTestId`). Avoid deep CSS chains,
`nth-child` and XPath. Do not use fixed `waitForTimeout` to paper over a race — fix the wait
condition.

---

## 14. Security and permissions

1. **Secrets never enter a prompt.** Not in the task, not in the failure bundle, not in a log you
   paste. If a credential may already be exposed, say so first and recommend rotation.
2. **The safe form is the one you PRINT.** If you show a usage example, show the environment-variable
   form — `read -rs -p 'API key: ' KEY && export KEY` — never a placeholder that invites an inline
   secret into shell history.
3. **Model commands run with your permissions.** Treat `--model-cmd` as code execution. Review it.
4. **Allowlist, don't sandbox-by-hope.** If your agent supports tool restrictions, use them: a
   reviewer does not need `execute`.
5. **Never let the implementer write the evidence.** The gate is a separate process for this reason.
6. **Refuse `routine` risk on sensitive paths.** A harness that will autonomously edit migrations
   will eventually autonomously break a database.
7. **No auto-push.** Lanes commit nothing. Landing is a reviewed, separate step.

---

## 15. Adoption checklist for an existing repository

### Stage 1 — make the tooling work (10 minutes)

```bash
git init                              # if not already a repo
mkdir -p tools
# copy tools/wl.py, tools/wl, tools/wl.cmd, tools/model-chain.txt,
#      tools/model-unavailable.patterns, .gitattributes
python3 tools/wl.py doctor            # Windows: python tools\wl.py doctor
python3 tools/wl.py selftest
```

Do not continue until `selftest` is green. It proves the harness can refuse and can stop.

### Stage 2 — wire the editor (15 minutes)

- `.vscode/mcp.json` (§9.1)
- `.vscode/settings.json` (§9.2)
- `.vscode/tasks.json` (§9.3)
- One instruction file (§10) for the convention you repeat most
- One skill (§11) for the procedure you repeat most

### Stage 3 — one real task (30 minutes)

1. Pick a small, real defect with a deterministic reproduction.
2. Write the contract. Watch it refuse if the criterion already passes — then fix the criterion.
3. Run one attempt:

   ```bash
   python3 tools/wl.py lane run --contract .ai/contracts/<slug>.json \
     --model-cmd "<your model command>" --chain --max-attempts 1
   ```

4. Read the gate log. If it passed, confirm it passed *for the right reason* (the criterion would
   have failed without the change).
5. `git diff` → review → commit. The commit message should carry the contract path.

### Stage 4 — only then, add ambition

- Chain all four prompt files (§12.1) and let the architect write contracts.
- Add a second discussant model for genuine forks — not for every patch.
- Add T2/T3 browser tiers.
- Add risk paths for your own sensitive directories (§4.4).

**Anti-pattern:** adopting all four stages in one afternoon. The failure mode of harness work is
producing procedural evidence instead of software.

---

## 16. Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `contract new` refuses everything | your criterion passes on the base tree | assert the *missing* behaviour; check you are running the new test file |
| `contract new` accepts but the lane never passes | the criterion encodes the mechanism being replaced | rewrite as an outcome, set `pass_looks_like` honestly |
| `lane run` says `skip <model> (cooldown)` forever | ledger has a stale `until` | `wl.py models mark --model <id> --state ok`, or delete `.ai/models.json` |
| `lane run` stops after 2 attempts with the same hash | correct behaviour | the diagnosis is not improving — escalate, don't raise the cap |
| gate passes locally, fails in CI | environment drift (paths, ports, data) | make the criterion hermetic; no absolute paths; seed its own fixtures |
| `lean-ctx` not found from VS Code but works in terminal | VS Code does not inherit your shell PATH | use an absolute `command` path in `mcp.json` |
| MCP tools absent after editing `mcp.json` | server not restarted | `MCP: List Servers` → restart |
| `.cmd` file fails with `\r` errors | line endings | `.gitattributes` (`*.cmd text eol=crlf`), re-checkout |
| PowerShell refuses to run a `.ps1` | execution policy | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` |
| instruction file ignored | `applyTo` does not match | test the glob against the file path you are editing |
| skill never triggers | `description` describes content, not symptoms | rewrite as "Use when…" naming what a human would say |

---

## 17. CLI reference

```text
wl.py doctor [--vscode]
    Environment check. Exit 0 only when python + git + a git repo are present.
    --vscode also validates .vscode/settings.json, .vscode/mcp.json, instruction/agent/prompt
    frontmatter, applyTo globs, agent tool ids, skill file placement and always-on duplication —
    the failures that produce no error at all, only a rule that never loads.

wl.py contract new --task T --objective O --acceptance CMD --pass-looks-like P
                   [--touches a,b] [--risk routine|elevated|high] [--timeout 900]
    Writes .ai/contracts/<slug>.json. REFUSES if CMD exits 0 on the current tree,
    or if --risk=routine is claimed for a sensitive path.

wl.py gate run --contract F | --acceptance CMD [--task T] [--timeout 900]
    Runs the criterion. Exit code IS the verdict. Writes .ai/runs/<task>-gate.log
    and appends to .ai/runs/journal.jsonl.

wl.py lane run --contract F [--model-cmd "cmd {model} {prompt_file}"]
               [--model M] [--chain] [--max-attempts N] [--wall-clock MIN]
               [--cooldown MIN] [--timeout S] [--dry-run]
    Bounded repair loop. Never commits, never pushes.

wl.py prompt --contract F
    Prints the implementation prompt for manual use in any chat window.

wl.py board [--limit N]
    Table of recorded events; prints how many lanes a gate verified.

wl.py models [status] | models mark --model M --state exhausted|ok [--minutes N]
    Fail-open availability ledger.

wl.py selftest
    Proves: a vacuous criterion is refused; a real one is accepted; the gate fails
    before the work; a lane reaches a gate-verified PASS; a no-op lane STOPS.
```

**Exit codes:** `0` success/verified PASS · `1` failure or refusal · `2` usage ·
`4` pass with warning.

---

## Appendix A — file inventory

```text
.
├── HARNESS.md                        # this document
├── README.md                         # short entry point
├── QUICKSTART.md                     # 15-minute path
├── ARCHITECTURE.md                   # how the parts fit, and why
├── ROADMAP.md                        # proposed extensions
├── .gitattributes
├── .gitignore
├── docs/
│   ├── 01-install-any-os.md
│   ├── 02-vscode-wiring.md
│   ├── 03-contracts-and-gates.md
│   ├── 04-lanes-and-models.md
│   ├── 05-context-efficiency.md
│   ├── 06-instructions-skills-agents.md
│   ├── 07-evidence-and-review.md
│   ├── 08-security.md
│   └── 09-design-discussion.md          # alternatives considered, and why they lost
├── templates/
│   ├── vscode/{mcp.json,settings.json,tasks.json,keybindings.json}
│   └── github/{copilot-instructions.md,instructions,skills,prompts,agents}
└── tools/
    ├── wl.py
    ├── wl
    ├── wl.cmd
    ├── model-chain.txt
    ├── model-unavailable.patterns
    └── worklane-risk-paths.txt        # optional overrides
```

---

*Worklane is deliberately small. Every rule in it exists because its absence produced a specific,
recorded failure. If a rule has no scar, delete it.*
