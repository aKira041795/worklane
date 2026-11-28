#!/usr/bin/env python3
"""worklane — a portable, governed AI-development harness.

Stdlib only. Python 3.9+. Runs identically on Windows, macOS and Linux.

The harness exists to make four failure modes expensive instead of invisible:

  1. THE OPTIMISTIC GREEN  - "tests pass" claimed without a criterion that could fail.
  2. THE UNBOUNDED LOOP    - edit/test/edit forever with no stop condition.
  3. THE CONTEXT FLOOD     - the whole repository fed to the model on every turn.
  4. THE INVISIBLE WORK    - a change nobody recorded, so nobody can audit it.

Subcommands
-----------
  wl.py doctor                        environment check (never blocks on optional tools)
  wl.py contract new ...              write a contract and PROVE its criterion fails now
  wl.py gate run --contract F         run the acceptance criterion the harness owns
  wl.py lane run --contract F ...     bounded repair loop over a model chain
  wl.py prompt --contract F           print the implementation prompt
  wl.py board                         list recorded runs
  wl.py models [status|mark]          model availability ledger
  wl.py selftest                      prove the gate can refuse and the lane can stop

Exit codes
----------
  0   success / verified PASS
  1   failure, or a refusal that means "you must change the task"
  2   usage error
  3   still running (only emitted by callers wrapping `lane run` in a supervisor)
  4   PASS-with-warning (acceptance green, but policy advised)
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

# ---------------------------------------------------------------------------
# Layout
# ---------------------------------------------------------------------------

ROOT = Path(os.environ.get("WL_ROOT") or Path.cwd()).resolve()
AI = ROOT / ".ai"
CONTRACTS = AI / "contracts"
RUNS = AI / "runs"
JOURNAL = RUNS / "journal.jsonl"
LEDGER = AI / "models.json"
CHAIN = ROOT / "tools" / "model-chain.txt"
UNAVAILABLE = ROOT / "tools" / "model-unavailable.patterns"

DEFAULT_CHAIN = [
    "deepseek/deepseek-v4-flash",
    "openai/gpt-5.6-terra",
    "anthropic/claude-sonnet-4",
]

# Paths that may never be declared "routine". Editing them is elevated at minimum.
DEFAULT_RISK_PATHS = [
    r"(^|/)migrations?/",
    r"(^|/)database/migrations/",
    r"(^|/)\.github/workflows/",
    r"(^|/)auth",
    r"(^|/)security",
    r"(^|/)crypto",
    r"(^|/)billing",
    r"(^|/)payments?/",
    r"(^|/)kernel/",
    r"(^|/)vendor/",
    r"package-lock\.json$",
    r"composer\.lock$",
]

DEFAULT_UNAVAILABLE = [
    "credit_balance_exhausted",
    "insufficient_quota",
    "rate_limit_exceeded",
    "rate limit reached",
    "usage limit reached",
    "out of credits",
    "quota exceeded",
    "resource_exhausted",
    "429",
    "context_length_exceeded",
    "conversation limit",
]


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------

def now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def slug(value: str, limit: int = 60) -> str:
    out = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return out[:limit] or "task"


def tail(text: str, lines: int = 40, chars: int = 4000) -> str:
    rows = text.strip().splitlines()[-lines:]
    joined = "\n".join(rows)
    return joined[-chars:]


def failure_hash(text: str) -> str:
    """A stable identity for a failure, so an identical repeat is detected.

    Timings, ports, temp paths and PIDs change between runs; if they are part of
    the hash then no failure is ever 'repeated' and the loop never stops.
    """
    norm = re.sub(r"\d+(\.\d+)?\s*(ms|s|sec|seconds)\b", "<dur>", text)
    norm = re.sub(r"\b(pid|port)\s*[:=]?\s*\d+", r"\1=<n>", norm)
    norm = re.sub(r"/(?:tmp|var/folders)/\S+", "<tmp>", norm)
    norm = re.sub(r"[A-Za-z]:\\\\[^ \n]+", "<tmp>", norm)
    norm = re.sub(r"\s+", " ", norm)
    return hashlib.sha256(norm.encode("utf-8", "replace")).hexdigest()[:16]


def run_shell(command: str, timeout: int | None = None, cwd: Path | None = None) -> tuple[int, str, float]:
    """Run a shell command portably. Returns (exit_code, combined_output, seconds)."""
    started = time.time()
    try:
        proc = subprocess.run(
            command,
            shell=True,
            cwd=str(cwd or ROOT),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            errors="replace",
            timeout=timeout,
            env={**os.environ, "WL": "1", "CI": os.environ.get("CI", "1")},
        )
        return proc.returncode, proc.stdout or "", time.time() - started
    except subprocess.TimeoutExpired as exc:
        out = exc.stdout or ""
        if isinstance(out, bytes):
            out = out.decode("utf-8", "replace")
        return 124, f"{out}\n[worklane] timeout after {timeout}s", time.time() - started
    except FileNotFoundError as exc:
        return 127, f"[worklane] command not found: {exc}", time.time() - started


def record(entry: dict[str, Any]) -> None:
    RUNS.mkdir(parents=True, exist_ok=True)
    entry.setdefault("ts", now())
    with JOURNAL.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry, ensure_ascii=False) + "\n")


def say(stream, *parts: object) -> None:
    print(*parts, file=stream)


def head(title: str) -> None:
    print(f"\n=== {title} ===")


# ---------------------------------------------------------------------------
# doctor
# ---------------------------------------------------------------------------

OPTIONAL_TOOLS = [
    ("git", ["--version"], "version control — required for any real adoption"),
    ("gh", ["--version"], "GitHub CLI — repo creation, PR review"),
    ("node", ["--version"], "needed by most JS tooling and the lean-ctx CLI shim"),
    ("npx", ["--version"], "Playwright and other task runners"),
    ("lean-ctx", ["--version"], "context gateway (MCP) — strongly recommended"),
    ("pwsh", ["-Command", "$PSVersionTable.PSVersion.ToString()"], "PowerShell 7 (Windows scripting)"),
]


def cmd_doctor(args: argparse.Namespace) -> int:
    head("worklane doctor")
    print(f"os           : {platform.system()} {platform.release()}")
    print(f"python       : {platform.python_version()} ({sys.executable})")
    print(f"project root : {ROOT}")
    shell_hint = "cmd /c" if os.name == "nt" else "/bin/sh -c"
    print(f"acceptance   : executed with `{shell_hint}`")

    required_ok = True
    print("\ntools:")
    for name, probe, why in OPTIONAL_TOOLS:
        path = shutil.which(name)
        if not path:
            required = name == "git"
            required_ok = required_ok and not required
            print(f"  [{'missing' if required else 'absent '}] {name:<9} — {why}")
            continue
        try:
            out = subprocess.run(
                [path, *probe], capture_output=True, text=True, timeout=15, errors="replace"
            ).stdout.strip().splitlines()
            version = out[0][:50] if out else path
        except Exception:  # noqa: BLE001 - doctor must never crash
            version = path
        print(f"  [ok     ] {name:<9} — {version}")

    head("state")
    for label, path in (
        ("contracts", CONTRACTS),
        ("runs", RUNS),
        ("journal", JOURNAL),
        ("model chain", CHAIN),
    ):
        print(f"  {label:<12}: {'present' if path.exists() else 'absent'}  {path}")

    git_dir = (ROOT / ".git").exists()
    print(f"  git repo    : {'yes' if git_dir else 'no — `git init` before adopting'}")

    if getattr(args, "vscode", False):
        editor_ok, errors, warnings = check_vscode_assets()
        required_ok = required_ok and editor_ok

    print("\nverdict:")
    if required_ok and git_dir:
        print("  READY. Next: `wl contract new --help`")
        return 0
    print("  NOT READY. Fix the [missing] items above, then re-run.")
    return 1


# ---------------------------------------------------------------------------
# VS Code wiring checks
#
# The failure this catches is SILENT: a misspelled settings key, a glob that
# matches nothing, or a tool id the installed build does not have produces no
# error at all — the rule simply never loads and the model never sees it.
# A file that looks correct and is never read is the harness's own worst case.
# ---------------------------------------------------------------------------

# Verified against an installed VS Code build by inspecting the Copilot
# extension's contributed configuration. Re-verify after a major upgrade:
#   grep -rho 'chat\.[a-zA-Z]*FilesLocations' <vscode>/resources/app/extensions/copilot
KNOWN_CHAT_KEYS = {
    "chat.promptFiles",
    "chat.promptFilesLocations",
    "chat.instructionsFilesLocations",
    "chat.agentFilesLocations",
    "chat.hookFilesLocations",
    "chat.modeFilesLocations",  # superseded by agentFilesLocations; kept so we can WARN
}

# Tool ids observed in an installed build. A restrictive role should name tools
# (an unknown id fails safe: fewer tools). A permissive role should OMIT the
# list, because an unknown id there fails unsafe.
OBSERVED_TOOL_IDS = {
    "search", "readFile", "fileSearch", "listDirectory", "codebase",
    "usages", "problems", "editFiles", "createFile", "fetch", "githubRepo",
}


def strip_jsonc(text: str) -> str:
    """Remove // and /* */ comments plus trailing commas, without touching strings."""
    out: list[str] = []
    i, n = 0, len(text)
    in_string = False
    escaped = False
    while i < n:
        ch = text[i]
        if in_string:
            out.append(ch)
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_string = False
            i += 1
            continue
        if ch == '"':
            in_string = True
            out.append(ch)
            i += 1
            continue
        if ch == "/" and i + 1 < n and text[i + 1] == "/":
            while i < n and text[i] != "\n":
                i += 1
            continue
        if ch == "/" and i + 1 < n and text[i + 1] == "*":
            i += 2
            while i + 1 < n and not (text[i] == "*" and text[i + 1] == "/"):
                i += 1
            i += 2
            continue
        out.append(ch)
        i += 1
    cleaned = "".join(out)
    return re.sub(r",(\s*[}\]])", r"\1", cleaned)


