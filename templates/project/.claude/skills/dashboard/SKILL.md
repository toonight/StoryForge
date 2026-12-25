---
name: dashboard
description: Display the StoryForge Kanban dashboard showing board status, features, active stories, sprint progress, and recent activity. Use to get a quick overview of project delivery state.
paths:
  - ".kanban/**/*"
---

# StoryForge Dashboard

Display the Kanban dashboard for the current project.

## Instructions

Run the StoryForge dashboard script to display the current project delivery state
(use `python3` or `py` if `python` is not available):

```bash
python .claude/storyforge/dashboard.py .
```

If the user wants a visual board, start the web UI in the background instead:

```bash
python .claude/storyforge/kanban_webui.py .
```

If the output has a WARNINGS section, report it and propose a fix for each item.

If the scripts are not installed, read the .kanban/ files directly and present a summary:

1. Read the story files in `.kanban/stories/` - count stories per status
2. For active stories, show progress on acceptance criteria
3. Read `.kanban/sprint.md` - show progress of the sprint's stories
4. Read `.kanban/changelog.md` - show last 5 entries

Present the information in a clear, structured format.
