"""Tests for scripts/kanban.py, the parser and board generator shared by all Kanban tools."""

import json
import shutil
import sys

import pytest

from helpers import PROJECT_SETTINGS, REPO_ROOT, find_bash, load_json, run_hook_command

sys.path.insert(0, str(REPO_ROOT / "scripts"))

import kanban
from dashboard import KanbanData, render_sprint
from kanban_webui import parse_board

TEMPLATE = REPO_ROOT / "templates" / "project" / ".kanban"
SAMPLE = REPO_ROOT / "examples" / "sample-project"


@pytest.fixture
def project(tmp_path):
    root = tmp_path / "Projet é"
    shutil.copytree(TEMPLATE, root / ".kanban")
    return root


def story(project, number, status="Backlog", title="Example", **meta):
    fields = {"Feature": "FEAT-001 - Core", "Initiative": "INIT-001 - Launch", "Status": status, **meta}
    lines = "\n".join(f"- **{k.replace('_', '-')}**: {v}" for k, v in fields.items())
    path = project / ".kanban" / "stories" / f"STORY-{number:03d}.md"
    path.write_text(f"# STORY-{number:03d}: {title}\n\n{lines}\n\n## Acceptance Criteria\n\n"
                    "- [x] One\n- [ ] Two\n\n## Follow-ups\n\n- [ ] Not a criterion\n", encoding="utf-8")
    return path


def feature(project, number=1, title="Core", status="In Progress"):
    path = project / ".kanban" / "features" / f"FEAT-{number:03d}.md"
    path.write_text(f"# FEAT-{number:03d}: {title}\n\n- **Initiative**: INIT-001 - Launch\n"
                    f"- **Status**: {status}\n\n## Goal\n\nShip it.\n", encoding="utf-8")
    return path


def board_text(project):
    return (project / ".kanban" / "board.md").read_text(encoding="utf-8")


class TestParsing:
    def test_table_keeps_empty_cells(self):
        rows = kanban.parse_table_rows("| ID | Title | Owner |\n|---|---|---|\n| STORY-001 | | me |\n")
        assert rows == [{"ID": "STORY-001", "Title": "", "Owner": "me"}]

    def test_table_keeps_dashes_and_escaped_pipes(self):
        rows = kanban.parse_table_rows("| ID | Title |\n| :--- | ---: |\n| A | a --- b |\n| B | x \\| y |\n")
        assert [r["Title"] for r in rows] == ["a --- b", "x | y"]

    def test_only_the_first_table_is_read(self):
        text = "| stray\n\n| ID |\n|---|\n| A |\n\nText\n\n| Other |\n|---|\n| B |\n"
        assert kanban.parse_table_rows(text) == [{"ID": "A"}]

    def test_metadata_keeps_colons(self, project):
        path = story(project, 1, title="API: core", Feature="FEAT-001 - API: core")
        data = kanban.load_story(path)
        assert data["title"] == "API: core"
        assert data["feature"] == "FEAT-001 - API: core"

    def test_empty_metadata_does_not_swallow_the_next_line(self, project):
        data = kanban.load_story(story(project, 1, Feature="", Created=""))
        assert data["feature"] == ""
        assert data["created"] == ""

    def test_criteria_come_from_their_section_only(self, project):
        data = kanban.load_story(story(project, 1))
        assert (data["criteria_done"], data["criteria_total"]) == (1, 2)

    def test_empty_criteria_section_has_no_criteria(self, project):
        path = story(project, 1)
        path.write_text(path.read_text(encoding="utf-8").replace("- [x] One\n- [ ] Two\n", ""), encoding="utf-8")
        assert kanban.load_story(path)["criteria_total"] == 0

    @pytest.mark.parametrize("raw,expected", [
        ("In Progress", "In Progress"), ("in-progress", "In Progress"), ("DONE", "Done"),
        ("Backlog | Ready | In Progress | Review | Done", None), ("Doing", None), ("", None),
        ("Done (accepted on 2026-12-22)", "Done"), ("In Progress (was Done)", "In Progress"),
        ("(Done)", None), ("Not Done (yet)", None),
    ])
    def test_status(self, raw, expected):
        assert kanban.normalize_status(raw) == expected

    def test_metadata_without_bold(self, project):
        path = project / ".kanban" / "stories" / "STORY-001.md"
        path.write_text("# STORY-001 : Page d'été\n\n- Feature: FEAT-004 Été\n"
                        "- Status: Review (créée lundi ; à relire)\n\n## Journal\n\n"
                        "- Created: not metadata\n", encoding="utf-8")
        data = kanban.load_story(path)
        assert data["title"] == "Page d'été"
        assert data["feature"] == "FEAT-004 Été"
        assert data["status"] == "Review"
        assert data["progress"] == "créée lundi ; à relire"
        assert data["created"] == ""

    def test_the_first_status_line_wins_whatever_its_style(self, project):
        path = project / ".kanban" / "stories" / "STORY-001.md"
        path.write_text("# STORY-001: X\n\n- Status: Done\n\n## Log\n\n- **Status**: Review\n", encoding="utf-8")
        assert kanban.load_story(path)["status"] == "Done"

    def test_progress_field_wins_over_the_status_note(self, project):
        data = kanban.load_story(story(project, 1, "Review (since Monday)", Progress="Waiting for sign-off"))
        assert data["progress"] == "Waiting for sign-off"

    def test_template_is_not_a_story(self, project):
        assert kanban.load_board(project / ".kanban")["stories"] == []

    def test_unreadable_bytes_do_not_crash(self, project):
        path = story(project, 1)
        path.write_bytes(b"\xef\xbb\xbf" + path.read_bytes() + b"\xe9\xff")
        assert kanban.load_story(path)["title"] == "Example"


