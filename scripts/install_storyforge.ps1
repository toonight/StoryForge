#Requires -Version 5.1
<#
.SYNOPSIS
    Install StoryForge user-level configuration to ~/.claude/

.DESCRIPTION
    v2 architecture: installs thin global layer with deny rules for credentials
    and destructive commands, universal agents, and global skills.
    Delivery hooks and project skills are installed per-project by
    bootstrap_project.ps1.

.PARAMETER Force
    Replace existing files instead of appending/skipping.

.PARAMETER Migrate
    Clean up v1 artifacts (project skills, delivery rule from global).

.EXAMPLE
    .\scripts\install_storyforge.ps1
    .\scripts\install_storyforge.ps1 -Force
    .\scripts\install_storyforge.ps1 -Migrate
#>

[CmdletBinding()]
param(
    [switch]$Force,
    [switch]$Migrate
)

$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$StoryForgeRoot = Split-Path -Parent $ScriptDir
$TemplateDir = Join-Path $StoryForgeRoot "templates\home\.claude"
$TargetDir = Join-Path $env:USERPROFILE ".claude"
$BackupDir = Join-Path $TargetDir ("backups\storyforge-" + (Get-Date -Format "yyyyMMdd-HHmmss"))

Write-Host "=== StoryForge Installer (v2) ===" -ForegroundColor Cyan
Write-Host ""
Write-Host "Source:  $TemplateDir"
Write-Host "Target:  $TargetDir"
Write-Host ""

if (-not (Test-Path $TemplateDir)) {
    Write-Error "Template directory not found: $TemplateDir"
    exit 1
}

if (-not (Test-Path $TargetDir)) {
    New-Item -ItemType Directory -Path $TargetDir -Force | Out-Null
}

function Install-FileWithBackup {
    param(
        [string]$Source,
        [string]$RelativePath
    )
    $Dest = Join-Path $TargetDir $RelativePath
    $DestDir = Split-Path -Parent $Dest

    if (-not (Test-Path $DestDir)) {
        New-Item -ItemType Directory -Path $DestDir -Force | Out-Null
    }

    if (Test-Path $Dest) {
        if (-not $Force) {
            Write-Host "  EXISTS: $RelativePath" -ForegroundColor Yellow
            $BackupPath = Join-Path $BackupDir $RelativePath
            $BackupPathDir = Split-Path -Parent $BackupPath
            if (-not (Test-Path $BackupPathDir)) {
                New-Item -ItemType Directory -Path $BackupPathDir -Force | Out-Null
            }
            Copy-Item $Dest $BackupPath
            Write-Host "    Backed up to: $BackupPath"
        }
    }

    Copy-Item $Source $Dest -Force
    Write-Host "  INSTALLED: $RelativePath" -ForegroundColor Green
}

# v1 -> v2 migration
if ($Migrate) {
    Write-Host "Migrating v1 -> v2 (cleaning global)..."
    foreach ($skill in @("story-write", "dashboard", "sprint-groom", "doc-update", "gh-link")) {
        $skillPath = Join-Path $TargetDir "skills\$skill"
        if (Test-Path $skillPath) {
            Remove-Item -Recurse -Force $skillPath
            Write-Host "  REMOVING: skills\$skill (now project-level)" -ForegroundColor Yellow
        }
    }
    $deliveryRule = Join-Path $TargetDir "rules\storyforge-delivery.md"
    if (Test-Path $deliveryRule) {
        Remove-Item -Force $deliveryRule
        Write-Host "  REMOVING: rules\storyforge-delivery.md (now project-level)" -ForegroundColor Yellow
    }
    Write-Host ""
}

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
$MergeScript = Join-Path $ScriptDir "merge_config.py"

# Install CLAUDE.md: one marked block, refreshed on every run
Write-Host "Installing CLAUDE.md..."
$ClaudeMdSource = Join-Path $TemplateDir "CLAUDE.md"
$ClaudeMdDest = Join-Path $TargetDir "CLAUDE.md"
$HasClaudeMd = (Test-Path $ClaudeMdDest) -and ((Get-Item $ClaudeMdDest).Length -gt 0)

