#!/usr/bin/env bash
# bootstrap_project.sh
# Bootstrap a project with StoryForge project-level structure.
#
# v2 architecture: installs delivery hooks, project skills, rules,
# and Kanban artifacts. Run this from the project root.
#
# Usage: ./bootstrap_project.sh [--update] [project-name]
#
# --update refreshes StoryForge's own skills and rules in a project that was
# bootstrapped with an earlier version. Changed files are backed up first.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
STORYFORGE_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
TEMPLATE_DIR="$STORYFORGE_ROOT/templates/project"
PROJECT_DIR="$(pwd)"
UPDATE=false
PROJECT_NAME=""
for arg in "$@"; do
    case "$arg" in
        --update) UPDATE=true ;;
        -*) echo "ERROR: Unknown option: $arg" >&2; exit 1 ;;
        *) PROJECT_NAME="$arg" ;;
    esac
done
PROJECT_NAME="${PROJECT_NAME:-$(basename "$PROJECT_DIR")}"
BACKUP_DIR="$PROJECT_DIR/.claude/storyforge-backups/$(date +%Y%m%d_%H%M%S)"
# Escape sed metacharacters in project name to prevent injection
PROJECT_NAME_SED=$(printf '%s\n' "$PROJECT_NAME" | sed 's/[&/\]/\\&/g')

echo "=== StoryForge Project Bootstrap ==="
echo ""
echo "Project:   $PROJECT_NAME"
echo "Directory: $PROJECT_DIR"
echo "Templates: $TEMPLATE_DIR"
echo ""

# Check we're not in the StoryForge repo itself
if [ "$PROJECT_DIR" = "$STORYFORGE_ROOT" ]; then
    echo "ERROR: Do not bootstrap the StoryForge repository itself."
    echo "Run this script from the project you want to set up."
    exit 1
fi

# Check template exists
if [ ! -d "$TEMPLATE_DIR" ]; then
    echo "ERROR: Template directory not found: $TEMPLATE_DIR"
    exit 1
fi

# Check if already bootstrapped
if [ -d "$PROJECT_DIR/.kanban" ]; then
    echo "WARNING: This project already has a .kanban/ directory."
    echo "Skipping Kanban setup to avoid overwriting existing artifacts."
    SKIP_KANBAN=true
else
    SKIP_KANBAN=false
fi

# Find a working Python 3 (Windows may expose a non-functional python3 stub)
PYTHON=""
for candidate in python3 python py; do
    if "$candidate" -c 'import sys; sys.exit(sys.version_info < (3, 8))' >/dev/null 2>&1; then
        PYTHON="$candidate"
        break
    fi
done

# Install a StoryForge file: create it, or refresh it with --update
install_owned() {
    local src="$1" rel="$2"
    local dest="$PROJECT_DIR/$rel"
    if [ ! -f "$dest" ]; then
        mkdir -p "${dest%/*}"
        cp "$src" "$dest"
        echo "  CREATED: $rel"
    elif cmp -s "$src" "$dest"; then
        echo "  CURRENT: $rel"
    elif [ "$UPDATE" = true ]; then
        mkdir -p "$BACKUP_DIR/${rel%/*}"
        cp "$dest" "$BACKUP_DIR/$rel"
        cp "$src" "$dest"
        echo "  UPDATED: $rel (previous version backed up)"
    else
        echo "  EXISTS:  $rel (differs from the template; use --update to refresh)"
    fi
}

# Create .claude/ structure
echo "Setting up .claude/ ..."
mkdir -p "$PROJECT_DIR/.claude"

if [ ! -f "$PROJECT_DIR/.claude/CLAUDE.md" ]; then
    sed "s/{{PROJECT_NAME}}/$PROJECT_NAME_SED/g" \
        "$TEMPLATE_DIR/.claude/CLAUDE.md" > "$PROJECT_DIR/.claude/CLAUDE.md"
    echo "  CREATED: .claude/CLAUDE.md"
else
    echo "  EXISTS:  .claude/CLAUDE.md (skipped)"
fi

if [ ! -f "$PROJECT_DIR/.claude/settings.json" ]; then
    cp "$TEMPLATE_DIR/.claude/settings.json" "$PROJECT_DIR/.claude/settings.json"
    echo "  CREATED: .claude/settings.json"
elif [ -z "$PYTHON" ] || ! "$PYTHON" "$SCRIPT_DIR/merge_config.py" settings \
        "$TEMPLATE_DIR/.claude/settings.json" "$PROJECT_DIR/.claude/settings.json" \
        --backup-dir "$BACKUP_DIR"; then
    echo "  WARNING: .claude/settings.json was NOT changed, so StoryForge hooks are not active."
    echo "  Merge them by hand from $TEMPLATE_DIR/.claude/settings.json"
fi

echo ""
echo "Installing rules and skills..."
for rule_file in "$TEMPLATE_DIR"/.claude/rules/*.md; do
    install_owned "$rule_file" ".claude/rules/${rule_file##*/}"