def parse_frontmatter(text: str) -> dict[str, str]:
    if not text.startswith("---"):
        return {}
    end = text.find("\n---", 3)
    if end == -1:
        return {}
    block = text[3:end]
    meta: dict[str, str] = {}
    for line in block.splitlines():
        if ":" not in line or line.strip().startswith("#"):
            continue
        key, _, value = line.partition(":")
        meta[key.strip()] = value.strip().strip('"').strip("'")
    return meta


def glob_matches(pattern: str, path: str) -> bool:
    """Expand {a,b}, then translate ** / * / ? into a regex. Good enough to catch typos."""
    alternatives = [pattern]
    match = re.search(r"\{([^{}]*)\}", pattern)
    if match:
        alternatives = []
        for option in match.group(1).split(","):
            alternatives.append(pattern[: match.start()] + option + pattern[match.end():])
    for alternative in alternatives:
        regex = (
            alternative.replace("**/", "\x00")
            .replace("**", "\x00")
            .replace("*", "[^/]*")
            .replace("?", "[^/]")
            .replace("\x00", ".*")
        )
        if re.fullmatch(regex, path):
            return True
    return False


def check_vscode_assets() -> tuple[bool, list[str], list[str]]:
    """Validate .vscode and .github customisation files. Returns (ok, errors, warnings)."""
    errors: list[str] = []
    warnings: list[str] = []

    head("vscode wiring")

    # --- settings.json -----------------------------------------------------
    settings_path = ROOT / ".vscode" / "settings.json"
    if settings_path.is_file():
        try:
            settings = json.loads(strip_jsonc(settings_path.read_text(encoding="utf-8")))
        except Exception as exc:  # noqa: BLE001
            errors.append(f"settings.json does not parse: {exc}")
            settings = {}
        for key in settings:
            if key.startswith("chat.") and key not in KNOWN_CHAT_KEYS:
                warnings.append(
                    f"settings.json: '{key}' is not in the verified key list — confirm it appears in the "
                    "Settings UI; an unrecognised key is ignored without an error"
                )
        if "chat.modeFilesLocations" in settings:
            warnings.append(
                "settings.json: 'chat.modeFilesLocations' is superseded by "
                "'chat.agentFilesLocations' — agent files may never load"
            )
        print(f"  [{'ok' if not errors else 'ERR'}] .vscode/settings.json  ({len(settings)} keys)")
    else:
        warnings.append(".vscode/settings.json absent — instruction/agent/prompt files may not be routed")

    # --- mcp.json ----------------------------------------------------------
    mcp_path = ROOT / ".vscode" / "mcp.json"
    if mcp_path.is_file():
        try:
            mcp = json.loads(strip_jsonc(mcp_path.read_text(encoding="utf-8")))
            servers = mcp.get("servers") or {}
            for name, spec in servers.items():
                if not isinstance(spec, dict):
                    errors.append(f"mcp.json: server '{name}' is not an object")
                elif spec.get("type", "stdio") == "stdio" and not spec.get("command"):
                    errors.append(f"mcp.json: stdio server '{name}' has no command")
                elif spec.get("command") and not shutil.which(str(spec["command"])) and not Path(str(spec["command"])).is_absolute():
                    warnings.append(
                        f"mcp.json: command '{spec['command']}' is not on PATH — "
                        "VS Code does not inherit your interactive shell PATH; use an absolute path"
                    )
            print(f"  [ok] .vscode/mcp.json  ({len(servers)} server(s): {', '.join(servers) or 'none'})")
        except Exception as exc:  # noqa: BLE001
            errors.append(f"mcp.json does not parse: {exc}")
    else:
        warnings.append(".vscode/mcp.json absent — no MCP context gateway configured")

    # --- instruction / prompt / agent files --------------------------------
    def scan(folder: str, suffix: str, required: tuple[str, ...]) -> int:
        count = 0
        for path in sorted((ROOT / folder).glob(f"*{suffix}")) if (ROOT / folder).is_dir() else []:
            count += 1
            meta = parse_frontmatter(path.read_text(encoding="utf-8"))
            label = f"{path.relative_to(ROOT)}"
            for field in required:
                if not meta.get(field):
                    errors.append(f"{label}: missing frontmatter '{field}' — the file will not be routed")
            if suffix == ".instructions.md":
                apply_to = meta.get("applyTo", "")
                if apply_to:
                    globs = [g for g in re.split(r"[,\s]+", apply_to) if g]
                    for glob in globs:
                        try:
                            glob_matches(glob, "x")
                        except re.error:
                            errors.append(f"{label}: applyTo glob '{glob}' is invalid")
                    if not globs:
                        warnings.append(f"{label}: applyTo is empty — it will never load")
        return count

    instructions = scan(".github/instructions", ".instructions.md", ("description", "applyTo"))
    prompts = scan(".github/prompts", ".prompt.md", ("name", "description"))
    agents = 0
    agents_dir = ROOT / ".github" / "agents"
    if agents_dir.is_dir():
        for path in sorted(agents_dir.glob("*.agent.md")):
            agents += 1
            meta = parse_frontmatter(path.read_text(encoding="utf-8"))
            label = str(path.relative_to(ROOT))
            if not meta.get("description"):
                errors.append(f"{label}: missing frontmatter 'description'")
            tools_raw = meta.get("tools", "")
            if tools_raw.startswith("["):
                ids = [t.strip().strip('"').strip("'") for t in tools_raw.strip("[]").split(",") if t.strip()]
                unknown = [t for t in ids if t not in OBSERVED_TOOL_IDS]
                if unknown:
                    warnings.append(
                        f"{label}: tool id(s) not in the verified list: {', '.join(unknown)} — "
                        "verify them in the tool picker (an unknown id is dropped silently)"
                    )
            if "{{" in meta.get("model", ""):
                errors.append(f"{label}: model is an unreplaced placeholder — the agent may fail to load")
    print(f"  [ok] .github: {instructions} instruction(s), {prompts} prompt(s), {agents} agent(s)")

    # --- skills ------------------------------------------------------------
    skills_dir = ROOT / ".github" / "skills"
    if skills_dir.is_dir():
        dir_skills = sorted(p for p in skills_dir.glob("*/SKILL.md"))
        flat = sorted(p for p in skills_dir.glob("*.md") if p.name.lower() != "skill.md")
        for path in flat:
            warnings.append(
                f"{path.relative_to(ROOT)}: flat skill file — the registry reads "
                "'skills/<name>/SKILL.md'; a flat file is prose, not a skill"
            )
        print(f"  [ok] skills: {len(dir_skills)} loadable (skills/<name>/SKILL.md), {len(flat)} flat file(s)")

    # --- duplication -------------------------------------------------------
    agents_md = ROOT / "AGENTS.md"
    copilot_md = ROOT / ".github" / "copilot-instructions.md"
    if agents_md.is_file() and copilot_md.is_file():
        warnings.append(
            "both AGENTS.md and .github/copilot-instructions.md exist — both load on every request. "
            "Make one canonical and the other a one-line pointer, or keep the duplicated rules only once."
        )

    for warning in warnings:
        print(f"  [warn] {warning}")
    for error in errors:
        print(f"  [ERR ] {error}")

    ok = not errors
    print(f"  verdict: {'OK' if ok else 'BROKEN'} ({len(errors)} error(s), {len(warnings)} warning(s))")
    return ok, errors, warnings