class TestBoardContent:
    def test_backlog_items_from_the_template_layout(self, project):
        path = project / ".kanban" / "backlog.md"
        text = path.read_text(encoding="utf-8")
        text = text.replace("(No items yet)", "### Export\n- CSV\n- PDF")
        path.write_text(text + "\n- Flaky login test\n", encoding="utf-8")
        assert kanban.load_board(project / ".kanban")["backlog_items"] == [
            {"title": "Export", "details": ["CSV", "PDF"]},
            {"title": "Flaky login test", "details": []},
        ]

    def test_fresh_project_has_no_placeholders(self, project):
        board = kanban.load_board(project / ".kanban")
        assert board["backlog_items"] == []
        assert board["initiatives"] == []
        assert board["sprint"] is None
        assert board["warnings"] == []

    def test_initiatives_group_features(self, project):
        feature(project)
        (project / ".kanban" / "backlog.md").write_text(
            "## Initiatives\n\n### INIT-001: Launch v1\n- Status: In Progress\n- Goal: x\n", encoding="utf-8")
        board = kanban.load_board(project / ".kanban")
        assert board["initiatives"] == [{"id": "INIT-001", "title": "Launch v1", "status": "In Progress"}]
        assert board["features"][0]["initiative"] == "INIT-001"

    def test_sample_project(self):
        board = parse_board(SAMPLE / ".kanban")
        assert board["sprint"] == "Sprint 1 - Initial Setup"
        assert [i["id"] for i in board["initiatives"]] == ["INIT-001"]
        assert board["backlog_items"]
        assert board["warnings"] == []

    def test_completed_sprints(self):
        text = ("## Current Sprint: Sprint 3\n\n### Sprint Backlog\n\n## Completed Sprints\n\n"
                "### Sprint 1 - A (2026-01-01 to 2026-01-07)\n\nResult: 3/4 stories completed\n\n"
                "### Sprint 2 - B\n\n| ID | Status |\n|---|---|\n| STORY-001 | Done |\n| STORY-002 | Review |\n")
        assert [(s["done"], s["total"]) for s in kanban.completed_sprints(text)] == [(3, 4), (1, 2)]


