---
name: context-efficiency
description: Keep model context small and relevant. Use when a task spans many files, when a session is getting long, before delegating research to a sub-agent, or when output is dominated by files you did not need.
---
# Context efficiency

Fewer round trips beat smaller outputs. One call that answers the question is cheaper than three
small ones.

## Retrieval ladder

Stop at the highest rung that answers the question.

| Rung | Question | Call |
|---|---|---|
| 1 | Where does this live? | ranked retrieval for the task (`ctx_compose`) |
| 2 | What is this symbol? | symbol lookup |
| 3 | What does the file expose? | signatures |
| 4 | How is the file shaped? | outline / map |
| 5 | What are these 40 lines? | line window |
| 6 | I will edit this file | full read (once) |
| 7 | What changed? | diff, not a re-read |

## Rules

1. **One ranked call first.** Do not start with five greps.
2. **Read the smallest representation.** Full reads are for files you are about to change.
3. **Never poll.** No `sleep` loops waiting for a job. Use execution that notifies on completion.
4. **Compress at the source.** `-q`, `--reporter=line`, `head`, `tail`, `grep -m 1`.
5. **Delegate breadth, return summaries.** A sub-agent returns `file:line` findings, never file dumps.
6. **Stop retrieving** when the next call would only confirm what you already know.

## Delegation prompt shape

```markdown
Read only: <list of paths>.
Return: numbered findings, each with file:line and one sentence.
Do not return file contents. Maximum 400 words.
If you cannot find it, list the paths you checked and stop.
```

## Without a context gateway

| Need | Fallback |
|---|---|
| ranked context | two or three anchor greps, then read only the hits |
| outline | first 60 lines + `grep "^(def\|class\|function\|export\|public)"` |
| symbol | literal grep for the definition forms |
| semantic | two or three different literal patterns |
| compressed output | `cmd 2>&1 \| tail -60` |

## Budget signals

- Prompt contains > ~8k tokens of repository content → retrieve instead of supplying.
- Session > ~50 turns → start fresh with the contract and a summary.
- Third read of the same file → write the fact down (note or contract).
