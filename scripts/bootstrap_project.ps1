#Requires -Version 5.1
<#
.SYNOPSIS
    Bootstrap a project with StoryForge project-level structure.

.DESCRIPTION
    Creates .claude/ and .kanban/ directories with templates.
    Run this from the root of the project you want to bootstrap.

.PARAMETER ProjectName
    Name of the project. Defaults to the current directory name.

.PARAMETER Update
    Refresh StoryForge's own skills and rules in a project bootstrapped with an
    earlier version. Changed files are backed up first.

.EXAMPLE
    .\scripts\bootstrap_project.ps1
    .\scripts\bootstrap_project.ps1 -ProjectName "MyProject"
#>

[CmdletBinding()]
param(
    [string]$ProjectName,
    [switch]$Update
)

$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$StoryForgeRoot = Split-Path -Parent $ScriptDir
$TemplateDir = Join-Path $StoryForgeRoot "templates\project"
$ProjectDir = Get-Location
if (-not $ProjectName) {
    $ProjectName = Split-Path -Leaf $ProjectDir
}

Write-Host "=== StoryForge Project Bootstrap ===" -ForegroundColor Cyan
Write-Host ""
Write-Host "Project:   $ProjectName"
Write-Host "Directory: $ProjectDir"
Write-Host "Templates: $TemplateDir"
Write-Host ""

# Safety check
if ($ProjectDir.Path -eq $StoryForgeRoot) {
    Write-Error "Do not bootstrap the StoryForge repository itself."
    exit 1
}

if (-not (Test-Path $TemplateDir)) {
    Write-Error "Template directory not found: $TemplateDir"
    exit 1
}

$SkipKanban = $false
if (Test-Path (Join-Path $ProjectDir ".kanban")) {
    Write-Host "WARNING: .kanban/ already exists. Skipping Kanban setup." -ForegroundColor Yellow
    $SkipKanban = $true
}

$BackupDir = Join-Path $ProjectDir ".claude\storyforge-backups\$(Get-Date -Format 'yyyyMMdd_HHmmss')"
$Utf8 = New-Object System.Text.UTF8Encoding($false)

# Find a working Python 3 (Windows may expose a non-functional python3 stub)
$Python = $null
foreach ($Candidate in @("py", "python", "python3")) {
    if (Get-Command $Candidate -ErrorAction SilentlyContinue) {
        try {
            & $Candidate -c "import sys; sys.exit(sys.version_info < (3, 8))" | Out-Null
            if ($LASTEXITCODE -eq 0) { $Python = $Candidate; break }
        } catch { continue }
    }
}

# Copy a template, inserting the project name literally, as UTF-8 without BOM
function Copy-NamedTemplate {
    param([string]$Source, [string]$Destination)
    $Text = [IO.File]::ReadAllText($Source, $Utf8).Replace("{{PROJECT_NAME}}", $ProjectName)
    [IO.File]::WriteAllText($Destination, $Text, $Utf8)
}

# Not Get-FileHash: Windows PowerShell cannot find it when PowerShell 7's modules come first
# in PSModulePath, as happens in a session started from PowerShell 7
function Test-SameContent {
    param([string]$First, [string]$Second)
    [Convert]::ToBase64String([IO.File]::ReadAllBytes($First)) -ceq `
        [Convert]::ToBase64String([IO.File]::ReadAllBytes($Second))
}

# Install a StoryForge file: create it, or refresh it with -Update
function Install-OwnedFile {
    param([string]$Source, [string]$RelativePath)
    $Dest = Join-Path $ProjectDir $RelativePath
    if (-not (Test-Path $Dest)) {
        New-Item -ItemType Directory -Path (Split-Path -Parent $Dest) -Force | Out-Null
        Copy-Item $Source $Dest
        Write-Host "  CREATED: $RelativePath" -ForegroundColor Green
    } elseif (Test-SameContent $Source $Dest) {
        Write-Host "  CURRENT: $RelativePath"
    } elseif ($Update) {
        $Backup = Join-Path $BackupDir $RelativePath
        New-Item -ItemType Directory -Path (Split-Path -Parent $Backup) -Force | Out-Null
        Copy-Item $Dest $Backup
        Copy-Item $Source $Dest -Force
        Write-Host "  UPDATED: $RelativePath (previous version backed up)" -ForegroundColor Green
    } else {
        Write-Host "  EXISTS:  $RelativePath (differs from the template; use -Update to refresh)" -ForegroundColor Yellow
    }
}

# Create .claude/ structure
Write-Host "Setting up .claude/ ..."
$ClaudeDir = Join-Path $ProjectDir ".claude"
if (-not (Test-Path $ClaudeDir)) {
    New-Item -ItemType Directory -Path $ClaudeDir -Force | Out-Null
}

$ClaudeMdDest = Join-Path $ClaudeDir "CLAUDE.md"
if (-not (Test-Path $ClaudeMdDest)) {
    Copy-NamedTemplate (Join-Path $TemplateDir ".claude\CLAUDE.md") $ClaudeMdDest
    Write-Host "  CREATED: .claude\CLAUDE.md" -ForegroundColor Green
} else {
    Write-Host "  EXISTS:  .claude\CLAUDE.md (skipped)" -ForegroundColor Yellow
}

$SettingsDest = Join-Path $ClaudeDir "settings.json"
if (-not (Test-Path $SettingsDest)) {
    Copy-Item (Join-Path $TemplateDir ".claude\settings.json") $SettingsDest
    Write-Host "  CREATED: .claude\settings.json" -ForegroundColor Green
} else {
    $Merged = $false
    if ($Python) {
        & $Python (Join-Path $ScriptDir "merge_config.py") settings `
            (Join-Path $TemplateDir ".claude\settings.json") $SettingsDest --backup-dir $BackupDir
        $Merged = ($LASTEXITCODE -eq 0)
    }
    if (-not $Merged) {
        Write-Host "  WARNING: .claude\settings.json was NOT changed, so StoryForge hooks are not active." -ForegroundColor Yellow
        Write-Host "  Merge them by hand from $TemplateDir\.claude\settings.json"
    }
}