class TestWarnings:
    def warnings(self, project):
        return "\n".join(kanban.load_board(project / ".kanban")["warnings"])

    def test_unknown_status(self, project):
        feature(project)
        story(project, 1, status="Doing")
        assert "STORY-001: unknown status 'Doing'" in self.warnings(project)

    def test_unknown_feature_and_dependency(self, project):
        story(project, 1, Depends_On="STORY-009")
        assert "FEAT-001" in self.warnings(project)
        assert "STORY-009" in self.warnings(project)

    @pytest.mark.parametrize("value", ["Cross-cutting", "Transverse (INIT-001)", "transverse"])
    def test_cross_cutting_story_needs_no_feature(self, project, value):
        story(project, 1, Feature=value)
        kanban.sync_board(project / ".kanban")
        assert self.warnings(project) == ""
        row = kanban.parse_table_rows(kanban.extract_section(board_text(project), "Backlog"))[0]
        assert row["Feature"] == "Cross-cutting"

    def test_story_without_a_feature(self, project):
        story(project, 1, Feature="")
        assert "STORY-001: no feature" in self.warnings(project)

    def test_several_stories_in_progress(self, project):
        feature(project)
        story(project, 1, "In Progress")
        story(project, 2, "In Progress")
        assert "STORY-001, STORY-002" in self.warnings(project)

    @pytest.mark.parametrize("value, reported", [
        ("High", True), ("1.5", True), ("10", False), ("10 (urgent)", False), ("(none)", False), ("", False)])
    def test_priority_must_be_a_number(self, project, value, reported):
        feature(project)
        story(project, 1, Priority=value)
        assert ("STORY-001: priority" in self.warnings(project)) is reported

    def test_stale_board(self, project):
        feature(project)
        story(project, 1)
        assert "out of date" in self.warnings(project)
        kanban.sync_board(project / ".kanban")
        assert self.warnings(project) == ""

    def test_hand_written_board_that_disagrees(self, project):
        feature(project)
        story(project, 1, "In Progress")
        (project / ".kanban" / "board.md").write_text(
            "# B\n\n### Done\n\n| ID | Title |\n|---|---|\n| STORY-001 | X |\n", encoding="utf-8")
        assert "STORY-001 is Done in board.md but In Progress in its file" in self.warnings(project)


class TestSync:
    def test_board_follows_story_files(self, project):
        feature(project)
        path = story(project, 1, "Ready", title="A | B")
        assert kanban.sync_board(project / ".kanban") is True
        ready = kanban.extract_section(board_text(project), "Ready")
        assert kanban.parse_table_rows(ready)[0]["Title"] == "A | B"

        path.write_text(path.read_text(encoding="utf-8").replace("Ready", "Done"), encoding="utf-8")
        kanban.sync_board(project / ".kanban")
        assert "STORY-001" not in kanban.extract_section(board_text(project), "Ready")
        assert "STORY-001" in kanban.extract_section(board_text(project), "Done")

    def test_board_shows_progress_notes(self, project):
        feature(project, status="In Progress (moved up)")
        story(project, 1, "Review", Progress="Built | not signed")
        story(project, 2, "Done")
        kanban.sync_board(project / ".kanban")
        review = kanban.parse_table_rows(kanban.extract_section(board_text(project), "Review"))
        assert review[0]["Progress"] == "Built | not signed"
        done = kanban.parse_table_rows(kanban.extract_section(board_text(project), "Done"))
        assert "Progress" not in done[0]
        features = kanban.parse_table_rows(kanban.extract_section(board_text(project), "Features"))
        assert features[0]["Status"] == "In Progress (moved up)"

    def test_priority_orders_every_column_but_done(self, project):
        for number, priority in ((1, ""), (2, "20"), (3, "9"), (4, "High"), (5, "9 (urgent)")):
            story(project, number, "Backlog", Priority=priority)
            story(project, number + 10, "Done", Priority=priority)
        kanban.sync_board(project / ".kanban")

        def column(status):
            rows = kanban.parse_table_rows(kanban.extract_section(board_text(project), status))
            return [int(r["ID"][-3:]) for r in rows]

        assert column("Backlog") == [3, 5, 2, 1, 4]
        assert column("Done") == [11, 12, 13, 14, 15]
        data = KanbanData(project)
        data.load()
        assert [int(s["id"][-3:]) for s in data.board_sections["Backlog"]] == [3, 5, 2, 1, 4]
        web = [s["id"] for s in parse_board(project / ".kanban")["stories"] if s["status"] == "Backlog"]
        assert [int(i[-3:]) for i in web] == [3, 5, 2, 1, 4]

    def test_is_idempotent(self, project):
        story(project, 1)
        kanban.sync_board(project / ".kanban")
        assert kanban.sync_board(project / ".kanban") is False

    def test_fresh_template_is_already_in_sync(self, project):
        assert kanban.sync_board(project / ".kanban") is False

    def test_keeps_text_outside_the_generated_part(self, project):
        path = project / ".kanban" / "board.md"
        path.write_text(board_text(project) + "\n## My notes\n\nKeep é\n", encoding="utf-8")
        story(project, 1)
        kanban.sync_board(project / ".kanban")
        assert board_text(project).endswith("\n## My notes\n\nKeep é\n")

    def test_never_overwrites_a_hand_written_board(self, project):
        path = project / ".kanban" / "board.md"
        path.write_text("# Mine\n\nprecious\n", encoding="utf-8")
        with pytest.raises(kanban.ManualBoard):
            kanban.sync_board(project / ".kanban")
        assert board_text(project) == "# Mine\n\nprecious\n"

    def test_adopt_keeps_the_old_board(self, project):
        story(project, 1)
        (project / ".kanban" / "board.md").write_text("# Mine\n\nprecious\n", encoding="utf-8")
        assert kanban.main(["sync", "--adopt", str(project)]) == 0
        assert (project / ".kanban" / "board.legacy.md").read_text(encoding="utf-8") == "# Mine\n\nprecious\n"
        assert board_text(project).startswith("# Mine\n")
        assert "STORY-001" in board_text(project)

    def test_adopt_reports_statuses_that_the_files_contradict(self, project, capsys):
        story(project, 1, "In Progress")
        (project / ".kanban" / "board.md").write_text(
            "# Mine\n\n### Done\n\n- STORY-001: Example\n", encoding="utf-8")
        assert kanban.main(["sync", "--adopt", str(project)]) == 0
        assert "STORY-001 is Done in board.md but In Progress in its file" in capsys.readouterr().out

    def test_adopt_refuses_to_lose_stories_without_a_file(self, project, capsys):
        old = "# Mine\n\n### Backlog\n\n- STORY-007: only here\n"
        (project / ".kanban" / "board.md").write_text(old, encoding="utf-8")
        assert kanban.main(["sync", "--adopt", str(project)]) == 1
        assert "STORY-007" in capsys.readouterr().err
        assert board_text(project) == old

    def test_check_exit_code(self, project):
        assert kanban.main(["check", str(project)]) == 0
        story(project, 1)
        assert kanban.main(["check", str(project)]) == 1


