"""Tests for the config merge used by the installer and by bootstrap --update."""

import json
import os
import stat
import subprocess
import sys
from pathlib import Path

import pytest

from helpers import HOME_SETTINGS, PROJECT_SETTINGS, REPO_ROOT, find_bash, load_json, run_bash

sys.path.insert(0, str(REPO_ROOT / "scripts"))

from merge_config import main, merge_claude_md, merge_settings

TEMPLATE_MD = (REPO_ROOT / "templates" / "home" / ".claude" / "CLAUDE.md").read_text(encoding="utf-8")

OLD_STORYFORGE = {
    "permissions": {
        "allow": ["Bash(npm test)"],
        "deny": ["Read(//.env)", "Write(//.env)", "Write(~/.ssh/**)", "Read(~/.ssh/**)", "Bash(mine *)"],
    },
    "hooks": {
        "PreToolUse": [
            {"matcher": "Bash", "hooks": [
                {"type": "command", "if": "chmod 777", "command": "echo 'BLOCKED by StoryForge: x' >&2; exit 2"},
                {"type": "command", "command": "my-own-check.sh"},
            ]},
        ],
        "Stop": [{"hooks": [{"type": "command", "command": "echo 'StoryForge reminder: x'"}]}],
    },
    "model": "opus",
}


