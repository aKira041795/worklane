# QUICKSTART — 15 minutes, one real task

You need: VS Code, Python 3.9+, git, and one task small enough to finish in a sitting.

---

## 00 · Copy the tooling (2 min)

```bash
cp -r tools .gitattributes .gitignore /path/to/your/repo/
cd /path/to/your/repo
chmod +x tools/wl tools/wl.py        # POSIX only
```

Windows: nothing to chmod. Use `tools\wl.cmd` or `python tools\wl.py`.

## 01 · Prove the environment (2 min)

```bash
python3 tools/wl.py doctor
```

Expect `verdict: READY`. If git is missing or the folder is not a repo, fix that first — the
harness records `base_rev` and refuses to pretend it did.

Once you have copied the editor files from `templates/`, re-run the same command with `--vscode`.
It reports the failures that are invisible in the editor: an unrecognised settings key, a glob that
matches nothing, an agent tool id the build drops, a skill file in the wrong place.

## 02 · Prove the harness (2 min)

```bash
python3 tools/wl.py selftest
```

Expect:

```
PASS — the gate can refuse, and the lane can stop.
```

If this fails, stop. A harness that cannot demonstrate its own refusals cannot judge your work.

## 03 · Pick a task with a deterministic reproduction (1 min)

Good first tasks:

- a rounding or formatting bug with an existing test file;
- a validation rule that lets bad input through;
- an endpoint that returns the wrong status code;
- a report column that is off by one.

Bad first tasks: "refactor the auth layer", "make the UI nicer", "improve performance".
They have no criterion that can fail.

## 04 · Write the contract (3 min)

```bash
python3 tools/wl.py contract new \
  --task "reject-negative-quantity" \
  --objective "A cart line with quantity < 1 is rejected with a 422 and no row is written." \
  --acceptance "python -m pytest tests/cart/test_validation.py -q" \
  --pass-looks-like "test_negative_quantity_is_rejected passes and cart_rows count stays 0" \
  --touches "src/cart/validation.py,tests/cart/test_validation.py"
```

**Two possible refusals, both useful:**

1. `REFUSED: the criterion ALREADY PASSES` — your criterion is not observing the bug. Tighten it
   until it fails.
2. `REFUSED: these touched paths are not 'routine'` — you are editing something sensitive. Re-run
   with `--risk=elevated`.

## 05 · Snapshot the plan for the model (1 min)

```bash
python3 tools/wl.py prompt --contract .ai/contracts/reject-negative-quantity.json
```

Paste that into any chat window, or let a lane do it:

```bash
python3 tools/wl.py lane run \
  --contract .ai/contracts/reject-negative-quantity.json \
  --model-cmd "your-agent-cli --print --model {model} --prompt-file {prompt_file}" \
  --chain --max-attempts 2
```

`{model}` and `{prompt_file}` are substituted. Everything else is your command.

## 06 · Read the gate, not the story (2 min)

```bash
cat .ai/runs/reject-negative-quantity-gate.log
```

Ask one question: **would this have been green without the change?** If yes, the criterion is still
wrong, whatever the exit code said.

## 07 · Review and land (2 min)

```bash
git diff
git add -A && git commit -m "reject negative quantity

Contract: .ai/contracts/reject-negative-quantity.json
Verified: python -m pytest tests/cart/test_validation.py -q"
```

`wl` never commits and never pushes. That is deliberate.

```bash
python3 tools/wl.py board
```

You should see the contract, the failed gate, and the verified PASS.

---

## Then, and only then

- add `.vscode/mcp.json` so the agent stops reading whole files (`templates/vscode/mcp.json`);
- add **one** instruction file for the convention you repeat most;
- add **one** skill for the procedure you repeat most;
- add the four prompt files so the architect writes contracts instead of you typing them.

Adopting all of that in one afternoon is how harness work turns into ceremony. Do the task first.
