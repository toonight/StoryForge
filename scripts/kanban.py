#!/usr/bin/env python3
"""
StoryForge Kanban core

Parses .kanban/ and generates board.md. Used by the terminal dashboard, the
web UI and the PostToolUse hook, so they always show the same state.

Story and feature files are the source of truth. The part of board.md between
the storyforge:board markers is generated from them; the rest is left alone.

Usage:
    python kanban.py sync  [PROJECT] [--adopt | --import]   Regenerate board.md
    python kanban.py check [PROJECT]                        Report inconsistencies (exit 1 if any)

A board.md without markers was written by hand and is never overwritten.
--adopt converts it and keeps the original as board.legacy.md.
--import does the same, after creating the stories and features that exist only
in board.md and copying its progress notes and priority order into the story files.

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
CROSS_CUTTING = r"\b(?:cross-cutting|transvers(?:e|al))\b"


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


def _meta_line(text: str, key: str) -> re.Match | None:
    """Find "- **Key**: value", or "- Key: value" before the first section, where it cannot be prose.

    The SessionStart hook reads the status the same way: keep them in line.
    """
    flags = re.MULTILINE | re.IGNORECASE
    name = re.escape(key)
    header = _header(text)
    found = [re.search(rf"^[ \t]*(?:[-*][ \t]+)?\*\*{name}(?:\*\*:|:\*\*)[ \t]*(.*?)[ \t]*$", text, flags),
             re.search(rf"^[ \t]*[-*][ \t]+{name}:[ \t]*(.*?)[ \t]*$", header, flags)]
    return min((m for m in found if m), key=lambda m: m.start(), default=None)


def _meta(text: str, key: str) -> str:
    m = _meta_line(text, key)
    return m.group(1) if m else ""


def _title(text: str, fallback: str) -> str:
    m = re.search(r"^#[ \t]+(?:(?:STORY|FEAT)-\d+(?:[^\S\n]*:)?[ \t]*)?(.*?)[ \t]*$", text, re.MULTILINE)
    return (m.group(1) if m else "") or fallback


def _is_placeholder(value: str) -> bool:
    return not value or value.startswith("(")


def normalize_status(value: str) -> str | None:
    """Return the canonical status, or None if it is not a known state. "Done (note)" is Done."""
    key = re.sub(r"[\s_-]+", "", value.split("(", 1)[0]).lower()
    return next((s for s in STATUSES if s.replace(" ", "").lower() == key), None)


def _progress(text: str) -> str:
    """Return the Progress field, or else the note that follows the status in parentheses."""
    progress = _meta(text, "Progress")
    if not _is_placeholder(progress):
        return progress
    status = _meta(text, "Status")
    if "(" not in status or normalize_status(status) is None:
        return ""
    note = status[status.index("("):]
    return note[1:-1].strip() if re.fullmatch(r"\((?:[^()]|\([^()]*\))*\)", note) else note


def _priority(text: str) -> int | None:
    m = re.match(r"(\d+)[ \t]*(?:\(|$)", _meta(text, "Priority"))
    return int(m.group(1)) if m else None


def _header(text: str) -> str:
    """Return what stands above the first section, where a field cannot be prose."""
    return re.split(r"^##", text, maxsplit=1, flags=re.MULTILINE)[0]


def _by_priority(story: dict) -> tuple[bool, int, int]:
    """Sort key: lowest priority number first, then by ID. Done stories only sort by ID."""
    ranked = story["priority"] is not None and story["status"] != "Done"
    return not ranked, story["priority"] if ranked else 0, _number(story["id"])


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
        "progress": _progress(text),
        "priority": _priority(text),
        "raw_priority": _meta(text, "Priority"),
        "created": _meta(text, "Created"),
        "risk": _meta(_header(text), "Risk"),
        "reviewed": _meta(_header(text), "Reviewed"),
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
        "progress": _progress(text),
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
    stories = [load_story(f) for f in _item_files(kanban_dir / "stories", "STORY")]
    return (sorted(stories, key=_by_priority),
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


def _parse_entry(text: str) -> dict:
    """Split "Title (FEAT-NNN) - note", as found after a story ID in a hand-written board."""
    text = re.sub(r"^\]\([^)]*\)", "", text).lstrip("\u00a0 \t:*_]\u2014\u2013-")
    m = re.search(rf"\(([^()]*(?:\bFEAT-\d+\b|{CROSS_CUTTING})[^()]*)\)", text, re.IGNORECASE)
    if m:
        title, feature, note = text[:m.start()], m.group(1), text[m.end():]
    else:
        title, _, note = re.sub(r"\s+[\u2014\u2013-]+\s+", "\n", text, count=1).partition("\n")
        feature = ""
    return {"title": title.strip(" \t*"), "feature": feature,
            "note": note.strip().lstrip("\u00a0 \t:;,\u2014\u2013-")}


def _manual_entries(board: str) -> dict[str, dict]:
    """Return the stories listed in a hand-written board: status, title, feature and note."""
    entries: dict[str, dict] = {}
    for status in STATUSES:
        texts: dict[str, str] = {}
        headers: list[str] = []
        current = None
        for line in extract_section(board, status).splitlines():
            bullet = re.match(r"^\s*[-*]\W*(STORY-\d+)\b(.*)$", line)
            if bullet:
                current = bullet.group(1)
                texts[current] = bullet.group(2)
            elif current and re.match(r"^\s+\S", line):
                texts[current] += " " + line.strip()
            else:
                current = None
            if line.lstrip().startswith("|"):
                cells = _cells(line)
                m = re.match(r"^\W*(STORY-\d+)\b", cells[0])
                if m:
                    row = dict(zip((h.lower() for h in headers), cells))
                    note = row.get("progress") or row.get("notes") or row.get("note") or ""
                    entries[m.group(1)] = {"status": status, "title": row.get("title", ""),
                                           "feature": row.get("feature", ""), "note": note}
                elif not re.match(r"^:?-+:?$", cells[0]):
                    headers = cells
        for story_id, text in texts.items():
            entries[story_id] = {"status": status, **_parse_entry(text)}
    return entries


def _manual_statuses(board: str) -> dict[str, str]:
    """Return the column of each story in a hand-written board."""
    return {story_id: entry["status"] for story_id, entry in _manual_entries(board).items()}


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


def dependency_loops(stories: list[dict]) -> list[list[str]]:
    """Return loops of unfinished stories that wait for each other, one per group, as a path back to its start."""
    needs = {s["id"]: s["depends_on"] for s in sorted(stories, key=lambda s: _number(s["id"]))
             if s["status"] != "Done"}

    def explore(start: str) -> dict[str, str]:
        """Return every story that start waits for, each with the one that leads to it."""
        came_from: dict[str, str] = {}
        queue = [start]
        for current in queue:
            for ref in needs[current]:
                if ref in needs and ref not in came_from:
                    came_from[ref] = current
                    queue.append(ref)
        return came_from

    loops, seen = [], []
    for start in needs:
        came_from = explore(start)
        if start not in came_from or any(start in group and first in came_from for first, group in seen):
            continue
        seen.append((start, came_from))
        path = [start, came_from[start]]
        while path[-1] != start:
            path.append(came_from[path[-1]])
        loops.append(path[::-1])
    return loops


def _plan_warnings(stories: list[dict]) -> list[str]:
    """Report what story files contradict together: order of the work, and missing reviews."""
    warnings = [f"Stories wait for each other in a loop: {' -> '.join(loop)}." for loop in dependency_loops(stories)]
    status = {s["id"]: s["status"] for s in stories}
    for s in stories:
        if s["status"] in ("In Progress", "Review", "Done"):
            warnings += [f"{s['id']} is {s['status']}, but it depends on {ref}, which is {status[ref]}."
                         for ref in s["depends_on"] if ref in status
                         and STATUSES.index(status[ref]) < STATUSES.index(s["status"])]
        risk = s["risk"].split("(", 1)[0].strip().lower()
        if risk not in ("", "normal", "high"):
            warnings.append(f"{s['id']}: unknown risk '{s['risk']}'. Use Normal or High.")
        elif risk == "high" and s["status"] == "Done" and not re.search(r"\d{4}-\d{2}-\d{2}", s["reviewed"]):
            warnings.append(f"{s['id']} is Done and high-risk, but its Reviewed field has no dated review.")
    return warnings


def _warnings(kanban_dir: Path, board: str, stories: list[dict], features: list[dict]) -> list[str]:
    warnings = []
    for item in stories + features:
        if normalize_status(item["raw_status"]) is None:
            warnings.append(f"{item['id']}: unknown status '{item['raw_status']}', shown as Backlog. "
                            f"Use one of: {', '.join(STATUSES)}.")
    story_ids = {s["id"] for s in stories}
    feature_ids = {f["id"] for f in features}
    for s in stories:
        if s["priority"] is None and not _is_placeholder(s["raw_priority"]):
            warnings.append(f"{s['id']}: priority '{s['raw_priority']}' is not a whole number, so it is ignored.")
        refs = _refs("FEAT", s["feature"])
        if not refs and not re.search(CROSS_CUTTING, s["feature"], re.IGNORECASE):
            warnings.append(f"{s['id']}: no feature (FEAT-NNN, or Cross-cutting).")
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
    warnings += _plan_warnings(stories)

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


def _feature_cell(feature: str) -> str:
    cross_cutting = re.search(CROSS_CUTTING, feature, re.IGNORECASE)
    return ", ".join(_refs("FEAT", feature)) or ("Cross-cutting" if cross_cutting else "")


def _generated(stories: list[dict], features: list[dict]) -> str:
    parts = [BOARD_START, BOARD_NOTE, "", "## Stories", ""]
    for status in STATUSES:
        column = [s for s in stories if s["status"] == status]
        headers = ["ID", "Title", "Feature", "Criteria"]
        rows = [[s["id"], s["title"], _feature_cell(s["feature"]),
                 f"{s['criteria_done']}/{s['criteria_total']}"] for s in column]
        if any(s["progress"] for s in column):
            headers.append("Progress")
            rows = [row + [s["progress"]] for row, s in zip(rows, column)]
        parts += [f"### {status}", "", _table(headers, rows) if rows else "(No stories)", ""]
    rows = []
    for f in features:
        own = [s for s in stories if f["id"] in _refs("FEAT", s["feature"])]
        done = sum(1 for s in own if s["status"] == "Done")
        rows.append([f["id"], f["title"], ", ".join(_refs("INIT", f["initiative"])),
                     f["status"] + (f" ({f['progress']})" if f["progress"] else ""),
                     f"{done}/{len(own)}"])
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


def _add_field(path: Path, key: str, value: str) -> bool:
    """Add a "Key: value" line below the status, leaving every other byte as it is."""
    try:
        text = path.read_bytes().decode("utf-8")
    except UnicodeDecodeError:
        return False
    unix = text.replace("\r\n", "\n")
    m = _meta_line(unix, "Status")
    if not m:
        return False
    label = re.sub("status", key, unix[m.start():m.start(1)], flags=re.IGNORECASE).rstrip()
    lines = text.split("\n")
    number = unix.count("\n", 0, m.start(1))
    ending = "\r" if lines[number].endswith("\r") else ""
    lines.insert(number + 1, f"{label} {value}{ending}")
    tmp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    tmp.write_bytes("\n".join(lines).encode("utf-8"))
    os.replace(tmp, path)
    return True


def _import_priorities(entries: dict[str, dict], stories: list[dict]) -> dict[str, int]:
    """Number the Ready and Backlog stories in board order, unless that order is already by ID."""
    columns = [[i for i, e in entries.items() if e["status"] == status] for status in ("Ready", "Backlog")]
    if all(c == sorted(c, key=_number) for c in columns) or any(s["priority"] is not None for s in stories):
        return {}
    return {story_id: 10 * n for n, story_id in enumerate(columns[0] + columns[1], start=1)}


def import_board(kanban_dir: Path) -> list[str]:
    """Move what only a hand-written board.md holds into story and feature files.

    Returns what was done. Raises ValueError, before any change, if something would be lost.
    """
    board = read_text(kanban_dir / "board.md")
    if _has_markers(board):
        return []
    if (kanban_dir / "board.legacy.md").exists():
        raise ValueError("board.legacy.md already exists. Move it away first.")
    stories, feature_files = _load_items(kanban_dir)
    entries = _manual_entries(board)
    features = {f["id"]: f for f in _load_features(board, feature_files)}
    new_stories, new_features = missing_stories(kanban_dir), missing_features(kanban_dir)
    lost = [i for i in new_stories if i not in entries] + [i for i in new_features if i not in features]
    if lost:
        raise ValueError(f"board.md mentions {', '.join(lost)} without an entry to import. "
                         "Create their files in stories/ and features/, or remove the mention.")

    backlog = read_text(kanban_dir / "backlog.md")
    titles = {i["id"]: i["title"] for i in _load_initiatives(board, backlog, feature_files + stories)}
    priorities = _import_priorities(entries, stories)

    def named(item_id: str, title: str) -> str:
        return f"{item_id} - {title}" if title else item_id

    def create(folder: str, item_id: str, title: str, meta: dict[str, str], rest: str) -> None:
        lines = "".join(f"- **{key}**: {value}\n" for key, value in meta.items() if value)
        (kanban_dir / folder).mkdir(exist_ok=True)
        _write(kanban_dir / folder / f"{item_id}.md", f"# {item_id}: {title or item_id}\n\n{lines}\n{rest}")

    source = "Imported from the hand-written board, kept in board.legacy.md.\n"
    done = []
    for feat_id in new_features:
        f = features[feat_id]
        own = sorted({i for i, e in entries.items() if feat_id in _refs("FEAT", e["feature"])}
                     | {s["id"] for s in stories if feat_id in _refs("FEAT", s["feature"])}, key=_number)
        initiative = ", ".join(named(i, titles.get(i, "")) for i in _refs("INIT", f["initiative"]))
        create("features", feat_id, f["title"], {
            "Initiative": initiative or f["initiative"], "Status": f["status"] or "Backlog",
        }, f"## Goal\n\n{source}\n## Stories\n\n" + "".join(f"- {i}\n" for i in own))
        done.append(f"Created features/{feat_id}.md")
    for story_id in new_stories:
        entry = entries[story_id]
        refs = [features[r] for r in _refs("FEAT", entry["feature"]) if r in features]
        inits = _refs("INIT", " ".join(f["initiative"] for f in refs))
        create("stories", story_id, entry["title"], {
            "Feature": ", ".join(named(f["id"], f["title"]) for f in refs) or entry["feature"],
            "Initiative": ", ".join(named(i, titles.get(i, "")) for i in inits),
            "Status": entry["status"], "Progress": entry["note"],
            "Priority": str(priorities.get(story_id, "")),
        }, f"## Context\n\n{source}\n## Acceptance Criteria\n\n(To be written)\n")
        done.append(f"Created stories/{story_id}.md")
    for s in stories:
        path = kanban_dir / "stories" / s["file"]
        text = read_text(path)
        # Each field goes right below the status, so the last one added comes first
        for key, value in (("Priority", str(priorities.get(s["id"], ""))),
                           ("Progress", entries.get(s["id"], {}).get("note"))):
            if value and _is_placeholder(_meta(text, key)):
                done.append(f"Added {key} to stories/{s['file']}" if _add_field(path, key, value) else
                            f"WARNING: {s['id']}: its {key} could not be added; see board.legacy.md")
    return done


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
                                  "Run kanban.py sync --import to generate it from now on; "
                                  "the original is kept as board.legacy.md.")
            legacy = kanban_dir / "board.legacy.md"
            if legacy.exists():
                raise ValueError("board.legacy.md already exists. Move it away first.")
            lost = missing_stories(kanban_dir) + missing_features(kanban_dir)
            if lost:
                raise ValueError(f"{', '.join(lost)} exist only in board.md. "
                                 "Use sync --import to create their files from it.")
            legacy.write_bytes(path.read_bytes())
        heading = re.match(r"\s*(# .*)", board)
        title = heading.group(1) if heading else f"# {kanban_dir.resolve().parent.name} Kanban Board"
        new = f"{title}\n\n{_generated(stories, features)}\n"

    if new == board:
        return False
    _write(path, new)
    return True


# --- Command line ---

def _hook(kanban_dir: Path, edited: str | None) -> None:
    """PostToolUse hook: sync, then tell Claude only what concerns the edited file."""
    notes = []
    item = re.search(r"\b((?:STORY|FEAT)-\d+)\.md$", edited or "")
    try:
        try:
            if sync_board(kanban_dir):
                notes.append("board.md was regenerated from the story and feature files. "
                             "Do not edit it by hand.")
        except ManualBoard as e:
            notes.append(str(e))
        notes += [w for w in load_board(kanban_dir)["warnings"]
                  if edited is None or (item and re.search(rf"\b{item.group(1)}\b", w))]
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
    parser.add_argument("--import", action="store_true", dest="import_board",
                        help="like --adopt, and create the files of stories that only board.md lists")
    parser.add_argument("--file", help=argparse.SUPPRESS)  # hook: the file that was edited
    # With older Pythons (3.9 for one), parse_args rejects a project given after --adopt
    args = parser.parse_intermixed_args(argv)
    kanban_dir = args.project / ".kanban"

    if not kanban_dir.is_dir():
        if args.command == "hook":
            return 0
        print(f"Error: no .kanban/ directory in {args.project.resolve()}", file=sys.stderr)
        return 1
    if args.command == "hook":
        _hook(kanban_dir, args.file)
        return 0
    conflicts = []
    if args.command == "sync":
        board = read_text(kanban_dir / "board.md")
        adopt = args.adopt or args.import_board
        if adopt and not _has_markers(board):
            conflicts = _status_conflicts(board, _load_items(kanban_dir)[0])
        try:
            if args.import_board:
                for line in import_board(kanban_dir):
                    print(line)
            changed = sync_board(kanban_dir, adopt=adopt)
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
