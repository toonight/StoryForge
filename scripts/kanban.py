#!/usr/bin/env python3
"""
StoryForge Kanban core

Parses .kanban/ and generates board.md. Used by the terminal dashboard, the
web UI and the PostToolUse hook, so they always show the same state.

Story and feature files are the source of truth. The part of board.md between
the storyforge:board markers is generated from them; the rest is left alone.

Usage:
    python kanban.py sync  [PROJECT] [--adopt]   Regenerate board.md
    python kanban.py check [PROJECT]             Report inconsistencies (exit 1 if any)

A board.md without markers was written by hand and is never overwritten.
--adopt converts it and keeps the original as board.legacy.md.

Requires: Python 3.8+ (stdlib only, no pip dependencies)
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

STATUSES = ["Backlog", "Ready", "In Progress", "Review", "Done"]
BOARD_START = "<!-- storyforge:board:start -->"
BOARD_END = "<!-- storyforge:board:end -->"
BOARD_NOTE = "<!-- Generated from stories/ and features/. Edit those files, not this section. -->"


class ManualBoard(Exception):
    """board.md has no markers, so it was written by hand."""


# --- Markdown ---

def read_text(path: Path) -> str:
    """Read a file, tolerating a BOM and invalid bytes. Missing files are empty."""
    if not path.is_file():
        return ""
    return path.read_text(encoding="utf-8-sig", errors="replace")


def _cells(line: str) -> list[str]:
    line = line.strip()
    line = line[1:] if line.startswith("|") else line
    if line.endswith("|") and not line.endswith("\\|"):
        line = line[:-1]
    return [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", line)]


def parse_table_rows(text: str) -> list[dict[str, str]]:
    """Parse the first markdown table into a list of dicts. Empty cells are kept."""
    lines = [line.strip() for line in text.splitlines()]
    start = next((i for i, (line, below) in enumerate(zip(lines, lines[1:]))
                  if line.startswith("|") and below.startswith("|")
                  and all(re.match(r"^:?-+:?$", c) for c in _cells(below))), None)
    if start is None:
        return []
    headers = _cells(lines[start])
    rows = []
    for line in lines[start + 2:]:
        if not line.startswith("|"):
            break
        cells = _cells(line)
        cells += [""] * (len(headers) - len(cells))
        rows.append(dict(zip(headers, cells)))
    return rows


def _sections(text: str, level: int) -> list[tuple[str, str]]:
    """Return (title, body) for headings of one level, up to the next equal or higher one."""
    lines = text.splitlines()
    headings = []
    for i, line in enumerate(lines):
        m = re.match(r"^(#{2,6})\s+(.*?)\s*$", line)
        if m:
            headings.append((i, len(m.group(1)), m.group(2)))
    result = []
    for n, (start, depth, title) in enumerate(headings):
        if depth == level:
            end = next((i for i, d, _ in headings[n + 1:] if d <= level), len(lines))
            result.append((title, "\n".join(lines[start + 1:end]).strip()))
    return result


def extract_section(text: str, heading: str) -> str:
    """Return the content under a ## or ### heading."""
    for level in (2, 3):
        for title, body in _sections(text, level):
            if title.lower() == heading.lower():
                return body
    return ""


def count_checkboxes(text: str) -> tuple[int, int]:
    """Return (checked, total) checkboxes."""
    boxes = re.findall(r"^\s*[-*] \[([ xX])\]", text, re.MULTILINE)
    return sum(1 for b in boxes if b != " "), len(boxes)


def _meta(text: str, key: str) -> str:
    m = re.search(rf"^[ \t]*(?:[-*][ \t]+)?\*\*{re.escape(key)}(?:\*\*:|:\*\*)[ \t]*(.*?)[ \t]*$",
                  text, re.MULTILINE | re.IGNORECASE)
    return m.group(1) if m else ""


def _title(text: str, fallback: str) -> str:
    m = re.search(r"^#[ \t]+(?:(?:STORY|FEAT)-\d+:?[ \t]*)?(.*?)[ \t]*$", text, re.MULTILINE)
    return (m.group(1) if m else "") or fallback


