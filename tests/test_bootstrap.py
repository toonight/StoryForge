"""Runs the bootstrap scripts and checks that skills and templates agree."""

import json
import os
import re
import shutil
import subprocess
import sys

import pytest

from helpers import PROJECT_SETTINGS, REPO_ROOT, find_bash, load_json, run_bash

TEMPLATE = REPO_ROOT / "templates" / "project"
SCRIPTS = ["kanban.py", "dashboard.py", "kanban_webui.py", "security_audit.py"]
NAME = "Étoile & Co $1"


def bootstrap_sh(cwd, *args):
    script = (REPO_ROOT / "scripts" / "bootstrap_project.sh").as_posix()
    return run_bash([script, *args], cwd=cwd)


def bootstrap_ps1(cwd, *args, env=None):
    args = ["-Update" if a == "--update" else a for a in args]
    return subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
         str(REPO_ROOT / "scripts" / "bootstrap_project.ps1"), *args],
        cwd=cwd, stdin=subprocess.DEVNULL, capture_output=True, timeout=120,
        env=dict(os.environ, **(env or {})))


RUNNERS = [
    pytest.param(bootstrap_sh, id="bash", marks=pytest.mark.skipif(
        find_bash() is None, reason="bash not available")),
    pytest.param(bootstrap_ps1, id="powershell", marks=pytest.mark.skipif(
        sys.platform != "win32", reason="Windows only")),
]


@pytest.mark.skipif(sys.platform != "win32", reason="Windows only")
def test_powershell_bootstrap_started_from_powershell_7(tmp_path):
    """Windows PowerShell then inherits PowerShell 7's modules, which it cannot load."""
    module = tmp_path / "modules" / "Microsoft.PowerShell.Utility"
    module.mkdir(parents=True)
    # Same header as the manifest that PowerShell 7 ships
    (module / "Microsoft.PowerShell.Utility.psd1").write_text(
        "@{ GUID = '1DA87E53-152B-403E-98DC-74D7B4D63D59'; ModuleVersion = '7.0.0.0'\n"
        "   PowerShellVersion = '3.0'; CompatiblePSEditions = @('Core')\n"
        "   NestedModules = 'Microsoft.PowerShell.Commands.Utility.dll'\n"
        "   FunctionsToExport = @(); AliasesToExport = @()\n"
        "   CmdletsToExport = @('Get-Date', 'Get-FileHash', 'New-Object', 'Select-String',\n"
        "                       'Write-Error', 'Write-Host') }\n", encoding="utf-8")
    project = tmp_path / "project"
    project.mkdir()
    env = {"PSMODULEPATH": str(module.parent)}
    assert bootstrap_ps1(project, env=env).returncode == 0
    again = bootstrap_ps1(project, env=env)
    assert again.returncode == 0, again.stderr
    assert b"CURRENT: .claude\\rules\\kanban.md" in again.stdout


@pytest.mark.parametrize("bootstrap", RUNNERS)
class TestBootstrap:
    def test_new_project(self, bootstrap, tmp_path):
        result = bootstrap(tmp_path, NAME)
        assert result.returncode == 0, result.stderr
        board = (tmp_path / ".kanban" / "board.md").read_text(encoding="utf-8")
        assert board.startswith(f"# {NAME} Kanban Board\n")
        assert load_json(tmp_path / ".claude" / "settings.json") == load_json(PROJECT_SETTINGS)
        for script in SCRIPTS:
            assert (tmp_path / ".claude" / "storyforge" / script).is_file()
        check = subprocess.run(
            [sys.executable, ".claude/storyforge/kanban.py", "check"], cwd=tmp_path, capture_output=True)
        assert check.returncode == 0, check.stdout
        dashboard = subprocess.run(
            [sys.executable, ".claude/storyforge/dashboard.py", "."], cwd=tmp_path, capture_output=True)
        assert dashboard.returncode == 0, dashboard.stderr
        assert not (tmp_path / ".claude" / "storyforge" / "__pycache__").exists()

    def test_existing_project_keeps_its_content(self, bootstrap, tmp_path):
        claude = tmp_path / ".claude"
        skill = claude / "skills" / "story-write" / "SKILL.md"
        skill.parent.mkdir(parents=True)
        skill.write_text("custom skill", encoding="utf-8")
        (claude / "CLAUDE.md").write_text("mine", encoding="utf-8")
        (claude / "settings.json").write_text('{"model": "opus"}', encoding="utf-8")
        (tmp_path / ".kanban").mkdir()
        (tmp_path / ".kanban" / "board.md").write_text("# Mine\n", encoding="utf-8")

        assert bootstrap(tmp_path).returncode == 0
        settings = load_json(claude / "settings.json")
        assert settings["model"] == "opus"
        assert "SessionStart" in settings["hooks"]
        assert skill.read_text(encoding="utf-8") == "custom skill"

        assert bootstrap(tmp_path, "--update").returncode == 0
        assert "name: story-write" in skill.read_text(encoding="utf-8")
        backups = list((claude / "storyforge-backups").rglob("SKILL.md"))
        assert [b.read_text(encoding="utf-8") for b in backups] == ["custom skill"]
        assert (claude / "CLAUDE.md").read_text(encoding="utf-8") == "mine"
        assert (tmp_path / ".kanban" / "board.md").read_text(encoding="utf-8") == "# Mine\n"


def frontmatter(path):
    return path.read_text(encoding="utf-8").split("---", 2)[1]


class TestSkillsMatchTemplates:
    def test_kanban_bootstrap_embeds_the_current_templates(self):
        text = (REPO_ROOT / "templates" / "home" / ".claude" / "skills" / "kanban-bootstrap"
                / "SKILL.md").read_text(encoding="utf-8")
        embedded = dict(re.findall(r"### File: `\.kanban/([^`]+)`\n\n```markdown\n(.*?)\n```", text, re.DOTALL))
        expected = {
            p.relative_to(TEMPLATE / ".kanban").as_posix(): p.read_text(encoding="utf-8").rstrip("\n")
            for p in (TEMPLATE / ".kanban").rglob("*.md")
        }
        assert embedded == expected

    def test_story_write_produces_every_template_field(self):
        skill = (TEMPLATE / ".claude" / "skills" / "story-write" / "SKILL.md").read_text(encoding="utf-8")
        template = (TEMPLATE / ".kanban" / "stories" / "STORY-TEMPLATE.md").read_text(encoding="utf-8")
        assert "STORY-TEMPLATE.md" in skill
        for marker in re.findall(r"^(?:- \*\*[\w-]+\*\*|## .+)", template, re.MULTILINE):
            assert marker in skill

    @pytest.mark.parametrize("name", ["story-write", "doc-update", "dashboard", "sprint-groom"])
    def test_claude_can_invoke_delivery_skills(self, name):
        assert "disable-model-invocation" not in frontmatter(
            TEMPLATE / ".claude" / "skills" / name / "SKILL.md")

    def test_skills_only_call_scripts_that_bootstrap_installs(self):
        for skill in (TEMPLATE / ".claude" / "skills").glob("*/SKILL.md"):
            text = skill.read_text(encoding="utf-8")
            assert not re.search(r"python3? scripts/", text), skill
            for script in re.findall(r"\.claude/storyforge/(\w+\.py)", text):
                assert script in SCRIPTS
