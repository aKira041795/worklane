# worklane

**A governed AI-development harness you can drop into any VS Code repository.**

Plan → contract → implement → verify → review → land, with the verification owned by a script
instead of by the model's opinion.

Works on **Windows · macOS · Linux · WSL**. Requires **Python 3.9+** and **git**. Nothing else is
mandatory.

```bash
python3 tools/wl.py doctor      # is this environment able to run the harness?
python3 tools/wl.py selftest    # can the harness refuse a bad criterion and stop a bad loop?
```

Windows: `python tools\wl.py doctor`

---

## Why

Four failure modes make AI-assisted development expensive. Each has a mechanism here, not a rule:

| Failure | Mechanism |
|---|---|
| "Tests pass" — for a test that could never fail | A criterion is **refused** unless it is proven to fail before dispatch |
| edit → test → edit → test, forever | Attempt cap, repeated-failure detection, wall clock |
| the whole repo in every prompt | Ranked retrieval + compressed reads, with a native-tool fallback |
| work nobody can audit | Contract per task, append-only journal, gate-owned verdict |

## Use it in 3 minutes

```bash
# 1. copy the tooling into your repo
cp -r tools .gitattributes .gitignore /path/to/your/repo/

# 2. prove it works
cd /path/to/your/repo && python3 tools/wl.py doctor && python3 tools/wl.py selftest

# 3. write your first contract — the criterion MUST fail, or it is refused
python3 tools/wl.py contract new \
  --task "first-task" \
  --objective "the behaviour you want to exist" \
  --acceptance "your test command" \
  --pass-looks-like "what a correct green looks like" \
  --touches "path/you/will/change"
```

Then hand `HARNESS.md` to your AI agent:

> Read `HARNESS.md` and implement it in this repository. Follow §0.2 in order and stop at
> the first refusal instead of working around it.

## What is in the box

| Path | What it is |
|---|---|
| `HARNESS.md` | the full operating document — self-contained, model-readable |
| `QUICKSTART.md` | the 15-minute path for one real task |
| `ARCHITECTURE.md` | the parts, the flow, and why each decision was made |
| `ROADMAP.md` | proposed extensions, with the failure each would remove |
| `docs/09-design-discussion.md` | alternatives considered (bash, YAML, embeddings, auto-retry) and why each lost |
| `tools/wl.py` | portable core: doctor, contract, gate, lane, board, models, selftest |
| `tools/wl`, `tools/wl.cmd` | OS entry points |
| `tools/model-chain.txt` | ordered model fallback chain |
| `templates/vscode/` | `mcp.json`, `settings.json`, `tasks.json`, keybindings |
| `templates/github/` | instruction files, skills, prompt files, custom agents |
| `docs/` | one focused document per topic |

## The one rule that matters

> A criterion that already passes cannot discriminate the change.
> So "green afterwards" proves nothing.

Everything else in worklane exists to make that sentence enforceable rather than aspirational.

## What this is not

- Not a framework you install into your application.
- Not an agent. It runs whatever agent command you give it, or none.
- Not a replacement for tests. It is a way to make sure the tests that exist are the ones that
  decide.

## License

MIT — see `LICENSE`.