def _is_placeholder(value: str) -> bool:
    return not value or value.startswith("(")


def normalize_status(value: str) -> str | None:
    """Return the canonical status, or None if it is not a known state."""
    key = re.sub(r"[\s_-]+", "", value).lower()
    return next((s for s in STATUSES if s.replace(" ", "").lower() == key), None)


def _number(item_id: str) -> int:
    return int(item_id.rsplit("-", 1)[1])


def _refs(prefix: str, text: str) -> list[str]:
    return sorted(set(re.findall(rf"\b{prefix}-\d+\b", text)), key=_number)


# --- Stories and features ---

def _item_files(folder: Path, prefix: str) -> list[Path]:
    files = [f for f in folder.glob(f"{prefix}-*.md") if re.match(rf"^{prefix}-\d+$", f.stem)]
    return sorted(files, key=lambda f: _number(f.stem))


def load_story(path: Path) -> dict:
    """Parse a STORY-NNN.md file."""
    text = read_text(path)
    raw_status = _meta(text, "Status")
    has_section = re.search(r"^#{2,3}[ \t]+Acceptance Criteria[ \t]*$", text, re.MULTILINE | re.IGNORECASE)
    criteria_text = extract_section(text, "Acceptance Criteria") if has_section else text
    criteria = [{"text": label.strip(), "done": mark != " "} for mark, label in
                re.findall(r"^\s*[-*] \[([ xX])\][ \t]*(.*)$", criteria_text, re.MULTILINE)]
    github = _meta(text, "GitHub")
    return {
        "id": path.stem,
        "file": path.name,
        "title": _title(text, path.stem),
        "feature": _meta(text, "Feature"),
        "initiative": _meta(text, "Initiative"),
        "status": normalize_status(raw_status) or "Backlog",
        "raw_status": raw_status,
        "created": _meta(text, "Created"),
        "depends_on": _refs("STORY", _meta(text, "Depends-On")),
        "github_ref": "" if _is_placeholder(github) else github,
        "criteria": criteria,
        "criteria_done": sum(1 for c in criteria if c["done"]),
        "criteria_total": len(criteria),
    }


def load_feature(path: Path) -> dict:
    """Parse a FEAT-NNN.md file."""
    text = read_text(path)
    raw_status = _meta(text, "Status")
    return {
        "id": path.stem,
        "file": path.name,
        "title": _title(text, path.stem),
        "initiative": _meta(text, "Initiative"),
        "status": normalize_status(raw_status) or "Backlog",
        "raw_status": raw_status,
        "created": _meta(text, "Created"),
        "goal": extract_section(text, "Goal"),
        "story_refs": _refs("STORY", extract_section(text, "Stories")),
    }


# --- Sprint and backlog ---

def current_sprint(text: str) -> dict | None:
    """Return the sprint being worked on, or None if none is planned."""
    for title, body in _sections(text, 2):
        m = re.match(r"^Current Sprint:\s*(.*)$", title, re.IGNORECASE)
        if m and not _is_placeholder(m.group(1)):
            goal = re.search(r"^- Goal:[ \t]*(.*?)[ \t]*$", body, re.MULTILINE)
            return {
                "name": m.group(1),
                "goal": goal.group(1) if goal and not _is_placeholder(goal.group(1)) else "",
                "rows": parse_table_rows(extract_section(body, "Sprint Backlog")),
            }
    return None


def completed_sprints(text: str) -> list[dict]:
    """Return the sprints under "## Completed Sprints", oldest first, with their results."""
    result = []
    for title, body in _sections(extract_section(text, "Completed Sprints"), 3):
        m = re.search(r"Result:\D*(\d+)\s*/\s*(\d+)", body)
        if m:
            done, total = int(m.group(1)), int(m.group(2))
        else:
            rows = parse_table_rows(body)
            done, total = sum(1 for r in rows if r.get("Status") == "Done"), len(rows)
        if total:
            result.append({"name": title, "done": done, "total": total})
    return result