class TestPlanContradictions:
    """What the story files say together, although each of them is valid on its own."""

    def warnings(self, project):
        feature(project)
        kanban.sync_board(project / ".kanban")
        return kanban.load_board(project / ".kanban")["warnings"]

    def test_reports_each_dependency_loop_once(self, project):
        story(project, 1, Depends_On="STORY-003, STORY-006")
        story(project, 2, Depends_On="STORY-001")
        story(project, 3, Depends_On="STORY-002")
        story(project, 4, Depends_On="STORY-005")
        story(project, 5, Depends_On="STORY-004")
        story(project, 6)
        story(project, 7, Depends_On="STORY-001")
        assert self.warnings(project) == [
            "Stories wait for each other in a loop: STORY-001 -> STORY-003 -> STORY-002 -> STORY-001.",
            "Stories wait for each other in a loop: STORY-004 -> STORY-005 -> STORY-004."]

    def test_reports_a_story_that_depends_on_itself(self, project):
        story(project, 1, Depends_On="STORY-001")
        assert self.warnings(project) == ["Stories wait for each other in a loop: STORY-001 -> STORY-001."]

    def test_shared_dependencies_are_not_a_loop(self, project):
        story(project, 1, Depends_On="STORY-002, STORY-003")
        story(project, 2, Depends_On="STORY-004")
        story(project, 3, Depends_On="STORY-004")
        story(project, 4)
        assert self.warnings(project) == []

    def test_a_done_story_blocks_nothing(self, project):
        story(project, 1, "Done")
        story(project, 2, Depends_On="STORY-001")
        assert self.warnings(project) == []

    def test_a_long_chain_is_handled(self):
        stories = [{"id": f"STORY-{n:03d}", "status": "Ready", "depends_on": [f"STORY-{n + 1:03d}"]}
                   for n in range(1, 1200)]
        stories.append({"id": "STORY-1200", "status": "Ready", "depends_on": ["STORY-1199"]})
        assert kanban.dependency_loops(stories) == [["STORY-1199", "STORY-1200", "STORY-1199"]]

    @pytest.mark.parametrize("status, needed, ahead", [
        ("Done", "Backlog", True), ("Done", "Review", True), ("Review", "In Progress", True),
        ("In Progress", "Ready", True), ("In Progress", "Review", False), ("Ready", "Backlog", False),
        ("Done", "Done", False)])
    def test_reports_a_story_ahead_of_one_it_needs(self, project, status, needed, ahead):
        story(project, 1, needed)
        story(project, 2, status, Depends_On="STORY-001")
        expected = [f"STORY-002 is {status}, but it depends on STORY-001, which is {needed}."]
        assert self.warnings(project) == (expected if ahead else [])

    @pytest.mark.parametrize("fields, missing", [
        ({"Risk": "High"}, True), ({"Risk": "high (payments)"}, True),
        ({"Risk": "High", "Reviewed": "(none)"}, True), ({"Risk": "High", "Reviewed": "none"}, True),
        ({"Risk": "High", "Reviewed": "2026-12-28 by the reviewer agent: no critical finding"}, False),
        ({"Risk": "Normal"}, False), ({"Risk": "(none)"}, False), ({}, False)])
    def test_done_high_risk_story_needs_a_recorded_review(self, project, fields, missing):
        story(project, 1, "Done", **fields)
        story(project, 2, "Review", **fields)
        expected = ["STORY-001 is Done and high-risk, but its Reviewed field has no dated review."]
        assert self.warnings(project) == (expected if missing else [])

    def test_unknown_risk_is_reported(self, project):
        story(project, 1, Risk="Hihg")
        assert self.warnings(project) == ["STORY-001: unknown risk 'Hihg'. Use Normal or High."]

    def test_risk_in_prose_is_not_the_field(self, project):
        path = story(project, 1, "Done")
        path.write_text(path.read_text(encoding="utf-8") + "\n## Risks\n\n- **Risk**: High chance of delay\n",
                        encoding="utf-8")
        assert self.warnings(project) == []


