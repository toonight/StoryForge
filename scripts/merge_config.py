#!/usr/bin/env python3
"""
StoryForge config merge

Merges StoryForge templates into an existing Claude Code configuration without
losing user settings. Safe to run repeatedly.

Usage:
    python scripts/merge_config.py settings  TEMPLATE TARGET [--backup-dir DIR]
    python scripts/merge_config.py claude-md TEMPLATE TARGET [--backup-dir DIR]

Exit codes: 0 done, 2 target is not valid JSON (left untouched).

Requires: Python 3.8+ (stdlib only, no pip dependencies)
"""

import argparse
import copy
import json
import os
import re
import shutil
import stat
import sys
from pathlib import Path

START = "<!-- storyforge:start -->"
END = "<!-- storyforge:end -->"

# Rules shipped by earlier versions that Claude Code never matched.
_OLD_PATHS = [
    "//.env", "//.env.*", ".env", ".env.*", "secrets/**", "~/.ssh/**", "~/.aws/**",
    "~/.config/gcloud/**", "~/.azure/**", "~/.kube/**", "~/.docker/**", "~/.npmrc",
    "~/.git-credentials",
]
OBSOLETE_RULES = {f"Write({p})" for p in _OLD_PATHS} | {
    f"{tool}({p})" for tool in ("Read", "Edit") for p in ("//.env", "//.env.*")
}

_MARKED_BLOCK = re.compile(re.escape(START) + r".*?" + re.escape(END) + r"\n?", re.DOTALL)
# Blocks appended by installers that had no markers.
_UNMARKED_BLOCK = re.compile(
    r"^# StoryForge\n+You are operating under the StoryForge execution framework"
    r".*?^Claude Code features\.\n?", re.DOTALL | re.MULTILINE)


# Texts found in the hooks of every release, and not merely in a path to StoryForge.
_STORYFORGE_HOOK = re.compile(
    r"StoryForge(?:: | reminder: | bell; | safety hooks')"
    r"|'BLOCKED: (?:force push|hard reset) requires explicit approval . remove this hook to proceed'")


def _is_storyforge_hook(hook):
    return _STORYFORGE_HOOK.search(hook.get("command", "")) is not None


def merge_settings(existing, template):
    """Return existing settings with the current StoryForge rules and hooks."""
    merged = copy.deepcopy(existing)

    permissions = merged.setdefault("permissions", {})
    deny = [r for r in permissions.get("deny", []) if r not in OBSOLETE_RULES]
    deny += [r for r in template.get("permissions", {}).get("deny", []) if r not in deny]
    permissions["deny"] = deny

    hooks = {}
    for event, groups in merged.get("hooks", {}).items():
        kept = []
        for group in groups:
            handlers = [h for h in group.get("hooks", []) if not _is_storyforge_hook(h)]
            if handlers:
                kept.append({**group, "hooks": handlers})
        if kept:
            hooks[event] = kept
    for event, groups in template.get("hooks", {}).items():
        hooks.setdefault(event, []).extend(copy.deepcopy(groups))
    if hooks:
        merged["hooks"] = hooks
    else:
        merged.pop("hooks", None)
    return merged


def merge_claude_md(existing, template):
    """Return existing text with exactly one, up-to-date StoryForge block."""
    text = _UNMARKED_BLOCK.sub("", _MARKED_BLOCK.sub("", existing)).rstrip()
    block = f"{START}\n{template.strip()}\n{END}\n"
    return f"{text}\n\n{block}" if text else block


def _write(target, text):
    """Replace target atomically, keeping its file mode and any symlink to it.

    Settings can hold tokens, so the temp file is private from the start.
    """
    target = target.resolve()
    mode = stat.S_IMODE(target.stat().st_mode) if target.exists() else 0o600
    tmp = target.with_name(f"{target.name}.storyforge-{os.getpid()}.tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        os.chmod(tmp, mode)
        os.replace(tmp, target)
    except BaseException:
        tmp.unlink()
        raise


def main(argv=None):
    parser = argparse.ArgumentParser(description="Merge StoryForge config into an existing one.")
    parser.add_argument("kind", choices=["settings", "claude-md"])
    parser.add_argument("template", type=Path)
    parser.add_argument("target", type=Path)
    parser.add_argument("--backup-dir", type=Path)
    args = parser.parse_args(argv)

    template = args.template.read_text(encoding="utf-8")
    current = args.target.read_text(encoding="utf-8-sig") if args.target.is_file() else ""

    if args.kind == "settings":
        try:
            existing = json.loads(current) if current.strip() else {}
            if not isinstance(existing, dict):
                raise ValueError("top level is not an object")
        except ValueError as e:
            print(f"  ERROR: {args.target} is not valid JSON ({e}). Left untouched.", file=sys.stderr)
            return 2
        merged = merge_settings(existing, json.loads(template))
        if current and merged == existing:
            print(f"  UP TO DATE: {args.target.name}")
            return 0
        result = json.dumps(merged, indent=2, ensure_ascii=False) + "\n"
    else:
        result = merge_claude_md(current, template)
        if result == current:
            print(f"  UP TO DATE: {args.target.name}")
            return 0

    if current and args.backup_dir:
        args.backup_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(args.target, args.backup_dir / args.target.name)
        print(f"  BACKED UP: {args.backup_dir / args.target.name}")
    args.target.parent.mkdir(parents=True, exist_ok=True)
    _write(args.target, result)
    print(f"  MERGED: {args.target.name}")
    return 0


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
