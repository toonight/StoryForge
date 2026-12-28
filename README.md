<p align="center">
  <img src="assets/banner.svg" alt="StoryForge — Structured Delivery for Claude Code" width="100%"/>
</p>

<p align="center">
  <strong>An Anthropic-aligned execution framework that brings agile delivery discipline to Claude Code.</strong>
</p>

<p align="center">
  <a href="#quick-start">Quick Start</a> &nbsp;&bull;&nbsp;
  <a href="#how-it-works">How It Works</a> &nbsp;&bull;&nbsp;
  <a href="#the-board">Board</a> &nbsp;&bull;&nbsp;
  <a href="#dashboard">Dashboard</a> &nbsp;&bull;&nbsp;
  <a href="#web-ui">Web UI</a> &nbsp;&bull;&nbsp;
  <a href="#documentation">Documentation</a> &nbsp;&bull;&nbsp;
  <a href="#cross-platform">Cross-Platform</a> &nbsp;&bull;&nbsp;
  <a href="#changelog">Changelog</a>
</p>

---

## Why StoryForge?

Claude Code is powerful, but without structure it drifts. You start fixing a bug and end up refactoring three modules. A "quick feature" grows into an unplanned rewrite. Context is lost between sessions.

**StoryForge solves this.** It wraps Claude Code in a lightweight agile operating system:

- Every session starts with a **board check** — which story is in progress
- Every piece of work maps to an **Initiative > Feature > Story > Task** hierarchy
- New ideas go to **Backlog**, not into the current scope
- A **portfolio-orchestrator** agent enforces discipline across all projects
- Work is not **Done** until implementation, tests, and artifacts are all updated

No external tools. No databases. Just markdown files, Claude Code primitives, and a clear process.

## How It Works

StoryForge uses a **thin global, rich project** architecture. The global layer provides security and agents; each project carries its own delivery rules, hooks, and skills.

```
~/.claude/  (thin — security + agents)     Per-project  (rich — delivery)
  CLAUDE.md      (~27 lines, identity)       .claude/CLAUDE.md   (full delivery rules)
  settings.json  (permission deny rules)     .claude/settings.json (hooks + deny rules)
  agents/        (8 agents)                  .claude/rules/      (kanban, discipline)
  skills/        (4 global skills)           .claude/skills/     (5 project skills)
                                             .claude/storyforge/ (dashboards, board sync)
                                             .kanban/
                                               stories/, features/  (source of truth)
                                               board.md             (generated)
                                               backlog.md, sprint.md
                                               decisions.md, changelog.md
```

| Layer | What it provides |
|:------|:-----------------|
| **Global** (`~/.claude/`) | Identity, anti-drift, permission deny rules, universal agents, global skills |
| **Project** (`.claude/`) | Full delivery rules, hooks (SessionStart, PostToolUse, Stop, Notification), deny rules, project skills, tools |
| **Kanban** (`.kanban/`) | Delivery tracking artifacts (stories, features, board, backlog, sprint, decisions, changelog) |

### Agents (8 — global)

| Agent | Role |
|:------|:-----|
| `portfolio-orchestrator` | Top-level coordinator. Checks the board, validates scope, delegates to specialists |
| `planner` | Creates initiatives, features, stories with acceptance criteria |
| `implementer` | Executes bounded work within the active story scope |
| `reviewer` | Verifies quality, story compliance, and artifact consistency |
| `doc-maintainer` | Updates story status, changelog, decisions, and backlog |
| `security-auditor` | Post-sprint security review — scans for secrets, injections, misconfigs |
| `upstream-watch` | Monitors Anthropic docs for changes that affect StoryForge |
| `upstream-monitor` | Automated monitoring, for scheduled runs (sonnet model) |

### Skills

#### Global skills (4 — installed in `~/.claude/skills/`)

| Skill | Usage |
|:------|:------|
| `/kanban-bootstrap` | Initialize `.kanban/` structure in any project |
| `/release-adapt` | Process an upstream Claude Code change |
| `/security-audit` | Run security scan (required before sprint closure) |
| `/upstream-check` | Check Anthropic docs for upstream changes |

#### Project skills (5 — installed in `.claude/skills/` by bootstrap)

