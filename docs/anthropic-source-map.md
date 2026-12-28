# Anthropic Source Map

This document maps every StoryForge capability to the official Anthropic documentation
that justifies or informs its design.

Last audited: 2026-12-25

## Capability Classification

Each StoryForge capability is classified as one of:

| Classification | Meaning |
|---|---|
| **Native** | Directly supported by Claude Code as documented by Anthropic |
| **Convention** | A StoryForge-defined pattern layered on top of native capabilities |
| **Enforcement** | Uses native enforcement mechanisms (settings, hooks, permissions) to guarantee behavior |

---

## Global CLAUDE.md (User-Level)

| Capability | Classification | Anthropic Source |
|---|---|---|
| `~/.claude/CLAUDE.md` as user-level instructions | Native | CLAUDE.md docs: user instructions scope |
| Content loaded as contextual guidance (not enforced) | Native | CLAUDE.md docs: "advisory context, not enforced policy" |
| Load order: managed, user, project, local (files are concatenated, none overrides another) | Native | CLAUDE.md docs: load order |
| Recommended < 200 lines for adherence | Native | CLAUDE.md docs: size limits |
| Agile workflow rules in CLAUDE.md | Convention | StoryForge convention, not an Anthropic native feature |
| Anti-scope-drift rules in CLAUDE.md | Convention | StoryForge convention, not an Anthropic native feature |
| Delivery artifact requirements in CLAUDE.md | Convention | StoryForge convention, not an Anthropic native feature |
| "Ask First" list of actions that need approval | Convention | StoryForge convention; advisory, unlike permission rules |

## Project CLAUDE.md

| Capability | Classification | Anthropic Source |
|---|---|---|
| `.claude/CLAUDE.md` for project-level instructions | Native | CLAUDE.md docs: project instructions scope |
| `.claude/rules/` for organized path-specific rules | Native | CLAUDE.md docs: frontmatter with paths field |
| `@path/to/import` for file imports | Native | CLAUDE.md docs: import syntax |
| Project architecture rules in CLAUDE.md | Convention | StoryForge convention |

## Settings.json

| Capability | Classification | Anthropic Source |
|---|---|---|
| `~/.claude/settings.json` for user-level settings | Native | Settings docs: user-level scope |
| `.claude/settings.json` for project-level settings | Native | Settings docs: project-level scope |
| `.claude/settings.local.json` for local overrides | Native | Settings docs: local settings scope |
| `permissions.allow` / `permissions.deny` rules | Native | Settings docs: permission configuration |
| `permissions.ask` rules for confirmation prompts | Native | Settings docs: permission configuration |
| `permissions.additionalDirectories` for extra working dirs | Native | Settings docs: permission configuration |
| `env` for environment variables | Native | Settings docs: env field |
| `model` for default model override | Native | Settings docs: model field |
| `hooks` configuration in settings.json | Native | Hooks docs: hook configuration format |
| `agent` for default session agent | Native | Settings docs: agent field |
| `claudeMdExcludes` to skip CLAUDE.md files by glob | Native | Settings docs: claudeMdExcludes field |
| `autoMemoryEnabled` to disable auto memory per project | Native | Settings docs: autoMemoryEnabled field |
| `autoMemoryDirectory` to customize memory location | Native | Settings docs: autoMemoryDirectory field |
| `disableAllHooks` to disable all hooks | Native | Settings docs: disableAllHooks field |
| `disableSkillShellExecution` to disable skill shell injection | Native | Settings docs: disableSkillShellExecution field |
| `attribution` for custom git commit/PR attribution | Native | Settings docs: attribution field |
| `language` for response language preference | Native | Settings docs: language field |
| `outputStyle` for output style configuration | Native | Settings docs: outputStyle field |
| `plansDirectory` for custom plan file storage | Native | Settings docs: plansDirectory field |
| `autoMode` for auto mode classifier configuration | Native | Settings docs: autoMode field |
| `worktree.symlinkDirectories` for worktree symlinks | Native | Settings docs: worktree settings |
| `worktree.sparsePaths` for worktree sparse checkout | Native | Settings docs: worktree settings |
| Safe default permission mode (default/acceptEdits) | Convention | StoryForge convention: prefer safety |

## Subagents

