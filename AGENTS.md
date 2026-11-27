# AGENTS.md

This repository ships a governed AI-development harness. Any agent working here should follow the
loop below. The full operating document is `HARNESS.md`.

## The loop

```
intent → contract → implement → harness-verified gate → review → land
```

## Non-negotiables

1. **The acceptance criterion must fail before the work.** `tools/wl.py contract new` refuses a
   criterion that already passes. That refusal is a feature — fix the criterion, do not bypass it.
2. **The harness owns the verdict.** Run `python3 tools/wl.py gate run --contract <path>`
   (`python tools\wl.py` on Windows) and quote its exit code. Do not narrate success.
3. **Never edit the acceptance command, its fixtures, or its tests to obtain green.**
4. **Never commit or push from inside an implementation task.** Landing is a separate, reviewed step.
5. **Stop on a repeated identical failure.** Report it; a third attempt buys nothing.
6. **Stay inside the contract's `touches` list.** Report deviations instead of making them silently.
7. **Secrets never enter a prompt, a contract, a log, or a commit.**

## Where things live

| Path | Purpose |
|---|---|
| `.ai/contracts/` | task contracts (committed — they are decisions) |
| `.ai/runs/` | gate logs, prompts, model output, journal (gitignored — evidence) |
| `tools/wl.py` | the harness |
| `.github/instructions/` | always-on rules, routed by `applyTo` |
| `.github/skills/` | on-demand procedures |
| `.github/prompts/` | `/architect`, `/implement`, `/review`, `/release-gate` |

## Before you finish

```
[ ] the gate exits 0
[ ] the same criterion failed before the change
[ ] the diff is inside the contract's scope
[ ] no generated artifact, log, or secret is tracked
[ ] the report is evidence, not narrative
```