def backlog_items(text: str) -> list[dict]:
    """Return items from the backlog sections, with their detail bullets."""
    items = []
    for title, body in _sections(text, 2):
        if title.lower() not in ("backlog items", "discovered during implementation") \
                and "future work" not in title.lower():
            continue
        under_heading = False
        for line in body.splitlines():
            heading = re.match(r"^###\s+(.*?)\s*$", line)
            bullet = re.match(r"^(\s*)[-*]\s+(.*?)\s*$", line)
            if heading:
                items.append({"title": heading.group(1), "details": []})
                under_heading = True
            elif bullet and not _is_placeholder(bullet.group(2)):
                if items and (under_heading or bullet.group(1)):
                    items[-1]["details"].append(bullet.group(2))
                else:
                    items.append({"title": bullet.group(2), "details": []})
    return items


# --- Board ---

def _load_items(kanban_dir: Path) -> tuple[list[dict], list[dict]]:
    return ([load_story(f) for f in _item_files(kanban_dir / "stories", "STORY")],
            [load_feature(f) for f in _item_files(kanban_dir / "features", "FEAT")])


def _load_features(board: str, feature_files: list[dict]) -> list[dict]:
    """Feature files, plus rows of a hand-written board that have no file yet."""
    features = []
    for f in feature_files:
        initiative = _refs("INIT", f["initiative"])
        features.append({"id": f["id"], "title": f["title"], "status": f["status"],
                         "initiative": initiative[0] if initiative else f["initiative"]})
    known = {f["id"] for f in features}
    for row in parse_table_rows(extract_section(board, "Features")):
        if re.match(r"^FEAT-\d+$", row.get("ID", "")) and row["ID"] not in known:
            features.append({"id": row["ID"], "title": row.get("Title", ""),
                             "status": row.get("Status", ""), "initiative": row.get("Initiative", "")})
    return features


def _load_initiatives(board: str, backlog: str, items: list[dict]) -> list[dict]:
    found: dict[str, dict] = {}

    def add(init_id: str, title: str = "", status: str = "") -> None:
        entry = found.setdefault(init_id, {"id": init_id, "title": "", "status": ""})
        if not entry["title"] and not _is_placeholder(title):
            entry["title"] = title
        entry["status"] = entry["status"] or status

    for title, body in _sections(extract_section(backlog, "Initiatives"), 3):
        m = re.match(r"^(INIT-\d+)[ \t]*[-:]?[ \t]*(.*)$", title)
        if m and not _is_placeholder(m.group(2)):
            status = re.search(r"^- Status:[ \t]*(.*?)[ \t]*$", body, re.MULTILINE)
            add(m.group(1), m.group(2), status.group(1) if status else "")
    for row in parse_table_rows(extract_section(board, "Initiatives")):
        if re.match(r"^INIT-\d+$", row.get("ID", "")):
            add(row["ID"], row.get("Title", ""), row.get("Status", ""))
    for item in items:
        m = re.match(r"^(INIT-\d+)[ \t]*[-:]?[ \t]*(.*)$", item["initiative"])
        if m:
            add(m.group(1), m.group(2))
    return sorted(found.values(), key=lambda i: _number(i["id"]))


def _manual_statuses(board: str) -> dict[str, str]:
    """Return the column of each story in a hand-written board."""
    result = {}
    for status in STATUSES:
        for line in extract_section(board, status).splitlines():
            m = re.match(r"^\s*(?:\||[-*])\W*(STORY-\d+)\b", line)
            if m:
                result[m.group(1)] = status
    return result


def _missing(kanban_dir: Path, folder: str, prefix: str) -> list[str]:
    refs = _refs(prefix, read_text(kanban_dir / "board.md"))
    return [r for r in refs if not (kanban_dir / folder / f"{r}.md").is_file()]


def missing_stories(kanban_dir: Path) -> list[str]:
    """Return stories named in board.md that have no file."""
    return _missing(kanban_dir, "stories", "STORY")


def missing_features(kanban_dir: Path) -> list[str]:
    """Return features named in board.md that have no file."""
    return _missing(kanban_dir, "features", "FEAT")


def _has_markers(board: str) -> bool:
    return BOARD_START in board and BOARD_END in board.split(BOARD_START, 1)[1]