| Capability | Classification | Anthropic Source |
|---|---|---|
| `~/.claude/agents/*.md` for user-level agents | Native | Subagents docs: user-level storage |
| `.claude/agents/*.md` for project-level agents | Native | Subagents docs: project-level storage |
| YAML frontmatter (name, description, tools, model, etc.) | Native | Subagents docs: supported frontmatter fields |
| `tools` field to restrict agent tool access | Native | Subagents docs: tool allowlist |
| `disallowedTools` field to deny specific tools | Native | Subagents docs: tool denylist |
| `model` field for agent-specific model | Native | Subagents docs: model field |
| `permissionMode` for agent permission override | Native | Subagents docs: permission modes |
| `maxTurns` for agent turn limits | Native | Subagents docs: maxTurns field |
| `skills` for preloading skills into agent | Native | Subagents docs: skills field |
| `hooks` scoped to agent lifecycle | Native | Subagents docs: hooks in frontmatter |
| `memory` field (scope: user, project, local) | Native | Subagents docs: memory field |
| `background` for background task execution | Native | Subagents docs: background field |
| `effort` for effort level override | Native | Subagents docs: effort field |
| `isolation` (worktree) for isolated execution | Native | Subagents docs: isolation field |
| `color` for UI display color | Native | Subagents docs: color field |
| `initialPrompt` for auto-submitted first turn | Native | Subagents docs: initialPrompt field |
| `mcpServers` scoped to a subagent | Native | Subagents docs: mcpServers field |
| Automatic delegation based on description | Native | Subagents docs: automatic delegation |
| Subagents can spawn subagents, three layers deep by default | Native | Subagents docs: nested subagents |
| `omitClaudeMd` to start a subagent without CLAUDE.md files | Native | Subagents docs: omitClaudeMd field |
| `autoCompactWindow` to lower a subagent's auto-compact window | Native | Subagents docs: autoCompactWindow field |
| portfolio-orchestrator as primary orchestrator | Convention | StoryForge convention |
| Specialist agents (planner, implementer, etc.) | Convention | StoryForge convention |
| Agile enforcement in agent prompts | Convention | StoryForge convention |

## Skills

| Capability | Classification | Anthropic Source |
|---|---|---|
| `~/.claude/skills/<name>/SKILL.md` for user-level | Native | Skills docs: user-level storage |
| `.claude/skills/<name>/SKILL.md` for project-level | Native | Skills docs: project-level storage |
| YAML frontmatter (name, description, etc.) | Native | Skills docs: supported frontmatter fields |
| `$ARGUMENTS` substitution in skill content | Native | Skills docs: string substitutions |
| `disable-model-invocation` for manual-only skills | Native | Skills docs: invocation control |
| `user-invocable: false` for Claude-only skills | Native | Skills docs: invocation control |
| `context: fork` for subagent execution | Native | Skills docs: context field |
| `allowed-tools` for skill-scoped permissions | Native | Skills docs: allowed-tools field |
| `disallowed-tools` to remove tools while a skill is active | Native | Skills docs: disallowed-tools field |
| `model` for skill-specific model override | Native | Skills docs: model field |
| `effort` for skill effort level | Native | Skills docs: effort field |
| `agent` for specifying subagent type with fork | Native | Skills docs: agent field |
| `arguments` for named positional argument declarations | Native | Skills docs: arguments field |
| `hooks` for skill-scoped lifecycle hooks | Native | Skills docs: hooks field |
| `paths` for glob-based auto-activation | Native | Skills docs: paths field |
| `Skill(name)` / `Skill(name *)` permission rule syntax | Native | Permissions docs: Skill tool rules |
| `PowerShell(<cmd>)` permission rule syntax | Native | Permissions docs: PowerShell rules |
| `Agent(AgentName)` permission rule syntax for subagents | Native | Permissions docs: Agent tool rules |
| `shell` for shell type (bash/powershell) | Native | Skills docs: shell field |
| `$ARGUMENTS[N]` / `$N` positional arguments | Native | Skills docs: argument substitutions |
| `${CLAUDE_SESSION_ID}` substitution variable | Native | Skills docs: session variable |
| `${CLAUDE_SKILL_DIR}` substitution variable | Native | Skills docs: skill directory variable |
| `${CLAUDE_EFFORT}` substitution variable for active effort level | Native | Skills docs: effort variable |
| Inline shell injection with `` !`command` `` | Native | Skills docs: shell injection syntax |
| Kanban bootstrap as a skill | Convention | StoryForge convention |
| Story writing as a skill | Convention | StoryForge convention |
| Sprint grooming as a skill | Convention | StoryForge convention |

## Hooks

