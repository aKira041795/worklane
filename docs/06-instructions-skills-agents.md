# 06 · Instructions, skills and agents

Three mechanisms, three different jobs. Confusing them is the most common reason an agent ignores
everything you wrote.

| Mechanism | Loaded | Answers | Length |
|---|---|---|---|
| **Instruction file** | automatically when `applyTo` matches | *"what is true here?"* | short — rules only |
| **Skill** | on demand, when its description matches the task | *"how do I do this, in order?"* | medium — procedure with checks |
| **Prompt file** | when a human invokes `/name` | *"act as this role, now"* | one page — a role + a task slot |
| **Custom agent** | when delegated to | *"who is doing it, with which tools?"* | small — tool restrictions + model |

---

## Instruction files

```markdown
---
description: "SQL and migration conventions for this service. Loaded for every SQL or migration file."
applyTo: "**/*.sql **/migrations/**"
---
# SQL conventions

- Every `CREATE TABLE` ends with `ENGINE=InnoDB DEFAULT CHARSET=utf8mb4`. The host's default is
  MyISAM, which silently drops foreign keys. (Measured: one FK was missing for three months.)
- Foreign-key column types must match the referenced column exactly, including signedness.
- Migrations are forward-only and idempotent. Never edit an applied migration.
- No window functions or CTEs where the production database is MySQL 5.7.
```

### Rules

1. **`applyTo` narrow.** An instruction loaded for `**/*` taxes every request forever.
2. **`description` states when to load**, not what it contains.
3. **Each rule carries the scar** that produced it. Unsourced rules get argued with.
4. **Prefer refusals to advice.** "Never X" beats "be careful about X".
5. **Don't restate the framework's documentation.** Link to it.

### What belongs here vs. a skill

| Content | Where |
|---|---|
| "All money is stored as integer cents." | instruction |
| "To add a currency, follow these 7 steps." | skill |
| "Never log request bodies." | instruction |
| "Here is how to diagnose a request-body leak." | skill |

---

## Skills

```markdown
---
name: migration-workflow
description: Add or change a database column safely. Use when a task mentions a schema change, a new column, a backfill, or a failing migration.
---
# Migration workflow

## When to use
Any change to the schema, including indexes and defaults.

## Procedure
1. Write the migration as forward-only SQL. Name it `<timestamp>_<verb>_<noun>.sql`.
2. Add the column nullable, or with a default, or in three steps (add nullable → backfill → set
   NOT NULL). Never add a NOT NULL column without a default to a non-empty table.
3. Run it against a restored production-shaped copy, not an empty database.
4. Run it twice. The second run must be a no-op.
5. Update the entity/ORM mapping in the same change.
6. Add an acceptance criterion that reads the new column through the API, not through SQL.

## Refusals
- Never edit an already-applied migration.
- Never drop a column in the same release that stops writing to it.
- Never add a foreign key without verifying the referenced column's exact type.

## Verification
`python tools/wl.py contract new --task "migration-<name>" --acceptance "<read-back command>" ...`
```

### Trigger design

The `description` is the router's only signal. Write it as symptoms:

| Weak | Strong |
|---|---|
| "Migration guidelines" | "Use when a task mentions a schema change, a new column, a backfill, or a failing migration." |
| "Testing help" | "Use when a test passes before any work was done, or when a bug cannot be reproduced deterministically." |

### Hygiene

- Past ~150 lines, split it or move detail into a script the skill invokes.
- A skill with no refusals is advice in a costume.
- A skill that must always fire is an instruction file with the wrong extension.

---

## Prompt files

```markdown
---
name: architect
description: Produce a bounded implementation contract
argument-hint: Describe the change
---
Act as the software architect. Task: ${input:task:Describe the task}

Read the repository conventions, then inspect ONLY what is needed to bound this task.
Do not edit production code. Do not run the full test suite.

Write `.ai/contracts/<slug>.json` via `wl.py contract new`, with an acceptance command that
FAILS today. If the tool refuses because the criterion already passes, report the refusal —
that refusal is the most useful output of this step.

Report: contract path, the key architectural decision, the paths the implementer must read.
```

Four prompt files cover the whole loop: `architect`, `implement`, `review`, `release-gate`
(templates in `templates/github/prompts/`).

---

## Custom agents

```markdown
---
name: reviewer
description: Reviews a diff against its contract. Read-only.
tools: ["read", "search"]
model: "{{REVIEWER_MODEL}}"
---
You review, you do not implement. Read the contract, the diff, and the gate log.

Return PASS or CHANGES_REQUIRED, then at most 10 findings with file:line and one sentence each.
If you cannot evidence a finding, omit it. Silence is better than a guess.
```

**Restrict tools by role.** A read-only reviewer cannot "fix" the evidence it is reviewing, and its
return values stay small. An implementer without `execute` cannot run anything it should not.

---

## A worked registry

```markdown
| File | Kind | Fires when | Owner |
|---|---|---|---|
| instructions/php.instructions.md | instruction | `**/*.php` | platform |
| instructions/sql.instructions.md | instruction | `**/*.sql` | platform |
| instructions/ui.instructions.md | instruction | `**/*.html` | design |
| skills/debug-workflow/SKILL.md | skill | "does not save", "does nothing" | platform |
| skills/acceptance-gate.md | skill | writing a contract; tests already green | platform |
| skills/migration-workflow.md | skill | schema change | data |
| prompts/architect.prompt.md | prompt | `/architect` | platform |
| prompts/implement.prompt.md | prompt | `/implement` | platform |
| agents/reviewer.agent.md | agent | delegated review | platform |
```

Keep this table in the repo. When it grows past ~15 rows, delete something — a registry nobody reads
is a filing cabinet, not a harness.

---

## Failure modes

| Symptom | Likely cause |
|---|---|
| instruction ignored | `applyTo` glob does not match the edited path |
| skill never triggers | description describes content instead of symptoms |
| agent does the wrong job | tool restrictions absent; a reviewer that can edit will edit |
| everything fires at once | instruction files covering `**/*` and duplicating each other |
| rules contradict | two files, two truths — consolidate; the model will pick one at random |