def _status_conflicts(board: str, stories: list[dict]) -> list[str]:
    """Return stories whose column in a hand-written board differs from their file."""
    by_id = {s["id"]: s["status"] for s in stories}
    return [f"{story_id} is {status} in board.md but {by_id[story_id]} in its file."
            for story_id, status in _manual_statuses(board).items()
            if by_id.get(story_id, status) != status]


def _warnings(kanban_dir: Path, board: str, stories: list[dict], features: list[dict]) -> list[str]:
    warnings = []
    for item in stories + features:
        if normalize_status(item["raw_status"]) is None:
            warnings.append(f"{item['id']}: unknown status '{item['raw_status']}', shown as Backlog. "
                            f"Use one of: {', '.join(STATUSES)}.")
    story_ids = {s["id"] for s in stories}
    feature_ids = {f["id"] for f in features}
    for s in stories:
        refs = _refs("FEAT", s["feature"])
        if not refs:
            warnings.append(f"{s['id']}: no feature (FEAT-NNN).")
        for ref in refs:
            if ref not in feature_ids:
                warnings.append(f"{s['id']}: feature {ref} has no file in features/.")
        for ref in s["depends_on"]:
            if ref not in story_ids:
                warnings.append(f"{s['id']}: depends on {ref}, which has no file in stories/.")
    for f in features:
        for ref in f["story_refs"]:
            if ref not in story_ids:
                warnings.append(f"{f['id']}: lists {ref}, which has no file in stories/.")
    active = [s["id"] for s in stories if s["status"] == "In Progress"]
    if len(active) > 1:
        warnings.append(f"Several stories are In Progress: {', '.join(active)}.")

    if _has_markers(board):
        if _replace_generated(board, stories, features) != board:
            warnings.append("board.md is out of date. Run: kanban.py sync")
        return warnings
    for folder, refs in (("stories", missing_stories(kanban_dir)),
                         ("features", missing_features(kanban_dir))):
        if refs:
            warnings.append(f"board.md names {', '.join(refs)}, with no file in {folder}/.")
    return warnings + _status_conflicts(board, stories)


def load_board(kanban_dir: Path) -> dict:
    """Load everything the dashboards display."""
    stories, feature_files = _load_items(kanban_dir)
    board = read_text(kanban_dir / "board.md")
    backlog = read_text(kanban_dir / "backlog.md")
    sprint = current_sprint(read_text(kanban_dir / "sprint.md"))
    return {
        "stories": stories,
        "features": _load_features(board, feature_files),
        "feature_files": feature_files,
        "initiatives": _load_initiatives(board, backlog, feature_files + stories),
        "sprint": sprint["name"] if sprint else None,
        "backlog_items": backlog_items(backlog),
        "missing_stories": missing_stories(kanban_dir),
        "missing_features": missing_features(kanban_dir),
        "warnings": _warnings(kanban_dir, board, stories, feature_files),
    }


# --- Board generation ---

def _table(headers: list[str], rows: list[list[str]]) -> str:
    lines = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    lines += ["| " + " | ".join(c.replace("|", "\\|") for c in row) + " |" for row in rows]
    return "\n".join(lines)


def _generated(stories: list[dict], features: list[dict]) -> str:
    parts = [BOARD_START, BOARD_NOTE, "", "## Stories", ""]
    for status in STATUSES:
        rows = [[s["id"], s["title"], ", ".join(_refs("FEAT", s["feature"])),
                 f"{s['criteria_done']}/{s['criteria_total']}"]
                for s in stories if s["status"] == status]
        parts += [f"### {status}", "",
                  _table(["ID", "Title", "Feature", "Criteria"], rows) if rows else "(No stories)", ""]
    rows = []
    for f in features:
        own = [s for s in stories if f["id"] in _refs("FEAT", s["feature"])]
        done = sum(1 for s in own if s["status"] == "Done")
        rows.append([f["id"], f["title"], ", ".join(_refs("INIT", f["initiative"])),
                     f["status"], f"{done}/{len(own)}"])
    parts += ["## Features", "",
              _table(["ID", "Title", "Initiative", "Status", "Stories done"], rows) if rows
              else "(No features)", "", BOARD_END]
    return "\n".join(parts)


