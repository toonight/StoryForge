"""Shared helpers for tests that execute hooks, scripts and permission rules."""

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).parent.parent
HOME_SETTINGS = REPO_ROOT / "templates" / "home" / ".claude" / "settings.json"
PROJECT_SETTINGS = REPO_ROOT / "templates" / "project" / ".claude" / "settings.json"
SAMPLE_SETTINGS = REPO_ROOT / "examples" / "sample-project" / ".claude" / "settings.json"
REPO_SETTINGS = REPO_ROOT / ".claude" / "settings.json"


def load_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def find_bash():
    """Return a usable bash. On Windows, skip System32's bash.exe (WSL launcher)."""
    if sys.platform != "win32":
        return shutil.which("bash")
    git = shutil.which("git")
    if git:
        for parent in Path(git).resolve().parents:
            candidate = parent / "bin" / "bash.exe"
            if candidate.is_file():
                return str(candidate)
    return None


def run_hook_command(command, cwd, stdin="", project_dir=None):
    """Run a hook the way Claude Code does: Git Bash on Windows, sh elsewhere."""
    shell = find_bash() if sys.platform == "win32" else "sh"
    env = dict(os.environ, CLAUDE_PROJECT_DIR=Path(project_dir or cwd).as_posix())
    return subprocess.run([shell, "-c", command], cwd=cwd, input=stdin.encode("utf-8"),
                          capture_output=True, env=env, timeout=300)


def run_bash(args, cwd=None, stdin="", env=None, timeout=300):
    full_env = dict(os.environ)
    full_env.update(env or {})
    return subprocess.run(
        [find_bash(), *args], cwd=cwd, input=stdin.encode("utf-8"),
        capture_output=True, env=full_env, timeout=timeout,
    )


# --- Permission rules -------------------------------------------------------
# Reference implementation of the matching rules documented at
# https://code.claude.com/docs/en/permissions (wildcards, compound commands).
# tests/test_guardrails_e2e.py checks the same commands against Claude Code itself.

def split_subcommands(command):
    """Split on shell operators that are outside quotes."""
    parts, current, quote, i = [], "", None, 0
    while i < len(command):
        ch = command[i]
        if quote:
            quote = None if ch == quote else quote
        elif ch in "'\"":
            quote = ch
        elif ch in ";|&\n":
            parts.append(current)
            current = ""
            i += 1
            continue
        current += ch
        i += 1
    parts.append(current)
    return [p.strip() for p in parts if p.strip()]


def rule_matches(rule, tool, command):
    m = re.match(r"^(\w+)\((.*)\)$", rule, re.DOTALL)
    if not m or m.group(1) != tool:
        return False
    pattern = m.group(2).replace("\\\\", "\\")  # a doubled backslash is a literal one
    regex = ".*".join(re.escape(p) for p in pattern.split("*"))
    if pattern.endswith(" *") and pattern.count("*") == 1:
        regex = re.escape(pattern[:-2]) + r"(?: .*)?"
    flags = re.DOTALL | (re.IGNORECASE if tool == "PowerShell" else 0)
    return re.match(rf"^{regex}$", command, flags) is not None


def is_denied(settings, tool, command):
    deny = settings.get("permissions", {}).get("deny", [])
    return any(
        rule_matches(rule, tool, sub)
        for sub in split_subcommands(command) for rule in deny
    )