HAND_WRITTEN = """# Mine

## Initiative: INIT-001 - Launch

### Backlog

- STORY-007 Export page (FEAT-003)
- STORY-008: Import page (v2) (FEAT-003) — blocked by STORY-007 ; see `a|b`
  and a second line
- [STORY-009](stories/STORY-009.md) - Cleanup (transverse)
- **STORY-010** – No feature – just a note

### Review

- STORY-001 Known story (FEAT-001) — built, to be accepted

### Done

| ID | Title | Feature | Notes |
|---|---|---|---|
| STORY-011 | From a table | FEAT-003 | fine |

## Features

| ID | Title | Initiative | Status |
|---|---|---|---|
| FEAT-001 | Core | INIT-001 | In Progress |
| FEAT-003 | Search: indexing (v1) | INIT-001 | In Progress (moved up by DECISION-002) |
"""


class TestImport:
    @pytest.fixture
    def big(self, project):
        (project / ".kanban" / "backlog.md").write_text(
            "## Initiatives\n\n### INIT-001 : Première version\n", encoding="utf-8")
        (project / ".kanban" / "board.md").write_text(HAND_WRITTEN, encoding="utf-8")
        feature(project)
        (project / ".kanban" / "stories" / "STORY-001.md").write_bytes(
            "# STORY-001: Known story\r\n\r\n- Feature: FEAT-001\r\n- Status: Review (since Monday)\r\n"
            "\r\n## Journal\r\n\r\né\r\n".encode("utf-8"))
        return project

    def run(self, project, *flags):
        return kanban.main(["sync", *flags, str(project)])

    def test_creates_the_missing_files(self, big):
        assert self.run(big, "--adopt", "--import") == 0
        board = kanban.load_board(big / ".kanban")
        stories = {s["id"]: s for s in board["stories"]}
        found = {i: (s["title"], s["feature"], s["status"], s["progress"]) for i, s in stories.items()}
        search = "FEAT-003 - Search: indexing (v1)"
        assert found == {
            "STORY-001": ("Known story", "FEAT-001", "Review", "built, to be accepted"),
            "STORY-007": ("Export page", search, "Backlog", ""),
            "STORY-008": ("Import page (v2)", search, "Backlog",
                          "blocked by STORY-007 ; see `a|b` and a second line"),
            "STORY-009": ("Cleanup", "transverse", "Backlog", ""),
            "STORY-010": ("No feature", "", "Backlog", "just a note"),
            "STORY-011": ("From a table", search, "Done", "fine"),
        }
        assert stories["STORY-007"]["initiative"] == "INIT-001 - Première version"
        feat = next(f for f in board["feature_files"] if f["id"] == "FEAT-003")
        assert (feat["title"], feat["status"], feat["progress"]) == (
            "Search: indexing (v1)", "In Progress", "moved up by DECISION-002")
        assert board["warnings"] == ["STORY-010: no feature (FEAT-NNN, or Cross-cutting)."]
        assert (big / ".kanban" / "board.legacy.md").read_text(encoding="utf-8") == HAND_WRITTEN

    def test_only_adds_a_line_to_existing_files(self, big):
        path = big / ".kanban" / "stories" / "STORY-001.md"
        before = path.read_bytes()
        self.run(big, "--import")
        after = path.read_bytes()
        assert after.replace(b"- Progress: built, to be accepted\r\n", b"") == before
        assert after != before

    def test_keeps_an_existing_progress_note(self, big):
        path = big / ".kanban" / "stories" / "STORY-001.md"
        path.write_text("# STORY-001: X\n\n- **Feature**: FEAT-001\n- **Status**: Review\n"
                        "- **Progress**: mine\n", encoding="utf-8")
        before = path.read_bytes()
        self.run(big, "--import")
        assert path.read_bytes() == before

    def test_does_not_rewrite_a_file_with_invalid_bytes(self, big, capsys):
        path = big / ".kanban" / "stories" / "STORY-001.md"
        path.write_bytes(b"# STORY-001: X\n\n- Feature: FEAT-001\n- Status: Review\n\xe9\xff\n")
        before = path.read_bytes()
        assert self.run(big, "--import") == 0
        assert path.read_bytes() == before
        assert "STORY-001" in capsys.readouterr().out

    def order(self, project, status):
        return [s["id"] for s in kanban.load_board(project / ".kanban")["stories"] if s["status"] == status]

    def test_keeps_the_order_of_the_backlog(self, big):
        text = ("# Mine\n\n### Ready\n\n- STORY-012 Next (FEAT-001)\n\n### Backlog\n\n- STORY-009 First (FEAT-001)\n"
                "- STORY-001 Known story (FEAT-001) — a note\n- STORY-007 Last (FEAT-001)\n\n"
                "### Done\n\n- STORY-011 B (FEAT-001)\n- STORY-010 A (FEAT-001)\n")
        (big / ".kanban" / "board.md").write_text(text, encoding="utf-8")
        path = big / ".kanban" / "stories" / "STORY-001.md"
        before = path.read_bytes().replace(b"Review (since Monday)", b"Backlog")
        path.write_bytes(before)
        assert self.run(big, "--import") == 0
        assert self.order(big, "Backlog") == ["STORY-009", "STORY-001", "STORY-007"]
        assert self.order(big, "Done") == ["STORY-010", "STORY-011"]
        priorities = {s["id"]: s["priority"] for s in kanban.load_board(big / ".kanban")["stories"]}
        assert priorities == {"STORY-012": 10, "STORY-009": 20, "STORY-001": 30, "STORY-007": 40,
                              "STORY-010": None, "STORY-011": None}
        assert path.read_bytes() == before.replace(
            b"- Status: Backlog\r\n", b"- Status: Backlog\r\n- Progress: a note\r\n- Priority: 30\r\n")

    def test_adds_no_priority_when_the_order_is_already_by_id(self, big):
        self.run(big, "--import")
        assert all(s["priority"] is None for s in kanban.load_board(big / ".kanban")["stories"])

    def test_adds_no_priority_when_the_files_already_have_some(self, big):
        path = story(big, 9, Priority="5")
        before = path.read_bytes()
        text = "# Mine\n\n### Backlog\n\n- STORY-009 Example (FEAT-001)\n- STORY-001 Known story (FEAT-001)\n"
        (big / ".kanban" / "board.md").write_text(text, encoding="utf-8")
        assert self.run(big, "--import") == 0
        assert path.read_bytes() == before
        assert b"Priority" not in (big / ".kanban" / "stories" / "STORY-001.md").read_bytes()

    def test_changes_nothing_when_an_item_has_no_entry(self, big, capsys):
        text = HAND_WRITTEN.replace("just a note", "wait for STORY-050")
        (big / ".kanban" / "board.md").write_text(text, encoding="utf-8")
        assert self.run(big, "--import") == 1
        assert "STORY-050" in capsys.readouterr().err
        assert board_text(big) == text
        assert sorted(p.name for p in (big / ".kanban" / "stories").glob("STORY-0*")) == ["STORY-001.md"]

    def test_changes_nothing_when_a_legacy_board_exists(self, big):
        (big / ".kanban" / "board.legacy.md").write_text("old", encoding="utf-8")
        assert self.run(big, "--import") == 1
        assert not (big / ".kanban" / "stories" / "STORY-007.md").exists()

    def test_adopt_alone_points_to_import(self, big, capsys):
        assert self.run(big, "--adopt") == 1
        assert "--import" in capsys.readouterr().err


