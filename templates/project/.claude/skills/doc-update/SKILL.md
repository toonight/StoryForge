---
name: doc-update
description: Update StoryForge delivery artifacts after work is completed. Updates story status, board, changelog, and captures follow-ups. Use after completing implementation work.
paths:
  - ".kanban/stories/*.md"
---

# Documentation Update

Update StoryForge delivery artifacts after work is completed.

## Instructions

1. Ask the user (or determine from context):
   - Which Story was completed or updated?
   - What was the new status? (Ready, In Progress, Review, Done)
   - What was accomplished?
   - Any follow-ups or discoveries?
   - Any decisions that need recording?

2. Update the Story file in `.kanban/stories/`:
   - Change the Status field, and the Progress line (what the board shows next to the Story)
   - Check off completed acceptance criteria
   - Add implementation notes if relevant
   - Add validation notes if tests were run
   - Add follow-ups if discovered
   - If work stops before Done, fill in the Handover section: what is finished, what
     was checked and how, what is still open
   - Before setting a high-risk Story (`Risk: High`) to Done, have the `reviewer` agent
     review it, and write `YYYY-MM-DD, who reviewed it, result` in `Reviewed`

3. Update the Feature file in `.kanban/features/` if its Status changed
   (for example, all its Stories are Done). Do not edit `.kanban/board.md`: the
   PostToolUse hook regenerates it from the Story and Feature files. If it is out
   of date, run `python .claude/storyforge/kanban.py sync`.

4. Update `.kanban/changelog.md`:
   - Add today's date header if not present
   - Add a bullet point describing what was done

5. If follow-ups were discovered:
   - Add them to `.kanban/backlog.md` under "Discovered During Implementation"
   - Include enough context to be actionable later

6. If an architectural decision was made:
   - Add a decision record to `.kanban/decisions.md`
   - Use the next sequential DECISION-NNN number

7. Confirm all updates were made and summarize what changed
