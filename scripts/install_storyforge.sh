#!/usr/bin/env bash
# install_storyforge.sh
# Install StoryForge user-level configuration to ~/.claude/
#
# v2 architecture: thin global layer with security + universal agents/skills.
# Delivery hooks, project skills, and rules are installed per-project
# by bootstrap_project.sh.
#
# Usage: ./scripts/install_storyforge.sh [--force] [--migrate]
#   --force    Replace existing files (default: backup and append)
#   --migrate  Clean up v1 artifacts (project skills, delivery rule from global)

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
STORYFORGE_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
TEMPLATE_DIR="$STORYFORGE_ROOT/templates/home/.claude"
TARGET_DIR="$HOME/.claude"
BACKUP_DIR="$TARGET_DIR/backups/storyforge-$(date +%Y%m%d-%H%M%S)"
FORCE=""
MIGRATE=""

for arg in "$@"; do
    case "$arg" in
        --force) FORCE="true" ;;
        --migrate) MIGRATE="true" ;;
    esac
done

echo "=== StoryForge Installer (v2) ==="
echo ""
echo "Source:  $TEMPLATE_DIR"
echo "Target:  $TARGET_DIR"
echo ""

# Check source exists
if [ ! -d "$TEMPLATE_DIR" ]; then
    echo "ERROR: Template directory not found: $TEMPLATE_DIR"
    exit 1
fi

# Create target if it doesn't exist
mkdir -p "$TARGET_DIR"

# Function to install a file with backup
install_file() {
    local src="$1"
    local relative="${src#$TEMPLATE_DIR/}"
    local dest="$TARGET_DIR/$relative"
    local dest_dir
    dest_dir="$(dirname "$dest")"

    mkdir -p "$dest_dir"

    if [ -f "$dest" ]; then
        if [ "$FORCE" != "true" ]; then
            echo "  EXISTS: $relative"
            echo "    Backing up to: $BACKUP_DIR/$relative"
            mkdir -p "$(dirname "$BACKUP_DIR/$relative")"
            cp "$dest" "$BACKUP_DIR/$relative"
        fi
    fi

    cp "$src" "$dest"
    echo "  INSTALLED: $relative"
}

# v1 -> v2 migration: remove project-specific artifacts from global
if [ "$MIGRATE" = "true" ]; then
    echo "Migrating v1 -> v2 (cleaning global)..."
    for skill in story-write dashboard sprint-groom doc-update gh-link; do
        if [ -d "$TARGET_DIR/skills/$skill" ]; then
            echo "  REMOVING: skills/$skill (now project-level)"
            rm -rf "$TARGET_DIR/skills/$skill"
        fi
    done
    if [ -f "$TARGET_DIR/rules/storyforge-delivery.md" ]; then
        echo "  REMOVING: rules/storyforge-delivery.md (now project-level)"
        rm -f "$TARGET_DIR/rules/storyforge-delivery.md"
    fi
    echo ""
fi

# Find a working Python 3 (Windows may expose a non-functional python3 stub)
PYTHON=""
for candidate in python3 python py; do
    if "$candidate" -c 'import sys; sys.exit(sys.version_info < (3, 8))' >/dev/null 2>&1; then
        PYTHON="$candidate"
        break
    fi
done

# Install CLAUDE.md: one marked block, refreshed on every run
echo "Installing CLAUDE.md..."
if [ "$FORCE" = "true" ] || [ ! -s "$TARGET_DIR/CLAUDE.md" ]; then
    install_file "$TEMPLATE_DIR/CLAUDE.md"
elif [ -n "$PYTHON" ]; then
    "$PYTHON" "$SCRIPT_DIR/merge_config.py" claude-md \
        "$TEMPLATE_DIR/CLAUDE.md" "$TARGET_DIR/CLAUDE.md" --backup-dir "$BACKUP_DIR"
elif grep -q "StoryForge execution framework" "$TARGET_DIR/CLAUDE.md"; then
    echo "  EXISTS: CLAUDE.md already contains the StoryForge block (skipped)"
else
    mkdir -p "$BACKUP_DIR"
    cp "$TARGET_DIR/CLAUDE.md" "$BACKUP_DIR/CLAUDE.md"
    printf '\n\n' >> "$TARGET_DIR/CLAUDE.md"
    cat "$TEMPLATE_DIR/CLAUDE.md" >> "$TARGET_DIR/CLAUDE.md"
    echo "  APPENDED: CLAUDE.md"
fi

# Install settings.json: merged into existing settings, never replaced
echo ""
echo "Installing settings.json..."
if [ ! -f "$TARGET_DIR/settings.json" ]; then
    install_file "$TEMPLATE_DIR/settings.json"
elif [ -n "$PYTHON" ] && "$PYTHON" "$SCRIPT_DIR/merge_config.py" settings \
        "$TEMPLATE_DIR/settings.json" "$TARGET_DIR/settings.json" --backup-dir "$BACKUP_DIR"; then
    rm -f "$TARGET_DIR/settings.storyforge.json"
else
    cp "$TEMPLATE_DIR/settings.json" "$TARGET_DIR/settings.storyforge.json"
    echo "  WARNING: settings.json was NOT changed, so the guardrails are not active yet."
    echo "  Merge the deny rules from settings.storyforge.json by hand."
fi

# Install agents
echo ""
echo "Installing agents..."
for agent_file in "$TEMPLATE_DIR"/agents/*.md; do
    if [ -f "$agent_file" ]; then
        install_file "$agent_file"
    fi
done

# Install skills (global only: kanban-bootstrap, release-adapt, security-audit, upstream-check)
echo ""
echo "Installing global skills..."
for skill_dir in "$TEMPLATE_DIR"/skills/*/; do
    if [ -d "$skill_dir" ]; then
        for skill_file in "$skill_dir"*; do
            if [ -f "$skill_file" ]; then
                install_file "$skill_file"
            fi
        done
    fi
done

echo ""
echo "=== Installation Complete ==="
echo ""
echo "Installed (thin global layer):"
echo "  - CLAUDE.md (identity + anti-drift rules)"
echo "  - settings.json (deny rules for credentials and destructive commands)"
echo "  - agents/ (8 universal agents)"
echo "  - skills/ (4 global: kanban-bootstrap, release-adapt, security-audit, upstream-check)"
echo ""
echo "Next steps:"
echo "  1. Run bootstrap_project.sh in each project to install delivery hooks + skills"
echo "     (add --update for projects bootstrapped with an earlier version)"
echo "  2. Use /kanban-bootstrap in a project to set up delivery tracking"
echo ""
echo "Note: Delivery hooks, project skills (story-write, dashboard, sprint-groom,"
echo "  doc-update, gh-link), and delivery rules are now project-level."
echo "  Run with --migrate to clean up v1 global artifacts."
echo ""