| Capability | Classification | Anthropic Source |
|---|---|---|
| `SessionStart` hook for session initialization | Native | Hooks docs: SessionStart event |
| `Setup` hook for one-time init (`--init-only` / `--init` / `--maintenance`) | Native | Hooks docs: Setup event |
| `PreToolUse` hook for pre-execution validation | Native | Hooks docs: PreToolUse event |
| `PostToolUse` hook for post-execution actions | Native | Hooks docs: PostToolUse event |
| `Stop` hook for completion checks | Native | Hooks docs: Stop event |
| `UserPromptSubmit` hook for prompt interception | Native | Hooks docs: UserPromptSubmit event |
| `Notification` hook for desktop alerts | Native | Hooks docs: Notification event |
| `InstructionsLoaded` hook for instruction debugging | Native | Hooks docs: InstructionsLoaded event |
| `PermissionRequest` hook for permission interception | Native | Hooks docs: PermissionRequest event |
| `PermissionDenied` hook for denial handling | Native | Hooks docs: PermissionDenied event |
| `PostToolUseFailure` hook for tool failure handling | Native | Hooks docs: PostToolUseFailure event |
| `SubagentStart` / `SubagentStop` lifecycle hooks | Native | Hooks docs: subagent lifecycle events |
| `TaskCreated` / `TaskCompleted` for agent teams | Native | Hooks docs: task lifecycle events |
| `TeammateIdle` for agent team coordination | Native | Hooks docs: TeammateIdle event |
| `ConfigChange` hook for config file changes | Native | Hooks docs: ConfigChange event |
| `CwdChanged` hook for directory changes | Native | Hooks docs: CwdChanged event |
| `FileChanged` hook for watched file changes | Native | Hooks docs: FileChanged event |
| `PreCompact` / `PostCompact` for context compaction | Native | Hooks docs: compaction events |
| `WorktreeCreate` / `WorktreeRemove` lifecycle hooks | Native | Hooks docs: worktree events |
| `Elicitation` / `ElicitationResult` for MCP input | Native | Hooks docs: elicitation events |
| `SessionEnd` hook for session termination | Native | Hooks docs: SessionEnd event |
| `StopFailure` hook for API error handling | Native | Hooks docs: StopFailure event |
| `PreModelSwitch` / `PostModelSwitch` for model changes | Native | Hooks docs: model switch events |
| `PreSkillShellCommand` before a skill's injected shell command | Native | Hooks docs: PreSkillShellCommand event |
| `DirectoryAdded` when a working directory is added | Native | Hooks docs: DirectoryAdded event |
| `Interrupt` when a turn is interrupted | Native | Hooks docs: Interrupt event |
| `MessageDisplay` while assistant text is displayed | Native | Hooks docs: MessageDisplay event |
| `http` hook handler type (webhooks) | Native | Hooks docs: http handler type |
| `prompt` hook handler type (LLM-evaluated) | Native | Hooks docs: prompt handler type |
| `agent` hook handler type (agent-evaluated) | Native | Hooks docs: agent handler type |
| `mcp_tool` hook handler type (MCP server tool call) | Native | Hooks docs: mcp_tool handler type |
| `UserPromptExpansion` hook for slash command expansion | Native | Hooks docs: UserPromptExpansion event |
| `PostToolBatch` hook after parallel tool batch resolves | Native | Hooks docs: PostToolBatch event |
| `${CLAUDE_PLUGIN_ROOT}` in hook commands | Native | Hooks docs: plugin environment variables |
| `${CLAUDE_PLUGIN_DATA}` in hook commands | Native | Hooks docs: plugin environment variables |
| `if` conditional field for permission filtering | Native | Hooks docs: if field |
| `statusMessage` for custom spinner text | Native | Hooks docs: statusMessage field |
| `once` flag for single execution per session | Native | Hooks docs: once field |
| `async` flag for background execution | Native | Hooks docs: async field |
| `asyncRewake` flag (background hook wakes Claude on exit code 2) | Native | Hooks docs: asyncRewake field |
| `shell` field for handler shell type | Native | Hooks docs: shell field |
| Exit code 2 to block actions | Native | Hooks docs: exit code behavior |
| JSON response format for structured control | Native | Hooks docs: structured JSON response |
| Hook matchers with regex patterns | Native | Hooks docs: hook matchers |
| `$CLAUDE_PROJECT_DIR` in hook commands | Native | Hooks docs: environment variables |
| `$CLAUDE_ENV_FILE` for persistent env in SessionStart | Native | Hooks docs: environment variables |
| `permissionDecision: "defer"` for Agent SDK integration | Native | Hooks docs: PreToolUse defer decision |
| `allowedEnvVars` for HTTP hook header interpolation | Native | Hooks docs: http handler security |
| `terminalSequence` JSON field for OSC notifications (v2.1.141+) | Native | Hooks docs: terminalSequence field |
| `systemMessage` JSON field shown to the user | Native | Hooks docs: JSON output |
| `additionalContext` JSON field added to Claude's context | Native | Hooks docs: JSON output |
| Destructive command guardrails | Enforcement | Permissions docs: Bash and PowerShell deny rules |
| Session-start context injection | Convention | StoryForge convention using native SessionStart |
| Agile discipline enforcement via hooks | Convention | StoryForge convention using native hooks |

