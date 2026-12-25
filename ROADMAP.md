# StoryForge Roadmap

## v1.2.0 - Current Release ✅

StoryForge is a structured execution framework for Claude Code.

### What's Included

**Core Framework**
- [x] Global CLAUDE.md operating system for ~/.claude/
- [x] User-level settings.json with permission deny rules
- [x] Project templates (.claude/ + .kanban/)
- [x] Story template with dependencies and GitHub fields
- [x] Install script (Bash + PowerShell)
- [x] Bootstrap script (Bash + PowerShell)

**Agents (8)**
- [x] portfolio-orchestrator (top-level coordinator with decision tree)
- [x] planner (story creation with good/bad examples)
- [x] implementer (scope-bounded execution with checklist)
- [x] reviewer (quality review with severity classification)
- [x] doc-maintainer (artifact updates)
- [x] upstream-watch (manual doc check)
- [x] upstream-monitor (automated scheduled monitoring)
- [x] security-auditor (post-sprint security review)

**Skills (9)**
- [x] /kanban-bootstrap, /story-write, /sprint-groom, /doc-update
- [x] /dashboard, /security-audit, /upstream-check, /release-adapt, /gh-link

**Kanban Enhancements (v1.2)**
- [x] Feature files (`features/FEAT-NNN.md`) with template
- [x] Board/stories sync validation (missing file detection + webui warning)
- [x] Feature display in webui: goal, story grouping, progress bars
- [x] Validation scripts fixed for v2 skill architecture

**Kanban Reliability (unreleased)**
- [x] Story files as single source of truth, generated board
- [x] Consistency checks shared by dashboard, web UI and hook

**Tooling**
- [x] Kanban dashboard (Python, terminal, colored output)
- [x] Kanban web UI (live reload, dark theme, feature/story views)
- [x] Upstream monitor (content hashing, GitHub Action cron, cloud trigger)
- [x] Security audit scanner (static analysis, secret detection)
- [x] Velocity tracking and dependency detection in dashboard
- [x] Test suite in CI (Linux and Windows)

**Documentation**
- [x] Architecture, operating model, source of truth policy
- [x] Anthropic source map (every capability classified)
- [x] Upstream adaptation process

---

## Future Considerations

These are not committed. They would be planned as new Initiatives only if
real-world usage demonstrates the need.

- Real-world validation across multiple projects
- Multi-project portfolio dashboard
- Release management workflow
- Sprint retrospective skill
- Enterprise deployment guide