| Skill | Usage |
|:------|:------|
| `/story-write` | Create a new story with structured fields |
| `/sprint-groom` | Plan or review a sprint |
| `/dashboard` | Display the Kanban dashboard |
| `/doc-update` | Update delivery artifacts after work completes |
| `/gh-link` | Link a story to a GitHub issue or PR |

Claude can also use `story-write`, `sprint-groom`, `dashboard` and `doc-update` on its own
when the work calls for them. The other skills only run when you type them.

### Hooks (project-level)

All hooks are defined in the project's `.claude/settings.json`, not at the global level.

| Event | Behavior |
|:------|:---------|
| `SessionStart` | Tells Claude how many stories exist and which one is in progress (new, resumed, cleared, compacted or forked session) |
| `PostToolUse` | Regenerates `board.md` when a story or feature file is edited, and tells Claude about inconsistencies |
| `Stop` | Shows you a reminder when there are uncommitted changes but nothing in `.kanban/` was updated |
| `Notification` | Rings the terminal bell when Claude needs your permission |

### Security

Guardrails are [permission deny rules](https://code.claude.com/docs/en/permissions), enforced by
Claude Code itself for both the Bash and PowerShell tools.

| Rules | What they block | Where |
|:------|:----------------|:------|
| Credentials | Reading or editing `.env` files anywhere on disk, `~/.ssh`, `~/.aws`, `gcloud`, `~/.azure`, `~/.kube`, `~/.docker`, `~/.npmrc`, `~/.git-credentials` | Global |
| Secrets | Reading or editing the project's `.env` files and `secrets/` | Project |
| Destructive commands | Force push, hard reset, `chmod 777`, piping into a shell, deleting `/` or the home directory | Global + project |

These rules match the text of a command. They stop common mistakes, but they are not a security
boundary: the same action written differently (`git -C dir push -f`, a script) is not caught.

The project's `CLAUDE.md` also lists what Claude must ask you first: deleting data for good, sending or
publishing, spending money, changing access, and irreversible changes in production. It is an
instruction, not a block.

`/security-audit` also reports deny rules and hook filters that Claude Code would silently ignore.

### Kanban Flow

```
  Backlog ──> Ready ──> In Progress ──> Review ──> Done
     │                       │                       │
     │  New ideas land       │  One story at a time  │  All criteria met
     │  here by default      │  Scope is fixed       │  Tests pass
     └───────────────────────┴───────────────────────┘  Artifacts updated
```

## Quick Start

### 1. Install the global layer

<table>
<tr><td><strong>Bash</strong> (macOS / Linux / Git Bash)</td><td><strong>PowerShell</strong> (Windows)</td></tr>
<tr>
<td>

```bash
git clone https://github.com/toonight/StoryForge.git
cd StoryForge
./scripts/install_storyforge.sh
```

</td>
<td>

```powershell
git clone https://github.com/toonight/StoryForge.git
cd StoryForge
.\scripts\install_storyforge.ps1
```

</td>
</tr>
</table>

The installer merges into an existing `~/.claude/`: your own settings and instructions are kept,
changed files are backed up, and running it again is safe.

### 2. Bootstrap a project

```bash
cd /path/to/your-project

# Bash
/path/to/StoryForge/scripts/bootstrap_project.sh

# PowerShell
/path/to/StoryForge/scripts/bootstrap_project.ps1
```

This creates `.claude/` (delivery rules, hooks, skills, rules, and tools) and `.kanban/` (delivery artifacts).
Existing files are kept, and hooks are merged into an existing `.claude/settings.json`.

The dashboards, the automatic board update and the settings merge need Python 3.8+. Hooks run in
Bash, so Windows needs [Git for Windows](https://git-scm.com/download/win).

### 3. Start working

```
1. Open Claude Code in your project
2. Claude is told which story is in progress (SessionStart hook)
3. Use /story-write to plan your first story
4. Implement within the story scope
5. Use /doc-update when done
```

### Upgrading from an earlier version

```bash
./scripts/install_storyforge.sh                              # refreshes ~/.claude/
cd /path/to/your-project
/path/to/StoryForge/scripts/bootstrap_project.sh --update    # -Update in PowerShell
python .claude/storyforge/kanban.py sync --import            # lets StoryForge generate board.md
```

Earlier guardrails had serious gaps: `.env` files stayed readable, and the project hooks meant to block
dangerous commands never ran. Upgrading replaces them. `--update` backs up any skill or rule you customized before
refreshing it. `--import` creates a file for each story and feature that only your old board lists, adds
its progress notes to the story files, keeps the order of your Ready and Backlog columns as priorities, and
saves the old board as `board.legacy.md`. It stops before changing anything if an item would be lost.
`--adopt` converts the board without touching the story files. Any script of yours that reads `board.md`
must then handle its new tables.

## The Board

Each story's `Status` field, in its own file, is the single source of truth. `board.md` is generated
from the story and feature files, so the board, the terminal dashboard and the web UI always agree.

```bash
python .claude/storyforge/kanban.py sync     # regenerate board.md (the hook does this for you)
python .claude/storyforge/kanban.py check    # list inconsistencies; exit code 1 if any
```

`check` finds unknown statuses, missing story or feature files, several stories in progress, and an
outdated board. It also finds contradictions in the plan: stories that wait for each other in a loop, a
story ahead of one it depends on, and a high-risk story marked Done without a dated review. After an
edit, the hook only mentions problems with the story or feature you changed.

Story fields can be written `- **Status**: Done` or `- Status: Done`. The board shows a progress note
next to each story: its `Progress` field, or else what follows the status in parentheses, as in
`Done (accepted on 2026-12-22)`. A story that serves the whole project can have `Cross-cutting` as its
feature.

Stories are sorted by ID. To put some first, give them a `Priority` number: the lowest comes first, in
every column but Done. Leave gaps (10, 20, 30) so that a story can be inserted later.

Mark a story `Risk: High` when a mistake could lose data or money, open access, expose secrets or break
production. An agent that did not write it must then review it, and the `Reviewed` field keeps the result.
When work stops before Done, the story's `Handover` section tells the next session what is finished, what
was checked and what is still open.

Only the part of `board.md` between the `storyforge:board` markers is generated:
anything you write outside it is kept, and a board without markers is never overwritten.

## Dashboard

StoryForge includes a terminal dashboard that renders your Kanban state at a glance.

```bash
python .claude/storyforge/dashboard.py
```

```
══════════════════════════════════════════════════════════════════════
                  STORYFORGE DASHBOARD — MyProject
══════════════════════════════════════════════════════════════════════

  KANBAN BOARD

    ○ Backlog     ◉ Ready     ▶ In Progress    ◈ Review     ✓ Done
                                █                            ████
        2            1            1               0            4

  Progress: ████████████████████████████████░░░░░░░░░░░░░░░░ 50% (4/8)

  FEATURES
    FEAT-001  Authentication System      [Done]
    FEAT-002  API Rate Limiting          [In Progress]

  ACTIVE STORIES
    ▶ STORY-005: Add rate limiter middleware
      Criteria: ██████████░░░░░░░░░░ 2/4 (50%)

  SPRINT
    Sprint 3 — API Hardening
    Stories: 4 total, 2 done, 1 in progress, 1 remaining
    Progress: ██████████████████████░░░░░░░░ 50%
```

- Python 3.8+ (stdlib only, zero dependencies)
- ANSI colors with graceful fallback
- Works on Windows, macOS, and Linux

## Web UI

For a visual board, StoryForge also includes a local web interface:

```bash
python .claude/storyforge/kanban_webui.py
```

Opens a browser with an interactive Kanban board featuring:

- **Board view** — 5 columns (Backlog, Ready, In Progress, Review, Done) with story cards
- **Features view** — grid of all features grouped by initiative
- **Backlog view** — backlog items and discoveries
- **Warnings** — inconsistencies between `.kanban/` files
- **Story modals** — click any card to see details, acceptance criteria, and progress
- **JSON API** — available at `/api/board` for integrations

Dark theme, zero dependencies, runs on `http://127.0.0.1:8742`. If that port is taken, the next free
one is used; if the project is already being served, the existing page is opened.

## Cross-Platform

Every script ships in both **Bash** and **PowerShell**:

| Script | Bash | PowerShell |
|:-------|:-----|:-----------|
| Install global config | `install_storyforge.sh` | `install_storyforge.ps1` |
| Bootstrap a project | `bootstrap_project.sh` | `bootstrap_project.ps1` |
| Validate templates | `validate_templates.sh` | `validate_templates.ps1` |
| Sync upstream docs | `sync_upstream_docs.sh` | `sync_upstream_docs.ps1` |
| Board generation and checks | `kanban.py` | `kanban.py` |
| Kanban dashboard | `dashboard.py` | `dashboard.py` |
| Kanban web UI | `kanban_webui.py` | `kanban_webui.py` |
| Security audit | `security_audit.py` | `security_audit.py` |
| Upstream monitor | `upstream_monitor.py` | `upstream_monitor.py` |
| Release validation | `validate_release.py` | `validate_release.py` |

## Source of Truth Policy

StoryForge clearly separates what comes from Anthropic and what it adds on top:

| Classification | Meaning | Example |
|:---------------|:--------|:--------|
| **Native** | Officially supported by Claude Code | `CLAUDE.md` loading, hooks, agent frontmatter, permissions |
| **Convention** | StoryForge pattern layered on native primitives | Kanban board, story templates, agile workflow rules |
| **Enforcement** | Native mechanism used for guarantees | Permission deny rules |

> CLAUDE.md guidance is contextual. Settings and permissions are enforcement.
> Hooks are lifecycle automation. Kanban discipline is a StoryForge convention.
>
> These categories are never blurred.

See [anthropic-source-map.md](docs/anthropic-source-map.md) for the full mapping.

## Documentation

| Document | Purpose |
|:---------|:--------|
| [Architecture](docs/architecture.md) | System design, layers, agent strategy, data flow |
| [Operating Model](docs/operating-model.md) | Work hierarchy, Kanban states, done criteria, anti-drift rules |
| [Source of Truth Policy](docs/source-of-truth-policy.md) | Authority levels, classification system |
| [Anthropic Source Map](docs/anthropic-source-map.md) | Every capability mapped to its official Anthropic source |
| [Upstream Doc Index](docs/upstream/doc-index.md) | 16 Anthropic doc pages with verification dates |
| [Release Watch](docs/upstream/release-watch.md) | Upstream change tracking and impact classification |
| [Adaptation Process](docs/upstream/changelog-adaptation-process.md) | How StoryForge adapts to Claude Code updates |

## Project Structure

```
storyforge/
  .claude/                    # StoryForge's own project config
    CLAUDE.md                 # Project-specific rules
    rules/                    # Path-specific rules (templates, docs, scripts)
  assets/                     # Banner and visual assets
  docs/                       # Architecture, policies, upstream tracking
  templates/
    home/.claude/             # Global layer (~/.claude/) — thin
      agents/                 # 8 agent definitions
      skills/                 # 4 global skills
      CLAUDE.md               # Identity + anti-drift (~27 lines)
      settings.json           # Permission deny rules
    project/                  # Project layer — rich
      .claude/                # Delivery rules, hooks, skills, rules
        skills/               # 5 project skills
        rules/                # kanban.md, storyforge-delivery.md
        CLAUDE.md             # Full delivery rules
        settings.json         # Hooks + deny rules
      .kanban/                # Kanban artifact templates
  scripts/                    # Bash + PowerShell + Python tooling
  tests/                      # pytest suite, run in CI on Linux and Windows
  examples/                   # Sample project with populated .kanban/
```

## Validation

```bash
# Run the full test suite
python -m pytest tests/ -v

# Run the template validation script
bash scripts/validate_templates.sh     # or .\scripts\validate_templates.ps1

# Optional: check the guardrails against a real Claude Code session (uses some tokens)
STORYFORGE_E2E=1 python -m pytest tests/test_guardrails_e2e.py -v
```

## Changelog

See [CHANGELOG.md](CHANGELOG.md) for a history of major updates.

## License

[MIT](LICENSE)

---

<p align="center">
  <sub>Built with discipline on <a href="https://claude.com/claude-code">Claude Code</a></sub>
</p>
