# 02 · VS Code wiring

Four files. Each one has a copy-ready template in `templates/vscode/`.

---

## `.vscode/mcp.json` — model context protocol servers

```json
{
  "servers": {
    "lean-ctx": { "type": "stdio", "command": "lean-ctx", "args": [], "env": {} },
    "playwright": {
      "type": "stdio",
      "command": "npx",
      "args": ["-y", "@playwright/mcp@latest"]
    }
  }
}
```

### Choosing servers

| Server | Use it when | Cost |
|---|---|---|
| **lean-ctx** | always — it is the context gateway: ranked retrieval, compressed reads, symbols | small; replaces many native calls |
| **playwright** | the change is user-facing and needs real browser evidence | moderate; useful only in UI work |
| **filesystem / git** | rarely needed — VS Code already has both | duplicates existing tools |
| **database** | ad-hoc schema questions | keep read-only credentials; never production |

Rule of thumb: **two servers is normal, five is a smell.** Every server's tool descriptions are
loaded into context whether you use them or not.

### PATH problems

VS Code does not inherit your interactive shell's `PATH`. Symptoms: a server works in the terminal
and is "not found" in VS Code. Fix by using an absolute command:

```json
"command": "C:\\Users\\you\\AppData\\Roaming\\npm\\lean-ctx.cmd"
```

```json
"command": "/home/you/.local/bin/lean-ctx"
```

### Verifying

`Ctrl+Shift+P` → **MCP: List Servers** → start/restart, then check the tool list in chat.

### Verify the whole wiring, not one file

```bash
python3 tools/wl.py doctor --vscode
```

This is the only check that catches the *silent* failure mode of editor configuration: a key the
build does not recognise, an `applyTo` glob that matches nothing, an agent tool id that is dropped,
or a `SKILL.md` in the wrong place. None of those produce an error — the rule simply never loads.
Treat its warnings as questions to resolve, not noise: an unrecognised key is ignored without a
message, so "it looks right" is not evidence that it is read.

---

## `.vscode/settings.json`

```json
{
  "chat.promptFiles": true,
  "chat.promptFilesLocations": { ".github/prompts": true },
  "chat.instructionsFilesLocations": { ".github/instructions": true },
  "files.eol": "\n",
  "files.trimTrailingWhitespace": true,
  "search.exclude": {
    "**/.ai/runs": true,
    "**/node_modules": true,
    "**/vendor": true
  }
}
```

Why `search.exclude` matters: a model that greps the repository will otherwise pull gate logs and
model logs into context. Excluding evidence from search is a context-efficiency decision, not a
tidiness one.

---

## `.vscode/tasks.json`

See `templates/vscode/tasks.json`. The important part is that every task declares a `windows`
override:

```json
{
  "label": "wl: selftest",
  "type": "shell",
  "command": "python3 tools/wl.py selftest",
  "windows": { "command": "python tools\\wl.py selftest" }
}
```

Without that, the file is a POSIX-only file that happens to live in a cross-platform repo.

---

## Keybindings (optional)

`templates/vscode/keybindings.json` binds:

- `ctrl+alt+g` → run the gate on the current contract
- `ctrl+alt+b` → show the board

Bind them only if you run the loop many times a day. A keybinding nobody presses is configuration
debt.

---

## Teaching the editor the loop

The editor should surface the harness in three places:

1. **Tasks** — the human path (`Tasks: Run Task`).
2. **Prompt files** — the model path (`/architect`, `/implement`, `/review`, `/release-gate`).
3. **Instruction files** — the always-on path (conventions, never procedures).

If a rule could be violated by a model that never opened a prompt file, it belongs in an
instruction file. If it is only relevant during a specific phase, it belongs in a prompt or a skill.

---

## Agent / chat mode files

Where each tool looks:

| Tool | Location | Notes |
|---|---|---|
| GitHub Copilot | `.github/agents/*.agent.md` | custom agents with tool restrictions |
| Copilot prompt files | `.github/prompts/*.prompt.md` | invoked as `/name` |
| Copilot instructions | `.github/instructions/*.instructions.md` | routed by `applyTo` |
| Claude Code | `CLAUDE.md`, `.claude/agents/`, `.claude/skills/*/SKILL.md` | same content, different paths |
| Cursor | `.cursor/rules/*.mdc` | frontmatter carries globs |
| Codex / others | `AGENTS.md` at repo root | widest support |

The **content** is portable; only the directory conventions differ. Write the rule once in
markdown, then copy it into the path each tool expects — or generate it (see `ROADMAP.md`,
"cross-editor config generation").
