# 01 · Install on any OS

Worklane is three files plus configuration. Nothing is installed into your application and nothing
runs as a service.

---

## Requirements

| Requirement | Version | Why |
|---|---|---|
| Python | 3.9+ | runs `tools/wl.py` |
| git | any recent | records `base_rev`; the harness refuses to pretend evidence |
| VS Code | any recent | the editor half of the loop |

Optional, detected by `doctor`: `gh`, `node`/`npx`, `lean-ctx`, `pwsh`.

---

## Windows

### 1. Python

```powershell
py -3 --version        # Python 3.9+ expected
```

If missing, install from python.org or the Microsoft Store. Prefer the **py launcher**; it is what
`tools\wl.cmd` uses.

### 2. Copy the harness

```powershell
Copy-Item -Recurse tools C:\path\to\repo\
Copy-Item .gitattributes, .gitignore C:\path\to\repo\
```

### 3. Verify

```powershell
cd C:\path\to\repo
python tools\wl.py doctor
python tools\wl.py selftest
```

### 4. Notes specific to Windows

- Acceptance commands run through `cmd /c`. Write portable ones: `python -m pytest`, `npm test`.
- Avoid `grep -P`, `sed -i`, and single-quoted shell arguments in criteria.
- If PowerShell refuses a `.ps1`: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.
- Long paths: enable `git config --system core.longpaths true` if your tree is deep.
- WSL works and is often easier for POSIX-heavy projects — the same files are used.

---

## macOS

```bash
python3 --version      # 3.9+; install with `brew install python` if needed
cp -r tools .gitattributes .gitignore /path/to/repo/
cd /path/to/repo && chmod +x tools/wl && python3 tools/wl.py doctor
```

Notes:

- BSD `sed`/`grep` differ from GNU. Prefer language-level assertions in criteria over shell text
  processing.
- Apple Silicon: if `lean-ctx` is installed under Rosetta, `doctor` still finds it but the MCP
  server may be slower. Install the native build.

---

## Linux

```bash
python3 --version
cp -r tools .gitattributes .gitignore /path/to/repo/
cd /path/to/repo && chmod +x tools/wl && python3 tools/wl.py doctor
```

Notes:

- Some minimal images ship `python3` without `venv`; the harness needs only the stdlib, so this is
  usually irrelevant.
- If `git` is missing in a container, install it — the harness records `base_rev`.

---

## The portable core, and why

Bash was rejected as the core language: it does not run natively on Windows, and the first thing
that breaks in a cross-platform harness is a `nohup`, a `notify-send`, or `date -Iseconds`.
PowerShell was rejected because it is absent on most CI images.

`tools/wl.py` is **stdlib only**, which means:

- no `pip install`, no virtualenv, no dependency drift;
- the whole harness is readable in one sitting, which matters when a model must reason about it;
- the file can be dropped into a repo and reviewed as a diff.

The `.sh` and `.cmd` wrappers exist only to find a Python interpreter.

---

## Coexistence with existing tooling

| You already have | What to do |
|---|---|
| `make` targets | wrap them: `--acceptance "make test-narrow"` — the harness runs commands, not test frameworks |
| tox / nox / hatch | same: pass the narrow environment as the criterion |
| a monorepo | one `tools/` at the root; contracts per package under `.ai/contracts/` |
| an existing AI harness (bash) | keep it; call worklane's gate from it, or ignore worklane entirely and take only the contract format |
| GitHub Actions | call `wl.py gate run` in a job; the exit code is the check |

---

## Uninstall

```bash
rm -rf .ai tools/wl.py tools/wl tools/wl.cmd tools/model-chain.txt tools/model-unavailable.patterns
# and remove the worklane blocks from .vscode/*.json
```

Nothing was added to your application code, so nothing else to unwind.