# ---------------------------------------------------------------------------
# contract
# ---------------------------------------------------------------------------

def risk_paths() -> list[str]:
    extra = ROOT / "tools" / "worklane-risk-paths.txt"
    patterns = list(DEFAULT_RISK_PATHS)
    if extra.is_file():
        for line in extra.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#"):
                patterns.append(line)
    return patterns


def matching_risk(touches: list[str]) -> list[str]:
    hits: list[str] = []
    for touch in touches:
        for pattern in risk_paths():
            try:
                if re.search(pattern, touch):
                    hits.append(f"{touch} ~ {pattern}")
                    break
            except re.error:
                continue
    return hits


def cmd_contract_new(args: argparse.Namespace) -> int:
    task = args.task.strip()
    objective = args.objective.strip()
    acceptance = args.acceptance.strip()
    pass_looks_like = (args.pass_looks_like or "").strip()

    if not task or not objective:
        say(sys.stderr, "[worklane] --task and --objective are required")
        return 2
    if not acceptance:
        say(sys.stderr, "[worklane] --acceptance is required: a command that FAILS on this tree")
        return 2
    if not pass_looks_like:
        say(
            sys.stderr,
            "[worklane] --pass-looks-like is required.\n"
            "  Without it a criterion can fail now and STILL be unsatisfiable,\n"
            "  because it encodes the mechanism your change replaces.\n"
            '  Example: --pass-looks-like "the row persists after reload"',
        )
        return 2

    touches = [t.strip() for t in (args.touches or "").split(",") if t.strip()]
    risk = args.risk
    hits = matching_risk(touches)
    if hits and risk == "routine":
        say(sys.stderr, "[worklane] REFUSED: these touched paths are not 'routine':")
        for hit in hits:
            say(sys.stderr, f"  - {hit}")
        say(sys.stderr, "  Re-run with --risk=elevated (or high). Autonomy must be earned by scope.")
        return 1

    head("pre-dispatch probe")
    print(f"acceptance: {acceptance}")
    rc, out, seconds = run_shell(acceptance, timeout=args.timeout)
    print(f"exit={rc} in {seconds:.1f}s")
    print(tail(out, lines=15) or "(no output)")
    if rc == 0:
        say(
            sys.stderr,
            "\n[worklane] REFUSED: the criterion ALREADY PASSES on this tree.\n"
            "  A criterion that already passes cannot discriminate the change, so a green\n"
            "  result afterwards proves nothing. Make it fail first (assert the missing\n"
            "  behaviour), or pick a different observable outcome.",
        )
        return 1

    base_rev = ""
    dirty = 0
    if (ROOT / ".git").exists():
        rc_git, out_git, _ = run_shell("git rev-parse --short HEAD")
        base_rev = out_git.strip() if rc_git == 0 else ""
        rc_dirty, out_dirty, _ = run_shell("git status --porcelain")
        dirty = len([ln for ln in out_dirty.splitlines() if ln.strip()]) if rc_dirty == 0 else -1

    contract = {
        "task": task,
        "objective": objective,
        "acceptance": acceptance,
        "pass_looks_like": pass_looks_like,
        "touches": touches,
        "risk": risk,
        "base_rev": base_rev,
        "base_dirty_files": dirty,
        "created": now(),
        "status": "READY_FOR_IMPLEMENTATION",
    }

    CONTRACTS.mkdir(parents=True, exist_ok=True)
    path = CONTRACTS / f"{slug(task)}.json"
    path.write_text(json.dumps(contract, indent=2) + "\n", encoding="utf-8")
    record({"event": "contract", "task": task, "path": str(path.relative_to(ROOT)), "risk": risk})

    head("contract written")
    print(path)
    print(f"criterion fails on base ({rc}) — the gate can now discriminate.")
    print("\nNext:")
    print(f"  python3 tools/wl.py prompt --contract {path.as_posix()}")
    print(f"  python3 tools/wl.py lane run --contract {path.as_posix()} --model-cmd \"...\"")
    return 0