Write-Host ""
Write-Host "Installing rules and skills..."
foreach ($RuleFile in Get-ChildItem (Join-Path $TemplateDir ".claude\rules") -Filter "*.md") {
    Install-OwnedFile $RuleFile.FullName ".claude\rules\$($RuleFile.Name)"
}
foreach ($SkillDir in Get-ChildItem (Join-Path $TemplateDir ".claude\skills") -Directory) {
    Install-OwnedFile (Join-Path $SkillDir.FullName "SKILL.md") ".claude\skills\$($SkillDir.Name)\SKILL.md"
}

# Tools used by the skills and hooks. Not meant to be customized: always refreshed.
Write-Host ""
Write-Host "Installing tools..."
$ToolsDir = Join-Path $ClaudeDir "storyforge"
New-Item -ItemType Directory -Path $ToolsDir -Force | Out-Null
foreach ($Tool in @("kanban.py", "dashboard.py", "kanban_webui.py", "security_audit.py")) {
    Copy-Item (Join-Path $ScriptDir $Tool) (Join-Path $ToolsDir $Tool) -Force
    Write-Host "  INSTALLED: .claude\storyforge\$Tool" -ForegroundColor Green
}
if (-not $Python) {
    Write-Host "  WARNING: Python 3.8+ was not found. The dashboards and automatic board updates need it." -ForegroundColor Yellow
}

# Create .kanban/ structure
if (-not $SkipKanban) {
    Write-Host ""
    Write-Host "Setting up .kanban/ ..."
    $KanbanDir = Join-Path $ProjectDir ".kanban"
    $StoriesDir = Join-Path $KanbanDir "stories"
    $FeaturesDir = Join-Path $KanbanDir "features"
    New-Item -ItemType Directory -Path $StoriesDir -Force | Out-Null
    New-Item -ItemType Directory -Path $FeaturesDir -Force | Out-Null

    $TemplateFiles = @("board.md", "backlog.md", "sprint.md", "decisions.md", "changelog.md")
    foreach ($FileName in $TemplateFiles) {
        $Source = Join-Path $TemplateDir ".kanban\$FileName"
        $Dest = Join-Path $KanbanDir $FileName
        Copy-NamedTemplate $Source $Dest
        Write-Host "  CREATED: .kanban\$FileName" -ForegroundColor Green
    }

    # Copy story template
    Copy-Item (Join-Path $TemplateDir ".kanban\stories\STORY-TEMPLATE.md") (Join-Path $StoriesDir "STORY-TEMPLATE.md")
    Write-Host "  CREATED: .kanban\stories\STORY-TEMPLATE.md" -ForegroundColor Green

    # Copy feature template
    Copy-Item (Join-Path $TemplateDir ".kanban\features\FEAT-TEMPLATE.md") (Join-Path $FeaturesDir "FEAT-TEMPLATE.md")
    Write-Host "  CREATED: .kanban\features\FEAT-TEMPLATE.md" -ForegroundColor Green
}

$BoardPath = Join-Path $ProjectDir ".kanban\board.md"
if ($SkipKanban -and (Test-Path $BoardPath) -and
        -not (Select-String -Path $BoardPath -Pattern "storyforge:board:start" -Quiet)) {
    Write-Host ""
    Write-Host "NOTE: board.md is maintained by hand. To generate it from the story files:"
    Write-Host "  python .claude\storyforge\kanban.py sync --import"
}

# Update .gitignore
$GitignorePath = Join-Path $ProjectDir ".gitignore"
if (Test-Path $GitignorePath) {
    $Content = [IO.File]::ReadAllText($GitignorePath, $Utf8)
    $Added = ""
    if ($Content -notmatch "settings\.local\.json") {
        $Added += "`n# Claude Code local settings`n.claude/settings.local.json`n.claude/agent-memory-local/`n.claude/worktrees/`n"
    }
    if ($Content -notmatch "storyforge-backups") {
        $Added += "`n.claude/storyforge-backups/`n"
    }
    if ($Added) {
        [IO.File]::AppendAllText($GitignorePath, $Added, $Utf8)
        Write-Host "  UPDATED: .gitignore" -ForegroundColor Green
    }
}

Write-Host ""
Write-Host "=== Bootstrap Complete ===" -ForegroundColor Cyan
Write-Host ""
Write-Host "Next steps:"
Write-Host "  1. Edit .claude\CLAUDE.md with project-specific architecture and conventions"
Write-Host "  2. Define your first Initiative in .kanban\backlog.md"
Write-Host "  3. Create your first Story with /story-write"
Write-Host ""
