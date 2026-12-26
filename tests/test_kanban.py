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
    ])
    def test_status(self, raw, expected):
        assert kanban.normalize_status(raw) == expected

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

    def test_several_stories_in_progress(self, project):
        feature(project)
        story(project, 1, "In Progress")
        story(project, 2, "In Progress")
        assert "STORY-001, STORY-002" in self.warnings(project)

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
        assert "--adopt" in out["hookSpecificOutput"]["additionalContext"]
        assert board_text(project) == "# Mine\n"