class TestMergeSettings:
    def test_keeps_user_settings(self):
        merged = merge_settings(OLD_STORYFORGE, load_json(HOME_SETTINGS))
        assert merged["model"] == "opus"
        assert merged["permissions"]["allow"] == ["Bash(npm test)"]
        assert "Bash(mine *)" in merged["permissions"]["deny"]
        commands = [h["command"] for g in merged["hooks"]["PreToolUse"] for h in g["hooks"]]
        assert commands == ["my-own-check.sh"]

    def test_replaces_inert_rules(self):
        deny = merge_settings(OLD_STORYFORGE, load_json(HOME_SETTINGS))["permissions"]["deny"]
        assert "Read(//.env)" not in deny
        assert not any(r.startswith("Write(") for r in deny)
        assert "Read(//**/.env)" in deny
        assert deny.count("Read(~/.ssh/**)") == 1

    def test_replaces_old_storyforge_hooks(self):
        merged = merge_settings(OLD_STORYFORGE, load_json(PROJECT_SETTINGS))
        assert len(merged["hooks"]["Stop"]) == 1
        assert "reminder: x" not in json.dumps(merged["hooks"])

    def test_keeps_user_hooks_that_mention_storyforge(self):
        mine = ["python .claude/storyforge/security_audit.py .", "/c/dev/StoryForge/my-check.sh"]
        settings = {"hooks": {"Stop": [{"hooks": [{"type": "command", "command": c} for c in mine]}]}}
        merged = merge_settings(settings, load_json(PROJECT_SETTINGS))
        assert [h["command"] for h in merged["hooks"]["Stop"][0]["hooks"]] == mine

    def test_removes_hooks_of_the_first_release(self):
        old = "echo 'BLOCKED: force push requires explicit approval \u2014 remove this hook to proceed' >&2; exit 2"
        settings = {"hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "command", "command": old}]}]}}
        assert "PreToolUse" not in merge_settings(settings, load_json(PROJECT_SETTINGS))["hooks"]

    @pytest.mark.parametrize("template", [HOME_SETTINGS, PROJECT_SETTINGS], ids=["home", "project"])
    def test_is_idempotent(self, template):
        once = merge_settings(OLD_STORYFORGE, load_json(template))
        assert merge_settings(once, load_json(template)) == once

    def test_does_not_mutate_input(self):
        before = json.dumps(OLD_STORYFORGE)
        merge_settings(OLD_STORYFORGE, load_json(PROJECT_SETTINGS))
        assert json.dumps(OLD_STORYFORGE) == before


class TestMergeClaudeMd:
    def test_appends_once_and_keeps_user_text(self):
        once = merge_claude_md("# Mine\n\nKeep me.\n", TEMPLATE_MD)
        assert once.startswith("# Mine\n\nKeep me.\n")
        assert once.count("# StoryForge\n") == 1
        assert merge_claude_md(once, TEMPLATE_MD) == once

    def test_collapses_blocks_duplicated_by_old_installers(self):
        old = "# Mine\n\n" + TEMPLATE_MD + "\n\n" + TEMPLATE_MD + "\n# After\n"
        merged = merge_claude_md(old, TEMPLATE_MD)
        assert merged.count("# StoryForge\n") == 1
        assert "# Mine" in merged
        assert "# After" in merged


class TestCommandLine:
    def test_invalid_json_is_left_untouched(self, tmp_path):
        target = tmp_path / "settings.json"
        target.write_text("{ // comment\n}", encoding="utf-8")
        assert main(["settings", str(HOME_SETTINGS), str(target)]) == 2
        assert target.read_text(encoding="utf-8") == "{ // comment\n}"

    def test_backs_up_before_writing(self, tmp_path):
        target = tmp_path / "settings.json"
        target.write_text('{"model": "opus"}', encoding="utf-8")
        assert main(["settings", str(HOME_SETTINGS), str(target), "--backup-dir", str(tmp_path / "b")]) == 0
        assert load_json(tmp_path / "b" / "settings.json") == {"model": "opus"}
        assert load_json(target)["model"] == "opus"

    def test_path_outside_the_console_encoding(self, tmp_path):
        target = tmp_path / "settings.json"
        target.write_text('{"model": "opus"}', encoding="utf-8")
        result = subprocess.run(
            [sys.executable, str(REPO_ROOT / "scripts" / "merge_config.py"), "settings", str(HOME_SETTINGS),
             str(target), "--backup-dir", str(tmp_path / "\u65e5\u672c")],
            capture_output=True, env=dict(os.environ, PYTHONIOENCODING="cp1252", PYTHONUTF8="0"))
        assert result.returncode == 0, result.stderr
        assert "permissions" in load_json(target)

    @pytest.mark.skipif(os.name == "nt", reason="POSIX file modes")
    @pytest.mark.parametrize("mode", [0o600, 0o644])
    def test_keeps_file_mode(self, tmp_path, monkeypatch, mode):
        """settings.json can hold tokens: neither it nor its temp file may become readable."""
        target = tmp_path / "settings.json"
        target.write_text('{"env": {"TOKEN": "x"}}', encoding="utf-8")
        target.chmod(mode)
        created = []
        real_open = os.open
        monkeypatch.setattr(os, "open", lambda p, f, m=0o777, **k: created.append(m) or real_open(p, f, m, **k))
        assert main(["settings", str(HOME_SETTINGS), str(target)]) == 0
        assert stat.S_IMODE(target.stat().st_mode) == mode
        assert created == [0o600]
        assert [p.name for p in tmp_path.iterdir()] == ["settings.json"]

    @pytest.mark.skipif(os.name == "nt", reason="symlinks need privileges on Windows")
    def test_writes_through_a_symlink(self, tmp_path):
        real = tmp_path / "dotfiles.json"
        real.write_text('{"model": "opus"}', encoding="utf-8")
        link = tmp_path / "settings.json"
        link.symlink_to(real)
        assert main(["settings", str(HOME_SETTINGS), str(link)]) == 0
        assert link.is_symlink()
        assert "permissions" in load_json(real)


@pytest.mark.skipif(find_bash() is None, reason="bash not available")
def test_installer_merges_and_is_repeatable(tmp_path):
    claude = tmp_path / ".claude"
    claude.mkdir()
    (claude / "settings.json").write_text('{"model": "opus"}', encoding="utf-8")
    (claude / "CLAUDE.md").write_text("# Mine\n", encoding="utf-8")
    script = (REPO_ROOT / "scripts" / "install_storyforge.sh").as_posix()
    for _ in range(2):
        result = run_bash([script], env={"HOME": tmp_path.as_posix()})
        assert result.returncode == 0, result.stderr
    settings = load_json(claude / "settings.json")
    assert settings["model"] == "opus"
    assert "Read(//**/.env)" in settings["permissions"]["deny"]
    text = (claude / "CLAUDE.md").read_text(encoding="utf-8")
    assert text.count("# StoryForge\n") == 1
    assert "# Mine" in text