if ($Force -or -not $HasClaudeMd) {
    Install-FileWithBackup -Source $ClaudeMdSource -RelativePath "CLAUDE.md"
} elseif ($Python) {
    & $Python $MergeScript claude-md $ClaudeMdSource $ClaudeMdDest --backup-dir $BackupDir
    if ($LASTEXITCODE -ne 0) { throw "Could not merge CLAUDE.md" }
} elseif (Select-String -Path $ClaudeMdDest -Pattern "StoryForge execution framework" -Quiet) {
    Write-Host "  EXISTS: CLAUDE.md already contains the StoryForge block (skipped)" -ForegroundColor Yellow
} else {
    New-Item -ItemType Directory -Path $BackupDir -Force | Out-Null
    Copy-Item $ClaudeMdDest (Join-Path $BackupDir "CLAUDE.md")
    $Utf8 = New-Object System.Text.UTF8Encoding($false)
    $Block = [IO.File]::ReadAllText($ClaudeMdSource, $Utf8)
    [IO.File]::AppendAllText($ClaudeMdDest, "`n`n" + $Block, $Utf8)
    Write-Host "  APPENDED: CLAUDE.md" -ForegroundColor Green
}

# Install settings.json: merged into existing settings, never replaced
Write-Host ""
Write-Host "Installing settings.json..."
$SettingsSource = Join-Path $TemplateDir "settings.json"
$SettingsDest = Join-Path $TargetDir "settings.json"
$SideFile = Join-Path $TargetDir "settings.storyforge.json"

if (-not (Test-Path $SettingsDest)) {
    Install-FileWithBackup -Source $SettingsSource -RelativePath "settings.json"
} else {
    $Merged = $false
    if ($Python) {
        & $Python $MergeScript settings $SettingsSource $SettingsDest --backup-dir $BackupDir
        $Merged = ($LASTEXITCODE -eq 0)
    }
    if ($Merged) {
        if (Test-Path $SideFile) { Remove-Item -Force $SideFile }
    } else {
        Copy-Item $SettingsSource $SideFile -Force
        Write-Host "  WARNING: settings.json was NOT changed, so the guardrails are not active yet." -ForegroundColor Yellow
        Write-Host "  Merge the deny rules from settings.storyforge.json by hand."
    }
}

# Install agents
Write-Host ""
Write-Host "Installing agents..."
$AgentFiles = Get-ChildItem (Join-Path $TemplateDir "agents") -Filter "*.md" -ErrorAction SilentlyContinue
foreach ($AgentFile in $AgentFiles) {
    $RelPath = "agents\$($AgentFile.Name)"
    Install-FileWithBackup -Source $AgentFile.FullName -RelativePath $RelPath
}

# Install skills
Write-Host ""
Write-Host "Installing skills..."
$SkillDirs = Get-ChildItem (Join-Path $TemplateDir "skills") -Directory -ErrorAction SilentlyContinue
foreach ($SkillDir in $SkillDirs) {
    $SkillFiles = Get-ChildItem $SkillDir.FullName -File
    foreach ($SkillFile in $SkillFiles) {
        $RelPath = "skills\$($SkillDir.Name)\$($SkillFile.Name)"
        Install-FileWithBackup -Source $SkillFile.FullName -RelativePath $RelPath
    }
}

# Install rules
Write-Host ""
Write-Host "Installing rules..."
$RulesDir = Join-Path $TemplateDir "rules"
if (Test-Path $RulesDir) {
    $RuleFiles = Get-ChildItem $RulesDir -Filter "*.md" -ErrorAction SilentlyContinue
    foreach ($RuleFile in $RuleFiles) {
        $RelPath = "rules\$($RuleFile.Name)"
        Install-FileWithBackup -Source $RuleFile.FullName -RelativePath $RelPath
    }
}

Write-Host ""
Write-Host "=== Installation Complete ===" -ForegroundColor Cyan
Write-Host ""
Write-Host "Installed (thin global layer):"
Write-Host "  - CLAUDE.md (identity + anti-drift rules)"
Write-Host "  - settings.json (deny rules for credentials and destructive commands)"
Write-Host "  - agents/ (8 universal agents)"
Write-Host "  - skills/ (4 global: kanban-bootstrap, release-adapt, security-audit, upstream-check)"
Write-Host ""
Write-Host "Next steps:"
Write-Host "  1. Run bootstrap_project.ps1 in each project to install delivery hooks + skills"
Write-Host "     (add -Update for projects bootstrapped with an earlier version)"
Write-Host "  2. Use /kanban-bootstrap in a project to set up delivery tracking"
Write-Host ""
Write-Host "Note: Delivery hooks, project skills, and delivery rules are now project-level."
Write-Host "  Run with -Migrate to clean up v1 global artifacts."
Write-Host ""