## Kanban Delivery System

| Capability | Classification | Anthropic Source |
|---|---|---|
| `.kanban/` directory with markdown artifacts | Convention | StoryForge convention, not an Anthropic native feature |
| Initiative > Feature > Story > Task hierarchy | Convention | StoryForge convention |
| Board states: Backlog, Ready, In Progress, Review, Done | Convention | StoryForge convention |
| Story template with structured fields | Convention | StoryForge convention |
| Independent review of high-risk stories (`Risk`, `Reviewed`) | Convention | StoryForge convention, reported by `kanban.py check` |
| Handover section for the next session | Convention | StoryForge convention |
| Dependency loop and work order checks (`kanban.py check`) | Convention | StoryForge convention |
| Board generated from story and feature files (`kanban.py`) | Convention | StoryForge convention using a native PostToolUse hook |
| `.claude/storyforge/` directory for project tools | Convention | StoryForge convention |
| Sprint planning artifacts | Convention | StoryForge convention |
| Kanban dashboard CLI tool (Python) | Convention | StoryForge convention |
| Dashboard skill (/dashboard) | Convention | StoryForge convention using native skill |

## Cross-Platform Support

| Capability | Classification | Anthropic Source |
|---|---|---|
| Bash scripts for macOS/Linux/Git Bash | Convention | StoryForge convention |
| PowerShell scripts for Windows | Convention | StoryForge convention |
| Python dashboard (stdlib only) | Convention | StoryForge convention |

## Upstream Adaptation

| Capability | Classification | Anthropic Source |
|---|---|---|
| Release watch process | Convention | StoryForge convention |
| Changelog adaptation workflow | Convention | StoryForge convention |
| Migration templates | Convention | StoryForge convention |
| Impact classification (no impact, docs, config, etc.) | Convention | StoryForge convention |
| Automated upstream monitoring via content hashing | Convention | StoryForge convention |
| GitHub Action cron for monthly doc checks | Convention | StoryForge convention |
| Claude Code scheduled trigger for monitoring | Native | Scheduled tasks docs: cloud remote agents |
| `/loop` bundled skill for session-scoped polling | Native | Scheduled tasks docs: /loop skill |
| `loop.md` for custom default loop prompt | Native | Scheduled tasks docs: loop.md customization |
| Desktop scheduled tasks (local, persistent) | Native | Scheduled tasks docs: desktop scheduled tasks |
| Cloud scheduled tasks (remote, durable) | Native | Scheduled tasks docs: cloud scheduled tasks |
| `CronCreate` / `CronList` / `CronDelete` tools | Native | Scheduled tasks docs: cron tools |
| upstream-monitor agent (sonnet, automated) | Native | Subagents docs: model, maxTurns fields |
| /upstream-check skill for manual trigger | Native | Skills docs: user-invocable skills |

## CLI Integration

| Capability | Classification | Anthropic Source |
|---|---|---|
| `claude -p` for non-interactive execution | Native | CLI docs: --print flag |
| `--agent` flag for session-wide agent | Native | CLI docs: --agent flag |
| `--permission-mode` for safety modes | Native | CLI docs: --permission-mode flag |
| `--append-system-prompt` for additional context | Native | CLI docs: append-system-prompt flag |
| `--bare` for minimal startup | Native | CLI docs: --bare flag |
| `--worktree` for parallel sessions | Native | CLI docs: --worktree flag |
| Install/bootstrap scripts using CLI | Convention | StoryForge convention using native CLI |

## Models & Runtime Modes

| Capability | Classification | Anthropic Source |
|---|---|---|
| Session model chosen by the user or the account default | Native | Model configuration docs |
| `model: inherit` in agent frontmatter (default) | Native | Subagents docs: model field |
| `/fast` slash command for low-latency sessions | Native | Fast mode docs: supported on some Opus and Fable models |
| Extended thinking budget | Native | Extended thinking docs |
| Prompt caching (five-minute or one-hour TTL) | Native | Prompt caching docs |
| StoryForge does not pin model IDs in templates | Convention | StoryForge convention to auto-adopt new releases |