def _replace_generated(board: str, stories: list[dict], features: list[dict]) -> str:
    start = board.index(BOARD_START)
    end = board.index(BOARD_END, start) + len(BOARD_END)
    return board[:start] + _generated(stories, features) + board[end:]


def _write(path: Path, text: str) -> None:
    newline = "\r\n" if path.is_file() and b"\r\n" in path.read_bytes() else "\n"
    tmp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    with open(tmp, "w", encoding="utf-8", newline=newline) as f:
        f.write(text)
    os.replace(tmp, path)


def sync_board(kanban_dir: Path, adopt: bool = False) -> bool:
    """Regenerate board.md from story and feature files. Returns True if it changed."""
    path = kanban_dir / "board.md"
    board = read_text(path)
    stories, features = _load_items(kanban_dir)

    if _has_markers(board):
        new = _replace_generated(board, stories, features)
    else:
        if board.strip():
            if not adopt:
                raise ManualBoard("board.md was written by hand, so it was left unchanged. "
                                  "Run kanban.py sync --adopt to generate it from now on; "
                                  "the original is kept as board.legacy.md.")
            legacy = kanban_dir / "board.legacy.md"
            if legacy.exists():
                raise ValueError("board.legacy.md already exists. Move it away first.")
            lost = missing_stories(kanban_dir) + missing_features(kanban_dir)
            if lost:
                raise ValueError(f"{', '.join(lost)} exist only in board.md. "
                                 "Create their files in stories/ and features/ first.")
            legacy.write_bytes(path.read_bytes())
        heading = re.match(r"\s*(# .*)", board)
        title = heading.group(1) if heading else f"# {kanban_dir.resolve().parent.name} Kanban Board"
        new = f"{title}\n\n{_generated(stories, features)}\n"

    if new == board:
        return False
    _write(path, new)
    return True


# --- Command line ---

def _hook(kanban_dir: Path) -> None:
    """PostToolUse hook: sync, then tell Claude only what it needs to know."""
    notes = []
    try:
        try:
            if sync_board(kanban_dir):
                notes.append("board.md was regenerated from the story and feature files. "
                             "Do not edit it by hand.")
        except ManualBoard as e:
            notes.append(str(e))
        notes += load_board(kanban_dir)["warnings"]
    except Exception as e:  # a hook must never disturb the edit that triggered it
        notes.append(f"board.md could not be regenerated ({e}).")
    if notes:
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PostToolUse", "additionalContext": "StoryForge: " + " ".join(notes)}}))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Keep .kanban/board.md in line with story files.")
    parser.add_argument("command", choices=["sync", "check", "hook"])
    parser.add_argument("project", nargs="?", type=Path, default=Path("."))
    parser.add_argument("--adopt", action="store_true", help="convert a hand-written board.md")
    # With older Pythons (3.9 for one), parse_args rejects a project given after --adopt
    args = parser.parse_intermixed_args(argv)
    kanban_dir = args.project / ".kanban"

    if not kanban_dir.is_dir():
        if args.command == "hook":
            return 0
        print(f"Error: no .kanban/ directory in {args.project.resolve()}", file=sys.stderr)
        return 1
    if args.command == "hook":
        _hook(kanban_dir)
        return 0
    conflicts = []
    if args.command == "sync":
        board = read_text(kanban_dir / "board.md")
        if args.adopt and not _has_markers(board):
            conflicts = _status_conflicts(board, _load_items(kanban_dir)[0])
        try:
            changed = sync_board(kanban_dir, adopt=args.adopt)
        except (ManualBoard, ValueError) as e:
            print(f"Error: {e}", file=sys.stderr)
            return 1
        print("board.md updated." if changed else "board.md is up to date.")
        for conflict in conflicts:
            print(f"WARNING: {conflict} The file was used; the old board is in board.legacy.md.")

    warnings = load_board(kanban_dir)["warnings"]
    for warning in warnings:
        print(f"WARNING: {warning}")
    if args.command == "check":
        print(f"{len(warnings)} warning(s)." if warnings else "No inconsistencies found.")
        return 1 if warnings else 0
    return 0


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