class TestDashboardAgreesWithWeb:
    def test_same_counts_when_board_is_stale(self, project):
        feature(project)
        story(project, 1, "In Progress")
        story(project, 2, "Done")
        data = KanbanData(project)
        assert data.load()
        cli = {column: len(rows) for column, rows in data.board_sections.items() if rows}
        assert cli == {"In Progress": 1, "Done": 1}
        assert set(data.stories) == {s["id"] for s in parse_board(project / ".kanban")["stories"]}
        assert any("out of date" in w for w in data.warnings)

    def test_sprint_progress_comes_from_story_files(self, project):
        story(project, 1, "Done")
        story(project, 2, "In Progress")
        (project / ".kanban" / "sprint.md").write_text(
            "## Current Sprint: Sprint 1\n\n- Goal: Go: live\n\n### Sprint Backlog\n\n"
            "| ID | Title |\n|---|---|\n| STORY-001 | A |\n| STORY-002 | B |\n", encoding="utf-8")
        data = KanbanData(project)
        data.load()
        out = render_sprint(data, 80)
        assert "Go: live" in out
        assert "50%" in out


@pytest.mark.skipif(find_bash() is None, reason="bash not available")
class TestPostToolUseHook:
    def run(self, project, file_path):
        command = load_json(PROJECT_SETTINGS)["hooks"]["PostToolUse"][0]["hooks"][0]["command"]
        payload = json.dumps({"tool_name": "Edit", "tool_input": {"file_path": file_path}})
        result = run_hook_command(command, project, payload)
        assert result.returncode == 0, result.stderr
        return result.stdout.decode("utf-8")

    def install(self, project):
        target = project / ".claude" / "storyforge"
        target.mkdir(parents=True)
        shutil.copy(REPO_ROOT / "scripts" / "kanban.py", target)

    @pytest.mark.parametrize("path", [
        "C:\\work\\app\\.kanban\\stories\\STORY-001.md", "/work/app/.kanban/stories/STORY-001.md"])
    def test_syncs_the_board(self, project, path):
        self.install(project)
        feature(project)
        story(project, 1, "In Progress")
        out = json.loads(self.run(project, path))
        assert "regenerated" in out["hookSpecificOutput"]["additionalContext"]
        assert "STORY-001" in kanban.extract_section(board_text(project), "In Progress")

    def test_ignores_other_files(self, project):
        self.install(project)
        story(project, 1)
        assert self.run(project, "/work/app/src/main.py") == ""
        assert "STORY-001" not in board_text(project)

    def test_without_the_script_asks_for_a_manual_update(self, project):
        out = json.loads(self.run(project, "/work/app/.kanban/stories/STORY-001.md"))
        assert "by hand" in out["hookSpecificOutput"]["additionalContext"]

    def test_leaves_a_hand_written_board_alone(self, project):
        self.install(project)
        story(project, 1)
        (project / ".kanban" / "board.md").write_text("# Mine\n", encoding="utf-8")
        out = json.loads(self.run(project, "/work/app/.kanban/stories/STORY-001.md"))
        assert "--import" in out["hookSpecificOutput"]["additionalContext"]
        assert board_text(project) == "# Mine\n"

    def test_only_reports_the_edited_item(self, project):
        self.install(project)
        for number in (1, 2):
            story(project, number, status="Doing")
        out = json.loads(self.run(project, "C:\\work\\app\\.kanban\\stories\\STORY-002.md"))
        context = out["hookSpecificOutput"]["additionalContext"]
        assert "STORY-002: unknown status" in context
        assert "STORY-001" not in context