# ---------------------------------------------------------------------------
# gate
# ---------------------------------------------------------------------------

def load_contract(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def run_gate(contract: dict[str, Any], timeout: int, label: str) -> tuple[bool, int, str, float]:
    rc, out, seconds = run_shell(contract["acceptance"], timeout=timeout)
    ok = rc == 0
    log_path = RUNS / f"{slug(contract['task'])}-{label}.log"
    RUNS.mkdir(parents=True, exist_ok=True)
    log_path.write_text(
        f"$ {contract['acceptance']}\nexit={rc} duration={seconds:.1f}s\n\n{out}",
        encoding="utf-8",
    )
    print(f"[gate] {label}: {'PASS' if ok else 'FAIL'}  exit={rc}  {seconds:.1f}s  log={log_path.name}")
    if not ok:
        print(tail(out, lines=25))
    return ok, rc, out, seconds


def cmd_gate_run(args: argparse.Namespace) -> int:
    if args.contract:
        contract = load_contract(Path(args.contract))
    elif args.acceptance:
        contract = {"task": args.task or "adhoc", "acceptance": args.acceptance}
    else:
        say(sys.stderr, "[worklane] --contract or --acceptance is required")
        return 2

    ok, rc, out, seconds = run_gate(contract, args.timeout, "gate")
    record(
        {
            "event": "gate",
            "task": contract.get("task"),
            "state": "PASS" if ok else "FAIL",
            "exit": rc,
            "duration_s": round(seconds, 2),
            "output_tail": tail(out, lines=12),
        }
    )
    return 0 if ok else 1


# ---------------------------------------------------------------------------
# models
# ---------------------------------------------------------------------------

def read_chain() -> list[str]:
    if CHAIN.is_file():
        rows = [
            ln.strip()
            for ln in CHAIN.read_text(encoding="utf-8").splitlines()
            if ln.strip() and not ln.strip().startswith("#")
        ]
        if rows:
            return rows
    return list(DEFAULT_CHAIN)


def read_ledger() -> dict[str, Any]:
    if not LEDGER.is_file():
        return {}
    try:
        return json.loads(LEDGER.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001 - fail open, never stall dispatch
        return {}


def write_ledger(data: dict[str, Any]) -> None:
    AI.mkdir(parents=True, exist_ok=True)
    LEDGER.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def available(model: str, ledger: dict[str, Any]) -> bool:
    """Fail-open: an unreadable or missing record means AVAILABLE."""
    entry = ledger.get(model) or {}
    until = entry.get("until")
    if not until:
        return True
    try:
        return datetime.fromisoformat(until) <= datetime.now(timezone.utc)
    except Exception:  # noqa: BLE001
        return True


def mark(model: str, state: str, minutes: int, reason: str) -> None:
    ledger = read_ledger()
    if state == "exhausted":
        ledger[model] = {
            "state": state,
            "until": (datetime.now(timezone.utc) + timedelta(minutes=minutes)).replace(microsecond=0).isoformat(),
            "reason": reason[:200],
            "marked": now(),
        }
    else:
        ledger[model] = {"state": "ok", "until": None, "marked": now()}
    write_ledger(ledger)


def unavailable_signatures() -> list[str]:
    if UNAVAILABLE.is_file():
        rows = [
            ln.strip().lower()
            for ln in UNAVAILABLE.read_text(encoding="utf-8").splitlines()
            if ln.strip() and not ln.strip().startswith("#")
        ]
        if rows:
            return rows
    return [s.lower() for s in DEFAULT_UNAVAILABLE]


def looks_unavailable(output: str) -> str | None:
    low = output.lower()
    for signature in unavailable_signatures():
        if signature in low:
            return signature
    return None


def cmd_models(args: argparse.Namespace) -> int:
    if args.action == "mark":
        if not args.model or args.state not in {"exhausted", "ok"}:
            say(sys.stderr, "usage: wl.py models mark --model <id> --state exhausted|ok [--minutes 30]")
            return 2
        mark(args.model, args.state, args.minutes, args.reason or "")
        print(f"[models] {args.model} -> {args.state}")
        return 0

    ledger = read_ledger()
    head("model chain")
    for position, model in enumerate(read_chain(), start=1):
        state = "available" if available(model, ledger) else "cooldown "
        print(f"  {position}. [{state}] {model}")
    return 0


# ---------------------------------------------------------------------------
# prompt
# ---------------------------------------------------------------------------

TASK_PROMPT = """# Implementation task

## Task
{task}

## Objective
{objective}

## Acceptance criterion (the harness will run this itself)
```
{acceptance}
```

## What PASS looks like
{pass_looks_like}

## Files you may touch
{touches}

## Rules
- Make the smallest correct change. Do not refactor unrelated code.
- Do not modify or weaken the acceptance command, its fixtures, or the tests it runs.
- Do not disable, skip, or xfail a failing test to obtain a green result.
- If the task requires an architectural change outside the touched paths, STOP and
  report `BLOCKED: ARCHITECTURE_DECISION_REQUIRED` with the reason. Do not invent architecture.
- Do not commit, do not push, do not create branches.

## Before you finish
1. Re-read the acceptance criterion and confirm it will pass for the right reason.
2. Remove generated artifacts and secrets from the diff.
3. Report: files changed, commands run, results, deviations, remaining risks.

Write no summary longer than 15 lines. Evidence over narrative.
"""

REPAIR_PROMPT = """# Repair attempt {attempt}

The acceptance criterion still fails on the current tree. Do not start over: diagnose
first, then change the minimum needed.

## Task
{task}

## Acceptance criterion
```
{acceptance}
```

## What PASS looks like
{pass_looks_like}

## Failure evidence (from the gate you must satisfy)
```
{evidence}
```

## Rules
- Fix the cause named by the evidence, not the symptom it surfaces as.
- Do not edit the acceptance command or its fixtures.
- If two different fixes have already failed for the same reason, STOP and report
  `BLOCKED: REPEATED_FAILURE` with what you ruled out.
"""


def build_prompt(contract: dict[str, Any], attempt: int, evidence: str = "") -> str:
    touches = "\n".join(f"- {t}" for t in contract.get("touches") or []) or "- (unspecified)"
    if attempt <= 1:
        return TASK_PROMPT.format(
            task=contract["task"],
            objective=contract["objective"],
            acceptance=contract["acceptance"],
            pass_looks_like=contract.get("pass_looks_like", ""),
            touches=touches,
        )
    return REPAIR_PROMPT.format(
        attempt=attempt,
        task=contract["task"],
        acceptance=contract["acceptance"],
        pass_looks_like=contract.get("pass_looks_like", ""),
        evidence=evidence or "(no evidence captured)",
    )


def cmd_prompt(args: argparse.Namespace) -> int:
    contract = load_contract(Path(args.contract))
    print(build_prompt(contract, 1))
    return 0


# ---------------------------------------------------------------------------
# lane
# ---------------------------------------------------------------------------

def expand(template: str, model: str, prompt_file: Path) -> str:
    return template.replace("{model}", model).replace("{prompt_file}", str(prompt_file))


def cmd_lane_run(args: argparse.Namespace) -> int:
    contract = load_contract(Path(args.contract))
    task = contract["task"]
    deadline = time.time() + args.wall_clock * 60
    chain = read_chain() if args.chain else [args.model]
    ledger = read_ledger()
    evidence = ""
    previous_hash: str | None = None
    attempts_used = 0
    model_used = ""

    RUNS.mkdir(parents=True, exist_ok=True)
    record({"event": "lane", "state": "started", "task": task, "chain": chain, "max_attempts": args.max_attempts})

    for attempt in range(1, args.max_attempts + 1):
        attempts_used = attempt
        if time.time() > deadline:
            record({"event": "lane", "state": "STOPPED", "task": task, "reason": "wall-clock", "attempt": attempt})
            print("[lane] STOPPED: wall-clock budget exhausted. Escalate rather than retry.")
            return 1

        prompt = build_prompt(contract, attempt, evidence)
        prompt_file = RUNS / f"{slug(task)}-prompt-{attempt}.md"
        prompt_file.write_text(prompt, encoding="utf-8")

        print(f"\n--- attempt {attempt}/{args.max_attempts} ---")

        # Model invocation with chain fallback. A model inside cooldown is SKIPPED,
        # never retried: retrying an exhausted provider burns budget to relearn one fact.
        invoke_failed = False
        for candidate in chain:
            if not available(candidate, ledger):
                print(f"[lane] skip {candidate} (cooldown)")
                continue
            if args.dry_run:
                print(f"[lane] DRY RUN would execute: {expand(args.model_cmd or 'NO COMMAND GIVEN', candidate, prompt_file)}")
                model_used = candidate
                break
            command = expand(args.model_cmd, candidate, prompt_file)
            print(f"[lane] model {candidate}")
            rc, out, seconds = run_shell(command, timeout=max(60, int(deadline - time.time())))
            model_used = candidate
            log = RUNS / f"{slug(task)}-model-{attempt}-{slug(candidate)}.log"
            log.write_text(f"$ {command}\nexit={rc} duration={seconds:.1f}s\n\n{out}", encoding="utf-8")
            print(f"[lane] model exit={rc} {seconds:.0f}s log={log.name}")
            if rc == 0:
                break
            signature = looks_unavailable(out)
            if signature:
                mark(candidate, "exhausted", args.cooldown, f"signature: {signature}")
                ledger = read_ledger()
                print(f"[lane] {candidate} marked exhausted ({signature}); falling through the chain")
                continue
            invoke_failed = True
            print(tail(out, lines=15))
            break
        if invoke_failed:
            record({"event": "lane", "state": "STOPPED", "task": task, "reason": "model-failed", "attempt": attempt})
            print("[lane] STOPPED: the model invocation failed for a non-quota reason.")
            return 1

        if args.dry_run:
            print("[lane] dry run: skipping gate")
            continue

        ok, rc, out, seconds = run_gate(contract, args.timeout, f"attempt{attempt}")
        record(
            {
                "event": "lane",
                "state": "PASS" if ok else "FAIL",
                "task": task,
                "attempt": attempt,
                "model": model_used,
                "exit": rc,
                "duration_s": round(seconds, 2),
                "output_tail": tail(out, lines=12),
            }
        )
        if ok:
            contract["status"] = "VERIFIED"
            Path(args.contract).write_text(json.dumps(contract, indent=2) + "\n", encoding="utf-8")
            print(f"\n[lane] PASS — verified by the gate itself, on attempt {attempt}.")
            print("[lane] Landing is a separate step: review the diff, then commit. This tool never pushes.")
            return 0

        evidence = tail(out, lines=40)
        digest = failure_hash(out)
        if digest == previous_hash:
            record({"event": "lane", "state": "STOPPED", "task": task, "reason": "repeated-failure", "attempt": attempt})
            print("\n[lane] STOPPED: identical failure twice. More attempts would repeat the diagnosis.")
            print("       Escalate to a human or an architect role with the evidence above.")
            return 1
        previous_hash = digest

    record({"event": "lane", "state": "EXHAUSTED", "task": task, "attempts": attempts_used})
    print(f"\n[lane] attempt limit reached ({attempts_used}). Recorded, not retried. Escalate.")
    return 1


# ---------------------------------------------------------------------------
# board
# ---------------------------------------------------------------------------

def cmd_board(args: argparse.Namespace) -> int:
    if not JOURNAL.is_file():
        print("[board] no runs recorded yet")
        return 0
    rows = [json.loads(ln) for ln in JOURNAL.read_text(encoding="utf-8").splitlines() if ln.strip()]
    head("board")
    print(f"{'when':<20} {'event':<9} {'state':<10} {'attempt':<7} task")
    for row in rows[-args.limit:]:
        print(
            f"{row.get('ts', '')[:19]:<20} "
            f"{row.get('event', ''):<9} "
            f"{str(row.get('state', '')):<10} "
            f"{str(row.get('attempt', '-')):<7} "
            f"{row.get('task', '')[:44]}"
        )
    states = [r.get("state") for r in rows if r.get("event") == "lane"]
    pass_count = states.count("PASS")
    print(f"\nlanes: {len(states)}  verified pass: {pass_count}  (a lane is only 'autonomous' when its gate said PASS)")
    return 0


# ---------------------------------------------------------------------------
# selftest — prove the harness detects its own failures
# ---------------------------------------------------------------------------

def cmd_selftest(args: argparse.Namespace) -> int:
    head("worklane selftest")
    failures: list[str] = []
    me = f'"{sys.executable}" "{Path(__file__).resolve()}"'
    py = f'"{sys.executable}"'

    def check(name: str, condition: bool, detail: str = "") -> None:
        print(f"  [{'ok' if condition else 'FAIL'}] {name}" + (f" — {detail}" if detail and not condition else ""))
        if not condition:
            failures.append(name)

    with tempfile.TemporaryDirectory(prefix="wl-selftest-") as tmp:
        work = Path(tmp)
        flag = work / "done.flag"

        # Acceptance as a SCRIPT, not an inline one-liner: quoting an inline command
        # inside the harness command is the most common cross-platform breakage.
        check_py = work / "check.py"
        check_py.write_text(
            "import os, sys\n"
            f"target = {str(flag)!r}\n"
            "if os.path.exists(target):\n"
            "    print('flag present')\n"
            "    sys.exit(0)\n"
            "print('flag MISSING:', target)\n"
            "sys.exit(1)\n",
            encoding="utf-8",
        )
        make_py = work / "make.py"
        make_py.write_text(
            "import sys\n"
            f"open({str(flag)!r}, 'w', encoding='utf-8').write('ok')\n"
            "print('flag written')\n",
            encoding="utf-8",
        )
        acceptance = f"{py} \"{check_py}\""

        # 1. A vacuous criterion must be refused by contract creation.
        rc, out, _ = run_shell(
            f'{me} contract new --task "vacuous" --objective "prove refusal" '
            f'--acceptance "exit 0" --pass-looks-like "anything"',
            timeout=120,
            cwd=work,
        )
        check("refuses a criterion that already passes", rc == 1 and "ALREADY PASSES" in out, tail(out, 6))

        # 2. A real criterion is accepted and its contract written.
        rc, out, _ = run_shell(
            f'{me} contract new --task "make flag" --objective "create the flag" '
            f'--acceptance "{acceptance}" --pass-looks-like "the flag exists after the change"',
            timeout=120,
            cwd=work,
        )
        check("accepts a criterion that fails on base", rc == 0, tail(out, 8))

        # 3. The gate must report failure before the work exists.
        rc, out, _ = run_shell(
            f'{me} gate run --contract .ai/contracts/make-flag.json',
            timeout=120,
            cwd=work,
        )
        check("gate fails on the un-worked tree", rc == 1, tail(out, 6))

        # 4. The bounded lane reaches PASS with a stub "model" that does the work.
        rc, out, _ = run_shell(
            f'{me} lane run --contract .ai/contracts/make-flag.json --max-attempts 2 '
            f'--model-cmd "{py} \\"{make_py}\\" # {{model}}"',
            timeout=300,
            cwd=work,
        )
        check("lane reaches a gate-verified PASS", rc == 0 and "verified by the gate itself" in out, tail(out, 12))

        # 5. A stub that does nothing must stop on the repeated-failure bound, not loop.
        check("bounded loop stops on a repeated identical failure", "STOPPED" in _stub_stuck_check(work, me, py))

    head("verdict")
    if failures:
        print(f"  FAIL — {len(failures)} check(s) failed: {', '.join(failures)}")
        return 1
    print("  PASS — the gate can refuse, and the lane can stop.")
    return 0


def _stub_stuck_check(work: Path, me: str, py: str) -> str:
    """Run a lane whose model does nothing; it must stop, not spin."""
    never = work / "never.flag"
    check_py = work / "check_never.py"
    check_py.write_text(
        "import os, sys\n"
        f"sys.exit(0 if os.path.exists({str(never)!r}) else 1)\n",
        encoding="utf-8",
    )
    contract = work / ".ai" / "contracts" / "stuck.json"
    contract.parent.mkdir(parents=True, exist_ok=True)
    contract.write_text(
        json.dumps(
            {
                "task": "stuck",
                "objective": "prove the bound",
                "acceptance": f"{py} \"{check_py}\"",
                "pass_looks_like": "never",
                "touches": [],
                "risk": "routine",
            }
        ),
        encoding="utf-8",
    )
    noop = f'{py} -c "pass"'
    _, out, _ = run_shell(
        f'{me} lane run --contract "{contract}" --max-attempts 3 --model-cmd "{noop} # {{model}}"',
        timeout=300,
        cwd=work,
    )
    return out


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="wl",
        description="worklane — portable governed development harness",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Typical session:\n"
            "  wl contract new --task \"fix tax rounding\" --objective \"...\" \\\n"
            "                  --acceptance \"python -m pytest tests/tax -q\" \\\n"
            "                  --pass-looks-like \"totals match to the cent\" --touches \"src/tax.py\"\n"
            "  wl lane run --contract .ai/contracts/fix-tax-rounding.json \\\n"
            "              --model-cmd \"pi --print --model {model} {prompt_file}\"\n"
            "  wl board\n"
        ),
    )
    sub = parser.add_subparsers(dest="command", required=True)

    doctor = sub.add_parser("doctor", help="check the environment")
    doctor.add_argument(
        "--vscode",
        action="store_true",
        help="also validate .vscode and .github customisation files (silent non-loading is the failure)",
    )
    doctor.set_defaults(func=cmd_doctor)

    contract = sub.add_parser("contract", help="task contracts").add_subparsers(dest="action", required=True)
    new = contract.add_parser("new", help="write a contract and prove its criterion fails now")
    new.add_argument("--task", required=True)
    new.add_argument("--objective", required=True)
    new.add_argument("--acceptance", required=True, help="command that FAILS on the current tree")
    new.add_argument("--pass-looks-like", dest="pass_looks_like", required=True)
    new.add_argument("--touches", default="", help="comma-separated path prefixes")
    new.add_argument("--risk", choices=["routine", "elevated", "high"], default="routine")
    new.add_argument("--timeout", type=int, default=900)
    new.set_defaults(func=cmd_contract_new)

    gate = sub.add_parser("gate", help="acceptance gate").add_subparsers(dest="action", required=True)
    gate_run = gate.add_parser("run", help="run the acceptance criterion")
    gate_run.add_argument("--contract")
    gate_run.add_argument("--acceptance")
    gate_run.add_argument("--task")
    gate_run.add_argument("--timeout", type=int, default=900)
    gate_run.set_defaults(func=cmd_gate_run)

    lane = sub.add_parser("lane", help="bounded repair loop").add_subparsers(dest="action", required=True)
    lane_run = lane.add_parser("run", help="dispatch a lane with chain fallback and bounded repair")
    lane_run.add_argument("--contract", required=True)
    lane_run.add_argument("--model-cmd", default="", help="template; {model} and {prompt_file} are substituted")
    lane_run.add_argument("--model", default="default-model", help="single model when --chain is not used")
    lane_run.add_argument("--chain", action="store_true", help="use tools/model-chain.txt")
    lane_run.add_argument("--max-attempts", type=int, default=2)
    lane_run.add_argument("--wall-clock", type=int, default=45, help="minutes")
    lane_run.add_argument("--cooldown", type=int, default=30, help="minutes to skip an exhausted model")
    lane_run.add_argument("--timeout", type=int, default=900)
    lane_run.add_argument("--dry-run", action="store_true")
    lane_run.set_defaults(func=cmd_lane_run)

    prompt = sub.add_parser("prompt", help="print the implementation prompt")
    prompt.add_argument("--contract", required=True)
    prompt.set_defaults(func=cmd_prompt)

    board = sub.add_parser("board", help="list recorded runs")
    board.add_argument("--limit", type=int, default=25)
    board.set_defaults(func=cmd_board)

    models = sub.add_parser("models", help="model availability ledger")
    models.add_argument("action", nargs="?", default="status", choices=["status", "mark"])
    models.add_argument("--model")
    models.add_argument("--state", choices=["exhausted", "ok"])
    models.add_argument("--minutes", type=int, default=30)
    models.add_argument("--reason", default="")
    models.set_defaults(func=cmd_models)

    sub.add_parser("selftest", help="prove the harness refuses and stops correctly").set_defaults(func=cmd_selftest)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
