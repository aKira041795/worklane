# 05 · Context efficiency

The goal is not fewer tokens. It is **more useful reasoning per token**. A model that has read the
relevant 200 lines reasons better than one that read 20,000 lines and is now summarising.

---

## The retrieval ladder

Stop at the highest rung that answers the question.

| Rung | Question | Tool |
|---|---|---|
| 1 | Where does this live? | `ctx_compose(task)` — ranked files + source in one call |
| 2 | What is this symbol? | `ctx_search(action="symbol")` |
| 3 | What does this file expose? | `ctx_read(mode="signatures")` |
| 4 | How is this file shaped? | `ctx_read(mode="map")` |
| 5 | What are these 40 lines? | `ctx_read(mode="lines:N-M")` |
| 6 | I am about to edit this file | `ctx_read(mode="anchored")` |
| 7 | What changed after my edit? | `ctx_read(mode="diff")` |

Rungs 6 and 7 are the only ones that need the whole file, and only when you are changing it.

---

## With lean-ctx

### Install and verify

```bash
curl -fsSL https://raw.githubusercontent.com/yvgude/lean-ctx/main/skills/lean-ctx/scripts/install.sh | bash
lean-ctx setup      # editor wiring, hooks, rules
lean-ctx doctor     # must be clean before you trust the tool set
```

### Calls that replace round trips

```text
ctx_compose(task="how invoice totals are computed")
    → ranked files, symbols, and the relevant source, in one response.
      Replaces: grep → read → grep → read → read.

ctx_callgraph(action="callers", symbol="computeTotal")
    → every call site with file:line. Replaces a manual grep sweep.

ctx_search(action="semantic", query="where rounding is applied to tax")
    → meaning-based. Use when you do not know the identifier.

ctx_shell(command="pytest -q tests/cart")
    → runs it and compresses the output. Replaces "run it and paste the log".
```

### The three rules

1. **One call that answers the question beats three small ones.** Do not add calls to shave tokens.
2. **Never poll.** No `sleep` + status loops. Use the host's background execution that notifies.
3. **Read before edit; diff after edit.** Re-reading a whole file after a two-line change is pure
   waste.

### Recovery

Compressed output carries a handle (`Archived:<id>` or a file path). Fetch the slice you need:

```text
ctx_expand(id="<id>", search="ERROR")
ctx_expand(id="<id>", head=120)
ctx_read(path, raw=true)          # exact bytes
```

Do not re-run the command to see more. That is the expensive way to get the same bytes.

---

## Without lean-ctx

The harness must work when the MCP server is absent, disabled, or refused.

| Need | Fallback | Cost |
|---|---|---|
| ranked context | 2–3 anchor greps, then read only the hit files | you choose the anchors |
| outline | first 60 lines + `grep "^(def\|class\|function\|export)"` | no cross-file ranking |
| symbol | literal `grep -n "def name\|function name\|class Name"` | misses aliases |
| semantic | two or three different literal patterns | misses paraphrase |
| compressed command output | `cmd 2>&1 \| tail -60` | more output in context |
| diff after edit | `git diff -- <file>` | none |

Fallback rules that survive either path:

- **Ask for summaries with `file:line` references**, not file contents.
- **Ask for the smallest slice**: "the 40 lines around the failure", not "the log".
- **Compress at the source**: `-q`, `--reporter=line`, `head`, `tail`, `grep -m 1`.

---

## Delegation and context

A sub-agent is a context **firewall**: it can read twenty files and return four hundred words. Use
it when breadth is needed, and always constrain its output:

```markdown
Read only these paths: <list>.
Return: a numbered list of findings, each with file:line, plus one sentence of explanation.
Do not return file contents. Do not return more than 400 words.
If you cannot find the answer, say which paths you checked and stop.
```

Failure modes worth knowing:

| Symptom | Cause | Fix |
|---|---|---|
| sub-agent returns nothing | prompt contained 5+ sub-tasks | split it into 1–2 |
| sub-agent dumps whole files | no output-format instruction | demand `file:line` summaries |
| sub-agent "confirms" a missing feature | it did not read the code | instruct: verify by reading, cite the path |
| second sub-agent repeats the first | overlapping scope | give each a disjoint path list |

---

## Budget heuristics

- If a prompt exceeds ~8k tokens of *repository content*, you are supplying data the model cannot
  use. Retrieve instead.
- If a session exceeds ~50 turns, start a new one with a contract and a summary — long sessions
  dilute attention even when the window is not full.
- If you are re-reading a file for the third time, write the fact into a note or a contract instead.
- If a fact can be re-derived by running a command, do not spend context storing it.