done
for skill_file in "$TEMPLATE_DIR"/.claude/skills/*/SKILL.md; do
    skill_dir="${skill_file%/SKILL.md}"
    install_owned "$skill_file" ".claude/skills/${skill_dir##*/}/SKILL.md"
done

# Tools used by the skills and hooks. Not meant to be customized: always refreshed.
echo ""
echo "Installing tools..."
mkdir -p "$PROJECT_DIR/.claude/storyforge"
cp "$SCRIPT_DIR/kanban.py" "$SCRIPT_DIR/dashboard.py" "$SCRIPT_DIR/kanban_webui.py" \
    "$SCRIPT_DIR/security_audit.py" "$PROJECT_DIR/.claude/storyforge/"
echo "  INSTALLED: .claude/storyforge/ (kanban, dashboard, kanban_webui, security_audit)"
if [ -z "$PYTHON" ]; then
    echo "  WARNING: Python 3.8+ was not found. The dashboards and automatic board updates need it."
fi

# Create .kanban/ structure
if [ "$SKIP_KANBAN" = false ]; then
    echo ""
    echo "Setting up .kanban/ ..."
    mkdir -p "$PROJECT_DIR/.kanban/stories"
    mkdir -p "$PROJECT_DIR/.kanban/features"

    for template_file in board.md backlog.md sprint.md decisions.md changelog.md; do
        sed "s/{{PROJECT_NAME}}/$PROJECT_NAME_SED/g" \
            "$TEMPLATE_DIR/.kanban/$template_file" > "$PROJECT_DIR/.kanban/$template_file"
        echo "  CREATED: .kanban/$template_file"
    done

    # Copy story template
    cp "$TEMPLATE_DIR/.kanban/stories/STORY-TEMPLATE.md" \
        "$PROJECT_DIR/.kanban/stories/STORY-TEMPLATE.md"
    echo "  CREATED: .kanban/stories/STORY-TEMPLATE.md"

    # Copy feature template
    cp "$TEMPLATE_DIR/.kanban/features/FEAT-TEMPLATE.md" \
        "$PROJECT_DIR/.kanban/features/FEAT-TEMPLATE.md"
    echo "  CREATED: .kanban/features/FEAT-TEMPLATE.md"

    # Create .gitkeep
    touch "$PROJECT_DIR/.kanban/stories/.gitkeep"
    touch "$PROJECT_DIR/.kanban/features/.gitkeep"
fi

if [ "$SKIP_KANBAN" = true ] && [ -f "$PROJECT_DIR/.kanban/board.md" ] \
        && ! grep -q "storyforge:board:start" "$PROJECT_DIR/.kanban/board.md"; then
    echo ""
    echo "NOTE: board.md is maintained by hand. To generate it from the story files:"
    echo "  python .claude/storyforge/kanban.py sync --import"
fi

# Add to .gitignore if it exists
if [ -f "$PROJECT_DIR/.gitignore" ]; then
    if ! grep -q ".claude/settings.local.json" "$PROJECT_DIR/.gitignore" 2>/dev/null; then
        echo "" >> "$PROJECT_DIR/.gitignore"
        echo "# Claude Code local settings" >> "$PROJECT_DIR/.gitignore"
        echo ".claude/settings.local.json" >> "$PROJECT_DIR/.gitignore"
        echo ".claude/agent-memory-local/" >> "$PROJECT_DIR/.gitignore"
        echo ".claude/worktrees/" >> "$PROJECT_DIR/.gitignore"
        echo "  UPDATED: .gitignore (added Claude Code local entries)"
    fi
    if ! grep -q ".claude/storyforge-backups/" "$PROJECT_DIR/.gitignore" 2>/dev/null; then
        printf '\n.claude/storyforge-backups/\n' >> "$PROJECT_DIR/.gitignore"
    fi
fi

echo ""
echo "=== Bootstrap Complete ==="
echo ""
echo "Created:"
echo "  .claude/CLAUDE.md         - Project instructions + delivery rules (customize this)"
echo "  .claude/settings.json     - Hooks and permission rules"
echo "  .claude/rules/            - Delivery discipline and Kanban format rules"
echo "  .claude/skills/           - Project skills (story-write, dashboard, sprint-groom, etc.)"
echo "  .claude/storyforge/       - Dashboards, board generator, security audit"
if [ "$SKIP_KANBAN" = false ]; then
    echo "  .kanban/board.md          - Kanban board"
    echo "  .kanban/backlog.md        - Backlog"
    echo "  .kanban/sprint.md         - Sprint planning"
    echo "  .kanban/decisions.md      - Decision records"
    echo "  .kanban/changelog.md      - Delivery changelog"
    echo "  .kanban/stories/          - Story files"
    echo "  .kanban/features/         - Feature files"
fi
echo ""
echo "Next steps:"
echo "  1. Edit .claude/CLAUDE.md with project-specific architecture and conventions"
echo "  2. Define your first Initiative in .kanban/backlog.md"
echo "  3. Create your first Story with /story-write"
echo "  4. Start working!"
echo ""
